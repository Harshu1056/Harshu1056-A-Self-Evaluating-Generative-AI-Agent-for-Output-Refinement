# Evaluation Harness

This folder contains the reproducible, resumable evaluation harness for the
conference-paper revision. It is intentionally separate from the interactive
application.

## Input format

Each dataset adapter writes JSONL records to `evaluation/data/<dataset>.jsonl`.
Every record must contain `id`, `prompt`, and `reference`. Optional metadata is
preserved unchanged in the result record. Dataset files are not bundled here:
they must be downloaded from their official source, with URL, version, split,
and checksum recorded before execution.

## Local pilot

```powershell
python -m evaluation.collect_environment --out results\comparison_pilot\environment.json

python -m evaluation.run --dataset local_pilot --system b1 --n 6 --seed 0 --out results\comparison_pilot\b1
python -m evaluation.run --dataset local_pilot --system b2 --n 6 --seed 0 --out results\comparison_pilot\b2
python -m evaluation.run --dataset local_pilot --system b3 --n 6 --seed 0 --out results\comparison_pilot\b3
python -m evaluation.run --dataset local_pilot --system p1 --n 6 --seed 0 --out results\comparison_pilot\p1
python -m evaluation.summarize --root results\comparison_pilot --out results\comparison_pilot
```

The runner resumes safely: a completed item ID is not rerun unless
`--overwrite` is supplied. Each completed item is written as a JSON object on a
new line in `items.jsonl`, and each pipeline call is written under
`traces/<item-id>.jsonl`. The static reference checks and a separate frozen
Gemma evaluation call are saved with every item.

Before running a pilot, capture the exact local environment:

```powershell
python -m evaluation.collect_environment --out results\environment.json
```

The resulting JSON is the source of truth for the paper's model and hardware
table. It records command output rather than inferring parameters or hardware.

## Systems

- `b1`: one Qwen3 4B Generator call; no refinement.
- `b2`: Qwen3 4B with exactly two draft-feedback-rewrite cycles.
- `b3`: dynamic loop with Qwen3 4B used for Generator, Critic, and Refiner.
- `p1`: proposed dynamic loop with Qwen3 4B for Generator/Refiner and Gemma3
  4B JSON critique.

All systems run on the same local machine and retain full per-item trajectories.
`summary.md` is suitable for Table IV after checking the run manifests and
environment capture. For the bundled pilot, hallucination-free scoring uses the
deterministic reference-contradiction check rather than an ambiguous local judge
rubric. The six-task pilot is a sanity check, not a substitute for
HumanEval/GSM8K-scale evaluation.

## Results policy

Do not place a number in the paper unless it can be traced to a file in
`results/`. Pilot results determine the final sample-size budget; long runs
require explicit approval after the pilot summary is reviewed.
