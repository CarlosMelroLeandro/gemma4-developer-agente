# v16_patchsmith: decision rules, fixed before any result exists

Written 2026-11-13, before `v16_patchsmith` was run anywhere. Do not edit after r1 is read; add a dated note below instead.

## Candidate and source

`submissions/v16_patchsmith/` is the "Patchsmith V7" recipe (Hanif Noer Rofiq, Apache 2.0; LICENSE.txt and NOTICE.txt kept), taken from `CONTROL_FILES` of the public notebook `gemma-4-repair-lab-compare-before-you-submit` (the parent that its author reports as official 0.22, version 5; their other draws of the same family: 0.17, 0.13, 0.15, 0.12). The notebook's own exp022 candidate differs only in one prompt sentence and is NOT used. Not verified here: that these bytes equal the archive that scored 0.22 (the notebook states SHA e3bd5f42..., 20,019 B for that zip; this directory has not been compared with it).

Differences from `v7_think1k` (the control): no analyzer, no graph tools (6 tools), no adapters, thinking_budget 4096, max_output_tokens 8192, max_tool_calls 28, timeout_seconds 60, max_turns 80, a 4.9 KB prompt that reserves 4 calls and 75 s for verification, and **max_time_minutes 8 (control 4)**.

`submissions/v16_patchsmith_4min/` is identical except `max_time_minutes: 4`, to separate the time cap from the rest.

## Reference: control `v7_think1k` r1-r3 on the 71 tasks

18, 18, 19 resolved (mean 18.33, SD 0.58); always-edit 18.0, never-edit 0.33; rich-only 9.0. The 71 tasks were selected from the control runs, so the control is overstated by about 0.5 per run (`selection_bias_loo.py`).

## Stage 1: r1 on the 71 tasks (Kaggle L4x4, concurrency 4)

Order: `v16_patchsmith_4min` first (same cap as the control, so a paired comparison with it is fair and costs about 1.5 h), then `v16_patchsmith` (8 min, about 3 h) only if quota allows. Notebooks `NoteBooks/run_v16_patchsmith_4min_v16_patchsmith_4min_sub71_r1.ipynb` and `NoteBooks/run_v16_patchsmith_v16_patchsmith_sub71_r1.ipynb`. Read with `compare_arms.py`, `gold_ok_arms.py`, `patch_emission.py`.

| Outcome (per arm) | Condition | Reading |
|---|---|---|
| **Better** | all-71 resolved >= 21 | Run r2. The recipe beats the control locally. |
| **Same** | 17 to 20 | No local evidence. Official draws of the family (0.12-0.22) are noisier than this test; the 0.08 official gap would then not be explained by the config. |
| **Worse** | <= 16 | Local protocol disagrees with the public 0.17-0.22. |

The 8-minute arm resolves more tasks mostly because it has more time, not because of the recipe; read it against the 4-minute arm. If 4-min is "Same" and 8-min is "Better", time is the lever. If both are "Same", the cap is not the explanation either.

## Limits of this test

- Local resolved has not predicted the official score (0.23 local vs 0.08 official for the control).
- The sandbox lacks `inline_snapshot` and `dirty_equals`; the 71 tasks are runnable ones.
- One run per arm is inside the noise of about 1.5 tasks; r2 is needed before any claim.
