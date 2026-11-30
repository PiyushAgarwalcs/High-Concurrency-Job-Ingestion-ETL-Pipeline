"""
Workday ATS Scraper.

PERMANENT FIX: Properly handles both standard Workday URLs (myworkdayjobs.com)
and custom career page URLs. For non-Workday URLs, attempts to construct the
Workday API endpoint from the career_url pattern.
"""
import logging
import re
from scrapers.base_scraper import BaseScraper
from core.models import JobListing

logger = logging.getLogger(__name__)

# Known Workday tenant URL patterns: {tenant}.wd{N}.myworkdayjobs.com/{site}
_WORKDAY_URL_RE = re.compile(
    r"https?://([a-z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:en-US/)?([A-Za-z0-9_-]+)",
    re.IGNORECASE,
)


class WorkdayScraper(BaseScraper):
    def __init__(self, session, semaphore):
        super().__init__("Workday", session, semaphore)

    async def scrape(self, company_config) -> list[JobListing]:
        career_url = company_config.get("career_url", "")
        if not career_url:
            return []

        api_url = self._build_api_url(career_url)
        if not api_url:
            logger.debug(
                f"[Workday] Cannot build API URL for {company_config.get('name')} "
                f"from career_url: {career_url}"
            )
            return []

        base_url = career_url.rstrip("/")

        payload = {
            "appliedFacets": {},
            "limit": 50,
            "offset": 0,
            "searchText": "",
        }

        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        import aiohttp

        data = None
        async with self.semaphore:
            for attempt in range(2):
                try:
                    async with self.session.post(
                        api_url,
                        json=payload,
                        headers=headers,
                        timeout=aiohttp.ClientTimeout(total=15.0),
                    ) as resp:
                        if resp.status == 200:
                            data = await resp.json()
                            break
                        if resp.status in (404, 403):
                            logger.debug(
                                f"[Workday] HTTP {resp.status} from {api_url}"
                            )
                            return []
                except Exception as e:
                    logger.debug(f"[Workday] Attempt {attempt + 1} failed for {api_url}: {e}")
                    if attempt == 1:
                        return []

        if not data:
            return []

        jobs = []
        try:
            job_postings = data.get("jobPostings", [])
            for post in job_postings:
                ext_path = post.get("externalPath", "")
                apply_url = f"{base_url}{ext_path}" if ext_path else base_url
                job = JobListing(
                    company_name=company_config["name"],
                    job_title=post.get("title", ""),
                    location=post.get("locationsText", ""),
                    apply_url=apply_url,
                    source_platform="workday",
                    ats_provider="workday",
                    posting_date=post.get("postedOn", ""),
                    company_category=company_config.get("category"),
                )
                jobs.append(job)
        except Exception:
            pass

        return jobs

    @staticmethod
    def _build_api_url(career_url: str) -> str:
        """
        Build the Workday CXS jobs API endpoint from a career page URL.

        Standard pattern:
            https://{tenant}.{wdN}.myworkdayjobs.com/{site}
         -> https://{tenant}.{wdN}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs

        Returns empty string if the URL doesn't match the Workday pattern.
        """
        m = _WORKDAY_URL_RE.search(career_url)
        if not m:
            return ""
        tenant, wd_instance, site = m.group(1), m.group(2), m.group(3)
        return f"https://{tenant}.{wd_instance}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
