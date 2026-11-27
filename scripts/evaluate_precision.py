"""
Precision evaluation runner for the FilterEngine classification system.

Loads the 500-record benchmark fixture, runs each listing through FilterEngine,
and computes precision, recall, F1-score, and accuracy against ground-truth labels.

Outputs results to console and optionally saves a markdown report.

Usage:
    python scripts/evaluate_precision.py [--save-report]
"""

import json
import os
import sys
from collections import Counter
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from core.models import JobListing
from core.filter_engine import FilterEngine


BENCHMARK_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "tests", "data", "evaluation_listings.json",
)
REPORTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "reports")


def load_benchmark() -> list:
    """Load benchmark listings from JSON fixture."""
    with open(BENCHMARK_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def run_evaluation():
    """Run the full precision evaluation."""
    listings_data = load_benchmark()
    engine = FilterEngine()

    # Counters
    true_positives = 0   # Expected accepted, actually accepted
    false_positives = 0  # Expected rejected, actually accepted
    true_negatives = 0   # Expected rejected, actually rejected
    false_negatives = 0  # Expected accepted, actually rejected

    fp_details = []
    fn_details = []
    category_results = Counter()

    for entry in listings_data:
        expected = entry["expected_accepted"]
        category = entry["evaluation_category"]

        # Build JobListing from fixture data
        job = JobListing(
            company_name=entry["company_name"],
            job_title=entry["job_title"],
            location=entry["location"],
            apply_url=entry["apply_url"],
            source_platform=entry["source_platform"],
            experience_required=entry.get("experience_required", ""),
            job_description_summary=entry.get("job_description_summary", ""),
            required_skills=entry.get("required_skills", []),
            salary=entry.get("salary"),
        )

        # Evaluate
        decision = engine.evaluate_job(job)
        actual = decision["accepted"]

        category_results[f"{category}_total"] += 1
        if actual == expected:
            category_results[f"{category}_correct"] += 1

        if expected and actual:
            true_positives += 1
        elif not expected and actual:
            false_positives += 1
            fp_details.append({
                "company": entry["company_name"],
                "title": entry["job_title"],
                "category": category,
                "decision": decision,
            })
        elif not expected and not actual:
            true_negatives += 1
        else:  # expected and not actual
            false_negatives += 1
            fn_details.append({
                "company": entry["company_name"],
                "title": entry["job_title"],
                "category": category,
                "decision": decision,
            })

    # Compute metrics
    total = len(listings_data)
    precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0
    recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    accuracy = (true_positives + true_negatives) / total if total > 0 else 0

    # Print results
    print("=" * 70)
    print("FilterEngine Precision Evaluation Report")
    print("=" * 70)
    print(f"Total listings evaluated: {total}")
    print(f"True Positives:  {true_positives}")
    print(f"False Positives: {false_positives}")
    print(f"True Negatives:  {true_negatives}")
    print(f"False Negatives: {false_negatives}")
    print("-" * 70)
    print(f"Precision: {precision * 100:.2f}%")
    print(f"Recall:    {recall * 100:.2f}%")
    print(f"F1-Score:  {f1 * 100:.2f}%")
    print(f"Accuracy:  {accuracy * 100:.2f}%")
    print("=" * 70)

    if fp_details:
        print(f"\nFalse Positives ({len(fp_details)}):")
        for fp in fp_details:
            reason = fp["decision"].get("classification_reason", "N/A")
            print(f"  - [{fp['category']}] {fp['company']} | {fp['title']} | reason: {reason}")

    if fn_details:
        print(f"\nFalse Negatives ({len(fn_details)}):")
        for fn_ in fn_details:
            reason = fn_["decision"].get("rejection_reason", "N/A")
            print(f"  - [{fn_['category']}] {fn_['company']} | {fn_['title']} | rejected: {reason}")

    # Category breakdown
    print("\nCategory Breakdown:")
    categories = sorted(set(c.replace("_total", "").replace("_correct", "") for c in category_results.keys()))
    for cat in categories:
        cat_total = category_results[f"{cat}_total"]
        cat_correct = category_results[f"{cat}_correct"]
        cat_acc = cat_correct / cat_total * 100 if cat_total > 0 else 0
        print(f"  {cat}: {cat_correct}/{cat_total} ({cat_acc:.1f}%)")

    # Save report if requested
    if "--save-report" in sys.argv:
        os.makedirs(REPORTS_DIR, exist_ok=True)
        report_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "total_listings": total,
            "true_positives": true_positives,
            "false_positives": false_positives,
            "true_negatives": true_negatives,
            "false_negatives": false_negatives,
            "precision": round(precision * 100, 2),
            "recall": round(recall * 100, 2),
            "f1_score": round(f1 * 100, 2),
            "accuracy": round(accuracy * 100, 2),
            "false_positive_details": fp_details,
            "false_negative_details": fn_details,
        }
        json_path = os.path.join(REPORTS_DIR, "precision_evaluation_report.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(report_data, f, indent=2, default=str)
        print(f"\nReport saved to {json_path}")

        md_path = os.path.join(REPORTS_DIR, "precision_evaluation_report.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(f"# FilterEngine Precision Evaluation Report\n\n")
            f.write(f"**Date:** {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}\n\n")
            f.write(f"## Summary\n\n")
            f.write(f"| Metric | Value |\n")
            f.write(f"|--------|-------|\n")
            f.write(f"| Total Listings | {total} |\n")
            f.write(f"| True Positives | {true_positives} |\n")
            f.write(f"| False Positives | {false_positives} |\n")
            f.write(f"| True Negatives | {true_negatives} |\n")
            f.write(f"| False Negatives | {false_negatives} |\n")
            f.write(f"| **Precision** | **{precision * 100:.2f}%** |\n")
            f.write(f"| **Recall** | **{recall * 100:.2f}%** |\n")
            f.write(f"| **F1-Score** | **{f1 * 100:.2f}%** |\n")
            f.write(f"| **Accuracy** | **{accuracy * 100:.2f}%** |\n\n")

            if fp_details:
                f.write(f"## False Positives ({len(fp_details)})\n\n")
                for fp in fp_details:
                    f.write(f"- **{fp['company']}** | {fp['title']} [{fp['category']}]\n")
            if fn_details:
                f.write(f"\n## False Negatives ({len(fn_details)})\n\n")
                for fn_ in fn_details:
                    f.write(f"- **{fn_['company']}** | {fn_['title']} [{fn_['category']}]\n")
        print(f"Markdown report saved to {md_path}")

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": accuracy,
        "fp_count": false_positives,
        "fn_count": false_negatives,
    }


if __name__ == "__main__":
    run_evaluation()
