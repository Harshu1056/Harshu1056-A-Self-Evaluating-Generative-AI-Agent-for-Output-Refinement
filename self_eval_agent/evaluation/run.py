"""Resumable local benchmark runner for paired response-refinement experiments."""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.generator import GeneratorAgent
from config import CRITIC_MODEL, CRITIC_TEMPERATURE, GENERATOR_MODEL, GENERATOR_TEMPERATURE
from pipeline.orchestrator import PipelineOrchestrator
from utils.ollama_client import OllamaClient
import utils.ollama_client as ollama_module


DATA_DIR = Path(__file__).parent / "data"
VALID_SYSTEMS = {"s0", "s1", "s2", "s3", "s4", "proposed"}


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


def fixed_self_refine(prompt: str, system_name: str) -> dict[str, Any]:
    """S1/S2 local baselines that use qwen3:4b for all calls and fixed retry budgets."""
    client = OllamaClient()
    initial = client.chat(
        model=GENERATOR_MODEL,
        temperature=GENERATOR_TEMPERATURE,
        role=f"{system_name}_generate",
        messages=[{"role": "user", "content": prompt}],
    )
    if system_name == "s1":
        feedback_prompt = (
            "Review the answer below against the original request. Give concrete corrections only.\n\n"
            f"Request:\n{prompt}\n\nAnswer:\n{initial}"
        )
    else:
        feedback_prompt = (
            "Reflect on the answer below. Identify one or more mistakes that could cause a wrong final answer, "
            "then state how to correct them.\n\n"
            f"Request:\n{prompt}\n\nAnswer:\n{initial}"
        )
    feedback = client.chat(
        model=GENERATOR_MODEL,
        temperature=GENERATOR_TEMPERATURE,
        role=f"{system_name}_feedback",
        messages=[{"role": "user", "content": feedback_prompt}],
    )
    final = client.chat(
        model=GENERATOR_MODEL,
        temperature=GENERATOR_TEMPERATURE,
        role=f"{system_name}_refine",
        messages=[
            {
                "role": "user",
                "content": (
                    f"Original request:\n{prompt}\n\nDraft:\n{initial}\n\nFeedback:\n{feedback}\n\n"
                    "Write a corrected final answer."
                ),
            }
        ],
    )
    return {
        "initial_answer": initial,
        "passes": [{"pass_no": 1, "answer": initial, "feedback": feedback, "refined_answer": final}],
        "final_answer": final,
        "stop_reason": "fixed baseline budget exhausted",
        "final_critique": None,
    }


def run_system(system_name: str, prompt: str) -> dict[str, Any]:
    if system_name == "s0":
        answer = GeneratorAgent().generate(prompt)
        return {
            "initial_answer": answer,
            "passes": [],
            "final_answer": answer,
            "stop_reason": "single pass baseline",
            "final_critique": None,
        }
    if system_name in {"s1", "s2"}:
        return fixed_self_refine(prompt, system_name)
    if system_name == "s3":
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
    }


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
    system_name = "s4" if args.system == "proposed" else args.system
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
                "model_call_count": len(trace_records),
                "trace_path": str(trace_path),
                **trajectory,
            },
        )
        print(f"{status}: {item_id}")


if __name__ == "__main__":
    main()
