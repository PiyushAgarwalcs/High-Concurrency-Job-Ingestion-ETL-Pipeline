"""
Generic career page scraper for companies with custom ATS (not Greenhouse/Lever/etc).
Fully async, works with the V2 ScraperManager.

Strategy (in priority order):
1. Extract structured job data from JSON-LD (schema.org JobPosting) embedded in the page
2. Extract jobs from inline JSON data blobs (React/Next.js __NEXT_DATA__, etc.)
3. Extract all <a> links whose text matches AI/ML/SWE title keywords
4. Fall back to structured card selectors (div/li/article with job-related class names)
5. Filter to India / Bangalore / Remote locations only
6. Return JobListings — location & role filtering happens in FilterEngine
"""

import json
import logging
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from config.search_terms import ATS_TITLE_KEYWORDS
from core.models import JobListing
from scrapers.base_scraper import BaseScraper

logger = logging.getLogger(__name__)

# Location tokens that indicate an India/Bangalore role
INDIA_LOCATION_TOKENS = re.compile(
    r"bangalore|bengaluru|karnataka|india|remote|pan.india|hyderabad|pune|chennai|"
    r"mumbai|delhi|gurugram|gurgaon|noida|work.from.home|wfh",
    re.IGNORECASE,
)

CARD_SELECTORS = [
    ("div",     re.compile(r"job|position|opening|career|role|listing|posting", re.I)),
    ("li",      re.compile(r"job|position|opening|career|role|listing|posting", re.I)),
    ("article", re.compile(r"job|position|opening|career|role|listing|posting", re.I)),
    ("tr",      re.compile(r"job|position|opening|career|role", re.I)),
]

