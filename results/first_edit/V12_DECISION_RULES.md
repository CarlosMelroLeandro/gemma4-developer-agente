# v12_think256: decision rules, fixed before any result was seen

Written 2026-11-01, while `v12_think256_sub71_r1` was running on Kaggle (no result of it had been looked at).
Do not edit after r1 is read; if a rule turns out to be wrong, add a dated note below instead.

## Reference: control `v7_think1k` r1-r3 restricted to the 71 never/always-edit tasks

Computed from `results/runnable97/r{1,2,3}/*/task_results.jsonl` and `noedit_tasks.csv`.

| Group | Tasks | Resolved per run (r1, r2, r3) | Mean | SD |
|---|---|---|---|---|
| never-edit | 36 | 0, 0, 1 | 0.33 | 0.58 |
| always-edit | 35 | 18, 18, 18 | 18.0 | 0.00 |
| all 71 | 71 | 18, 18, 19 | 18.33 | 0.58 |

On the 97 tasks the control SD is 1.5 (21, 24, 22), and the 71-task SD comes from three runs only, so the
rules below use a margin of at least 2 tasks and never a single-task difference. The always-edit group had
no run-to-run variation in the control, so a drop there is informative. `v11_min` (the cautionary case)
moved always-edit 18.0 -> 14.0 and never-edit 0.33 -> 1.50.

## Stage 1: r1 on the 71 tasks (about 1.5 h GPU)

Read with `compare_arms.py --cand <r1 dir>`. Count a "run with an edit" as at least one successful
or attempted `edit_file`/`write_file` call, as `compare_arms.py` does.

| Outcome of r1 | Condition (all must hold) | Action |
|---|---|---|
| **Reject** | always-edit resolved <= 15 (a drop of 3 or more, the `v11_min` pattern) | Stop. Record as a regression. No r2/r3. |
| **Continue** | always-edit resolved >= 17 **and** (all-71 resolved >= 20 **or** P1: runs with an edit on never-edit tasks >= 6 of 36 and P3 holds in direction) | Run r2 and r3 on the same 71 tasks. |
| **Inconclusive** | anything else (for example always-edit 16, or no movement anywhere) | Run r2 only. Then apply the Stage 2 table to the two runs, so a second flat run means stop. |

P1-P5 in the header of `compare_arms.py` stay the descriptive checklist; the table above is what decides.

## Stage 2: r1-r3 on the 71 tasks

Paired by task against the control mean, bootstrap over tasks (`compare_arms.py`).

- **Go to the 97 tasks (3 runs)** if the mean all-71 gain is at least +2.0 resolved per run, the 95 % interval of the
  per-task paired difference has a lower bound above zero, and the always-edit mean is at least 17.
- **Stop** if the mean gain is below +1.0, or the always-edit mean is 16 or less.
- Between those (gain +1.0 to +2.0, or interval touching zero): one more set of 71-task runs is not worth it;
  go to the 97 tasks only if nothing else is queued, otherwise stop.

## Stage 3: 97 tasks, 3 runs

Same rule as the project protocol (`PLAN.md`): paired by task against `v7_think1k` r1-r3, bootstrap over tasks.
A candidate is **submitted** only if the mean gain is at least +2.0 resolved per run (the control SD is 1.5) and the
95 % interval of the per-task difference has a lower bound above zero. One official submission is a coarse
check, not a comparison, and does not override this table.

## What would change the plan regardless of v12

- If the Docker gold run (`results/gold_docker/`) shows that the official sandbox cannot resolve many of the 97
  "runnable" tasks, or can resolve some of the 32 "blocked" ones, the task set and the denominators change and
  these thresholds must be restated on the new set (add a dated note, keep the old text).

## Dated note, 2026-11-01 (after reading r1): rich-only view

Added after seeing r1, so it does not change the table above, which was applied as written (result: continue to r2/r3).
`gold_docker/REPORT.md` suggests that only the rich tasks carry signal if the official grader behaves like the public harness.
`compare_arms.py --prefix rich_` on r1 (35 rich tasks; 19 never-edit, 16 always-edit; the group labels in the printout still say 36/35):
resolved control 9.0 (11, 12, 11 on the 97; 9, 9, 9 on these 35) -> v12 8, paired -1.0 per run (CI per task -0.105..+0.038);
never-edit rich 0 -> 0 although edit attempts rise 0 -> 5 of 19; always-edit rich 9 -> 8; lost rich_2943 (1.00 -> 0.00) and
rich_3777 (0.67 -> 0.00). No rich never-edit task has ever been resolved by the control or by v12.
