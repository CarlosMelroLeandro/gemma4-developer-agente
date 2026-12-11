# The problem in the `gemma-4-developer-agent` competition

Written 2026-10-25, translated to English the same day. Sources: `CLAUDE.md`, `data/competitions/gemma-4-developer-agent/HARNESS_README.md`, `PLAN.md`, `TRAINING_PLAN.md`, `results/runs.md`, `results/REVIEW_2026-10-24.md`. It separates what is measured, what is inferred and what is unknown.

## 1. The problem

**Task.** Given a Python repository (snapshot in `/workspace`) and the text of an issue, produce a patch. The 129 local tasks are: fastapi 67, rich 48, requests 13, httpx 1. The median problem statement is ~420 characters and is almost always a PR title and body, not a bug report. There is no `hints_text`.

**Deliverable.** Not a model and not Python code. It is a `submission.zip` containing a declarative agent:
- YAML and prompts;
- optionally skills and LoRA adapters (PEFT);
- all on top of **one fixed base model**, `gemma-4-31b-it-qat-w4a16-ct`.

**Metric.** Resolution Rate = resolved tasks / total tasks in the evaluation split, in [0, 1]. A task counts as resolved only if, in a clean container B, the patch is applied, the tests and runner configs touched by the patch are reset, the hidden `test_patch` is applied and `pytest` exits 0 with a valid JUnit XML. There is no partial credit.

**Current state.** Two official scores: `v6_bundle` 0.06 and `v7_think1k` 0.08. The second changed only `thinking_budget` from 4096 to 1024.

## 2. Constraints

**Hard (validated by the harness).**
- A single base model. Adapters are selected per agent.
- Submission < 3 GiB, only `.yaml/.yml/.md/.txt/.py/.json/.safetensors`, LoRA rank <= 128.
- 32768-token context shared between input, `max_output_tokens` and `thinking_budget`. The harness compacts at ~14k.
- Offline sandbox, 4 GiB RAM, 2 vCPU.
- `read_file` returns at most 150 lines or 10k characters. Command output is cut at 5k.
- The patch is `git add -N . && git diff`. Any untracked file in `/workspace` ends up in the patch.
- Nine fixed tools. `submit_patch` ends the session.

**Time and execution.**
- The **4-minute per-task cap** was our own choice, after two "Notebook Timeout" results at 30 min per task. The real runtime limit of the submission notebook is **not known**.
- Generation speed: ~27-30 tok/s per request. A step costs about 2 s + 4.25 s per 100 output tokens. That gives ~20 calls in 4 min.
- One submission per day. Failed ones (error or timeout) count. The first four all failed.

**Data and environment.**
- 32 of the 129 tasks (all fastapi) are blocked by missing dependencies in the sandbox (`inline_snapshot`, `dirty_equals`). That leaves 97 "runnable" tasks.
- Compute: Thunder A100 x1 (billed hourly, no instance at the moment, balance ~USD 7.3 according to the project memory) and Kaggle 30 h/week for the measurements that count.
- Final submission deadline: **2 Dec 2026**. Team merger by 25 Nov. Optional paper by 12 Nov.

**Measurement.** Noise dominates. With 30 tasks and p~0.25 the standard error is ~2.4 tasks (calculation in `REVIEW` section 2). On 97 tasks it drops to ~4.4 pp.

## 3. Methodological objectives

The objective is to maximise the official resolution rate within these limits. The methodology rests on three ideas.

1. **Measure before changing.**
   - 97-task runnable protocol, paired comparison by task, >= 3 runs per arm and a bootstrap CI.
   - Control `v7_think1k`: 21, 24 and 22 resolved (mean 22.3, SD 1.5). Per task: 17 resolved 3 of 3, 5 resolved 2 of 3, 6 resolved 1 of 3 and 69 never.
   - Prompt variants only count if they clear that noise.
2. **Attack the measured bottleneck: time and localisation, not representation.** In the control runs, 63-77 % hit the 4-minute cap. In 46 of 90 cases there was never an edit. In the control, resolved runs make their first edit at about call 8 / 121 s (median); 51 % of runs never edit and only 1 of those resolved (`results/first_edit/REPORT.md`). The prompt variants (`v8_explore`, `v11_min`) and reasoning variant (`v12_think256`, prepared and not yet run) try to cut the time spent before the first edit.
3. **Adapter training (LoRA) by distilling SWE-smith trajectories**, as SFT with loss masked on tool outputs. The hypothesis is that the adapter teaches the format and pace of the harness. The result so far is negative:
   - T5 fell into a loop (58 repetitions of the same `find`), because the history format it was trained on was not the one the QAT server sends.
   - T6b, already in format B, scored 3/30 against 6-8 for the control.
   - Feature distillation (KD-GAE) was archived in `Docs/arquivo/KD-GAE/`: with a bf16 teacher and a QAT student of the same model, the projection does not apply. The KD-0 gate failed, with bf16 at 5 and 5 against QAT at 7, 8 and 6.