# Pattern to find JSON data blobs commonly embedded by React/Next.js frameworks
_NEXT_DATA_RE = re.compile(
    r'<script\s+id="__NEXT_DATA__"\s+type="application/json"[^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)


class CustomCareerScraper(BaseScraper):
    """Async scraper for companies whose career pages use a bespoke/unknown ATS."""

    def __init__(self, session, semaphore):
        super().__init__("custom_career", session, semaphore)

    async def scrape(self, company_config: Dict[str, Any]) -> List[JobListing]:
        career_url = company_config.get("career_url", "")
        if not career_url:
            return []

        company_name = company_config.get("name", "Unknown")
        html = await self._get(career_url)
        if not html:
            logger.debug(f"[custom] No HTML for {company_name}")
            return []

        jobs: List[JobListing] = []
        seen_urls: set = set()

        try:
            soup = BeautifulSoup(html, "lxml")

            # Strategy 1: JSON-LD structured data (highest quality)
            jsonld_jobs = self._extract_from_jsonld(soup, career_url, company_config, seen_urls)
            if jsonld_jobs:
                jobs.extend(jsonld_jobs)
                logger.info(f"[custom] {company_name}: {len(jsonld_jobs)} jobs from JSON-LD")

            # Strategy 2: Next.js / React embedded JSON data
            nextdata_jobs = self._extract_from_nextdata(html, career_url, company_config, seen_urls)
            if nextdata_jobs:
                jobs.extend(nextdata_jobs)
                logger.info(f"[custom] {company_name}: {len(nextdata_jobs)} jobs from embedded JSON")

            # Strategy 3: Anchor tag scan
            jobs.extend(self._extract_from_links(soup, career_url, company_config, seen_urls))

            # Strategy 4: Card/row scan
            jobs.extend(self._extract_from_cards(soup, career_url, company_config, seen_urls))

        except Exception as e:
            logger.warning(f"[custom] Parse error for {company_name}: {e}")

        logger.info(f"[custom] {company_name}: {len(jobs)} relevant jobs total")
        return jobs

    # ── Strategy 1: JSON-LD (schema.org JobPosting) ──────────────────────────

    def _extract_from_jsonld(
        self, soup: BeautifulSoup, base_url: str, cfg: Dict, seen: set,
    ) -> List[JobListing]:
        """Extract jobs from <script type='application/ld+json'> blocks."""
        results = []
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
            except (json.JSONDecodeError, TypeError):
                continue

            postings = []
            if isinstance(data, dict):
                if data.get("@type") == "JobPosting":
                    postings.append(data)
                elif isinstance(data.get("@graph"), list):
                    postings.extend(
                        item for item in data["@graph"]
                        if isinstance(item, dict) and item.get("@type") == "JobPosting"
                    )
            elif isinstance(data, list):
                postings.extend(
                    item for item in data
                    if isinstance(item, dict) and item.get("@type") == "JobPosting"
                )

            for posting in postings:
                title = posting.get("title", "") or posting.get("name", "")
                url = posting.get("url", "") or posting.get("sameAs", "")
                if not url:
                    url = base_url
                if url in seen or not title:
                    continue
                seen.add(url)

                loc = ""
                job_loc = posting.get("jobLocation")
                if isinstance(job_loc, dict):
                    addr = job_loc.get("address", {})
                    if isinstance(addr, dict):
                        loc = addr.get("addressLocality", "") or addr.get("addressRegion", "")
                elif isinstance(job_loc, list):
                    parts = []
                    for jl in job_loc:
                        if isinstance(jl, dict):
                            addr = jl.get("address", {})
                            if isinstance(addr, dict):
                                parts.append(addr.get("addressLocality", ""))
                    loc = ", ".join(p for p in parts if p)

                job = self._make_job(title, loc or "India", url, cfg)
                if job:
                    results.append(job)

        return results

    # ── Strategy 2: Embedded framework JSON ──────────────────────────────────

    def _extract_from_nextdata(
        self, html: str, base_url: str, cfg: Dict, seen: set,
    ) -> List[JobListing]:
        """Extract jobs from __NEXT_DATA__ or similar embedded JSON."""
        results = []
        kws = [k.lower() for k in ATS_TITLE_KEYWORDS]

        m = _NEXT_DATA_RE.search(html)
        if not m:
            return results

        try:
            data = json.loads(m.group(1))
        except (json.JSONDecodeError, TypeError):
            return results

        # Walk the JSON tree looking for job-like objects
        self._walk_json_for_jobs(data, base_url, cfg, seen, kws, results, depth=0)
        return results

    def _walk_json_for_jobs(
        self, obj, base_url: str, cfg: Dict, seen: set,
        kws: List[str], results: List[JobListing], depth: int,
    ):
        """Recursively search JSON for objects that look like job postings."""
        if depth > 15:
            return
        if isinstance(obj, dict):
            # Heuristic: dict has a 'title' and either 'url' or 'slug' or 'id'
            title = obj.get("title", "") or obj.get("name", "")
            url = obj.get("url", "") or obj.get("apply_url", "") or obj.get("applyUrl", "")
            slug = obj.get("slug", "") or obj.get("id", "")

            if title and isinstance(title, str) and len(title) > 3:
                title_lower = title.lower()
                if any(kw in title_lower for kw in kws):
                    if not url and slug:
                        url = urljoin(base_url + "/", str(slug))
                    if not url:
                        url = base_url
                    if url not in seen:
                        seen.add(url)
                        loc = obj.get("location", "") or obj.get("locationName", "") or "India"
                        if isinstance(loc, dict):
                            loc = loc.get("name", "") or loc.get("city", "") or "India"
                        job = self._make_job(title, str(loc), url, cfg)
                        if job:
                            results.append(job)

            for v in obj.values():
                self._walk_json_for_jobs(v, base_url, cfg, seen, kws, results, depth + 1)

        elif isinstance(obj, list):
            for item in obj:
                self._walk_json_for_jobs(item, base_url, cfg, seen, kws, results, depth + 1)

    # ── Strategy 3: anchor tag scan ──────────────────────────────────────────

    def _extract_from_links(
        self,
        soup: BeautifulSoup,
        base_url: str,
        cfg: Dict,
        seen: set,
    ) -> List[JobListing]:
        results = []
        kws = [k.lower() for k in ATS_TITLE_KEYWORDS]

        for a in soup.find_all("a", href=True):
            text = a.get_text(strip=True)
            if not text or len(text) < 4 or len(text) > 200:
                continue
            text_lower = text.lower()
            if not any(kw in text_lower for kw in kws):
                continue

            href = a["href"]
            url = href if href.startswith("http") else urljoin(base_url, href)
            if url in seen:
                continue
            seen.add(url)

            location = self._find_nearby_location(a) or "India"
            job = self._make_job(text, location, url, cfg)
            if job:
                results.append(job)

        return results

    # ── Strategy 4: card/row scan ─────────────────────────────────────────────

    def _extract_from_cards(
        self,
        soup: BeautifulSoup,
        base_url: str,
        cfg: Dict,
        seen: set,
    ) -> List[JobListing]:
        results = []
        kws = [k.lower() for k in ATS_TITLE_KEYWORDS]

        for tag, cls_pattern in CARD_SELECTORS:
            for card in soup.find_all(tag, class_=cls_pattern):
                title_elem = (
                    card.find("h1") or card.find("h2") or card.find("h3")
                    or card.find("h4") or card.find("strong")
                    or card.find("a", href=True)
                )
                if not title_elem:
                    continue
                title = title_elem.get_text(strip=True)
                if not title or not any(kw in title.lower() for kw in kws):
                    continue

                link = card.find("a", href=True)
                if not link:
                    continue
                href = link["href"]
                url = href if href.startswith("http") else urljoin(base_url, href)
                if url in seen:
                    continue
                seen.add(url)

                location = self._find_nearby_location(card) or "India"
                job = self._make_job(title, location, url, cfg)
                if job:
                    results.append(job)

        return results

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _find_nearby_location(self, elem) -> Optional[str]:
        """Look for a location string near the element (siblings, parent text)."""
        for text in [elem.get_text(" ", strip=True),
                     elem.parent.get_text(" ", strip=True) if elem.parent else ""]:
            m = INDIA_LOCATION_TOKENS.search(text)
            if m:
                start = max(0, m.start() - 5)
                end = min(len(text), m.end() + 30)
                return text[start:end].strip()
        return None

    def _make_job(
        self, title: str, location: str, url: str, cfg: Dict
    ) -> Optional[JobListing]:
        if not url or not title:
            return None
        try:
            return JobListing(
                company_name=cfg["name"],
                job_title=title,
                location=location,
                apply_url=url,
                source_platform="custom_career",
                ats_provider="custom",
                company_category=cfg.get("category"),
                company_prestige_score=cfg.get("prestige_score", 6),
                job_description_summary=f"Career page listing | {cfg['name']} | {title}",
            )
        except Exception:
            return None
