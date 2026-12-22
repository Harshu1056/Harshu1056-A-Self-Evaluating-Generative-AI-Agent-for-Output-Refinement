"""Create a quantitative comparison table from saved item-level pilot results."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean
from typing import Any


METHOD_LABELS = {
    "b1": "B1: One-pass baseline",
    "b2": "B2: Fixed-loop baseline",
    "b3": "B3: Single-model baseline",
    "p1": "P1: Proposed method",
}


def read_records(path: Path) -> list[dict[str, Any]]:
    records_path = path / "items.jsonl"
    if not records_path.exists():
        raise FileNotFoundError(f"Missing run output: {records_path}")
    records = [
        json.loads(line)
        for line in records_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    completed = [record for record in records if record.get("status") == "completed"]
    if len(completed) != len(records):
        raise ValueError(f"{records_path} contains failed items; do not summarize a partial run.")
    return completed


def mean(records: list[dict[str, Any]], get_value: Any) -> float:
    return fmean(float(get_value(record)) for record in records)


def summarize(method: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "method_id": method,
        "method": METHOD_LABELS[method],
        "tasks": len(records),
        "correctness_pass_rate_percent": round(
            100 * mean(records, lambda item: bool(item["reference_evaluation"]["correct"])), 2
        ),
        "mean_quality_score": round(
            mean(records, lambda item: item["evaluation_critique"]["overall_score"]), 2
        ),
        "hallucination_error_rate_percent": round(
            100 * mean(records, lambda item: bool(item["reference_evaluation"]["hallucination_error"])), 2
        ),
        "mean_completeness_score": round(
            mean(records, lambda item: item["evaluation_critique"]["completeness_score"]), 2
        ),
        "reference_completeness_score": round(
            mean(records, lambda item: item["reference_evaluation"]["completeness"]), 2
        ),
        "mean_iterations": round(mean(records, lambda item: item["refinement_cycles"]), 2),
        "mean_latency_seconds": round(mean(records, lambda item: item["wall_time_seconds"]), 2),
        "mean_model_calls_per_query": round(mean(records, lambda item: item["model_call_count"]), 2),
        "mean_evaluator_calls_per_query": round(
            mean(records, lambda item: item["evaluation_model_call_count"]), 2
        ),
    }


def write_markdown(path: Path, summary: list[dict[str, Any]]) -> None:
    rows = [
        "# Quantitative Pilot Results",
        "",
        "This is a three-task stratified local pilot: one programming task with deterministic function tests, "
        "one exact-answer reasoning task, and one factual/explanatory task checked against predefined "
        "reference criteria. It is not a statistically powered benchmark.",
        "",
        "| Method | Tasks | Correctness / pass rate | Mean quality score | Hallucination error rate | Mean completeness | Mean iterations | Mean latency (s) | Model calls / query |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in summary:
        rows.append(
            f"| {row['method']} | {row['tasks']} | {row['correctness_pass_rate_percent']:.2f}% | "
            f"{row['mean_quality_score']:.2f}/10 | {row['hallucination_error_rate_percent']:.2f}% | "
            f"{row['mean_completeness_score']:.2f}/10 | {row['mean_iterations']:.2f} | "
            f"{row['mean_latency_seconds']:.2f} | {row['mean_model_calls_per_query']:.2f} |"
        )
    rows.extend(
        [
            "",
            "Notes: accuracy, consistency, completeness, and clarity are from the same frozen Gemma3 4B evaluation call for every method; those evaluator calls are excluded from `Model calls / query`. The hallucination-free dimension and hallucination error rate use the deterministic reference-contradiction check because the raw local judge inverted the configured 0-10 convention. This check flags only explicit contradictions defined in the factual-task reference criteria, not every possible unsupported claim.",
        ]
    )
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Directory containing b1, b2, b3, and p1 runs")
    parser.add_argument("--out", type=Path, required=True, help="Directory for summary.csv and summary.md")
    args = parser.parse_args()
    summary = [summarize(method, read_records(args.root / method)) for method in METHOD_LABELS]
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    write_markdown(args.out / "summary.md", summary)
    print(args.out / "summary.csv")
    print(args.out / "summary.md")


if __name__ == "__main__":
    main()