## 4. What is established and what is not

| Established | Source |
|---|---|
| The adapters tested make the result worse instead of better | T6b dev30 |
| The 4-minute cap does not bite harder on 4xL4 than on A100 (7/8 on the easy tasks) | `kaggle_speed_run`, n=8 |
| Doubling the cap to 8 minutes did not help | v7_cap8: 7 against 7 |
| Multi-call and parallel branches: estimated effect <~ +0.7 tasks per run | analysis in REVIEW 12-13 |

**What is still unexplained.** The difference between local results and the official score:
- Local: 22.3/97 ~ 0.23 on the runnable tasks, or ~0.17 if the 32 blocked ones count as failed.
- Official: 0.08.
- The official/dev30 ratio is ~0.35 in both versions.
- Task composition and the blocked tasks **do not explain** the gap, according to the review.

## 5. Open questions

**About the evaluator (the ones that weigh most).**
1. Is the hidden set the same as the public one, larger or different? Kaggle says it may differ. The idea of ~64 public tasks is **inferred** from the score grid and is not in any file.
2. Does the evaluator environment have the same dependencies as the local sandbox? 32 tasks are blocked here. If they are unblocked there, the numbers change, and in which direction?
3. What is the evaluator's real concurrency? It affects speed and the value of any parallel strategy.
4. What is the real runtime limit of the submission notebook? It has never been seen.

**About the methodology.**
5. Is the `compressed-tensors` w4a16 checkpoint trainable, and does an adapter trained on NF4 transfer to the QAT model? T3 showed that vLLM applies the adapter, but T6b showed that the current training does not improve results.
6. Which model produces the trajectories? Only the public SWE-smith ones are fixed. Only 5 of the 9 tools have data (`get_status` and the 3 graph tools are missing).
7. Is there room for gain with the fixed model? The 69 never-resolved tasks may be beyond the model's capability and not only the prompt. The simulated pass@3 gives 27 %, which suggests a close ceiling for prompt strategies.
8. Literature claims. The SWE-Swiss figures (11.8 -> 36.0 -> 45.0) are now verified against the real paper (`Docs/referencias/`, base model Qwen2.5-32B). The Flex-KD description in `metodo.md` is still unverified, and several papers cited in `REVIEW` came from web search and have not been read in full. The index of verified papers and their caveats is `Docs/referencias/README.md`; the brief for the next search round is `BRIEFING_LITERATURA.md`.

**About the process.**
9. With one submission per day and noise of +-1.5 to 2.4 tasks, a difference of 0.02 in the official score does not distinguish versions. It remains to decide how many submissions are worth spending and on what criterion.

## 6. A note on the documents

Parts of the project documents are out of date. The header of `PLAN.md` still says "Thunder to fail cheaply, training on Kaggle only", but recent work runs on Thunder. The task list under "Status" dates from 1 to 5 October. The reliable source for the current state is `results/runs.md` plus `results/REVIEW_2026-10-24.md`.

## 7. Formal statement (added 2026-11-07)

Notation only; every quantity is tagged **[measured]**, **[inferred]** or **[unknown]**.

### 7.1 Objects

- **Tasks.** A task is τ = (R, s, H): a repository snapshot R at `base_commit`, a statement s (usually a PR title and body), and hidden tests H (`test_patch`). The local set is 𝒯 = {τ_1..τ_N}, N = 129. The evaluation split 𝒯_eval is **[unknown]**: Kaggle says it may differ from the public one; "about 64 public tasks" is **[inferred]** from the score grid.
- **Environment.** Phase 2 runs in a container B with environment E (Python, installed wheels, one version per package). The agent's own sandbox uses E_local (subprocess, host Python). E_B (the grader) is **[unknown]**; the public image E_pub (Dockerfile.public + `wheels/`) is the closest reference we have.
- **Agent (what we submit).** π = (p, c, b, A) on the fixed base model M = `gemma-4-31b-it-qat-w4a16-ct`: p = prompts, c = sampling config (thinking budget, temperature, output cap), b = per-task budget, A = optional LoRA adapters. The unpacked size is < 3 GiB.
- **Budget.** b = (T_max, K_max, N_turns) = (240 s, 60 tool calls, 100 turns) **[our choice; the real notebook limit L is unknown]**.

### 7.2 The episode

