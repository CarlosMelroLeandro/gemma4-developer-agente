# Briefing: literature relevant to a software-engineering agent under a tight budget

Fourth round, if any. Rounds 1-3 produced the sets in `Docs/referencias/`, `Docs/referencias_r2/` and `Docs/referencias_r3/` (indexes with per-paper verification notes: the `README.md` in each). This round should fill the gaps listed in "What we already have" and go deeper into the held papers' relevant sections, not repeat the search.

## Your task
Identify academic work (papers, preprints, technical reports) that helps **raise the resolution rate of an SWE agent** under the conditions below. I do not want a general survey: I want work that applies to these conditions, with verified evidence, and I want to know which of the items we already hold should be dropped.

## The problem
- **Task:** given a Python repository and the text of an issue (usually a PR title and body, ~420 characters, no hints), the agent produces a patch. SWE-bench style, 129 tasks (fastapi, rich, requests, httpx).
- **Metric:** resolution rate = fraction of tasks whose hidden tests pass once the patch is applied. Binary per task, no partial credit.
- **The agent:** declarative (YAML + prompts, optionally LoRA adapters). Nine fixed tools (shell, file read/edit/write, submit, three code-graph tools). Offline sandbox.
- **Model:** a single fixed one, `Gemma 4 31B-it` with QAT w4a16 quantization, LoRA optional (< 3 GiB, rank <= 128). We cannot change the model or the harness.

## Constraints that decide relevance
1. **Per-task budget of 4 minutes wall clock and <= 60 tool calls**, ~27 tok/s, ~20 useful calls. 32k-token context (compaction at ~14k).
2. **A quantized 31B model**, not a frontier model. Results that depend on models >= 70B or on hundreds of steps are of little use to us.
3. **Small data and compute:** one A100 80 GB on demand; hundreds of trajectories, not hundreds of thousands.
4. **High evaluation noise:** one run over 97 tasks varies by +-1.5 tasks (SD), and there is one official submission per day.
5. Deadline: 2 Dec 2026.

## What we have already measured (do not repeat; use as context)
- Official resolution rate 0.06-0.08; local ~0.23 on the 97 runnable tasks. **The local/official gap is unexplained.**
- **63-77 % of runs hit the 4-minute cap**; in ~50 % there was not even one edit. In the control, resolved runs make their first edit at about call 8 / 121 s (median); 51 % of runs never edit and only 1 of those resolved (`results/first_edit/REPORT.md`). Forcing an earlier first edit (`v11_min`) cut no-edit runs to 33 % without raising resolution.
- Doubling the cap to 8 minutes did not help. Reducing reasoning (thinking_budget 4096 -> 1024) made no difference distinguishable from noise.
- **SFT with LoRA on SWE-smith trajectories made things worse** (3/30 against 6-8 for the control). Symptoms: repetition loops (the same `find` 58 times), the model "forgets" the history and starts over, no verification before submitting. There was also a mismatch between the training history format and the one the server sends.
- Representation distillation (bf16 teacher -> QAT student of the same model) failed its first gate (bf16 does not resolve more than QAT).

## Questions where the literature can help (in priority order)
1. **SWE agents under a strict time/step budget.** How to localise and edit early? Agentless-style approaches (no agent loop), hierarchical localisation, stopping policies, step management. What is known about the failure distribution (running out of steps before editing)?
2. **Why SFT/LoRA on trajectories degrades an agent** (repetition loops, loss of conditioning on history, tool-call format mismatch, forgetting), and which remedies are documented (data mixing, repetition filtering, loss masking, learning rate, rejection sampling, on-policy data).
3. **LoRA/QLoRA on quantized models (QAT/compressed-tensors) and transfer of adapters trained on a different quantization** (NF4 -> QAT w4a16).
4. **Test-time compute with little time:** best-of-n, execution-free verifiers, parallel branches, patch selection; what gain is realistic with small n and a ~30B model?
5. **Harness and prompt design:** scaffold sensitivity, ACI (agent-computer interface), tool format, effect of the "thinking" budget on agentic tasks, repetition/loops.
6. **Evaluation methodology for high-variance agents:** number of runs, paired tests by task, bootstrap, pass@k versus mean of k runs; confidence intervals for small benchmarks.
7. **Public/hidden split and benchmark gap:** contamination, weak tests, environment differences in SWE-bench and its variants (SWE-bench Verified, SWE-bench Live, SWE-bench Multilingual, etc.).
8. (Low priority) Agent and representation distillation, only if there is evidence on agentic coding tasks.

