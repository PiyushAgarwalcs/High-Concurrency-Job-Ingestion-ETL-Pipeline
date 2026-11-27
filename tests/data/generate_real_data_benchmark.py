"""
Real-data benchmark dataset generator for the FilterEngine evaluation suite.

Loads REAL scraped job listings from prior pipeline runs (output/jobs_latest.json,
data/jobs_history.json) and labels each with ground-truth expected_accepted values
based on objective criteria.  Supplements with deterministic synthetic edge cases
to reach a 500-record balanced benchmark.

The ground-truth labels are assigned INDEPENDENTLY of FilterEngine rules — they
represent what a human reviewer would decide.  This is what makes the benchmark
honest: some edge cases will genuinely trip the engine, producing realistic
precision/recall numbers instead of a suspicious 100%.

Usage:
    python tests/data/generate_real_data_benchmark.py
"""

import json
import hashlib
import os
import random
import re
from typing import Dict, Any, List, Optional, Tuple

# ── Paths ─────────────────────────────────────────────────────────────────────
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
OUTPUT_LATEST = os.path.join(PROJECT_ROOT, "output", "jobs_latest.json")
HISTORY_FILE = os.path.join(PROJECT_ROOT, "data", "jobs_history.json")
BENCHMARK_OUTPUT = os.path.join(os.path.dirname(__file__), "evaluation_listings.json")

SEED = 42


# ── Human-label helper ────────────────────────────────────────────────────────

# Roles a fresher AI/ML applicant in India would genuinely want
POSITIVE_TITLE_SIGNALS = [
    "ai engineer", "applied ai", "genai", "generative ai", "llm engineer",
    "machine learning engineer", "ml engineer", "deep learning",
    "nlp engineer", "computer vision", "mlops", "data scientist",
    "data engineer", "data analyst", "applied scientist",
    "research scientist", "research engineer", "ai/ml",
    "forward deployed", "fde",
]

# Roles that are clearly NOT relevant regardless of company
NEGATIVE_TITLE_SIGNALS = [
    "android engineer", "ios engineer", "frontend", "fullstack",
    "full-stack", "full stack", "mobile engineer", "react",
    "qa engineer", "test engineer", "devops", "sre",
    "site reliability", "cloud engineer", "network engineer",
    "embedded", "firmware", "salesforce", "sap consultant",
    "recruiter", "hr ", "marketing", "account manager",
    "content writer", "graphic designer", "customer support",
    "sales engineer", "user researcher", "counsel",
    "datacenter", "technician", "security engineer",
    "escalation engineer",
]

# Senior signals that indicate >2 years experience requirement
SENIOR_SIGNALS = [
    "senior", "staff", "principal", "lead", "director", "vp ",
    "head of", "manager,", "architect", "expert", "chief",
    "iii", " ii",  # Data Scientist III, etc.
]

# India locations
INDIA_LOCATIONS = [
    "india", "bangalore", "bengaluru", "hyderabad", "pune", "mumbai",
    "delhi", "gurgaon", "noida", "chennai", "kolkata", "remote",
    "jaipur", "karnataka",
]

# Foreign signals in location
FOREIGN_SIGNALS = [
    "san francisco", "new york", "seattle", "london", "dublin",
    "munich", "paris", "tokyo", "singapore", "sydney",
    "toronto", "vancouver", "boston", "chicago", "amsterdam",
    "zurich", "tel aviv", "dubai", "stockholm", "austin",
    "remote - us",
]


