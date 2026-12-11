# Paper outline and evidence map (started 2026-11-08; due 2026-11-12 if the optional paper is entered)

Language: English (project rule). Rule for every number in the paper: it must have a row in the evidence map below with the file it comes from, and a number not yet traced is marked `[TODO]` in `paper.md`, never rounded from memory.

## Working title

*What limits a declarative software-engineering agent on a fixed quantized 31B model? A failure decomposition, a paired evaluation protocol, and eight interventions that did not help.*

## Thesis (one paragraph)

On a fixed model and a four-minute budget per task, the resolution rate is the product of three probabilities (localise x emit an edit x edit is correct), and the dominant loss is the second factor: half of the runs never edit, and that failure is a property of the task (36 of 71 tasks never edit in three of three runs), not of the run. Prompt changes, a harness budget signal and two LoRA adapters moved the outcome by less than the noise or made it worse. The paper's contribution is the measurement: the decomposition, the paired-by-task protocol with stop rules fixed before each run, the explanation of a gap between local and official scores, and the negative results with the mechanisms that were checked.

## Contributions

1. A formal statement of the problem and of the success decomposition (`PROBLEMA.md` section 7).
2. A task-level failure structure: never-edit tasks versus always-edit tasks, and which task types are solvable at all (gold-patch size, repository).
3. A paired-by-task evaluation protocol with a measured noise floor and pre-registered decision rules (`results/first_edit/V1x_DECISION_RULES.md` files).
4. An account of the gap between local and official scores using the gold patch run in the public Docker image.
5. Eight interventions with measured outcomes, including one diagnostic that rules out a train/serve mismatch as the cause of an adapter regression.

## Sections

1. Introduction
2. Setting: harness, model, budget, scoring (`HARNESS_README.md`)
3. Problem statement and decomposition
4. Evaluation protocol: tasks, paired comparison, noise, stop rules
5. Where runs fail: never-edit versus always-edit; solvability by gold size
6. Interventions: prompts (v8, v11-v14), harness signal (v15), adapters (T5, T6b), replay conditions (C4, C5)
7. Why the adapter regression is not a quantization mismatch (Step 0)
8. The local-versus-official gap (gold-in-Docker)
9. Limitations
10. Related work (only papers in `Docs/referencias/`, each checked against its README note)
11. Conclusion

## Evidence map (every number in the paper traces to a row here)

