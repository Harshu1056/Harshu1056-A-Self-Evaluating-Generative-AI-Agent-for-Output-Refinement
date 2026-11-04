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

## Pilot command

```powershell
python -m evaluation.run --dataset gsm8k --system proposed --n 5 --seed 0 --out results\pilot
```

`proposed` is an alias for `s4`, the configured Generator/Critic/Refiner
pipeline. The runner resumes safely: a completed item ID is not rerun unless
`--overwrite` is supplied. Each completed item is written as a JSON object on a
new line in `items.jsonl`, and each model-call trace is written under
`traces/<item-id>.jsonl`.

Before running a pilot, capture the exact local environment:

```powershell
python -m evaluation.collect_environment --out results\environment.json
```

The resulting JSON is the source of truth for the paper's model and hardware
table. It records command output rather than inferring parameters or hardware.

## Systems

- `s0`: one Generator call; no self-critique.
- `s1`: Self-Refine-style fixed two-round draft-feedback-rewrite baseline using
  the Generator model for every role.
- `s2`: Reflexion-style verbal-feedback retry baseline using the Generator
  model; it makes one reflective retry after the initial answer.
- `s3`: proposed orchestration with the Generator model used for all roles.
- `s4` / `proposed`: configured Generator/Critic/Refiner orchestration.

All systems run on the same local machine and retain full per-item trajectories.
The runner does not tune prompts or thresholds based on the sampled test items.

## Results policy

Do not place a number in the paper unless it can be traced to a file in
`results/`. Pilot results determine the final sample-size budget; long runs
require explicit approval after the pilot summary is reviewed.