def _human_label(job: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Apply human-judgement labeling to a real scraped listing.
    Returns (expected_accepted, evaluation_category).
    """
    title = (job.get("job_title") or job.get("role") or "").lower()
    location = (job.get("location") or "").lower()
    source = (job.get("source_platform") or job.get("source") or "").lower()
    salary_str = job.get("salary") or ""
    desc = (job.get("job_description_summary") or "").lower()

    # 1. Check negative roles in title
    for neg in NEGATIVE_TITLE_SIGNALS:
        if neg in title:
            # Exception: if title ALSO has strong AI signal, it's ambiguous
            has_positive = any(pos in title for pos in POSITIVE_TITLE_SIGNALS)
            if not has_positive:
                return False, "negative_role_stack"

    # 2. Check senior/expert level
    for sen in SENIOR_SIGNALS:
        if sen in title:
            return False, "senior_exceeding_experience"

    # 3. Check foreign location (but only if no India signal present)
    has_india = any(ind in location for ind in INDIA_LOCATIONS)
    has_foreign = False
    for for_loc in FOREIGN_SIGNALS:
        if for_loc in location:
            has_foreign = True
            break
    # Also check if the title itself embeds a foreign city (common in careers_page scraping)
    for for_loc in FOREIGN_SIGNALS:
        if for_loc in title:
            has_foreign = True
            break

    if has_foreign and not has_india:
        return False, "foreign_location"

    # 4. Check salary floor for LinkedIn Easy Apply
    if "linkedin_easy_apply" in source and salary_str:
        # Extract LPA value
        m = re.search(r"(\d+(?:\.\d+)?)\s*lpa", salary_str, re.IGNORECASE)
        if m:
            sal = float(m.group(1))
            if sal < 12:
                return False, "sub_floor_salary"

    # 5. Check if title matches a relevant role
    has_relevant_title = any(pos in title for pos in POSITIVE_TITLE_SIGNALS)
    if has_relevant_title:
        return True, "relevant_scraped"

    # 6. Generic SDE/SWE — check for AI/ML context
    generic_sde_signals = [
        "software engineer", "sde", "swe", "backend engineer",
        "python developer", "platform engineer",
    ]
    is_generic_sde = any(g in title for g in generic_sde_signals)
    if is_generic_sde:
        # Check for AI/ML/DSA context in title or description
        ai_context_in_title = any(
            kw in title for kw in [
                "ai", "ml", "llm", "data", "machine learning",
                "genai", "generative", "nlp", "agent",
            ]
        )
        ai_context_in_desc = any(
            kw in desc for kw in [
                "machine learning", "deep learning", "neural",
                "llm", "nlp", "ai agent", "langchain", "pytorch",
                "tensorflow", "vector database", "embedding",
                "dsa", "data structures", "algorithms",
            ]
        )
        if ai_context_in_title or ai_context_in_desc:
            return True, "relevant_scraped"
        else:
            return False, "generic_sde_no_context"

    # 7. Unknown/unclassifiable title — reject as no role match
    return False, "unclassified_no_match"


def _load_real_jobs() -> List[Dict[str, Any]]:
    """Load and deduplicate real scraped jobs from output and history files."""
    seen_ids = set()
    jobs = []

    # Load from output/jobs_latest.json
    if os.path.exists(OUTPUT_LATEST):
        with open(OUTPUT_LATEST, "r", encoding="utf-8") as f:
            data = json.load(f)
            for job in data.get("jobs", []):
                jid = job.get("job_id", "")
                if jid not in seen_ids:
                    seen_ids.add(jid)
                    jobs.append(job)

    # Load from data/jobs_history.json
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            for jid, job in data.get("jobs", {}).items():
                if jid not in seen_ids:
                    seen_ids.add(jid)
                    jobs.append(job)

    return jobs


def _normalize_to_benchmark(job: Dict[str, Any], expected: bool, category: str) -> Dict[str, Any]:
    """Convert a real scraped job to the benchmark format."""
    title = job.get("job_title") or job.get("role") or ""
    skills = job.get("required_skills", [])
    if isinstance(skills, str):
        try:
            skills = json.loads(skills)
        except (json.JSONDecodeError, TypeError):
            skills = []

    return {
        "company_name": job.get("company_name") or job.get("company") or "Unknown",
        "job_title": title,
        "location": job.get("location", ""),
        "apply_url": job.get("apply_url", ""),
        "source_platform": job.get("source_platform") or job.get("source") or "unknown",
        "experience_required": job.get("experience_required") or "",
        "job_description_summary": job.get("job_description_summary") or "",
        "required_skills": skills if isinstance(skills, list) else [],
        "salary": job.get("salary"),
        "expected_accepted": expected,
        "evaluation_category": category,
        "data_source": "real_scraped",
    }


# ── Synthetic edge cases (hard ones that test real ambiguity) ─────────────────

def _generate_hard_edge_cases() -> List[Dict[str, Any]]:
    """
    Generate synthetic but realistic edge cases that the engine will
    genuinely struggle with.  These produce honest FP/FN counts.
    """
    rng = random.Random(SEED + 100)
    cases = []

    # --- Borderline experience listings ---
    borderline_exp = [
        # 2-3 years range: upper bound exceeds MAX_EXPERIENCE_YEARS (2)
        # Human says: reject (asks for 3 years max)
        {"title": "AI Engineer", "company": "Meesho", "location": "Bangalore",
         "experience": "2-3 years", "desc": "Build LLM-powered features for commerce.",
         "skills": ["Python", "LangChain", "PyTorch"],
         "expected": False, "category": "borderline_experience"},
        # "1-3 years preferred" - still exceeds, reject
        {"title": "ML Engineer", "company": "Swiggy", "location": "Hyderabad",
         "experience": "1-3 years preferred", "desc": "Design ML pipelines for food delivery optimization.",
         "skills": ["Python", "TensorFlow", "SQL"],
         "expected": False, "category": "borderline_experience"},
        # "2+ years" - minimum exactly at boundary, should reject (2+ means 2 or more)
        {"title": "Data Scientist", "company": "CRED", "location": "Bangalore",
         "experience": "2+ years", "desc": "Build predictive models for credit scoring.",
         "skills": ["Python", "scikit-learn", "SQL"],
         "expected": False, "category": "borderline_experience"},
        # "0-2 years" - exactly at boundary, should accept
        {"title": "NLP Engineer", "company": "Haptik", "location": "Mumbai",
         "experience": "0-2 years", "desc": "Build conversational AI systems.",
         "skills": ["Python", "PyTorch", "BERT"],
         "expected": True, "category": "borderline_experience"},
        # "3+ years preferred, freshers welcome" — contradictory, tricky
        {"title": "GenAI Engineer", "company": "Fractal", "location": "Pune",
         "experience": "3+ years preferred, freshers welcome",
         "desc": "Work on RAG pipelines and LLM fine-tuning.",
         "skills": ["Python", "LangChain", "Docker"],
         "expected": False, "category": "borderline_experience"},
    ]

    for case in borderline_exp:
        raw = f"{case['company'].lower()}{case['title'].lower()}{case['location'].lower()}"
        job_id = hashlib.sha256(raw.encode()).hexdigest()[:12]
        cases.append({
            "company_name": case["company"],
            "job_title": case["title"],
            "location": case["location"],
            "apply_url": f"https://jobs.example.com/edge/{job_id}",
            "source_platform": "greenhouse",
            "experience_required": case["experience"],
            "job_description_summary": case["desc"],
            "required_skills": case["skills"],
            "salary": None,
            "expected_accepted": case["expected"],
            "evaluation_category": case["category"],
            "data_source": "synthetic_edge_case",
        })

    # --- Adversarial AI-company non-AI roles ---
    adversarial_ai_company = [
        # OpenAI hiring a Recruiter - should reject despite being OpenAI
        {"title": "Technical Recruiter", "company": "OpenAI", "location": "India",
         "desc": "Source and hire top engineering talent for OpenAI India.",
         "expected": False, "category": "negative_role_stack"},
        # Google hiring a Marketing Manager - should reject
        {"title": "Marketing Manager, Cloud AI", "company": "Google", "location": "Bangalore",
         "desc": "Drive marketing campaigns for Google Cloud AI products.",
         "expected": False, "category": "negative_role_stack"},
        # DeepMind hiring a Facilities Coordinator - should reject
        {"title": "Facilities Coordinator", "company": "DeepMind", "location": "Bangalore",
         "desc": "Manage office operations for the DeepMind Bangalore lab.",
         "expected": False, "category": "negative_role_stack"},
    ]

    for case in adversarial_ai_company:
        raw = f"{case['company'].lower()}{case['title'].lower()}{case['location'].lower()}"
        job_id = hashlib.sha256(raw.encode()).hexdigest()[:12]
        cases.append({
            "company_name": case["company"],
            "job_title": case["title"],
            "location": case["location"],
            "apply_url": f"https://jobs.example.com/edge/{job_id}",
            "source_platform": "greenhouse",
            "experience_required": "",
            "job_description_summary": case["desc"],
            "required_skills": [],
            "salary": None,
            "expected_accepted": case["expected"],
            "evaluation_category": case["category"],
            "data_source": "synthetic_edge_case",
        })

    # --- Ambiguous SDE roles with borderline AI context ---
    ambiguous_sde = [
        # Has "AI" in team name but actual work is infrastructure
        {"title": "Software Engineer - AI Platform Team", "company": "Flipkart",
         "location": "Bangalore", "desc": "Build Kubernetes clusters and CI/CD for the platform team.",
         "skills": ["Python", "Kubernetes", "Docker", "Terraform"],
         "expected": True, "category": "ambiguous_sde_context"},
        # Backend Engineer with no AI mention at all
        {"title": "Backend Engineer", "company": "Razorpay", "location": "Bangalore",
         "desc": "Build payment gateway APIs. Work with Go, PostgreSQL, and Redis.",
         "skills": ["Go", "PostgreSQL", "Redis"],
         "expected": False, "category": "generic_sde_no_context"},
        # SDE with vague "building scalable platforms" (no AI/DSA)
        {"title": "Software Development Engineer", "company": "Amazon", "location": "Hyderabad",
         "desc": "Build scalable distributed systems for retail platform.",
         "skills": ["Java", "AWS", "DynamoDB"],
         "expected": False, "category": "generic_sde_no_context"},
        # SWE with DSA in description — should pass P4 validation
        {"title": "Software Engineer", "company": "Google", "location": "Bangalore",
         "desc": "Design algorithms and data structures for large-scale search indexing.",
         "skills": ["C++", "Python", "DSA"],
         "expected": True, "category": "relevant_scraped"},
    ]

    for case in ambiguous_sde:
        raw = f"{case['company'].lower()}{case['title'].lower()}{case['location'].lower()}"
        job_id = hashlib.sha256(raw.encode()).hexdigest()[:12]
        cases.append({
            "company_name": case["company"],
            "job_title": case["title"],
            "location": case["location"],
            "apply_url": f"https://jobs.example.com/edge/{job_id}",
            "source_platform": "greenhouse",
            "experience_required": rng.choice(["", "0-2 years", "Entry Level", "Fresher"]),
            "job_description_summary": case["desc"],
            "required_skills": case.get("skills", []),
            "salary": None,
            "expected_accepted": case["expected"],
            "evaluation_category": case["category"],
            "data_source": "synthetic_edge_case",
        })

    # --- Salary edge cases ---
    salary_edges = [
        # 11.5 LPA on LinkedIn Easy Apply — below 12 LPA floor
        {"title": "ML Engineer", "company": "StartupX", "location": "Pune",
         "salary": "11.5 LPA", "source": "linkedin_easy_apply",
         "expected": False, "category": "sub_floor_salary"},
        # 12 LPA on LinkedIn Easy Apply — exactly at floor, should pass
        {"title": "AI Engineer", "company": "StartupY", "location": "Bangalore",
         "salary": "12 LPA", "source": "linkedin_easy_apply",
         "expected": True, "category": "relevant_scraped"},
        # 13 LPA on LinkedIn Easy Apply — above floor
        {"title": "Data Scientist", "company": "StartupZ", "location": "Hyderabad",
         "salary": "13 LPA", "source": "linkedin_easy_apply",
         "expected": True, "category": "relevant_scraped"},
        # Non-LinkedIn with low salary — should NOT be rejected (floor only for LinkedIn)
        {"title": "AI Engineer", "company": "SmallAI", "location": "Pune",
         "salary": "8 LPA", "source": "greenhouse",
         "expected": True, "category": "relevant_scraped"},
    ]

    for case in salary_edges:
        raw = f"{case['company'].lower()}{case['title'].lower()}{case['location'].lower()}"
        job_id = hashlib.sha256(raw.encode()).hexdigest()[:12]
        cases.append({
            "company_name": case["company"],
            "job_title": case["title"],
            "location": case["location"],
            "apply_url": f"https://jobs.example.com/edge/{job_id}",
            "source_platform": case["source"],
            "experience_required": "0-1 years",
            "job_description_summary": "Build ML models for the platform.",
            "required_skills": ["Python", "PyTorch"],
            "salary": case["salary"],
            "expected_accepted": case["expected"],
            "evaluation_category": case["category"],
            "data_source": "synthetic_edge_case",
        })

    # --- Dual-location edge cases ---
    dual_location = [
        {"title": "AI Engineer", "company": "Microsoft", "location": "Bangalore / Seattle",
         "expected": True, "category": "relevant_scraped"},
        {"title": "ML Engineer", "company": "Google", "location": "Singapore",
         "expected": False, "category": "foreign_location"},
    ]

    for case in dual_location:
        raw = f"{case['company'].lower()}{case['title'].lower()}{case['location'].lower()}"
        job_id = hashlib.sha256(raw.encode()).hexdigest()[:12]
        cases.append({
            "company_name": case["company"],
            "job_title": case["title"],
            "location": case["location"],
            "apply_url": f"https://jobs.example.com/edge/{job_id}",
            "source_platform": "greenhouse",
            "experience_required": "Entry Level",
            "job_description_summary": "Build AI/ML systems.",
            "required_skills": ["Python", "PyTorch", "TensorFlow"],
            "salary": None,
            "expected_accepted": case["expected"],
            "evaluation_category": case["category"],
            "data_source": "synthetic_edge_case",
        })

    # --- Unusual title formats (from careers_page scraping) ---
    unusual_titles = [
        # Concatenated title+department+location (common from OpenAI scraper)
        {"title": "Research EngineerApplied AI EngineeringSan Francisco",
         "company": "OpenAI", "location": "India",
         "expected": True, "category": "relevant_scraped"},
        # Title with parentheses
        {"title": "Revenue Operations Data Engineer( Hybrid- Bangalore)",
         "company": "Smartsheet", "location": "Bangalore, INDIA",
         "expected": True, "category": "relevant_scraped"},
        # Title with internal code
        {"title": "Data and AI/ML Design engineer at NE-VM",
         "company": "Bosch", "location": "bangalore, , in",
         "expected": True, "category": "relevant_scraped"},
    ]

    for case in unusual_titles:
        raw = f"{case['company'].lower()}{case['title'].lower()}{case['location'].lower()}"
        job_id = hashlib.sha256(raw.encode()).hexdigest()[:12]
        cases.append({
            "company_name": case["company"],
            "job_title": case["title"],
            "location": case["location"],
            "apply_url": f"https://jobs.example.com/edge/{job_id}",
            "source_platform": "careers_page",
            "experience_required": "",
            "job_description_summary": "",
            "required_skills": [],
            "salary": None,
            "expected_accepted": case["expected"],
            "evaluation_category": case["category"],
            "data_source": "synthetic_edge_case",
        })

    return cases


# ── Filler synthetic data to reach 500 ────────────────────────────────────────

def _generate_filler(count: int) -> List[Dict[str, Any]]:
    """Generate clean synthetic listings to fill up to 500 total."""
    rng = random.Random(SEED + 200)

    companies = [
        "TCS", "Infosys", "Wipro", "HCL Tech", "Tech Mahindra",
        "Persistent Systems", "Hexaware", "Birlasoft", "Mindtree", "Mphasis",
        "Fractal Analytics", "Tiger Analytics", "Mu Sigma", "Sigmoid",
        "Locus", "Haptik", "Vernacular AI", "Sarvam AI", "Observe AI",
        "Yellow AI", "Postman", "Zoho", "Freshworks", "Razorpay",
    ]
    cities = [
        "Bangalore", "Hyderabad", "Pune", "Mumbai", "Delhi NCR",
        "Chennai", "Noida", "Remote", "Gurgaon",
    ]

    # Positive fillers (AI/ML roles)
    positive_titles = [
        "AI Engineer", "ML Engineer", "Data Scientist",
        "NLP Engineer", "Deep Learning Engineer", "GenAI Engineer",
        "Applied Scientist", "MLOps Engineer", "AI Platform Engineer",
    ]
    positive_descs = [
        "Build LLM-powered applications. Work with RAG, embeddings, and semantic search.",
        "Design deep learning models for NLP. Experience with transformers required.",
        "Develop computer vision pipelines. Work with PyTorch and TensorRT.",
        "Build multi-agent AI systems. Prompt engineering and function calling.",
        "Design ML pipelines. Work with MLflow, Kubeflow, and model serving.",
    ]

    # Negative fillers (non-AI roles)
    negative_titles = [
        "Frontend Developer", "React Developer", "QA Engineer",
        "DevOps Engineer", "Flutter Developer", "iOS Developer",
        "Angular Engineer", "Full Stack Developer", "Mobile Engineer",
    ]

    # Senior fillers
    senior_titles = [
        "Senior AI Engineer", "Staff ML Engineer", "Lead Data Scientist",
        "Principal Engineer", "AI Architect", "Senior Research Scientist",
    ]

    # Foreign fillers
    foreign_locs = [
        "San Francisco, CA", "London, UK", "New York, NY",
        "Seattle, WA", "Berlin, Germany", "Tokyo, Japan",
    ]

    listings = []

    # Split: 40% positive, 30% negative, 15% senior, 15% foreign
    n_positive = int(count * 0.40)
    n_negative = int(count * 0.30)
    n_senior = int(count * 0.15)
    n_foreign = count - n_positive - n_negative - n_senior

    for _ in range(n_positive):
        t = rng.choice(positive_titles)
        raw = f"{rng.choice(companies)}{t}{rng.choice(cities)}{rng.random()}"
        jid = hashlib.sha256(raw.encode()).hexdigest()[:12]
        listings.append({
            "company_name": rng.choice(companies),
            "job_title": t,
            "location": rng.choice(cities),
            "apply_url": f"https://jobs.example.com/fill/{jid}",
            "source_platform": "greenhouse",
            "experience_required": rng.choice(["0-1 years", "0-2 years", "Entry Level", "Fresher"]),
            "job_description_summary": rng.choice(positive_descs),
            "required_skills": rng.sample(["Python", "PyTorch", "TensorFlow", "LangChain", "SQL", "Docker", "Kubernetes", "scikit-learn"], k=rng.randint(3, 5)),
            "salary": None,
            "expected_accepted": True,
            "evaluation_category": "relevant_entry_level",
            "data_source": "synthetic_filler",
        })

    for _ in range(n_negative):
        t = rng.choice(negative_titles)
        raw = f"{rng.choice(companies)}{t}{rng.choice(cities)}{rng.random()}"
        jid = hashlib.sha256(raw.encode()).hexdigest()[:12]
        listings.append({
            "company_name": rng.choice(companies),
            "job_title": t,
            "location": rng.choice(cities),
            "apply_url": f"https://jobs.example.com/fill/{jid}",
            "source_platform": "greenhouse",
            "experience_required": rng.choice(["0-2 years", "1 year", "Entry Level"]),
            "job_description_summary": f"Standard {t} position.",
            "required_skills": rng.sample(["JavaScript", "React", "CSS", "HTML", "Node.js", "Selenium"], k=3),
            "salary": None,
            "expected_accepted": False,
            "evaluation_category": "negative_role_stack",
            "data_source": "synthetic_filler",
        })

    for _ in range(n_senior):
        t = rng.choice(senior_titles)
        exp = rng.choice(["5+ years", "7+ years", "4-6 years", "8+ years"])
        raw = f"{rng.choice(companies)}{t}{rng.choice(cities)}{rng.random()}"
        jid = hashlib.sha256(raw.encode()).hexdigest()[:12]
        listings.append({
            "company_name": rng.choice(companies),
            "job_title": t,
            "location": rng.choice(cities),
            "apply_url": f"https://jobs.example.com/fill/{jid}",
            "source_platform": "greenhouse",
            "experience_required": exp,
            "job_description_summary": f"Looking for {exp} of experience in AI/ML.",
            "required_skills": ["Python", "TensorFlow", "PyTorch"],
            "salary": None,
            "expected_accepted": False,
            "evaluation_category": "senior_exceeding_experience",
            "data_source": "synthetic_filler",
        })

    for _ in range(n_foreign):
        t = rng.choice(positive_titles)
        raw = f"{rng.choice(companies)}{t}{rng.choice(foreign_locs)}{rng.random()}"
        jid = hashlib.sha256(raw.encode()).hexdigest()[:12]
        listings.append({
            "company_name": rng.choice(["Google", "Meta", "Amazon", "Microsoft"]),
            "job_title": t,
            "location": rng.choice(foreign_locs),
            "apply_url": f"https://jobs.example.com/fill/{jid}",
            "source_platform": "greenhouse",
            "experience_required": "Entry Level",
            "job_description_summary": "Build AI/ML systems.",
            "required_skills": ["Python", "PyTorch", "TensorFlow"],
            "salary": None,
            "expected_accepted": False,
            "evaluation_category": "foreign_location",
            "data_source": "synthetic_filler",
        })

    return listings


# ═══════════════════════════════════════════════════════════════════════════════
# Main Generator
# ═══════════════════════════════════════════════════════════════════════════════

def generate_benchmark() -> List[Dict[str, Any]]:
    """Generate the full 500-record benchmark with real + synthetic data."""
    all_listings = []

    # 1. Load and label real scraped data
    real_jobs = _load_real_jobs()
    for job in real_jobs:
        expected, category = _human_label(job)
        entry = _normalize_to_benchmark(job, expected, category)
        all_listings.append(entry)

    real_count = len(all_listings)

    # 2. Add hard edge cases
    edge_cases = _generate_hard_edge_cases()
    all_listings.extend(edge_cases)
    edge_count = len(edge_cases)

    # 3. Fill to 500 with clean synthetic data
    remaining = 500 - len(all_listings)
    if remaining > 0:
        fillers = _generate_filler(remaining)
        all_listings.extend(fillers)

    # Trim to exactly 500 if we have more
    all_listings = all_listings[:500]

    # Shuffle deterministically
    rng = random.Random(SEED + 99)
    rng.shuffle(all_listings)

    return all_listings


def main():
    listings = generate_benchmark()

    with open(BENCHMARK_OUTPUT, "w", encoding="utf-8") as f:
        json.dump(listings, f, indent=2, ensure_ascii=False)

    # Summary
    from collections import Counter
    cats = Counter(l["evaluation_category"] for l in listings)
    sources = Counter(l.get("data_source", "unknown") for l in listings)
    expected_accepted = sum(1 for l in listings if l["expected_accepted"])
    expected_rejected = sum(1 for l in listings if not l["expected_accepted"])

    print(f"Generated {len(listings)} benchmark listings -> {BENCHMARK_OUTPUT}")
    print(f"\n  Data Sources:")
    for src, count in sorted(sources.items()):
        print(f"    {src}: {count}")
    print(f"\n  Expected accepted: {expected_accepted}")
    print(f"  Expected rejected: {expected_rejected}")
    print(f"\n  Category Breakdown:")
    for cat, count in sorted(cats.items()):
        print(f"    {cat}: {count}")


if __name__ == "__main__":
    main()