The agent interacts with the workspace through nine tools 𝒜 (`run_command`, `read_file`, `edit_file`, `write_file`, `get_status`, `submit_patch`, and three graph tools). Observations are truncated (150 lines or 10k characters per read, 5k per command). The context is at most 32 768 tokens, compacted at about 14k. The episode ends at `submit_patch`, at T_max, at K_max, or at an error. The output is the patch P = `git add -N . && git diff`; untracked files in `/workspace` are included.

The outcome is random, with ω = (sampling noise, latency noise). Latency matters because T_max is wall-clock, so ω also contains system speed.

### 7.3 Objective

Let r_E(τ, P) ∈ {0, 1} be 1 iff, in container B with environment E, the patch P is applied, tests and runner configs it touched are reset, H is applied, and `pytest` exits 0 with a valid JUnit XML. There is no partial credit.

    J(π) = (1 / |𝒯_eval|) · Σ_{τ ∈ 𝒯_eval} E_ω [ r_{E_B}(τ, P_π(τ; ω)) ]

Maximise J over (p, c, b, A) subject to:
1. M fixed, size < 3 GiB, context 32 768, offline sandbox (4 GiB RAM, 2 vCPU);
2. **total evaluation time**: |𝒯_eval| · E[t_τ] / κ + t_setup ≤ L, where t_τ ≤ T_max is the time of a task, κ the scorer's concurrency **[unknown]** and L the notebook limit **[unknown]**. Two timeouts at T_max = 30 min (about 10 h of execution) are the only evidence about L;
3. one submission per day, final deadline 2 Dec 2026; a failed submission counts.

### 7.4 Attainability (what the grader can count at all)

Let G(E) = {τ : r_E(τ, P_gold) = 1}, the tasks whose gold patch passes in E. Then J(π) ≤ |G(E_B) ∩ 𝒯_eval| / |𝒯_eval|.
- G(E_pub) has **52 of 129** tasks (rich 39, fastapi 10, requests 3, httpx 0) **[measured, `results/gold_docker/`]**: 34 fastapi tasks fail without `typing_inspection`, 16 more on starlette 1.x, and 32 are blocked by `inline_snapshot`/`dirty_equals`.
- Our local protocol estimates J with the 97 tasks our sandbox can run, which is not G(E_B). Of the 28 tasks the control ever solved, **12 are outside G(E_pub)** **[measured]**. The control restricted to G(E_pub) gives 11, 13, 12 resolved, that is 0.093 of 129, against 0.08 official **[measured; a coincidence of numbers until E_B is known]**.
- Whether G(E_B) is larger than 52 is **[unknown]**. The public leaderboard (top 0.24, median 0.13 on 3561 teams, 2026-10-23) would be easier to read if it were.

### 7.5 Decomposition of the success probability

For a task τ and a run:

    P(resolve) = P(localise) · P(edit emitted within b | localised) · P(correct | edit)

Control `v7_think1k` on the 97 runnable tasks **[measured]**:
- P(localise) is about 0.79 to 0.87 (a whole gold hunk is read by about call 3);
- P(edit emitted) is 0.49 (51 % of runs never edit, and 1 of 149 of those resolves);
- P(correct | edit) is 0.47.
- The product 0.49 × 0.47 = 0.23 matches the observed 22.3 / 97.

The 36 "never-edit" tasks never edit in 3 of 3 runs (13 expected under independence): the failure is a property of the task, not of the run. Of the 28 tasks ever solved, 26 have a gold patch of at most 13 changed lines.

### 7.6 The resource model

Step latency is about ℓ(n) = 2 s + 4.25 s · (n / 100) for n output tokens **[measured]**, so K steps in T_max satisfy Σ ℓ_k ≤ T_max. With T_max = 240 s and K ≈ 15 to 20 steps, the output budget is about 4 000 to 5 000 tokens per task (measured: 4 274 completion tokens per run). The policy is therefore a search problem under a token budget B_tok, and the decision variables we control (prompt text, `thinking_budget`, adapter) act on how B_tok is spent, not on B_tok itself.

### 7.7 Estimation and decision

- Noise **[measured]**: run-to-run SD of the control is 1.5 tasks on the 97 (21, 24, 22) and 0.58 on the 71 never/always-edit tasks; the standard error of a 30-task run is about 2.4 tasks.
- A candidate is judged by the paired difference by task against the control over at least 3 runs, bootstrap over tasks (10 000 draws). Adopt only if the mean gain is at least +2.0 per run and the 95 % interval has a lower bound above zero. The result is also read restricted to G(E_pub) and to rich.
- One official submission is a coarse check, not a comparison: the public half has about 64 tasks, so one task is about 0.015.

