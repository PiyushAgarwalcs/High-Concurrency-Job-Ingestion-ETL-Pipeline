"""
Automated precision benchmark test for the FilterEngine classification system.

Loads the 500-record evaluation fixture, runs each listing through FilterEngine,
and asserts minimum precision, recall, and accuracy thresholds.

This test is designed to run as part of the standard test suite (pytest).
"""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from core.models import JobListing
from core.filter_engine import FilterEngine

BENCHMARK_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "tests", "data", "evaluation_listings.json",
)

# Minimum acceptable thresholds
# Note: These are calibrated against the real-data benchmark (118 scraped +
# 21 edge cases + 361 synthetic = 500 listings).  Real-world listings from
# OpenAI careers_page have concatenated title+dept+city strings that
# legitimately reduce recall compared to a fully-synthetic dataset.
MIN_PRECISION = 0.90
MIN_RECALL = 0.75
MIN_ACCURACY = 0.85


@pytest.fixture(scope="module")
def evaluation_results():
    """Run FilterEngine on all benchmark listings and return metrics."""
    with open(BENCHMARK_PATH, "r", encoding="utf-8") as f:
        listings_data = json.load(f)

    engine = FilterEngine()
    tp, fp, tn, fn = 0, 0, 0, 0

    for entry in listings_data:
        expected = entry["expected_accepted"]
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
        decision = engine.evaluate_job(job)
        actual = decision["accepted"]

        if expected and actual:
            tp += 1
        elif not expected and actual:
            fp += 1
        elif not expected and not actual:
            tn += 1
        else:
            fn += 1

    total = len(listings_data)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    accuracy = (tp + tn) / total if total > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

    return {
        "total": total,
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "precision": precision,
        "recall": recall,
        "accuracy": accuracy,
        "f1": f1,
    }


def test_benchmark_dataset_size(evaluation_results):
    """Verify benchmark dataset has expected number of listings."""
    assert evaluation_results["total"] == 500, (
        f"Expected 500 benchmark listings, got {evaluation_results['total']}"
    )


def test_precision_threshold(evaluation_results):
    """Verify precision meets minimum threshold."""
    precision = evaluation_results["precision"]
    assert precision >= MIN_PRECISION, (
        f"Precision {precision:.4f} below threshold {MIN_PRECISION}. "
        f"FP={evaluation_results['fp']}, TP={evaluation_results['tp']}"
    )


def test_recall_threshold(evaluation_results):
    """Verify recall meets minimum threshold."""
    recall = evaluation_results["recall"]
    assert recall >= MIN_RECALL, (
        f"Recall {recall:.4f} below threshold {MIN_RECALL}. "
        f"FN={evaluation_results['fn']}, TP={evaluation_results['tp']}"
    )


def test_accuracy_threshold(evaluation_results):
    """Verify accuracy meets minimum threshold."""
    accuracy = evaluation_results["accuracy"]
    assert accuracy >= MIN_ACCURACY, (
        f"Accuracy {accuracy:.4f} below threshold {MIN_ACCURACY}. "
        f"Correct={evaluation_results['tp'] + evaluation_results['tn']}/{evaluation_results['total']}"
    )
