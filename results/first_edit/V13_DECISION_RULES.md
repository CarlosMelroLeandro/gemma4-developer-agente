# v13_heredoc: decision rules, fixed before any result exists

Written 2026-11-01, before `v13_heredoc` was run anywhere. Do not edit after r1 is read; if a rule turns out to be wrong, add a dated note below instead.

## Candidate

`submissions/v13_heredoc/` is `v7_think1k` with exactly one change: in `prompts/system.md`, section 2, the first bullet (the `edit_file` instruction)
is replaced by the C5 form (one `run_command` with `python3 - <<'PYEOF'`, raw triple-quoted old/new, an assert), with `edit_file` kept as the fallback when the text contains `'''`.
`agent.yaml`, `configs/sampling.yaml` (thinking_budget 1024), `eval_config.yaml` and the adapters are identical to the control. `validate_submission.py` passes.
Rationale: the C5 replay (`C5_DECISION_RULES.md`, dated note) lifted P(patch) on the never-edit group from 22 % (C2) to 69 % and pass@1 by +0.130 (CI +0.014..+0.261), but rich only was +0.103 (CI +0.000..+0.256) and always-edit was never tested.

## What the replay does not tell us

The replay put the instruction in a user message at the decision step; here it sits in the system prompt from step 0, so the agent may ignore it or use it too early.
`edit_file` stays in the tool list, so adoption is not guaranteed. Adoption is therefore measured, not assumed (see Descriptive checks).

## Reference: control `v7_think1k` r1-r3 on the 71 never/always-edit tasks (from `V12_DECISION_RULES.md`)

| Group | Tasks | Resolved per run | Mean |
|---|---|---|---|
| never-edit | 36 | 0, 0, 1 | 0.33 |
| always-edit | 35 | 18, 18, 18 | 18.0 |
| all 71 | 71 | 18, 18, 19 | 18.33 |

Rich-only control on these 71 tasks: 9.0 (35 tasks: 19 never-edit, 16 always-edit).

## Stage 1: r1 on the 71 tasks (Kaggle L4x4, concurrency 4, 4 min cap)

Read with `compare_arms.py --cand <r1 dir>` and again with `--prefix rich_`.
Note: `compare_arms.py` counts only `edit_file`/`write_file` as edit attempts, so it cannot see heredoc edits; its P1 line is not used here.
Edit evidence for this candidate is the non-empty `agent_patch` in `task_results.jsonl` (to be tabulated by a short script before reading resolved).

| Outcome of r1 | Condition (all must hold) | Action |
|---|---|---|
| **Reject** | always-edit resolved <= 15 | Stop. Record as a regression. No r2/r3. This is the `v11_min` pattern and the risk the C4 replay showed. |
| **Continue** | always-edit resolved >= 17 **and** all-71 resolved >= 20 **and** at least 4 of the 36 never-edit tasks end with a non-empty patch that they did not have under the control | Run r2 and r3 on the same 71 tasks. |
| **Inconclusive** | anything else | Run r2 only, then apply the Stage 2 table to the two runs; a second flat run means stop. |

"Did not have under the control" means the task had an empty patch in all three control runs (`results/runnable97/r{1,2,3}`).
A gain in resolved with no change in patch emission is not credited to the prompt (noise: the control SD on the 71 tasks is 0.58, on the 97 it is 1.5).

## Stage 2: r1-r3 on the 71 tasks

Paired by task against the control mean, bootstrap over tasks (`compare_arms.py`).
- **Go to the 97 tasks (3 runs)** if the mean all-71 gain is at least +2.0 per run, the per-task 95 % interval has a lower bound above zero, the always-edit mean is at least 17, **and** the rich-only gain is not negative (the grader may count only rich tasks; fastapi-only gains do not justify a submission).
- **Stop** if the mean gain is below +1.0, or the always-edit mean is 16 or less, or the rich-only gain is at or below -1.0 per run.
- Between those: stop unless nothing else is queued.

## Stage 3: 97 tasks, 3 runs

Project rule (`PLAN.md`): paired by task against `v7_think1k` r1-r3; submit only if the mean gain is at least +2.0 per run and the 95 % interval has a lower bound above zero.
Report the rich-only result next to it. One official submission is a coarse check and does not override this table.

## Descriptive checks (recorded, not decisive)

- Adoption: share of runs with at least one `run_command` whose command contains `PYEOF`, per group; share of edits made through `edit_file` instead.
- Heredoc failures: share of those commands that exit non-zero or print the assert message.
- Empty-patch share per group against the control; time share in steps of at least 1000 tokens.

## If v13 ends flat or negative

This line ends: both `edit_file` and shell edit routes have been tried. The remaining budget goes to the official 0.08 vs local 0.23 gap (`results/gold_docker/REPORT.md`) and to the documentation debt in `PLAN.md`.

## Dated note, 2026-11-01 (after writing `patch_emission.py`, before any v13 run)

The script run on `v12_think256` sub71 r1 (a flat run: 18 resolved, never-edit 1.00 against 0.33) shows 7 never-edit tasks with a non-empty patch that was empty in all three control runs
(fastapi_15589, fastapi_15785, fastapi_5624, rich_3061, rich_3130, rich_3470, rich_3472). So the "at least 4 new patches" condition of the Stage 1 Continue row is already met by a candidate that did nothing for the score:
it does not discriminate. It stays in the table as written; the conditions that actually decide are always-edit >= 17 and all-71 resolved >= 20.
New patches are reported as a descriptive number, and for v13 they are read against the v12 value of 7 (never-edit) rather than against zero.
Adoption cannot be inferred from v12 (0 PYEOF commands there, as expected); a v13 run with fewer than 10 of 71 runs using a PYEOF command means the prompt did not move the behaviour, and an r2/r3 would then test nothing: record that as "not adopted" and stop.

## Dated note, 2026-11-04 (after v13 r1)

Rules above unchanged. r1 on the 71 tasks: 15 resolved (control 18.33), always-edit 15 (rule: reject at <= 15), all-71 15 (< 20), new never-edit patches 0 of 36 (< 4). **Outcome: Reject.** r2/r3 not run.
Adoption: heredoc (`PYEOF`) in 31 of 35 always-edit runs, 1 of 36 never-edit runs; 5 of 77 heredoc commands failed. Always-edit runs ended by the cap 10.3 -> 14.0, first edit 103 s -> 197 s.
Details in `results/runs.md`. The notebooks `NoteBooks/run_v13_heredoc_v13_heredoc_sub71_r{2,3}.ipynb` stay unused.
