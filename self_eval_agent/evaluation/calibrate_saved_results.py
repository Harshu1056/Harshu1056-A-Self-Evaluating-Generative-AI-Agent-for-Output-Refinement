"""Calibrate existing pilot result records after an evaluator-rubric correction."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from evaluation.run import calibrate_hallucination_score


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    for method in ("b1", "b2", "b3", "p1"):
        path = args.root / method / "items.jsonl"
        lines: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("status") == "completed":
                record["evaluation_critique"] = calibrate_hallucination_score(
                    record["evaluation_critique"], record["reference_evaluation"]
                )
                if method in {"b3", "p1"}:
                    record["refinement_cycles"] = max(
                        0,
                        len(record.get("passes", []))
                        - (1 if record.get("quality_approved") else 0),
                    )
            lines.append(json.dumps(record, ensure_ascii=True))
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(path)


if __name__ == "__main__":
    main()
