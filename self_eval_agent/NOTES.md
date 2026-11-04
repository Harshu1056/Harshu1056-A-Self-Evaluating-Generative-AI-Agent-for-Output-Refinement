# Review Revision Notes

## Phase 0 status

Completed in commit `ba45ca7`:

- strict critique JSON handling, including a conservative fallback for missing,
  null, malformed, or invalid-scale scores;
- rescaling of a consistently reported 0-100 critic rubric to the required
  0-10 scale;
- optional `RETURN_BEST_SO_FAR` and minimum-dimension acceptance-gate ablations,
  both disabled by default;
- per-call Ollama JSONL tracing for model, role, token counts, durations, and
  wall-clock time;
- port consistency at 8010 and a dossier correction to remove nonexistent
  similarity and stagnation stopping rules;
- scorer regression tests.

## Current execution block

The local Ollama service was started successfully, but the desktop approval
service then rejected the command needed to query the service and collect pilot
measurements due to an account usage-limit error. No benchmark results, runtime
numbers, hardware specifications, model metadata, or paper-result claims have
been fabricated.

## Required next commands

When local-command access is available, run from `self_eval_agent`:

```powershell
python -m evaluation.collect_environment --out results\environment.json
python -m evaluation.run --dataset gsm8k --system proposed --n 5 --seed 0 --out results\pilot\gsm8k_s4_seed0
```

Dataset acquisition must precede the second command and be recorded in
`evaluation/data/` with official-source provenance, version, split, and checksum.
The five-item pilots for every selected dataset must complete before sample
sizes, long-run time budget, and Tier 1/Tier 2 split are proposed for approval.
