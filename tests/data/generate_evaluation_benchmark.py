"""
Deterministic benchmark dataset generator for the FilterEngine evaluation suite.

Produces a stratified 500-record JSON fixture covering six classification scenarios:
  - 150 relevant entry-level AI/ML/Data Science listings (expected: accepted)
  - 100 senior-level listings exceeding MAX_EXPERIENCE_YEARS (expected: rejected)
  - 100 negative-stack listings (frontend, QA, DevOps, etc.) (expected: rejected)
  -  80 generic SDE/SWE listings WITHOUT AI/DSA context   (expected: rejected)
  -  40 foreign-location listings                         (expected: rejected)
  -  30 LinkedIn Easy Apply listings below 12 LPA floor   (expected: rejected)

Usage:
    python tests/data/generate_evaluation_benchmark.py
"""

import json
import hashlib
import os
import random
from typing import Dict, Any, List


# ── Seed for reproducibility ──────────────────────────────────────────────────
SEED = 42
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "evaluation_listings.json")


# ── Helper ────────────────────────────────────────────────────────────────────

def _make_listing(
    *,
    company: str,
    title: str,
    location: str,
    source_platform: str = "greenhouse",
    experience: str = "",
    description: str = "",
    skills: list = None,
    salary: str = None,
    expected_accepted: bool,
    category: str,
) -> Dict[str, Any]:
    """Build a single benchmark listing dict."""
    raw = f"{company.lower()}{title.lower()}{location.lower()}"
    job_id = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return {
        "company_name": company,
        "job_title": title,
        "location": location,
        "apply_url": f"https://jobs.example.com/{job_id[:12]}",
        "source_platform": source_platform,
        "experience_required": experience,
        "job_description_summary": description,
        "required_skills": skills or [],
        "salary": salary,
        "expected_accepted": expected_accepted,
        "evaluation_category": category,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Category 1: Relevant entry-level AI/ML/Data Science listings (150)
# ═══════════════════════════════════════════════════════════════════════════════

def _generate_relevant_listings() -> List[Dict]:
    companies_tier1 = [
        "Google", "Microsoft", "Amazon", "Meta", "Apple", "NVIDIA", "OpenAI",
        "Anthropic", "DeepMind", "Palantir", "Databricks", "Scale AI",
    ]
    companies_tier2 = [
        "Fractal Analytics", "Tiger Analytics", "Mu Sigma", "Sigmoid",
        "AbsoluteData", "Locus", "Haptik", "Vernacular AI", "Sarvam AI",
        "Observe AI", "Yellow AI", "Postman", "Zoho", "Freshworks", "Razorpay",
    ]
    companies_tier3 = [
        "TCS", "Infosys", "Wipro", "HCL Tech", "Tech Mahindra", "LTIMindtree",
        "Mphasis", "Persistent Systems", "Hexaware", "Birlasoft", "Mindtree",
        "Cyient", "KPIT Technologies",
    ]
    all_companies = companies_tier1 + companies_tier2 + companies_tier3

    titles_p1 = [
        "AI Engineer", "Applied AI Engineer", "AI Software Engineer",
        "LLM Engineer", "Generative AI Engineer", "AI Agent Engineer",
        "RAG Engineer", "AI Deployment Engineer", "AI Integration Engineer",
        "Forward Deployed Engineer", "Applied Research Engineer",
        "AI Product Engineer", "GenAI Engineer",
    ]
    titles_p2 = [
        "Machine Learning Engineer", "ML Engineer", "Deep Learning Engineer",
        "NLP Engineer", "Computer Vision Engineer", "MLOps Engineer",
        "AI Platform Engineer", "ML Platform Engineer", "AI/ML Engineer",
        "AI Infrastructure Engineer",
    ]
    titles_p3 = [
        "Data Scientist", "Junior Data Scientist", "Associate Data Scientist",
        "Applied Scientist", "Research Scientist", "Data Analyst",
        "Data Engineer", "AI/ML Analyst",
    ]
    titles_p4_valid = [
        "Software Engineer", "SDE", "Backend Engineer", "Python Developer",
        "Software Development Engineer", "SDE 1", "SWE",
    ]

    ai_descriptions = [
        "Build and deploy LLM-powered applications using LangChain and vector databases. Work with RAG pipelines and semantic search.",
        "Design and implement deep learning models for NLP tasks. Experience with transformers, fine-tuning, and model evaluation.",
        "Develop computer vision pipelines for real-time object detection. Work with PyTorch, ONNX, and TensorRT for inference optimization.",
        "Build multi-agent AI systems for enterprise automation. Experience with prompt engineering, function calling, and AI agent architectures.",
        "Design ML pipelines for production deployment. Work with MLflow, Kubeflow, and model serving infrastructure.",
        "Develop generative AI features for consumer products. Work with large language models, embeddings, and retrieval-augmented generation.",
        "Build AI-powered search and recommendation systems. Experience with vector databases, semantic embeddings, and ranking algorithms.",
        "Research and implement reinforcement learning algorithms for robotics applications. Strong background in neural networks required.",
        "Design NLP systems for multilingual text processing. Experience with BERT, GPT architectures, and natural language understanding.",
        "Build predictive modeling pipelines for financial risk assessment. Experience with machine learning, feature engineering, and model validation.",
    ]

    # SDE roles that mention AI/DSA context (should pass Priority 4 validation)
    sde_ai_descriptions = [
        "Build backend services for our machine learning platform. Work with model serving APIs, vector databases, and inference pipelines.",
        "Develop data structures and algorithms for high-performance AI inference. Strong DSA and competitive programming background required.",
        "Build the backend for our LLM-powered chatbot. Work with embeddings, semantic search, and AI agent orchestration.",
        "Design scalable systems for our deep learning training infrastructure. Experience with distributed systems and neural network optimization.",
        "Develop APIs for our NLP platform. Experience with natural language processing, text classification, and ML model integration.",
    ]

    indian_cities = [
        "Bangalore", "Bengaluru", "Hyderabad", "Pune", "Mumbai",
        "Gurgaon", "Noida", "Delhi NCR", "Chennai", "Remote",
        "Bangalore, India", "Hyderabad, India", "Remote India",
    ]

    experience_values = [
        "0-1 years", "0-2 years", "1 year", "Entry Level",
        "Fresher", "New Grad", "0 years", "1-2 years",
        "Fresh Graduate", "Campus Hiring",
    ]

    rng = random.Random(SEED)
    listings = []

    # 110 listings from P1/P2/P3 roles
    for i in range(110):
        if i < 40:
            title = rng.choice(titles_p1)
        elif i < 75:
            title = rng.choice(titles_p2)
        else:
            title = rng.choice(titles_p3)

        listings.append(_make_listing(
            company=rng.choice(all_companies),
            title=title,
            location=rng.choice(indian_cities),
            experience=rng.choice(experience_values),
            description=rng.choice(ai_descriptions),
            skills=rng.sample(["Python", "PyTorch", "TensorFlow", "LangChain", "SQL", "Docker", "Kubernetes", "scikit-learn", "Pandas", "NumPy"], k=rng.randint(3, 6)),
            expected_accepted=True,
            category="relevant_entry_level",
        ))

    # 40 SDE roles with AI/DSA validation (should be accepted)
    for i in range(40):
        listings.append(_make_listing(
            company=rng.choice(all_companies),
            title=rng.choice(titles_p4_valid),
            location=rng.choice(indian_cities),
            experience=rng.choice(experience_values),
            description=rng.choice(sde_ai_descriptions),
            skills=rng.sample(["Python", "C++", "Java", "DSA", "Machine Learning", "PyTorch", "Docker", "SQL", "Redis", "gRPC"], k=rng.randint(3, 5)),
            expected_accepted=True,
            category="relevant_entry_level",
        ))

    return listings


# ═══════════════════════════════════════════════════════════════════════════════
# Category 2: Senior listings exceeding experience (100)
# ═══════════════════════════════════════════════════════════════════════════════

def _generate_senior_listings() -> List[Dict]:
    senior_titles = [
        "Senior AI Engineer", "Senior Machine Learning Engineer",
        "Senior Data Scientist", "Senior NLP Engineer",
        "Staff ML Engineer", "Lead AI Engineer",
        "Principal Data Scientist", "Senior Software Engineer",
        "Lead Data Engineer", "Staff Software Engineer",
        "Senior Backend Engineer", "Senior Python Developer",
        "AI Architect", "ML Architect",
        "Director of AI", "VP Engineering",
        "Head of Data Science", "Manager, Machine Learning",
        "Senior Research Scientist", "Staff AI Engineer",
    ]
    companies = [
        "Google", "Microsoft", "Amazon", "Meta", "NVIDIA", "Adobe",
        "Uber", "LinkedIn", "Netflix", "Stripe", "Airbnb", "Snap",
        "Salesforce", "VMware", "Oracle", "SAP", "Cisco", "Intel",
        "Qualcomm", "Samsung",
    ]
    rng = random.Random(SEED + 1)
    listings = []
    for i in range(100):
        title = senior_titles[i % len(senior_titles)]
        exp = rng.choice(["5+ years", "3-5 years", "4+ years", "6+ years",
                          "7+ years", "8+ years", "10+ years", "5-7 years"])
        listings.append(_make_listing(
            company=rng.choice(companies),
            title=title,
            location=rng.choice(["Bangalore", "Hyderabad", "Pune", "Remote", "Mumbai"]),
            experience=exp,
            description=f"Looking for experienced professionals with {exp} of experience in AI/ML systems.",
            skills=["Python", "TensorFlow", "PyTorch", "Kubernetes"],
            expected_accepted=False,
            category="senior_exceeding_experience",
        ))
    return listings


# ═══════════════════════════════════════════════════════════════════════════════
# Category 3: Negative role stack (100)
# ═══════════════════════════════════════════════════════════════════════════════

def _generate_negative_role_listings() -> List[Dict]:
    negative_titles = [
        "Frontend Developer", "React Developer", "Angular Engineer",
        "Vue Developer", "UI Engineer", "UX Designer", "Web Developer",
        "Full Stack Developer", "Fullstack Engineer", "Full-Stack Developer",
        "Android Developer", "iOS Engineer", "Flutter Developer",
        "React Native Developer", "Mobile Developer", "Mobile Engineer",
        "QA Engineer", "Test Engineer", "Automation Tester",
        "Quality Assurance Engineer", "Software Test Engineer",
        "DevOps Engineer", "Site Reliability Engineer", "Cloud Engineer",
        "Network Engineer", "Embedded Engineer", "Firmware Engineer",
        "Salesforce Developer", "SAP Consultant", "Technical Support Engineer",
        "Sales Engineer", "Recruiter", "HR Executive",
        "Marketing Executive", "Account Manager", "Content Writer",
        "Graphic Designer", "Customer Support Engineer",
        "Business Development Executive",
    ]
    companies = [
        "Flipkart", "Swiggy", "Zomato", "PhonePe", "Paytm", "Myntra",
        "Meesho", "CRED", "Ola", "Rapido", "Nykaa", "BigBasket",
        "Urban Company", "Cars24", "PolicyBazaar", "Lenskart",
        "ShareChat", "Dream11", "Groww", "Jupiter",
    ]
    rng = random.Random(SEED + 2)
    listings = []

    # Adversarial edge cases: company descriptions mentioning "machine learning" in boilerplate
    # but the actual role is frontend/QA/DevOps — these should still be rejected
    adversarial_boilerplate = [
        "We are a leading AI-first company transforming industries with machine learning. "
        "As a {title}, you will work on building beautiful user interfaces for our web platform. "
        "Experience with React, HTML, CSS required.",
        "Our platform uses advanced machine learning to deliver personalized experiences. "
        "As a {title}, you will be responsible for maintaining our CI/CD pipelines, "
        "cloud infrastructure on AWS, and monitoring dashboards.",
        "Join our AI-powered fintech startup! We leverage deep learning for fraud detection. "
        "As a {title}, you will design and execute test plans, write automation scripts, "
        "and ensure product quality across releases.",
        "We are building the future of AI-driven commerce. As a {title}, you will develop "
        "mobile applications using Flutter and Dart, ensuring smooth user experience.",
    ]

    # Staffing agency listings that mention AI but are actually placing non-AI roles
    staffing_adversarial = [
        "ABC Staffing is hiring on behalf of a leading AI/ML client. "
        "Role: {title}. Responsibilities include building responsive web interfaces, "
        "optimizing page load performance, and cross-browser compatibility testing.",
        "XYZ Recruitment partners with top AI companies. Current opening: {title}. "
        "You will manage cloud deployments, Kubernetes clusters, and infrastructure as code.",
    ]

    for i in range(100):
        title = negative_titles[i % len(negative_titles)]
        company = rng.choice(companies)

        if i < 4:
            # Adversarial: company boilerplate mentions ML but role is negative
            desc = adversarial_boilerplate[i].format(title=title)
        elif i < 6:
            # Staffing agency adversarial
            desc = staffing_adversarial[i - 4].format(title=title)
        elif i < 9:
            # RAG acronym collision (Red/Amber/Green status reporting, not Retrieval-Augmented Generation)
            rag_descs = [
                f"As a {title}, you will maintain RAG (Red/Amber/Green) status dashboards "
                "for project health monitoring. Update stakeholder reports weekly.",
                f"The {title} will track project RAG status across sprints. "
                "Manage Jira boards and ensure timely delivery of frontend components.",
                f"Monitor RAG ratings for all ongoing projects. As {title}, coordinate "
                "with product teams on release readiness and quality metrics.",
            ]
            desc = rag_descs[i - 6]
        else:
            desc = f"Standard {title} position. Work on core product features."

        listings.append(_make_listing(
            company=company,
            title=title,
            location=rng.choice(["Bangalore", "Hyderabad", "Pune", "Remote", "Mumbai", "Delhi NCR"]),
            experience=rng.choice(["0-2 years", "1 year", "Entry Level", "Fresher"]),
            description=desc,
            skills=rng.sample(["JavaScript", "React", "Node.js", "HTML", "CSS", "Swift", "Kotlin", "Flutter", "Selenium", "Jenkins", "Terraform", "AWS"], k=rng.randint(2, 4)),
            expected_accepted=False,
            category="negative_role_stack",
        ))
    return listings


# ═══════════════════════════════════════════════════════════════════════════════
# Category 4: Generic SDE/SWE WITHOUT AI/DSA context (80)
# ═══════════════════════════════════════════════════════════════════════════════

def _generate_generic_sde_listings() -> List[Dict]:
    sde_titles = [
        "Software Engineer", "Software Developer", "SDE", "SWE",
        "Backend Engineer", "Backend Developer", "Python Developer",
        "Platform Engineer", "Systems Engineer", "Software Development Engineer",
    ]
    generic_descriptions = [
        "Build and maintain RESTful APIs using Python and Flask. Work with PostgreSQL databases and Redis caching.",
        "Develop microservices for our e-commerce platform. Experience with Java, Spring Boot, and MySQL required.",
        "Design and implement backend services for our payment gateway. Work with Node.js, Express, and MongoDB.",
        "Build scalable web applications using Django. Experience with REST APIs, unit testing, and CI/CD pipelines.",
        "Develop features for our SaaS platform. Work with Ruby on Rails, PostgreSQL, and background job processing.",
        "Maintain and improve our internal tools. Experience with Go, gRPC, and containerized deployments.",
        "Build backend services for our logistics platform. Work with Java, Kafka, and distributed databases.",
        "Develop APIs for our fintech application. Experience with Python, FastAPI, and cloud services required.",
    ]
    companies = [
        "Accenture", "Cognizant", "Capgemini", "Deloitte", "PwC",
        "EY", "KPMG", "Mindtree", "Mphasis", "Hexaware",
        "Persistent Systems", "Birlasoft", "Cyient", "Zensar",
        "L&T Infotech", "Coforge", "NIIT Technologies",
    ]
    rng = random.Random(SEED + 3)
    listings = []
    for i in range(80):
        listings.append(_make_listing(
            company=rng.choice(companies),
            title=rng.choice(sde_titles),
            location=rng.choice(["Bangalore", "Hyderabad", "Pune", "Chennai", "Noida"]),
            experience=rng.choice(["0-2 years", "1-2 years", "Entry Level", "Fresher"]),
            description=rng.choice(generic_descriptions),
            skills=rng.sample(["Python", "Java", "SQL", "REST API", "Git", "Docker", "PostgreSQL", "Redis", "AWS", "Linux"], k=rng.randint(3, 5)),
            expected_accepted=False,
            category="generic_sde_no_context",
        ))
    return listings


# ═══════════════════════════════════════════════════════════════════════════════
# Category 5: Foreign location listings (40)
# ═══════════════════════════════════════════════════════════════════════════════

def _generate_foreign_listings() -> List[Dict]:
    foreign_locs = [
        "San Francisco, CA", "New York, NY", "Seattle, WA", "Austin, TX",
        "London, UK", "Berlin, Germany", "Amsterdam, Netherlands",
        "Singapore", "Sydney, Australia", "Tokyo, Japan",
        "Dublin, Ireland", "Paris, France", "Zurich, Switzerland",
        "Tel Aviv, Israel", "Dubai, UAE", "Boston, MA",
        "Chicago, IL", "Toronto, Canada", "Vancouver, Canada",
        "Stockholm, Sweden",
    ]
    titles = [
        "AI Engineer", "Machine Learning Engineer", "Data Scientist",
        "NLP Engineer", "ML Engineer", "Software Engineer",
    ]
    rng = random.Random(SEED + 4)
    listings = []
    for i in range(40):
        listings.append(_make_listing(
            company=rng.choice(["Google", "Meta", "Amazon", "Microsoft", "Apple", "NVIDIA", "OpenAI", "Anthropic"]),
            title=rng.choice(titles),
            location=foreign_locs[i % len(foreign_locs)],
            experience=rng.choice(["0-2 years", "1 year", "Entry Level"]),
            description="Build AI/ML systems. Experience with deep learning, NLP, and LLMs required.",
            skills=["Python", "PyTorch", "TensorFlow"],
            expected_accepted=False,
            category="foreign_location",
        ))
    return listings


# ═══════════════════════════════════════════════════════════════════════════════
# Category 6: Sub-floor salary LinkedIn Easy Apply (30)
# ═══════════════════════════════════════════════════════════════════════════════

def _generate_sub_floor_salary_listings() -> List[Dict]:
    titles = [
        "AI Engineer", "ML Engineer", "Data Scientist", "NLP Engineer",
        "Machine Learning Engineer", "Data Analyst",
    ]
    salaries = [
        "3 LPA", "4 LPA", "5 LPA", "6 LPA", "7 LPA", "8 LPA",
        "3.5 LPA", "4.5 LPA", "5.5 LPA", "6.5 LPA", "9 LPA",
        "10 LPA", "11 LPA", "2.5 LPA", "10.5 LPA",
    ]
    rng = random.Random(SEED + 5)
    listings = []
    for i in range(30):
        sal = salaries[i % len(salaries)]
        listings.append(_make_listing(
            company=rng.choice(["StartupA", "StartupB", "SmallCorp", "TinyTech", "MicroAI", "NanoML", "BudgetTech", "LeanAI"]),
            title=rng.choice(titles),
            location=rng.choice(["Bangalore", "Hyderabad", "Pune", "Remote"]),
            source_platform="linkedin_easy_apply",
            experience="0-1 years",
            description="Build ML models for our platform. Experience with Python and scikit-learn required.",
            skills=["Python", "scikit-learn", "SQL"],
            salary=sal,
            expected_accepted=False,
            category="sub_floor_salary",
        ))
    return listings


# ═══════════════════════════════════════════════════════════════════════════════
# Main Generator
# ═══════════════════════════════════════════════════════════════════════════════

def generate_benchmark() -> List[Dict[str, Any]]:
    """Generate the full 500-record stratified benchmark dataset."""
    all_listings = []
    all_listings.extend(_generate_relevant_listings())       # 150
    all_listings.extend(_generate_senior_listings())          # 100
    all_listings.extend(_generate_negative_role_listings())   # 100
    all_listings.extend(_generate_generic_sde_listings())     #  80
    all_listings.extend(_generate_foreign_listings())         #  40
    all_listings.extend(_generate_sub_floor_salary_listings())#  30

    # Shuffle deterministically so categories are interleaved
    rng = random.Random(SEED + 99)
    rng.shuffle(all_listings)

    return all_listings


def main():
    listings = generate_benchmark()
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(listings, f, indent=2, ensure_ascii=False)

    # Summary
    from collections import Counter
    cats = Counter(l["evaluation_category"] for l in listings)
    expected_accepted = sum(1 for l in listings if l["expected_accepted"])
    expected_rejected = sum(1 for l in listings if not l["expected_accepted"])

    print(f"Generated {len(listings)} benchmark listings -> {OUTPUT_PATH}")
    print(f"  Expected accepted: {expected_accepted}")
    print(f"  Expected rejected: {expected_rejected}")
    for cat, count in sorted(cats.items()):
        print(f"  {cat}: {count}")


if __name__ == "__main__":
    main()
