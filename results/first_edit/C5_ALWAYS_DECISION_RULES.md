# C5 replay on the always-edit tasks: plan B, rules fixed before v13 r1 is read

Written 2026-11-04, while `v13_heredoc` r1 is running on Kaggle and its result has not been seen. Do not edit after the Thunder run; add a dated note instead.

## Why this exists

The C5 replay (`C5_DECISION_RULES.md`, dated note) only covered the never-edit group. The risk to the other group is open: the 35 always-edit tasks hold about 18 of the ~18.3 resolved per run, and C4 lowered them (-0.082, "near").
`v13_heredoc` tests this directly in the agent loop (always-edit floor: reject at <= 15). This replay is **plan B**: it is run only if v13 r1 is Rejected or Inconclusive, to learn whether the heredoc form itself is what hurts the always-edit tasks, or whether the loss comes from how the prompt acts from step 0.
It is not run if v13 r1 reads "Continue" (r2 and r3 on Kaggle answer the question and cost no Thunder credit).

## Condition

Same as C5: 71 always-edit prefixes (25 tasks) from `replay_prefixes.jsonl`, nudge to edit with one `run_command` heredoc, no thinking, temperature 0.8, k = 3 samples (213 samples), same Phase 2 verification.
Run with `GROUP=always bash run_c5.sh` (new option in `thunder/run_c5.sh`; default is still the never-edit group).

References on these same prefixes (per-task means, 25 tasks, from `REPORT.md` section on C4):

| Condition | P(patch) | pass@1 per task |
|---|---|---|
| C2 (`edit_file` nudge) | 0.51 | 0.367 |
| C3 (text patch) | 0.93 | 0.631 |
| C4 (`python -c`) | 0.47 | 0.284 |
| B (oracle window, no tools) | | 0.667 |

C5 is compared paired by task (tasks resampled, 10 000 draws, as in `replay_analysis.py`) with C2, which is the route the control agent uses today.

## Rule

| Outcome | Condition | Action |
|---|---|---|
| **Heredoc does not hurt** | C5 - C2 >= -0.03 (point estimate) **and** CI lower bound > -0.15 | The replay does not explain a v13 always-edit loss. If v13 was Rejected, the cause is the system-prompt placement (step 0), and the next candidate gives the heredoc form only at the edit step (the "offer after a few exploration calls" idea in `REPORT.md`). |
| **Heredoc hurts** | C5 - C2 < -0.08 **or** CI upper bound < 0 | The route is dead for always-edit tasks. Keep `edit_file` for them; the only remaining option is a conditional prompt (heredoc only after N calls without an edit), tested on Kaggle. Do not build more variants of the heredoc text. |
| **Unclear** | anything else | Do not repeat on Thunder (25 tasks do not narrow the interval enough). Decide on the Kaggle r1 evidence alone. |

Information, not the rule: the same numbers for rich only, and P(patch) (C2 0.51; C5 is expected higher), and the share of C5 patches that apply but fail (a high share with high P(patch) is the failure to watch).

## Cost (checked against the plan of 2026-11-01; credit now about $10)

| Step | Time | Cost at about $1.165/h |
|---|---|---|
| Create A100 x1 instance (`a100xl_x1`, template `base`, 250 GB disk), rebuild environment, start vLLM | 0.65 h | about $0.76 |
| Generation 71 prefixes x 3 + verification | about 0.35 h | about $0.40 |
| **Total** | about 1.0 h | **about $1.2** |
| Hard ceiling: delete the instance at 1.8 h whatever the state | 1.8 h | $2.10 |

Same stop rule as before: if vLLM is not serving 0.9 h after creation, delete.

## Lesson from the first C5 run (do before generating)

The fresh instance lacked `annotated_doc` and 30 of 34 fastapi collection errors were environment errors. Before verification: `pip install annotated-doc==0.0.5` in the verification Python (it is not yet in `thunder/setup_env.sh`; add it there or install it by hand). Check with one gold patch that fastapi collection works.

## Session checklist

As in `C5_DECISION_RULES.md` (create, setup, user `scp`s the same files, `python serve_base.py`), but step 4 is `GROUP=always nohup bash run_c5.sh > ~/run/c5_always.log 2>&1 &`,
output to `~/results/gen_c5.jsonl` / `verify_c5.jsonl` (rename on copy-back so they do not overwrite the never-edit files). Delete the instance as soon as the files are copied back.
Analysis: `replay_analysis.py results/first_edit/replay_prefixes.jsonl <dir with c1..c4 results, the never-edit C5 files and the always-edit C5 files merged>`; the always-edit block prints the C5 - C2 comparison.