| Claim | Value | Source |
|---|---|---|
| Official score v6 / v7 | 0.06 / 0.08 | `results/runs.md` rows `submit_v6`, v7 note |
| Control on 97 runnable tasks, r1-r3 | 21, 24, 22 | `results/runs.md`, `results/runnable97/` |
| Control on the 71 never/always-edit tasks, r1-r3 | 18, 18, 19; SD 0.58 | `results/first_edit/V15_DECISION_RULES.md` |
| Decomposition | localise 0.79-0.87; emit 0.49; correct 0.47; product 0.23 | `PROBLEMA.md` 7.5 |
| Never-edit tasks | 36 of 71 never edit in 3 of 3 runs; 1 of 149 never-edit runs resolves | `PROBLEMA.md` 7.5, `results/first_edit/noedit_tasks.csv` |
| Solvability by gold size (share of runs resolving, control r1-r3, 97 runnable tasks) | <= 4 changed lines 34 % (36 tasks), 5-15 35 % (25), 16-40 7 % (14), > 40 2 % (22); 28 tasks ever solved, 26 with gold <= 13 lines, one above 40 lines (157) | `results/first_edit/solvability_by_gold_size.py` (written and run 2026-11-08; the earlier "1 %" for > 40 was 0.3/22 rounded down) |
| Gold-in-Docker | gold patch resolves 52 of 129 in the public image; control restricted to them 11, 13, 12 (about 0.093 of 129) | `results/runs.md` rows `gold_docker`, `gold_docker_ti`, `gold_ok_arms` |
| v8_explore (Commit Rule prompt) | 4 / 30 in r1 and r2 (Thunder); control on the same setup 7, 8, 6; rule broken in 21-23 of 30 v8 runs vs 15-21 control | `results/runs.md` rows `v8_r1_thunder`, `v8_r2_thunder`, `ctrl_think1k_r{1,2}_thunder`, `results/thunder_dev30_2026-10-18.md` lines 72-77 |
| v11_min (short prompt, same thinking budget) | 21 and 17 of 97; -3.3 tasks per run paired | `results/runs.md` rows `v11_min_r1`, `v11_min_r2`, `compare_arms_tool` |
| v12_think256 | 18 / 71 (control 18.33); paired -0.33/run, per-task CI -0.052..+0.042; never-edit 0.33 -> 1.00, always-edit 18.0 -> 17 | `results/runs.md` row `v12_think256_sub71_r1`, `results/runnable97_v12/sub71_r1/` |
| v13_heredoc | 15 / 71; always-edit 18 -> 15; never-edit 0.33 -> 0 | `memory/project-c5-result` note, `results/first_edit/V13_DECISION_RULES.md` |
| v14_actfirst | 16 / 71; always-edit 18.0 -> 14 | `results/runs.md` row `v14_actfirst_sub71_r1` |
| v15_budgetwarn r1 and r2 | 17 and 19 of 71 (mean 18.0, control 18.33); always-edit 17 and 18; never-edit 0 and 1; warning seen in 13 and 15 of 36 never-edit runs, 5 edited in each run; r2 paired +0.67/run (CI -0.028..+0.052) | `results/first_edit/V15_DECISION_RULES.md` notes 2026-11-07 and 2026-11-08, `results/runs.md` |
| T6b adapter on dev30 | 3 / 30 (control 7, 8, 6); 11 empty patches, 22 of 30 at the cap, mean 16.6 calls; smoke: 12 calls = 2 reads + 10 `edit_file`, several `old_string not found`, no test run | `results/runs.md` rows `T6b_dev30`, `T6b_smoke` |
| Step 0 | served w4a16: base 0.9759, adapter 0.1669; bf16: 1.0853, 0.1538; served template: 0.9684, 0.1671 | `results/t7_step0/RESULT.md` |
| Replay at the step after the whole gold hunk is read (123 prefixes; 23 never-edit + 25 always-edit tasks) | C1 edit_file 1 % / 6 %; C2 27 % / 69 % emit, 19 % / 24 % malformed, pass@1 0.051 / 0.357; C3 search-replace text patch 78 % / 93 %, pass@1 0.160 / 0.638; single-turn reference 0.254 / 0.667; C4 shell route C4 - C2 -0.005 (CI -0.077..+0.077); edit_file rejected for missing parameters 168/431 | `results/runs.md` rows `replay_probe`, `replay_c4`, `results/first_edit/REPORT.md` |
| Never-edit mechanism | gold hunk read by call 3 in 79 % of runs, seen in 87 %; after it 0 % of calls are edits (40 % grep, 38 % read_file); 9 % of steps at the 1,024-token cap take 35 % of time (21 % in always-edit); first five calls touch the gold file 79 % vs 93 % (resolved) | `results/runs.md` rows `noedit36`, `first5_gold`, `trace_vs_single_turn` |
| Gold patches that need long edits | >= 30 added lines: 16 of 36 never-edit vs 4 of 35 always-edit; triple quotes 15 vs 4; backslashes 7 vs 4; backticks 7 vs 7; no gold patch creates a file or contains `<|"|>` | `results/first_edit/gold_edit_features.py` (run 2026-11-08) |
| v13 adoption | heredoc used in 31 of 35 always-edit runs and 1 of 36 never-edit runs | `results/runs.md` row `v13_heredoc_sub71_r1` |
| Template mismatch | training data used the bf16 v1 template; served template differs in two places | `TRAINING_PLAN_T7.md` section 8 |
| Leaderboard context | top 0.24, median 0.13, 3561 teams (2026-10-23) | `results/leaderboard_public_2026-10-23.csv` |

## TODO status (2026-11-08)

Traced: v8 control, gold-size table (script written), v12 source, T6b behaviour, README facts of section 2 (lines 180, 249-251, 328; default session 60 min), gold-in-Docker wording (README does not say which image the scorer uses). Done 2026-11-08: related work written from the abstracts and introductions of six papers in `Docs/referencias/` (SWE-agent, Agentless, SWE-Swiss, SWE-Protege, Bjarnason et al., Weinberger and Hozez), claims limited to what those passages say; Harness-Bench left out (not software engineering). Done 2026-11-08: sections 3 and 4 written (4-minute cap explained from `PLAN.md` lines 96-97 and 152-160: four early official submissions failed with the 30-minute session limit, two of them Notebook Timeout, and the first score came after the cap was lowered; selection-bias check added, `results/first_edit/selection_bias_loo.py`: control overstated by about 0.5 resolved per run, 19.8 vs 19.3). Done 2026-11-08: section 5 and conclusion. Still open: the exact repository contents to publish.

