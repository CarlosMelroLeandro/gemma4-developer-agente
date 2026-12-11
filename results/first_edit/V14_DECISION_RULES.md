# v14_actfirst: decision rules, fixed before any result exists

Written 2026-11-07, before `v14_actfirst` was run anywhere. Do not edit after r1 is read; if a rule turns out to be wrong, add a dated note below instead.
Idea from the user: execute the required action first, review, and reason only if the task is not completed.

## Candidate

`submissions/v14_actfirst/` is `v7_think1k` with exactly one change, in `prompts/system.md` (`agent.yaml`, `configs/sampling.yaml` with thinking_budget 1024, `eval_config.yaml` and the adapters are identical; `validate_submission.py` passes):
1. A new section `## Act First` before `## Workflow`: make the most likely edit right after reading the lines the task points to, no repro script before the first edit; then one check (`py_compile` plus one snippet or one targeted test); submit if it passes; reason at length only after a check has failed, never before a simple command.
2. Two sentences that contradicted it were adjusted: the "quick repro in /tmp before editing is worth one or two calls" sentence is removed, and "A reproduction is optional" now reads "optional and only comes after your first edit".

Signal it should move: fewer repro scripts and fewer steps of >= 900 completion tokens before the first edit, a non-empty patch on never-edit tasks.
Undo first if the score drops: the "no reproduction script before the first edit" clause (repros take 22 % of session time but may be what makes the always-edit tasks resolve).

## Prior (why a flat or negative result is the expected outcome)

Edit-forcing prompts have already failed five times: `v8_explore` (Commit Rule, 4/30 against 6-8), `v11_min` (-3.3 per run, always-edit 18.0 -> 14.0), `v12_think256` (flat, 18/71), `v13_heredoc` (15/71, always-edit 15), and the replay C4/C5 routes. What differs here is that the instruction targets how the agent reasons (act, check, think only after a failure), not when it edits. The v12 traces showed that a 256-token thinking budget does not remove steps of 1300-2100 tokens (text-only steps), so a prompt may not shorten them either.

## Reference: control `v7_think1k` r1-r3 on the 71 never/always-edit tasks

| Group | Tasks | Resolved per run | Mean |
|---|---|---|---|
| never-edit | 36 | 0, 0, 1 | 0.33 |
| always-edit | 35 | 18, 18, 18 | 18.0 |
| all 71 | 71 | 18, 18, 19 | 18.33 |

Rich-only control on these 71 tasks: 9.0 (35 tasks). Earlier arms on the same 71: `v12_think256` 18 (never 1.00, always 17), `v13_heredoc` 15 (never 0, always 15). Control SD on the 71 tasks is 0.58.
Official grader note (`results/gold_docker/REPORT.md`): only 52 of the 129 tasks pass with the gold patch in the public image, so also read every result restricted to those (`results/first_edit/gold_ok_arms.py`).

## Stage 1: r1 on the 71 tasks (Kaggle L4x4, concurrency 4, 4 min cap)

Notebook `NoteBooks/run_v14_actfirst_v14_actfirst_sub71_r1.ipynb` (differs from the v13 one only in the name, RUN_NAME and the embedded zip). Read with `compare_arms.py --cand <r1 dir>`, again with `--prefix rich_`, and with `gold_ok_arms.py`.

| Outcome of r1 | Condition (all must hold) | Action |
|---|---|---|
| **Reject** | always-edit resolved <= 15 | Stop. Record as a regression. No r2/r3. |
| **Continue** | always-edit resolved >= 17 **and** all-71 resolved >= 20 | Run r2 and r3 on the same 71 tasks. |
| **Inconclusive** | anything else | Run r2 only, then apply the Stage 2 table to the two runs; a second flat run means stop. |

New never-edit patches (empty in all three control runs) are descriptive only: `v12` had 7 and was flat, `v13` had 0. A gain in resolved with no change in patch emission is not credited to the prompt.

## Stage 2: r1-r3 on the 71 tasks

Paired by task against the control mean, bootstrap over tasks (`compare_arms.py`).
- **Go to the 97 tasks (3 runs)** if the mean all-71 gain is at least +2.0 per run, the per-task 95 % interval has a lower bound above zero, the always-edit mean is at least 17, **and** the rich-only gain is not negative and the gold-ok restricted gain is not negative.
- **Stop** if the mean gain is below +1.0, or the always-edit mean is 16 or less, or the rich-only gain is at or below -1.0 per run.
- Between those: stop unless nothing else is queued.

## Stage 3: 97 tasks, 3 runs

Project rule (`PLAN.md`): paired by task against `v7_think1k` r1-r3; submit only if the mean gain is at least +2.0 per run and the 95 % interval has a lower bound above zero. Report the rich-only and gold-ok results next to it.

## Descriptive checks (recorded, not decisive)

- Share of runs whose first edit comes before any `cat > /tmp/*.py` repro script; median call and second of the first edit (control: 103 s for always-edit runs).
- Time share and count of steps with >= 900 completion tokens (control: 36 % never-edit, 19 % always-edit; v12: 7 %).
- Repeated identical commands at the end of a run (the degenerate loop seen in rich_3470 and rich_3063).
- Runs that submit after a passing check without the verification the control does (`git status`, import check), and whether they lose on always-edit tasks.
- Empty-patch share per group; runs ended by the cap (control 46; v13 50).

## If v14 ends flat or negative

The prompt lever is exhausted for edit behaviour (six prompt variants, no paired gain). The remaining budget goes to confirming the final submission of `v7_think1k` and, if wanted, to the 12 Nov paper and the documentation debt in `PLAN.md`.

## Dated note, 2026-11-07 (after v14 r1)

Rules above unchanged. r1 on the 71 tasks (`~/Downloads/results_v14_actfirst_sub71_r1`, read with `read_v14_r1.sh`): 16 resolved (control 18.33), always-edit 14 (rule: reject at <= 15), all-71 16 (< 20). **Outcome: Reject.** No r2/r3.
Always-edit paired -4.00 per run (per task CI -0.238..-0.010, the only interval clearly below zero). Never-edit 0.33 -> 2.00 (CI 0.000..+0.120): 7 of 36 never-edit tasks got a patch that was empty in all control runs (v12: 7, v13: 0), but rich never-edit stays 0 -> 0 (3 new rich patches, none resolved). Rich only 9 -> 7 (CI -0.162..+0.029); gold-ok restricted -1.33 per run (CI -0.132..+0.053).
Lost: fastapi_14463, requests_6644, rich_2943, rich_3676, rich_3777 (all always-edit); gained fastapi_14851, fastapi_5624, rich_3454 (partly noise: control 0.33 on two of them).
Mechanism: the prompt did not remove the long steps (steps >= 1000 tokens per run 1.08 -> 1.30, their time share 27 % -> 31 %; never-edit 36 % -> 38 %); first edit 126 s -> 130 s; in 19 of 39 runs with an edit there was no `/tmp` repro script before the first edit.
