"""Resumable local benchmark runner for paired response-refinement experiments."""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.generator import GeneratorAgent
from config import CRITIC_MODEL, CRITIC_TEMPERATURE, GENERATOR_MODEL, GENERATOR_TEMPERATURE
from pipeline.orchestrator import PipelineOrchestrator
from utils.ollama_client import OllamaClient
from utils.scorer import parse_critique_json
import utils.ollama_client as ollama_module
from evaluation.reference_checks import evaluate_reference


DATA_DIR = Path(__file__).parent / "data"
SYSTEM_ALIASES = {
    "b1": "b1",
    "b2": "b2",
    "b3": "b3",
    "p1": "p1",
    "proposed": "p1",
    "s0": "b1",
    "s1": "b2",
    "s3": "b3",
    "s4": "p1",
}
VALID_SYSTEMS = set(SYSTEM_ALIASES)


def load_items(dataset: str) -> list[dict[str, Any]]:
    path = DATA_DIR / f"{dataset}.jsonl"
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset file not found: {path}. Obtain it from its official source and record its provenance "
            "before running an experiment."
        )
    records: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        record = json.loads(line)
        missing = {"id", "prompt", "reference"} - set(record)
        if missing:
            raise ValueError(f"{path}:{line_no} is missing required fields: {sorted(missing)}")
        records.append(record)
    if not records:
        raise ValueError(f"Dataset file is empty: {path}")
    return records


def sample_items(items: list[dict[str, Any]], n: int, seed: int) -> list[dict[str, Any]]:
    if n < 1:
        raise ValueError("--n must be at least 1")
    if n > len(items):
        raise ValueError(f"Requested {n} items, but only {len(items)} are available.")
    ordered = list(items)
    random.Random(seed).shuffle(ordered)
    return ordered[:n]


def completed_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    completed: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            completed.add(str(json.loads(line)["item_id"]))
    return completed


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=True) + "\n")


def fixed_two_pass_refinement(prompt: str) -> dict[str, Any]:
    """B2: a Qwen-only fixed baseline with exactly two feedback-rewrite cycles."""
    client = OllamaClient()
    # Keep the initial prompt identical to B1, B3, and P1.
    current = GeneratorAgent().generate(prompt)
    initial = current
    passes: list[dict[str, Any]] = []
    for pass_no in range(1, 3):
        feedback_prompt = (
            "Review the answer below against the original request. Give concrete corrections only.\n\n"
            f"Request:\n{prompt}\n\nAnswer:\n{current}"
        )
        feedback = client.chat(
            model=GENERATOR_MODEL,
            temperature=GENERATOR_TEMPERATURE,
            role=f"b2_feedback_{pass_no}",
            messages=[{"role": "user", "content": feedback_prompt}],
        )
        refined = client.chat(
            model=GENERATOR_MODEL,
            temperature=GENERATOR_TEMPERATURE,
            role=f"b2_refine_{pass_no}",
            messages=[
                {
                    "role": "user",
                    "content": (
                        f"Original request:\n{prompt}\n\nDraft:\n{current}\n\nFeedback:\n{feedback}\n\n"
                        "Write a corrected final answer."
                    ),
                }
            ],
        )
        passes.append(
            {
                "iteration_no": pass_no,
                "response": current,
                "feedback": feedback,
                "refined_response": refined,
            }
        )
        current = refined
    return {
        "initial_answer": initial,
        "passes": passes,
        "final_answer": current,
        "stop_reason": "fixed two-pass refinement budget exhausted",
        "final_critique": None,
        "refinement_cycles": 2,
    }


def run_system(system_name: str, prompt: str) -> dict[str, Any]:
    if system_name == "b1":
        answer = GeneratorAgent().generate(prompt)
        return {
            "initial_answer": answer,
            "passes": [],
            "final_answer": answer,
            "stop_reason": "single pass baseline",
            "final_critique": None,
            "refinement_cycles": 0,
        }
    if system_name == "b2":
        return fixed_two_pass_refinement(prompt)
    if system_name == "b3":
        result = PipelineOrchestrator(
            generator_model=GENERATOR_MODEL,
            critic_model=GENERATOR_MODEL,
            refiner_model=GENERATOR_MODEL,
        ).run(prompt)
    else:
        result = PipelineOrchestrator().run(prompt)
    return {
        "initial_answer": result.initial_response,
        "passes": result.iterations,
        "final_answer": result.final_response,
        "stop_reason": result.stop_reason,
        "final_critique": result.final_critique,
        "quality_approved": result.quality_approved,
        "final_score": result.final_score,
        "pipeline_duration_seconds": result.duration_seconds,
        # An attempted refinement counts even if the model returns identical text.
        "refinement_cycles": max(
            0, len(result.iterations) - (1 if result.quality_approved else 0)
        ),
    }