## What we already have (do not rediscover it)

**Held and checked** (`Docs/referencias/`): title and authors match the ID, and the figures below were located in the PDF text. **None has been read in full**, so the experimental setup behind each figure is not reviewed.

| Paper | Located figure | Caveat |
|---|---|---|
| Agentless (2407.01489) | 32.00 % SWE-bench Lite, $0.70 | Older, larger budgets than ours |
| SWE-agent (2405.15793) | ACI abstract | 118 pages, mostly appendix |
| Cost-Effective Repository Exploration (2608.29675) | 78-94 % of reference Hit@3, 499 tasks | Its own IssueLoc-Bench |
| On Randomness in Agentic Evals (2602.07150) | single-run pass@1 varies 2.2-6.0 pp, SD > 1.5 pp at temperature 0 | Workshop paper; three models, two scaffolds |
| Prompt-Induced Waste in Coding Agents (2608.01347) | preregistered benchmark | Abstract-level only |
| Sample, Mix, or Verify? (2610.23255) | SPLIT within 0.02-0.8 pp of the oracle | Assumes enough sampling budget |
| Thinking Longer, Not Larger (2503.23803) | 46 % SWE-bench Verified, 32B | Large test-time budgets |
| SWE-Protege (2602.22124) | "pervasive action looping"; loop penalty in the RL reward | Uses an expert model; unclear without it |
| SWE-Swiss (ACL 2026 Findings, 2026.findings-acl.790) | 11.8 -> 36.0 (SFT) -> 45.0 (RL); 60.2 % final | Base model Qwen2.5-32B-Instruct |
| SWE-smith (2504.21798), SWE-ZERO to SWE-HERO (2604.01496) | central to our training data | Held in `Docs/` |

**Held but not useful for us:**
- Harness-Bench (2605.27922): a general 300-task work benchmark, **not SWE**. A previous report overstated it (a "23.8 points, 76.2 vs 52.4" figure that is not in the paper).
- Scale-QLoRA (2609.04526): about merging LoRA into native NVFP4/MXFP4 checkpoints. It mentions neither NF4 nor w4a16, so it does **not** answer question 3.

**Archived as irrelevant (do not propose again without justification):** LeaF (maths), OPRD (maths), TinyBERT (BERT/GLUE), a retail-banking paper that was mislabeled as SWE-Swiss, and JADE (professional-task evaluation) that was mislabeled as Flex-KD.

**Round 2 (`Docs/referencias_r2/`, checked the same way, none read in full):**

| Paper | Located figure | Caveat |
|---|---|---|
| Budget-Aware Tool Use (2511.17006) | SWE experiment: 55.4 % with a budget tracker vs 36.8 % baseline at budget 50 | Frontier model, budget in calls, no CI seen; a hypothesis for us |
| SWE-Lego (2601.01426) | 42.2 % / 52.6 %; 35.14 % of failures are "ran out of turns" after epoch 1 | Full-parameter SFT, Qwen3, 18k trajectories |
| SWE-Gym (2412.21139) | "Stuck in Loop" metric; 1.0 -> 10.0 % for 7B on Lite | Full FT, own scaffold |
| SWE-Spot (2601.21649) | LoRA r=128 17.23 % vs full FT 24.29 %; paired permutation protocol | 4B, one repo |
| Harness design study (2609.20804) | context-management gain 35.7 pp at 32k vs 2.7 pp at 128k | Not Gemma |
| SHERLOC (2606.24820), Cost-Inefficient Behaviors (2609.30725), Fail-Fast/Restart-Smart (2608.03222) | localisation, waste and restart results | Frontier or ~30B reasoning models; costs of their own |
| Trajectory curation for LoRA (2607.17205), ROME (2512.24873) | CE-loss only / context-distribution assertion | No resolve-rate evidence |
| Benchmark-validity papers (2503.15223, 2505.23419, 2603.00520, 2410.06992, 2610.19447, 2607.12338) | inflated scores, leakage, task-count sufficiency | All about false positives; ours is a lower hidden score |

