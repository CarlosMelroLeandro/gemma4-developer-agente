# What limits a declarative software-engineering agent on a fixed quantized 31B model? A failure decomposition, a paired evaluation protocol, and eight interventions that did not help

*Final version, 2026-12-11. Team mellean, Kaggle `gemma-4-developer-agent`. Every number is traced to a file in this repository (`paper/OUTLINE.md` maps them; `results/runs.md` logs each run). This is a self-published report, not a peer-reviewed paper.*

## Abstract

We study a software-engineering agent that is configured, not programmed: a prompt, sampling settings and optional LoRA adapters on one fixed model (Gemma 4 31B, 4-bit QAT), run for at most four minutes per task on 129 GitHub-issue tasks scored by hidden tests. Three of our submissions were scored. The best, `v7_think1k` (the unmodified control apart from a thinking budget of 1,024 tokens), scored 0.12 on the private leaderboard (rank 4609, 1,337 places above its public rank; public score 0.08). A later variant scored 0.10 and the first scored one 0.05. Locally the control resolves 0.23 of the 97 tasks our sandbox can run. We decompose resolution into localising, emitting an edit and the edit being correct, and show that emitting the edit dominates: half of the runs never edit, a property of the task (36 of 71 tasks never edit in three of three runs). A replay places the loss in producing the edit through the structured tool call, not in its correctness. Eight interventions (prompt rules, a lower thinking budget, a shell edit route, the harness's budget warning, two adapters) did not beat the control; the last four were run under a paired-by-task protocol with decision rules fixed in advance. A diagnostic on the served weights rules out a train/serve quantization mismatch as the cause of the adapter regression. The public Docker image resolves the gold patch for only 52 of 129 tasks, which limits what local scores can say about official ones. The main result is negative: the cheap levers did not move the dominant failure, and our best entry is the simplest one. We also did not audit the scorer, and the first-place write-up shows it could be influenced by the submitted patch, so leaderboard positions are not a clean measure of agent quality (Section 9).

## 1. Introduction

Agents that resolve real repository issues are usually built by training a model or by writing code around it. The setting studied here removes both: the harness, the nine tools and the model are fixed, and the contestant submits only a configuration. This makes the agent cheap to modify and expensive to measure: one official evaluation costs a day, and a local run of 71 tasks about an hour and a half of GPU. Most of our effort went into deciding, with few runs, whether a change helped.

We contribute a statement of the problem and of the success decomposition (Section 3); a paired-by-task evaluation protocol with a measured noise floor and stop rules written before each run (Section 4); a task-level failure structure that locates the loss in producing the edit (Section 5); eight interventions with measured outcomes, including a diagnostic that rules out a quantization mismatch (Sections 6 and 7); an account of the official results and the local-versus-official gap (Section 8); and an account of what we failed to audit in the scorer (Section 9). We do not claim a new method. We claim that the cheap levers (prompt text, thinking budget, a budget signal) do not move the dominant failure, and we give the protocol that lets a reader check it.

## 2. Setting

The agent works in `/workspace` with nine tools (shell, read, edit, write, status, submit, and three code-graph queries) in an offline sandbox with 4 GiB of memory and two vCPUs. A patch is the working-tree diff; scoring applies it in a fresh container, applies the hidden test patch and runs `pytest`; a task is resolved only if every required test passes. The model is `gemma-4-31b-it-qat-w4a16-ct` on four L4 GPUs, the only model allowed in scoring. The harness default is a 60-minute session; we cap each task at four minutes and 60 tool calls unless stated (reason in Section 3). Context is 32,768 tokens, compacted at about 14,000. At roughly 30 tokens per second a step costs about two seconds plus 4.25 seconds per hundred output tokens, so a task has room for about 4,000 to 5,000 output tokens: this budget, more than the model's capability, shapes what follows.

## 3. Problem statement and decomposition

A task is a repository snapshot, a statement (usually a pull-request title and body) and hidden tests. The contestant chooses the agent configuration (prompts, sampling settings, per-task budget, optional adapters) on the fixed model; the objective is the expected fraction of evaluation tasks whose patch makes every hidden test pass, with no partial credit. Two constraints shape the problem beyond the model itself: the whole evaluation must fit a notebook time limit we do not know, which is why we cap a task at four minutes (our first four official submissions, run with a 30-minute per-task session limit, failed, two of them with a notebook timeout, and the first score came only after the cap was lowered to four minutes; the real limit remains unknown), and one official submission is allowed per day.

The objective is bounded by what the grader can count. Let G be the set of tasks whose gold patch passes in the grader's environment; no configuration can exceed |G| over the number of tasks. We cannot observe the official environment, but in the public Docker image the gold patch passes for 52 of 129 tasks (Section 8).

For a task and a run, the probability of resolution factors as

    P(resolve) = P(localise) x P(edit emitted within the budget | localised) x P(correct | edit).

On the 97 tasks that run locally, our control configuration has P(localise) between 0.79 and 0.87 (a whole gold hunk has been read by about the third call), P(edit emitted) of 0.49 and P(correct | edit) of 0.47; the product, 0.23, matches the observed 22.3 of 97. Of the runs that never edit, 1 of 149 resolves. The full notation, with each quantity tagged as measured, inferred or unknown, is in `PROBLEMA.md` section 7.

## 4. Evaluation protocol

*Tasks.* The 129 tasks come from four repositories (rich, fastapi, requests, httpx). Our sandbox can run 97; the other 32 are blocked by test dependencies missing from the offline packages. Development comparisons use two fixed sets: the 30-task development set on a rented A100 early on, and, from the point where we decomposed the failure, the 71 tasks (of the 97) on which the control behaves consistently over three runs: 36 never edit and 35 always edit, with the 26 mixed tasks left out. The 97- and 71-task runs use the Kaggle machine that matches the scoring hardware (four L4 GPUs, tensor parallel 4).

*Paired comparison.* A candidate and the control are compared task by task; the effect is the mean paired difference in resolved tasks per run, with a 95 % bootstrap interval over tasks (10,000 draws, seed 0). Run-to-run noise is large: the control scores 21, 24 and 22 on the 97 tasks and 18, 18 and 19 on the 71 (standard deviation 0.58 tasks), so one run can only show a large loss, and a gain needs three.

*Decision rules.* From v12 on, before each candidate's first run we wrote a table of outcomes in a file that is not edited afterwards. For the 71-task stage: reject if the always-edit tasks drop to 15 resolved or fewer (the control has 18.0); continue to three runs only if always-edit stays at 17 or more and the total reaches 20; otherwise the run is inconclusive and one more run is allowed. Moving to the 97 tasks needs a mean gain of at least 2.0 tasks per run with the lower interval bound above zero, a non-negative gain on the rich repository and on the tasks whose gold patch passes locally, and an always-edit mean of at least 17. A candidate is declared better only after three runs on the 97 tasks with a gain of at least 2.0 tasks per run and the 95 % interval above zero.

*A selection effect we measured.* The 71 tasks were selected from the same three control runs we compare against, which favours the control: tasks that edited in all three runs are likely to edit a little less in a fresh run. To estimate the size, we selected tasks from two control runs and read the third. Tasks that edited in both selecting runs resolve 19.5 per run in the selecting runs and 18.0 in the held-out run; tasks that edited in neither resolve 0.33 and 1.33. Net, the selection overstates the control by about 0.5 resolved tasks per run (19.8 against 19.3). That is small against the effects we reject (the worst candidates lose two to three tasks per run) but comparable with a result such as 17 against 18.33. A fresh control run on the 71 tasks would remove it; we have not run one.

## 5. Where runs fail

*The failure belongs to the task.* On the 71 consistent tasks the control resolves 18.0 of the 35 always-edit tasks per run and 0.33 of the 36 never-edit tasks. The split is not sampling noise: 36 tasks never edit in three of three runs, where independence at the observed edit rate would give about 13. Among the 28 tasks any control run solved, 26 have a gold patch of at most 13 changed lines. The share of runs that resolve falls from 34 % for four changed lines or fewer (36 tasks) and 35 % for five to fifteen (25 tasks) to 7 % for sixteen to forty (14 tasks) and 2 % above forty (22 tasks); one task above forty lines is ever solved.

*Localisation is not the bottleneck.* In 79 % of the control runs on the never-edit tasks the agent has read a whole gold hunk by about the third call, and in 87 % it saw it at some point; in the first five calls the gold file is touched in 79 % of these runs against 93 % in resolved runs. After reading the hunk it keeps searching and reading: 40 % of the later calls are `grep` and 38 % `read_file`.

*Steps are long, and the edit call is fragile.* In never-edit runs 9 % of the steps reach the 1,024-token thinking cap and take 35 % of the session time (21 % in always-edit runs). We replayed the control's history at the step after the whole hunk was read, on 23 never-edit and 25 always-edit tasks, and scored the edits with the hidden tests. Left alone, the agent calls `edit_file` in 1 % of the never-edit cases. Told to call it, 27 % emit it and 19 % of those are malformed; asked instead for a plain-text search-and-replace block, 78 % emit a patch and pass@1 rises from 0.051 to 0.160, towards a single-turn reference (0.254). Given a patch, correctness is the same in both forms: the loss is in producing the edit through the structured tool call. In the control traces 39 % of `edit_file` calls were rejected for missing parameters (168 of 431). No task requires `edit_file`, since the patch is the working-tree diff, but the never-edit tasks need long edits more often: 16 of their 36 gold patches add 30 lines or more, against 4 of 35 for the always-edit tasks, and 15 contain triple-quoted strings against 4 (an observational count, confounded with patch size). The shell route (a Python snippet through `run_command`) gave no gain in replay (-0.005, interval -0.077 to +0.077), and as a system-prompt rule (`v13_heredoc`) it was adopted in one of 36 never-edit runs.

The harness fixes the edit tool, so a prompt cannot offer the model the cheaper output form that works in replay. Hence the interventions below act on the loop around the edit, not on the edit itself.

## 6. Interventions

All comparisons are against the unmodified control on the same tasks.

| Variant | Change | Outcome | Reading |
|---|---|---|---|
| v8_explore | "Commit Rule": at most 8 exploration calls, the 9th must be an edit; heredoc edit example | 4 / 30 in both runs (control 7, 8, 6, same setup) | regression; the rule was broken as often as without it (runs without an edit within 9 calls: 21-23 of 30 against 15-21 for the control), so the prompt did not change the behaviour |
| v9_sft1 (T5) | LoRA on SWE-smith trajectories, old tool-turn format | loops on one command (one-task smoke) | rejected |
| v10_sft2b (T6b) | LoRA on 471 training steps in the server's format | 3 / 30, one run (control 7, 8, 6) | worse than no adapter |
| v11_min | short twenty-line prompt (thinking budget unchanged) | 21 and 17 of 97 (control 21, 24, 22); -3.3 tasks per run, paired | regression |
| v12_think256 | thinking budget 256 | 18 / 71 (control 18.33); paired -0.33 per run, per-task interval -0.052 to +0.042 | flat; one run, and the rule said continue, but r2 and r3 were not run |
| v13_heredoc | edit through the shell with a heredoc | 15 / 71, one run; always-edit 18 -> 15 | rejected by rule |
| v14_actfirst | "act first" prompt section | 16 / 71, one run; always-edit 18 -> 14 | rejected by rule |
| v15_budgetwarn | harness `budget_warning` through `max_tool_calls` 24 | r1 17 / 71, r2 19 / 71 (mean 18.0); always-edit 17 and 18, never-edit 0 and 1 | flat; stopped by the rule fixed before r2 |

Interventions that make a first edit cheaper raise the number of never-edit tasks that produce a patch, but those patches rarely pass the hidden tests (v14: seven new patches, none in the largest repository; v15: about five per run, none and one resolved), and they cost resolved always-edit tasks.

## 7. A quantization mismatch does not explain the adapter regression

The T5 and T6b adapters were trained on the bf16 checkpoint (4-bit NF4 at training time) and served on the 4-bit compressed-tensors weights, so the mismatch is a natural suspect. We measured the held-out negative log-likelihood of the T6b completions with vLLM serving the quantized model with the adapter, on the 14 held-out sequences (from five trajectories) of training time; this is teacher-forced likelihood, not rollouts.

| | base | base + adapter |
|---|---|---|
| bf16 (training log) | 1.0853 | 0.1538 |
| served 4-bit, prompts as trained | 0.9759 | 0.1669 |
| served 4-bit, prompts with the served chat template | 0.9684 | 0.1671 |

The adapter's predictions transfer, with an NLL increase of 0.013, and the served chat template, which differs from the one used to render our training data in two places, moves nothing. What the agent loop showed instead: in a one-task smoke the adapter made 12 calls, two reads and ten `edit_file` calls, several failing with `old_string not found`, none running a test; on the 30 development tasks 11 patches were empty, 22 runs hit the four-minute cap and the mean was 16.6 calls. We do not know which property of the training data produced this: every edit step in our data follows a read of the same file, but only 59 % of the edited strings appear verbatim in an earlier tool output (a crude check).

## 8. Official results and the local-versus-official gap

*Scored submissions.* Three submissions received a score. Public and private scores come from the same submission page.

| Submission | Difference from the previous row | Public | Private |
|---|---|---|---|
| v6_bundle | first configuration with a four-minute cap; thinking budget 4,096, thoughts excluded, placeholder adapters | 0.06 | 0.05 |
| v7_think1k | thinking budget 4,096 -> 1,024; rewritten system prompt, no analyzer sub-agent | 0.08 | **0.12** |
| v15_budgetwarn | v7 with `max_tool_calls` 60 -> 24 (budget warning from call 14) | 0.06 | 0.10 |

Our four earlier submissions (v2 and v3 with a 30-minute per-task session) produced no score: two ended in Kaggle errors and two in notebook timeouts, which is why every later candidate carries a four-minute cap. The final private rank of v7 is 4609, 1,337 places above its public rank; the public ordering of our own three submissions (0.08, 0.06, 0.06) is not the private one (0.12, 0.10, 0.05).

*What the scores support.* The difference between v7 and v15 (0.02, about 2.6 tasks if the denominator is 129) is within the run-to-run noise we measured locally, and matches the flat local result for v15 (Section 6). The difference between v6 and v7 (0.07, about 9 tasks) is large, and the only change we record besides the prompt rewrite is the thinking budget; but it is one official run each, so we read it as consistent with the local finding that long thinking steps consume the four-minute budget (Section 5), not as a measured effect. The public-to-private movement of the same file (0.08 to 0.12 for v7) shows that two scores on one agent can differ by about four points with no change in the agent, so small leaderboard gaps carry little information. We never learned the size of the private set, so we do not convert scores to task counts with confidence.

*Local versus official.* The control scores 0.23 on the 97 tasks our sandbox can run, and 0.08 public and 0.12 private officially. Running the gold patch of every task in the public Docker image resolves 52 of 129; on those tasks the control scores 11, 13 and 12 of 129 (about 0.093). That matched the public score (0.08) when we first wrote this section, but the private score (0.12, about 15 or 16 tasks of 129) is above it, and twelve of the 28 tasks our control solves lie outside the set the gold patch resolves in that image. So either the scorer's image differs from the public one, or the private tasks differ from these 129; the harness documentation does not say which. We therefore treat the 52-of-129 figure as a warning about local evidence, not as a model of the official grader.

## 9. Evaluation integrity: what we did not audit

We studied the agent and treated the scorer as a fixed measuring instrument. That was a mistake of method, and the first-place write-up of this competition (Kaggle, 2026-12-03; reported score 0.34) shows why. We know it only from that public text, not from our own verification, and we do not reproduce its techniques here.

*What that write-up reports.* The scorer decides whether a task is resolved from a pytest report, and code in the submitted patch runs in the same process that produces that report. The authors describe two ways of making the report show the expected tests as passed without the original bug being fixed: one in which tests are collected but their bodies never run, and one in which the report is fabricated from inferred test names when collection fails. They say the hosts silently fixed this on 2026-11-18, 14 days before the deadline, and that the method had been worth 0.84 on the leaderboard before that. Their final approach, which they describe as not specific to this harness, changes the repository's own source during the agent phase so that the hidden tests pass without the bug being fixed; they report it passes 15 of 58 public tasks locally. We have not verified any of these numbers.

*What we missed.* Our protocol checked everything about the agent and nothing about the path from patch to score. The harness source (`swegemma`) was installed on our machine and could have been read. The documentation already said that test files and runner configuration touched by a patch are reset to baseline, which means the organisers expected patches to try to influence scoring; we never asked what is not reset.

*Signals we had and explained away.* Section 8 records that the gold patch resolves only 52 of 129 tasks in the public image, that 12 of the 28 tasks our control solves lie outside that set, and that the private score (0.12) is above what the gold-resolvable set predicted (0.093). We wrote these as limitations. Each was evidence that the scorer differed from our model of it, and a discrepancy of that kind is a reason to read the scorer, not to hedge a paragraph.

*Consequences for this report.*
- Leaderboard positions are not comparable. Entries above ours may owe part of their score to the scorer rather than to the agent, so our rank (4609) says little about agent quality, and the public statistics we quoted in an earlier draft (top 0.24, median 0.13) are likely contaminated by an amount we cannot measure.
- Our 0.12 comes from a configuration whose patches are ordinary source edits, so we believe it reflects agent behaviour, but we have not audited our own patches against the scorer, and we cannot exclude that the official image differs from the public one (Section 8).
- A paired local protocol is more robust to this than a leaderboard: both arms face the same scorer. That is a property of the design, not a reason to skip auditing it.

*What we would do now.* Treat the scorer as an object under test before the first submission: read its source, list which parts of the patch can execute before or during collection and reporting, run a known-bad patch and a known-good patch through it, and compare gold-patch results with official scores per task. Report any weakness to the hosts, with the evidence, rather than depending on it. Independent integrity checks, such as a second step that judges whether a patch addresses the issue, are the mitigation the first-place authors propose; they are also the one we would add to a local protocol first.

## 10. Limitations

One model, one harness, 129 public tasks, and a noise floor (SD 0.58 tasks per run on 71) that limits detectable effects to about two tasks per run. Variants are compared only locally; three configurations have official scores, one run each, with public and private scores that disagree on ordering. The never-edit mechanism is read from traces and replay, not established by intervention. The 71 tasks were selected from the control runs we compare against, which favours the control by about 0.5 tasks per run (Section 4). v12 was never extended past one run. What generalises is the protocol (paired comparison, rules fixed before the run, a measured noise floor); the failure structure is specific to this model and harness.

## 11. Related work

*Interfaces and pipelines.* SWE-agent shows that the interface between model and computer changes agent performance (Yang et al., 2024); here the nine-tool interface is fixed. Agentless replaces the agent loop with localisation, repair and validation at low cost (Xia et al., 2024); we borrow its localise-versus-repair split inside a loop we cannot remove.

*Training.* SWE-Swiss combines multi-task fine-tuning and reinforcement learning on a 32B model (He et al., 2026); our adapters are far smaller and cannot be compared. SWE-Protégé reports pervasive action looping in small models and penalises it during reinforcement learning (Kon et al., 2026); our first adapter repeated one command 58 times, but we did not test a loop penalty.

*Evaluation.* Bjarnason et al. (2026) report that single-run pass@1 on SWE-bench Verified varies by 2.2 to 6.0 points depending on the run, with standard deviations above 1.5 points even at temperature 0, and recommend multiple runs and power analysis; our protocol follows the first and approximates the second. Weinberger and Hozez (2026) find that prompt wording can change reasoning and verification behaviour without changing the task, and that an intervention's value depends on the harness; they study cost, not resolution, but our prompt results agree with the second point.

## 12. Conclusion

On a fixed quantized 31B model with a four-minute budget, half of the runs never edit and the loss is concentrated at the structured edit call and the long steps before it, not at localisation or at the correctness of a patch once written. Eight interventions that change the prompt, the thinking budget, the edit route, the harness budget signal or the weights did not beat the control under a paired protocol, and a diagnostic on the served weights excludes a train/serve quantization mismatch as the reason the adapters regressed. Our best official result, 0.12 private, came from the simplest configuration; the more elaborate one scored 0.10. What we did not show is a way to make the edit call reliable inside this harness. The replay suggests that is where a gain would come from, and a larger or better-targeted adapter is the lever we could not test. Our rank is not a clean measure of agent quality, because we did not audit the scorer (Section 9). The protocol, the decision rules and the per-run records in this repository are what we offer for checking and reuse; task statements and gold patches are not redistributed.

## References

Bjarnason, B. H., Silva, A., Monperrus, M. (2026). On Randomness in Agentic Evals. arXiv:2602.07150.
He, Z., et al. (2026). SWE-Swiss: A Multi-Task Fine-Tuning and RL Recipe for High-Performance Issue Resolution. Findings of ACL 2026.
Kon, P. T. J., et al. (2026). SWE-Protégé: Learning to Selectively Collaborate With an Expert Unlocks Small Language Models as Software Engineering Agents. arXiv:2602.22124.
Weinberger, S., Hozez, A. (2026). Prompt-Induced Waste in Coding Agents: Reasoning, Effort, Harness Design, and End-to-End Cost. arXiv:2608.01347.
Xia, C. S., Deng, Y., Dunn, S., Zhang, L. (2024). Agentless: Demystifying LLM-based Software Engineering Agents. arXiv:2407.01489.
Yang, J., et al. (2024). SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. arXiv:2405.15793.