### 7.8 Research questions, in this form

- **Q1 (what counts).** Estimate G(E_B). Observable only through official scores, or through the forum and public notebooks of teams above 0.13. Until then the working target is G(E_pub) (52 tasks, 39 of them rich).
- **Q2 (budget).** How does J vary with T_max under the constraint of 7.3(2)? Evidence: `v7_cap8` resolved 7 against 7 on one dev30 Thunder run each **[measured, n = 1, inside the noise]**; the PLAN notes of 2026-10-19 say the 4-minute cap probably blocks some tasks that 30 min solved. Open, and the cap's value depends on L, which is unknown.
- **Q3 (policy under B_tok).** Which controllable variable changes P(edit emitted) without lowering P(correct | edit) on the always-edit tasks? Six prompt or budget variants (`v8`, `v11`, `v12`, `v13`, `v14`, replay C4/C5) gave no paired gain; `v11`, `v13` and `v14` lowered the always-edit group (18.0 to 14 to 15) while raising the never-edit one. This is a trade, not a gain.
- **Q4 (adapters).** Can LoRA change the token spend per step? Two attempts (T5, T6b) regressed (3/30 against 6 to 8). Untested: other data or objectives.

### 7.9 Updates to sections 1-6 (dated 2026-11-07)

- Section 4 says task composition and the blocked tasks do not explain the official-against-local gap. The gold-in-Docker measurement (7.4) shows the gap is the same size as the share of locally solved tasks that the public image cannot count; it is not a proof about E_B.
- Section 3 lists `v12_think256` as "prepared, not run". It ran (18/71, flat) together with `v13_heredoc` (15/71, rejected) and `v14_actfirst` (16/71, rejected); see `results/runs.md`.
- The `PLAN.md` note of 2026-10-18 says smaller base models (12b, e4b, e2b) are allowed. The current `HARNESS_README.md` (section 3.2) lists only `gemma-4-31b-it-qat-w4a16-ct` in `ALLOWED_MODEL_NAMES` for scoring; the smaller ones are for local CLI evaluation only. Treat them as not allowed.

### 7.10 Checkpoint availability (verified 2026-11-07)

Kaggle model listing for `google/gemma-4` (kagglesdk `get_model`, framework transformers): `gemma-4-31b-it-qat-q4_0-unquantized` (version 2) **exists**, and so do the same variant for 12b, 26b-a4b, e4b and e2b, plus `gemma-4-31b-it` (version 1, already in `data/models/`). The competition-scoring model remains only `gemma-4-31b-it-qat-w4a16-ct` (README 3.2). An earlier claim that the QAT-unquantized checkpoint is not available on Kaggle was wrong. Not yet checked: file size, and whether the w4a16-ct weights are exactly its quantization.

Sizes (Kaggle API, 2026-11-07): `gemma-4-31b-it-qat-q4_0-unquantized` v2 62.6 GB (2 safetensors shards, 49.8 + 12.8 GB), same size as `gemma-4-31b-it` v1 (62.6 GB, bf16); `gemma-4-31b-it-qat-w4a16-ct` v2 23.3 GB. `gemma-4-12b-it` v2 24.0 GB, `gemma-4-12b-it-qat-w4a16-ct` v2 10.3 GB, but `gemma-4-12b-it-qat-q4_0-unquantized` v2 is a single 3.1 GB `model.safetensors`, far too small for bf16 12B weights (anomaly; not inspected). The local `data/models/.../gemma-4-31b-it` folder is 31 MB (metadata only; weights are not on this disk).

Config inspection (2026-11-07, config.json / index / README of the Kaggle instances): `gemma-4-31b-it-qat-q4_0-unquantized` is `Gemma4ForConditionalGeneration`, bf16, 32.68 B parameters, 60 layers, hidden 5376, standard layout (`model.language_model.layers.N.self_attn.{q,k,v,o}_proj`, `mlp.{gate,up,down}_proj`), transformers 5.6.2. Its model card says the unquantized QAT checkpoints are "half-precision weights extracted from the QAT pipeline" and the w4a16 compressed-tensors checkpoint is the same QAT serialized for vLLM, so training on it is the documented way to match the served weights (values not compared tensor by tensor). The 12B family is a different architecture, `Gemma4UnifiedForConditionalGeneration` (`gemma4_unified`, 48 layers, hidden 3840, transformers 5.10.0.dev0): it is a weak proxy for the 31B pipeline. The 12B-unquantized `config.json` matches `gemma-4-12b-it`, so it is a real 12B, but its listed file is 3.1 GB (anomaly unresolved, no weight index exists to check).