def evaluation_critique(prompt: str, answer: str, reference: Any) -> dict[str, Any]:
    """Score each final answer with the same frozen evaluator, outside the method budget."""
    client = OllamaClient()
    evaluator_request = {
        "original_query": prompt,
        "candidate_answer": answer,
        "reference_criteria": reference,
        "required_output": {
            "accuracy_score": "0-10",
            "consistency_score": "0-10",
            "completeness_score": "0-10",
            "clarity_score": "0-10",
            "hallucination_score": "0-10",
            "issues_found": "specific output-based list",
            "suggestions": "specific output-based list",
            "overall_score": "average of five scores",
            "refinement_needed": "boolean",
        },
    }
    raw = client.chat(
        model=CRITIC_MODEL,
        temperature=0.0,
        role="evaluation_judge",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a frozen evaluation judge. Return valid JSON only. Evaluate the candidate "
                    "against the supplied reference criteria, not against a preferred writing style. "
                    "The hallucination_score is a hallucination-free grounding score: 10 means no unsupported "
                    "or fabricated claims, and 0 means the answer is entirely fabricated. Never use 0 to mean "
                    "'zero hallucinations'."
                ),
            },
            {"role": "user", "content": json.dumps(evaluator_request, ensure_ascii=True)},
        ],
    )
    return parse_critique_json(raw).model_dump()


def calibrate_hallucination_score(
    critique: dict[str, Any], reference_evaluation: dict[str, Any]
) -> dict[str, Any]:
    """Use the deterministic reference contradiction check for grounding in this pilot.

    Small local judges may treat zero as "zero hallucinations" despite an inverse rubric.
    Preserve that raw value, then use the explicit reference check for the public metric.
    """
    calibrated = dict(critique)
    calibrated["model_hallucination_score"] = calibrated.get("hallucination_score")
    calibrated["hallucination_score"] = (
        0.0 if reference_evaluation["hallucination_error"] else 10.0
    )
    calibrated["hallucination_score_source"] = "deterministic_reference_contradiction_check"
    dimensions = (
        "accuracy_score",
        "consistency_score",
        "completeness_score",
        "clarity_score",
        "hallucination_score",
    )
    calibrated["overall_score"] = round(
        sum(float(calibrated[field]) for field in dimensions) / len(dimensions), 2
    )
    calibrated["refinement_needed"] = calibrated["overall_score"] < 7.5
    return calibrated


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, help="Dataset JSONL stem under evaluation/data")
    parser.add_argument("--system", choices=sorted(VALID_SYSTEMS), required=True)
    parser.add_argument("--n", type=int, required=True, help="Number of deterministically sampled items")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", type=Path, required=True, help="Run directory")
    parser.add_argument("--overwrite", action="store_true", help="Rerun item IDs already present in items.jsonl")
    return parser


def main() -> None:
    args = make_parser().parse_args()
    system_name = SYSTEM_ALIASES[args.system]
    selected = sample_items(load_items(args.dataset), args.n, args.seed)
    args.out.mkdir(parents=True, exist_ok=True)
    records_path = args.out / "items.jsonl"
    manifest_path = args.out / "manifest.json"
    if manifest_path.exists() and not args.overwrite:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["dataset"] != args.dataset or manifest["system"] != system_name or manifest["seed"] != args.seed:
            raise ValueError("Existing run manifest conflicts with requested dataset, system, or seed.")
    else:
        manifest_path.write_text(
            json.dumps(
                {
                    "created_at_utc": datetime.now(UTC).isoformat(),
                    "dataset": args.dataset,
                    "system": system_name,
                    "seed": args.seed,
                    "requested_n": args.n,
                    "models": {"generator": GENERATOR_MODEL, "critic": CRITIC_MODEL},
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    done = set() if args.overwrite else completed_ids(records_path)
    for item in selected:
        item_id = str(item["id"])
        if item_id in done:
            print(f"Skipping completed item {item_id}")
            continue
        trace_path = args.out / "traces" / f"{item_id}.jsonl"
        trace_path.parent.mkdir(parents=True, exist_ok=True)
        trace_path.unlink(missing_ok=True)
        previous_trace_path = ollama_module.OLLAMA_TRACE_PATH
        ollama_module.OLLAMA_TRACE_PATH = trace_path
        started = perf_counter()
        try:
            trajectory = run_system(system_name, str(item["prompt"]))
            trace_records_before_judge = [
                json.loads(line)
                for line in trace_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ] if trace_path.exists() else []
            reference_evaluation = evaluate_reference(
                trajectory["final_answer"],
                item.get("metadata", {}).get("evaluation", {}),
            )
            judge = evaluation_critique(
                str(item["prompt"]), trajectory["final_answer"], item["reference"]
            )
            judge = calibrate_hallucination_score(judge, reference_evaluation)
            status = "completed"
            error = None
        except Exception as exc:
            trajectory = {}
            status = "failed"
            error = {"type": type(exc).__name__, "message": str(exc)}
        finally:
            ollama_module.OLLAMA_TRACE_PATH = previous_trace_path
        trace_records = [
            json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines() if line.strip()
        ] if trace_path.exists() else []
        append_jsonl(
            records_path,
            {
                "item_id": item_id,
                "dataset": args.dataset,
                "system": system_name,
                "seed": args.seed,
                "prompt": item["prompt"],
                "reference": item["reference"],
                "metadata": item.get("metadata", {}),
                "status": status,
                "error": error,
                "wall_time_seconds": round(perf_counter() - started, 6),
                "model_call_count": len(trace_records_before_judge) if status == "completed" else 0,
                "evaluation_model_call_count": (
                    len(trace_records) - len(trace_records_before_judge) if status == "completed" else 0
                ),
                "total_model_call_count": len(trace_records),
                "trace_path": str(trace_path),
                "reference_evaluation": reference_evaluation if status == "completed" else {},
                "evaluation_critique": judge if status == "completed" else {},
                **trajectory,
            },
        )
        print(f"{status}: {item_id}")


if __name__ == "__main__":
    main()
