# v15_budgetwarn: decision rules, fixed before any result exists

Written 2026-11-07, before `v15_budgetwarn` was run anywhere. Do not edit after r1 is read; if a rule turns out to be wrong, add a dated note below instead.

## Candidate

`submissions/v15_budgetwarn/` is `v7_think1k` with exactly one change: `eval_config.yaml` `max_tool_calls` 60 -> **24** (everything else identical, including the prompt and thinking_budget 1024; `validate_submission.py` passes; the notebook uses `EVAL_OVERRIDE = None`, so the submission's own `eval_config.yaml` applies).

Mechanism (checked in `swegemma/tools/base.py`, `_attach_low_budget_warning`, and README section 6): when `max_tool_calls >= 20` and 10 or fewer calls remain, every JSON tool response carries `"budget_warning": "Only X tool call(s) remaining (Y/Z used). Finalize your edits and call submit_patch soon."` With 60 calls and a 4-minute cap (median 11-13 calls) it never fires; with 24 it fires from call 14. The control prompt already says "When less than 25% of the time or calls remain, or you see a `budget_warning`, stop exploring: make your best edit now, verify it, and call `submit_patch`", so the warning is wired to an instruction the agent has had all along. `submit_patch` and `get_status` are free calls.
This is a harness-native signal, not new prompt text; it differs from `v8` (Commit Rule) and `v14` (Act First), which were prompt text only.

## Why 24 (from the 213 control runs on the 71 never/always-edit tasks, `r1-r3`)

- Runs reaching call 14: never-edit 46 of 108 (43 %); call 20: 27 of 108 (25 %). So 30 would warn only a quarter of the never-edit runs; 24 warns 43 %.
- Cost: resolved control runs whose **last** edit comes after call 24: 3 of 55 (rich_3676 twice, rich_3777), after call 20: 4 of 55, after call 30: 1 of 55. Edits already on disk survive the cut, so only a late edit is lost. Upper bound of the loss at 24: about 1 resolved task per run (edit detection is a heuristic: edit_file/write_file plus shell rewrites).
- Dose and cost trade off: 20 reaches more runs and costs 1.3; 30 costs 0.3 and reaches few. 24 is the compromise and is fixed here.

## Reference: control `v7_think1k` r1-r3 on the 71 tasks

| Group | Tasks | Resolved per run | Mean |
|---|---|---|---|
| never-edit | 36 | 0, 0, 1 | 0.33 |
| always-edit | 35 | 18, 18, 18 | 18.0 |
| all 71 | 71 | 18, 18, 19 | 18.33 |

Rich-only control: 9.0 (35 tasks). Control SD on the 71 tasks 0.58. Earlier arms on the same 71: `v12_think256` 18, `v13_heredoc` 15, `v14_actfirst` 16.

## Stage 1: r1 on the 71 tasks (Kaggle L4x4, concurrency 4, 4 min cap)

Notebook `NoteBooks/run_v15_budgetwarn_v15_budgetwarn_sub71_r1.ipynb`. Read with `read_v14_r1.sh`-style calls (`compare_arms.py`, `patch_emission.py`, `--prefix rich_`), `gold_ok_arms.py`, and `budget_warning_check.py <result dir>`.

| Outcome of r1 | Condition (all must hold) | Action |
|---|---|---|
| **Reject** | always-edit resolved <= 15 | Stop. Record as a regression. No r2/r3. |
| **Not exposed** | fewer than 8 of the 36 never-edit runs see a `budget_warning` | The dose was too low (expected about 15); resolved is not a test of the mechanism. Record; the only follow-up is `max_tool_calls` 20, with a new rules file. |
| **Continue** | always-edit resolved >= 17 **and** all-71 resolved >= 20 **and** at least 3 never-edit runs make their first edit only after the warning | Run r2 and r3 on the same 71 tasks. |
| **Inconclusive** | anything else | Run r2 only, then apply the Stage 2 table to the two runs; a second flat run means stop. |

## Stage 2 and Stage 3

Same as `V14_DECISION_RULES.md`: Stage 2 (r1-r3 on the 71, go to the 97 only at a mean gain of at least +2.0 per run, per-task CI lower bound above zero, always-edit mean at least 17, rich-only and gold-ok gains not negative; stop below +1.0 or always-edit at 16 or less); Stage 3 (97 tasks, 3 runs, project rule: at least +2.0 per run with the 95 % interval above zero).

## Descriptive checks (recorded, not decisive)

- Exposure: runs that saw a `budget_warning`, by group (control: 0 by construction); edit after warning; mean calls per run.
- Runs cut by the call cap, and resolved runs whose last edit came after call 24 (the cost side of the trade).
- Time of first edit (control 126 s) and share of runs ending by the 4-minute cap (control 46 of 71 per run).
- Always-edit runs lost to the call cap, listed by task, next to the 3 predicted (rich_3676, rich_3777).

## If v15 ends flat or negative

The harness's own budget signal does not change the edit behaviour either. The levers left are outside the agent's configuration: a re-trained adapter (only with a concrete reason, see `PROBLEMA.md` 7.8 Q4) or closing with `v7_think1k`.

## Note 2026-11-07: r1 read (Stage 1)

v15_budgetwarn r1: all-71 17/71 (control 18.33, SD 0.58), always-edit 17 (control 18.0), never-edit 0 (control 0.33). 13 of 36 never-edit runs saw a `budget_warning` (exposed); only 5 never-edit runs made an edit (4 first edits only after the warning) and none resolved. Lost vs control: rich_3777, rich_3454, fastapi_14851 (never-edit, control 1/3). Rich-only 8 vs 9.0. Outcome by the table: **Inconclusive** (all-71 17 < 20, so not Continue; always 17 > 15, so not Reject) -> r2 only; a second flat run means stop. `gold_ok_arms_v15.py` was not run (path to gold129.jsonl not found from this directory).

## Note 2026-11-07: r2 prepared, reading rule fixed before r2 exists

Notebook `NoteBooks/run_v15_budgetwarn_v15_budgetwarn_sub71_r2.ipynb`: same 71 ids, same embedded zip (same SHA-256 as r1), differs from the r1 notebook only in `RUN_NAME` (`v15_budgetwarn_sub71_r2`). "Flat" for the r1 + r2 reading is fixed now: take the mean of the two runs on the 71 tasks. **Stop** if the mean is below 19.3 (control 18.33 + 1.0, the Stage 2 stop line) or the always-edit mean is below 17; **continue to r3** only if the mean is at least 20.3 (control + 2.0) with always-edit mean at least 17 and at least 3 never-edit runs per run edited only after the warning. Anything between: stop, since the effect is then below the +2.0 per run the project requires.

## Note 2026-11-08: r2 read, final outcome of the v15 line

v15_budgetwarn r2: all-71 **19/71**, always-edit 18 (control 18.0), never-edit 1 (control 0.33); rich-only 9 (control 9.0); paired vs control +0.67 tasks/run (per-task CI -0.028..+0.052). 15 of 36 never-edit runs saw a `budget_warning` (13 in r1); 5 never-edit runs edited (2 only after the warning), 1 of them resolved (r1: 5 edited, 0 resolved). Runs ended by the 4-minute cap fell from 46 per run (control) to 37.
Rule written on 2026-11-07 for the r1 + r2 reading: mean of the two runs (17 and 19) = **18.0**, below the stop line 19.3 (control 18.33 + 1.0), although the always-edit mean (17.5) is above 17. **Outcome: stop; no r3.** `max_tool_calls` 24 is flat against the control (+0.67 and -1.33 per run in the two runs, mean -0.33, inside the noise and inside the selection effect of about 0.5 estimated in `selection_bias_loo.py`). The harness-native budget signal does not change the edit behaviour of the never-edit tasks: about 5 of 36 edit per run against 0 for the control, and 0 or 1 of those resolve.