## Open items before this can be submitted

- The paper-track rules are not in the repository: length, format, review criteria, whether a code/results appendix is expected, deadline time zone. `[ASK USER]`
- v15 r2 result (pending Kaggle run), then update the interventions table.
- Official score of any variant besides v6 and v7 does not exist; the paper must say that all comparisons are local.
- The causal mechanism of the never-edit failure is described (long steps, repro loops, no edit within the cap), not proven; wording must reflect that.
- Related work: use only the verified set in `Docs/referencias/` (with the corrections listed in its README); do not cite anything from the external-AI texts pasted in the conversation.
- Do not claim the wins of other teams or what the 0.24 teams do: unknown.

## Track rules (pasted by the user on 2026-11-08; the text came from an external AI summary, so confirm against the Kaggle page before relying on a detail)

- Format: a Kaggle Writeup, **at most 3,000 words**: title and subtitle, abstract, introduction, description of the research (methods and experiments), related work and citations (optional). Alternative: a public PDF (LaTeX or Word, arXiv-ready) through "Public Project Link", reachable without login.
- Five criteria, each 0 to 5, final score the mean: Novelty (new insight, deeper understanding, or important properties of existing methods), Quality (how general the approach is), Relevance (significance for software engineering and agentic learning), Verifiability (enough information to see how the innovation works and how the data were obtained, analysed and interpreted), Clarity.
- Code is optional ("Additional Asset"): a public Kaggle notebook or a public project link (for example a GitHub repository), reachable without login.
- Deadline: **2026-11-12 23:59 UTC**; a writeup left as a draft does not count.

## What the criteria mean for this paper

| Criterion | What we have | What to add |
|---|---|---|
| Novelty | decomposition, task-level never-edit structure, the Step 0 diagnostic, the local-versus-official gap account; all are insights about existing methods, no new method | state plainly that the contribution is diagnostic; do not present the negative interventions as a method |
| Quality (generality) | the protocol (paired by task, noise floor, pre-registered rules) transfers to any fixed-model agent setting | one short paragraph on what generalises and what is specific to this harness |
| Relevance | cheap configuration levers do not move the dominant failure | tie to the practice of tuning prompts on small benchmarks |
| Verifiability | evidence map, decision rules, per-run records | a public repository or notebook with the protocol scripts, decision rules and aggregated per-task outcomes. Open question: the competition data (task statements, gold patches, snapshots) may not be redistributable; publish only aggregates and scripts unless the rules allow more |
| Clarity | draft 0 | cut to the word limit, one table per claim, no TODO markers |

## Word budget (3,000 maximum, counting tables conservatively)

Abstract 200; introduction 250; setting 250; problem and decomposition 250; protocol 300; where runs fail 300; interventions (table plus two paragraphs) 450; Step 0 250; local-versus-official gap 250; limitations 150; related work 200; conclusion 100. Total about 2,950. Draft 0 is below that but still has TODO sections to write, so expect to cut.

## Schedule to the deadline

- 8-9 Nov: trace every `[TODO]` number to a file; read the v15 r2 result when the run is back; write related work from `Docs/referencias/` only.
- 10 Nov: full draft inside 3,000 words; prepare the public repository or notebook (scripts, decision rules, aggregated outcomes, no gold patches).
- 11 Nov: review pass (reviewer persona or `academic-paper-reviewer`), citation check, reread for claims not in the evidence map.
- 12 Nov: submit before noon UTC, leaving the evening as buffer.

## Status 2026-11-08 (end of day)

Draft 1 is complete and below the limit: 2,965 words counting tables and the title block, 2,673 without tables, references not counted (about 140 words). Cuts were made in the abstract (276 to 205), introduction, setting, section 7 and related work (276 to 213); section 4 (protocol) is unchanged by request. Remaining: remove the draft note under the title (about 40 words), confirm whether the Writeup counts references, public repository (scripts, decision rules, aggregated outcomes, no gold patches), reviewer pass, citation check against the PDFs (author lists abbreviated), decide Writeup versus PDF, submit before 2026-11-12 23:59 UTC.

Status update 2026-11-08: after the second round of cuts the paper is 2,960 words with tables and the title block (2,934 once the 26-word draft note is removed), references not counted: a margin of about 66 words under 3,000.

Review pass done 2026-11-08: see `paper/REVIEW_2026-11-08.md` (fixes made, simulated reading by criterion, open issues). Word count 2,975 without the draft note.
