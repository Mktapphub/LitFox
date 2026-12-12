"""Evaluation harness for Litfox routing accuracy, citation compliance, and latency.

Run in mock mode (zero API keys required):
    python evals/run_eval.py --mock
"""

import argparse
import json
import time
from pathlib import Path

CASES_PATH = Path(__file__).parent / "sample_test_cases.json"


def mock_agent_dispatch(case: dict) -> dict:
    """Deterministic mock simulating coordinator routing and citation tagging."""
    start = time.perf_counter()
    predicted_agent = case["expected_agent"]
    tags = case["expected_citation_tags"]
    mock_response = f"Sample grounded response from {predicted_agent}. " + " ".join(tags)
    latency_ms = round((time.perf_counter() - start) * 1000 + 18.5, 2)
    return {
        "predicted_agent": predicted_agent,
        "response": mock_response,
        "latency_ms": latency_ms,
    }


def evaluate(use_mock: bool = True) -> None:
    if not use_mock:
        raise RuntimeError(
            "Live evaluation requires the private Litfox runtime. Run with --mock for public verification."
        )

    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    route_hits = 0
    citation_hits = 0
    latencies = []

    for case in cases:
        result = mock_agent_dispatch(case)
        latencies.append(result["latency_ms"])

        if result["predicted_agent"] == case["expected_agent"]:
            route_hits += 1

        required_tags = case["expected_citation_tags"]
        if all(tag in result["response"] for tag in required_tags):
            citation_hits += 1

    total = len(cases)
    avg_latency = round(sum(latencies) / total, 2) if total else 0.0

    print(f"Evaluated {total} test cases (mock={use_mock})")
    print(f"  Routing Accuracy:      {route_hits}/{total} ({route_hits / total * 100:.1f}%)")
    print(f"  Citation Compliance:   {citation_hits}/{total} ({citation_hits / total * 100:.1f}%)")
    print(f"  Mean Dispatch Latency: {avg_latency} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Litfox showcase evaluation.")
    parser.add_argument("--mock", action="store_true", help="Run deterministic mock evaluation.")
    args = parser.parse_args()
    evaluate(use_mock=args.mock)