**Checked and set aside:** Flex-KD (2507.10155) and MapCoder-Lite (2509.17489) are real but not repository-level agent work. Harness-Zero (2609.24974) is a real paper but not SWE. DeepSWE (2607.07946) is a SWE benchmark for frontier agents (context for question 7 only). PE-QAT (ACL 2026 SRW, `2026.acl-srw.63`) exists, but its PDF was not opened; it is about repairing quantization loss, not adapter transfer. Do not propose these again without a new reason.

**Still unverified:** "Analysis of Degenerate Behaviors" (ACM DL) was not found by title. The arXiv ID 2607.17205 is not printed in its own PDF; it rests on a search result.

**Round 3 (`Docs/referencias_r3/`, restricted to questions 3, 7 and 1; checked the same way):** QLoRA, QA-LoRA, LoftQ, Recover-LoRA, PE-QAT and On the Clock. QA-LoRA is about merge-then-requantize (keep the adapter separate); LoftQ, Recover-LoRA and PE-QAT are 2-bit/W4A4 accuracy recovery; On the Clock is not SWE. A GitHub issue (Marin #10493) gives Gemma 4 **26B-A4B** SWE-bench Verified scores under context and summarisation ablations (0.513 at 65k without summary vs 0.162 with); it is not a paper and was checked against the issue text itself.

**Known gaps (priority for the next round, if any):**
- **Question 3** (NF4 -> QAT w4a16 adapter transfer): nothing after three rounds. Unopened leads: Trans-LoRA (NeurIPS 2024), Cross-LoRA (2508.05232). Likely only answerable by measuring.
- **Question 7** (hidden score ~3x lower than local): no study explains it. Treat as an internal-data question (timeout and error counting in the official run, per-task call counts, time to first edit, cap rate), unless a source on evaluation-environment mismatch in agent benchmarks turns up.
- **Question 1** at 4 min / ~20 calls / ~30B: no paper reports first-edit step or tests a forced-early-edit policy. Open question whether a "calls remaining" line helps resolution, not only on-time submission (On the Clock suggests the latter).
- **Question 2:** no controlled study of loops under small-LoRA SFT with a history-format mismatch ablation. SWE-Gym suggests SFT can reduce loops.
- **Question 4** at small n (<= 4) with a ~30B model: only large-n results.
- **Question 6:** the paired-permutation recipe of SWE-Spot and the noise size of On Randomness exist; a recipe for ~100 tasks and one daily submission does not.

## Verification rules (important)
- **Do not cite a number you have not read in the text of the paper.** Distinguish "read the PDF" from "saw only the abstract/title/snippet". We have already been burned by PDFs that were not what their label said, and by a report that attributed a figure to a paper that does not contain it.
- Check that the identifier (arXiv/DOI) matches the title and the authors.
- State the status: peer-reviewed, preprint, technical report, blog post.
- For every quantitative result, record the conditions: model size, benchmark, step/time budget, number of runs, whether there is a confidence interval.
- Check the benchmark: a paper that is not about software-engineering tasks must say so in the table.

## Response format
A table, ordered by usefulness for the questions above, with the columns:

| Reference (authors, year, ID/link) | Question (1-8) | What it shows (1-2 sentences, only what you verified) | Applicable to our constraints? (model, budget, data) | Verification level (PDF read / abstract) | Suggested action |
|---|---|---|---|---|---|

At the end: (a) the 3-5 works that would most change what we do next, with justification; (b) gaps, i.e. questions for which no useful literature was found; (c) popular works that do **not** apply, and why.

If a question has no good evidence, say so instead of filling the table with marginal material.
