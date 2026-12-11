# TRAINING_PLAN.md

Plan for training the first LoRA adapter **using Kaggle compute only** (no Thunder). Companion to `PLAN.md` (this replaces its stage 1-2 "Thunder" steps; stages 3-4 are unchanged). Written 2026-10-04. Nothing here has been run: every number marked *estimate* or *unverified* must be measured at the gate that follows it.

**Update 2026-10-23, later:** T4 and T5 are done (T5 adapter in `results/t5_train/`); T6 is next.

**Update 2026-10-23** (after the KD-GAE audit, `Docs/arquivo/KD-GAE/AUDITORIA_adequacao.md`): sections 0, 4b, 5 and 6 changed. Compute is no longer Kaggle-only: Thunder A100 x1 is in use (`results/thunder_dev30_2026-10-18.md`) and gate KD-1 needs it. The final submission deadline is **2 Dec 2026**.

## 0. Principle

Training is a bet that has to beat a **control**: the same submission without an adapter (`v4_budget`, placeholders removed or ignored). A change is only real if it clears the dev30 noise (2-3 tasks). Each gate is cheap and fails early; do not start the next one before the previous passes.

**Control (updated 2026-10-23).** The no-adapter control is now `v7_think1k` (= `v6_bundle` with `thinking_budget` 1024): 7, 8 and 6 resolved on dev30 in three runs (`results/runs.md`). The official score of `v6_bundle` is 0.06.

**What an adapter can attack.** On the `v6_bundle` dev30 run, 21 of 30 tasks hit the 4 min cap with an empty patch, about 7 are blocked by the environment, and the rest are wrong patches. An adapter can only plausibly move the first and last groups: fewer turns before the first edit, well-formed tool calls, and correct patches. It cannot fix environment-blocked tasks. Training data and the T6 comparison should be judged on the share of empty patches as well as on resolved tasks.

## 1. Kaggle constraints that shape the plan

| Fact | Consequence |
|---|---|
| GPU quota 30 h/week; accelerators seen so far: L4 x4 (4 x 24 GB, 96 GB total) | Budget ~3 long sessions per week. Plan for 4 x 24 GB, not for one 80 GB card. |
| A session is bounded (about 9-12 h, *unverified*; the scoring run timed out at ~10 h) | Checkpoint often; every training run must be resumable across sessions. |
| `/kaggle/working` is deleted when the session ends | Use **Save Version > Save & Run All**; attach a finished version's output as an input dataset of the next notebook. Checkpoints = adapter only (small). |
| Python 3.12 environment only on the old pinned notebooks; imported notebooks lose their inputs | Re-select inputs after importing (or paste cells instead of importing). |
| Internet is **off** in competition/submission notebooks, but can be **on** in a plain notebook | Data download and `pip install` happen in separate notebooks with internet on; the training notebook can then run offline from datasets (or with internet on, since it is not a submission). |
| Submission limit: adapters < 3 GiB total, rank <= 128, all agents on `gemma-4-31b-it-qat-w4a16-ct` | LoRA r=16 on all linear layers is expected to be a few hundred MB (*estimate*). |
| Context ceiling 32768 tokens; harness compacts at ~14k | Train on trajectories <= ~12-14k tokens, which is what the agent actually sees. |

## 2. Key technical risks (check at G0, before any data work)

1. **Which weights to train on.** The competition model is a `compressed-tensors` w4a16 QAT checkpoint; PEFT/bitsandbytes cannot train it directly (*unverified*). Candidate: load the bf16 `gemma-4-31b-it` (if it is available as a Kaggle model input; *unverified*) in 4-bit NF4 with bitsandbytes (the wheelhouse has `bitsandbytes 0.46.1`, `transformers 5.13.1`, `compressed_tensors`), train LoRA, then serve the adapter on the QAT model. Risk: an adapter trained on one quantization of the model may behave differently on another. G2 tests exactly this.
2. **Does vLLM 0.19.1 load the adapter** for this model (module names, `target_modules`, rank) and does the `gemma4` tool-call parser still work with it.
3. **Chat/tool-call format.** Training text must be rendered with the Gemma 4 chat template, with tools, exactly as vLLM renders it at inference. Reference: the real traces in `results/*/traces/trace_<id>.json` (system prompt, tool calls, thought format).
4. **Speed.** With a 31B NF4 model split over 4 GPUs (`device_map`, naive pipeline) only one GPU computes at a time. *Estimate:* ~60-150 tokens/s, so ~2-5 M tokens per 10 h session, i.e. roughly 150-400 trajectories of 10-15k tokens. That is enough for a format/behaviour SFT, not for knowledge. G0 measures the real tokens/s and this number fixes the dataset size.
5. **Packages.** `peft`, `trl`, `accelerate`, `torch` are not in the wheelhouse; the training notebook needs internet on (or a wheel dataset) to install them, and they must work with `transformers 5.13.1`.

## 3. Data

Two tracks, A first.

- **A. Teacher trajectories (off-policy).** `SWE-bench/SWE-smith-trajectories`, `xml` split, resolved only, converted to the harness tools per `Docs/Trajectories.md` (5 tools mapped; `get_status` and the 3 graph tools have no teacher data). Select **short** trajectories (<= 12k tokens), prefer Python repos and tasks that look like our target (PR-style problem statement, edit in source and `docs_src/`). Keep ~300-800 after filtering. Conversion runs in a CPU notebook with internet on; output is a private Kaggle dataset `gemma4-swe-sft-data`.
- **B. Self-distillation / rejection sampling (on-policy).** Run the current best submission with concurrency on the 99 held-out tasks (several rollouts per task) and keep the resolved trajectories. Format-perfect by construction, but only ~40% of the runnable tasks resolve, so expect tens of examples; a supplement to A, not a replacement.
- **Hygiene.** Never train on the 30 dev tasks (`dev_set.json`) or on their gold patches, or the dev measurement is void. Loss only on assistant tokens (thought + tool call); mask system, user and tool outputs. Keep the system prompt the one used at inference (`prompts/system.md` of the target submission).
- **Gate to leave this stage:** 20 rendered samples diffed against real traces: same special tokens, same tool-call syntax, same thinking markers.

## 4. Stages and gates

| # | Notebook / where | What | Gate |
|---|---|---|---|
| T0 | `v4_budget` measured and submitted | Baseline score exists; the timeout problem is understood (`PLAN.md`). | An official score for a no-adapter submission, or at least a run that finishes inside the limit. |
| T1 | GPU notebook, L4 x4, internet on, ~2-3 h | **Feasibility.** Load the model in NF4, install `peft`/`trl`, run 1-2 optimizer steps at 8k and 16k tokens, record tokens/s and peak memory. Save a LoRA, merge nothing. | No OOM at 14k tokens with gradient checkpointing; tokens/s measured; adapter file written. |
| T2 | same notebook | **Overfit test.** 20 samples, a few epochs. | Loss falls clearly; the model then reproduces a training tool call. |
| T3 | `run_*` eval notebook (Python 3.12), vLLM | **Serve test.** Put the T2 adapter in a copy of `v4_budget` (`adapters/main_lora`), validate with `validate_submission.py`, serve with vLLM, run the 2-task smoke. | Adapter loads; valid tool calls; no truncated `<\|tool_call>`; non-empty patches; no harness errors. If it fails here, fix format/target modules before spending a long session. |
| T4 | CPU notebook, internet on | Build dataset A, run the template check from section 3. | 20-sample diff against real traces passes. |
| T5 | GPU notebook, one long session (~9 h) | **Train.** LoRA r=16, all linear projections, 1-2 epochs over the data that fits, lr ~1e-4 to 2e-4 (cosine), checkpoint every ~30 min, log loss. *Hyperparameters are starting points, not tuned.* | Loss decreases without divergence; adapter < 3 GiB; checkpoint reloads. |
| T6 | eval notebook, `CONCURRENCY` 3 | **Measure.** dev30 with the adapter vs. dev30 with the control, **two runs each** (run-to-run noise at temperature 0.2). | Adapter beats the control by >= 3 resolved tasks on average, and empty patches/errors do not increase. Otherwise: iterate on data (T4/T5), not on hyperparameters. |
| T7 | starter-style/direct zip | Full 129 tasks if time allows, then submit. | Only after T6 passes and the run fits the runtime limit (see `PLAN.md` timeout sections). |

**T1 result (2026-10-23, Thunder A100 80GB, not Kaggle L4 x4).** The gate passes on this host: the bf16 checkpoint loads in NF4 in 72 s (17.0 GiB), LoRA r=16 on all language-model linear layers (122.4 M trainable parameters) trains at 8,192 tokens in 26.1 s/step (314 tok/s, peak 33.75 GiB) and at 16,384 tokens in 80.9 s/step (203 tok/s, peak 45.34 GiB), with no OOM. Two steps per length, random token ids, loss on the last 2,048 positions only (the 262,144-token vocabulary would otherwise need a (L, V) logits tensor), so the numbers are a lower bound on memory for a full-loss step. The adapter saved with the expected tensor-name prefix. The training was done on the **bf16** checkpoint quantised to NF4; the QAT `compressed-tensors` checkpoint was not tried, so the "train on one quantisation, serve on another" risk of section 2 is still open until T3. Details: `results/t1_feasibility/t1.log`, `thunder/t1_feasibility.py`.

Consequences (estimates): at ~300 tok/s, 3 M tokens (roughly 300 trajectories of 10 k tokens, one epoch) take about 2.8 h, about $3 on this host; the "150-400 trajectories per 10 h" estimate of section 2 (point 4) was too pessimistic for a single 80 GB card. T3 still has to show that vLLM loads an adapter saved this way: the PEFT config stores `target_modules` as a regex string, and the placeholder adapters use an explicit list; save with an explicit list if vLLM rejects the regex.

**T3 result (2026-10-23): passes.** The T1 adapter (r=16, `target_modules` written as an explicit list of the 7 module names, base name set to the competition alias, fp32 weights, 490 MB) went into a copy of `v7_think1k` as `adapters/main_lora`. vLLM 0.19.1 on the QAT checkpoint with LoRA enabled loaded it without changes to the key names. The adapter is applied: on a 48-token greedy completion its logprobs differ from the base by up to 0.109, while the untouched placeholder `tool_lora` matches the base exactly. A 2-task smoke (`rich_3718`, `fastapi_14077`) resolved 2/2 with non-empty patches, no truncated tool calls, no `edit_file` invoke failures and no harness errors. Limits of this evidence: n=2 and both tasks are ones the base already resolves; the adapter only had 4 optimizer steps on random ids, so its effect is tiny and this tests loading and format, not benefit. The regex form of `target_modules` was not tested (the list was used from the start). The train-on-bf16-NF4, serve-on-QAT risk of section 2 point 1 therefore did not show up as a load or format problem; whether a properly trained adapter transfers is for T5/T6. Details: `results/t3_smoke/`.

**T4 result (2026-10-23): passes on format, with one open item.** Dataset A was built from SWE-smith (`xml`, resolved): 8,603 trajectories converted to the harness tools, 5,564 eligible, and two 3.0 M-token training files: `sft_v1.jsonl` (407 per-turn samples, about 72 k supervised tokens) and `sft_v1_packed.jsonl` (329 whole trajectories, 601,758 supervised tokens). Gate: 20/20 samples well-formed; tools, argument keys and response envelopes match the real traces; rendering matches vLLM's own prompt-token counts up to a constant 74-token offset in the static prefix (unexplained, to be closed by capturing the raw prompt on the first GPU session). No competition repo (fastapi, rich, requests, httpx) is in SWE-smith. Assumed, not verified: completions end with `<|tool_response>`. Report: `results/t4_dataset/REPORT.md`; code: `train_data/`; data: `data/train/` (not in the repo).

**T5 result (2026-10-23): passes two of three criteria; the third is untested.** One epoch of `sft_v1_packed.jsonl` (319 train trajectories, 2.89 M tokens, 581 k supervised; 10 held out) on the bf16 31B loaded NF4: 39 steps, 2.8 h on one A100 (255 s/step, peak 39.3 GiB, `thunder/t5_train.py`). Loss decreases without divergence: held-out NLL **0.8117 -> 0.2571**; train loss 0.76 -> about 0.2 and flat from step 15 (gradient norm swings 0.3-10, clipped at 1.0). Adapter 233.6 MiB (< 3 GiB), exported in the T3 form, copied to `results/t5_train/export/` (SHA-256 in `results/runs.md`). Not tested: reloading the final adapter in vLLM on the QAT model (T3 did that only with the T1 adapter). The drop in NLL measures fit to SWE-smith style and format on held-out SWE-smith trajectories, not resolution on the competition repos; only T6 answers that. Choice made: the packed file (whole trajectories, earlier thoughts left in context) rather than the per-turn file, so the per-turn comparison is still open. Checkpoints `ckpt_20`, `ckpt_30`, `final` are on the instance only.

**T6 smoke result (2026-10-23): fails.** `v9_sft1` (T5 adapter) on `rich_3718`: 58 identical `find` calls, empty patch (control resolves it). Hypotheses, none tested: (1) train/serve mismatch in the packed file: training keeps earlier thoughts in context but the served template strips them, so the model never sees its own earlier reasoning; the per-turn file (`sft_v1.jsonl`) does not have this mismatch; (2) over-fit: lr 2e-4 and rank 16 on all projections for 39 steps, train loss 0.2, thoughts almost empty (median 86 characters), so the model skipped reasoning; (3) the completion end token (`<|tool_response>` vs `<turn|>`) differs from what the base model emits. Checked 2026-10-23: `ckpt_20` and `ckpt_30` also loop (57 and 52 calls, empty patches), so hypothesis (2) alone is not enough. Raw-token probe done (`results/runs.md`, row `T6_raw_probe`): hypothesis 3 is refuted (both models end with `<|tool_response>`). The adapter restarts the SWE-smith opening boilerplate at every step instead of using the history, which points to hypothesis 1 (history as seen in training vs. as served) or to the first-turn boilerplate dominating the supervised thoughts. Still to check before retraining: a per-turn run (hypothesis 1), and whether most thoughts in the data start with that boilerplate.

**Cause found 2026-10-23 (format oracle, `train_data/check_format.py`, `results/runs.md` row `T4b_format_oracle`).** The QAT server renders the tool history in the native Gemma 4 form inside ONE model turn (`...<tool_call|><|tool_response>response:NAME{value:<|"|>JSON<|"|>}<tool_response|>` repeated, no `<turn|>` between steps). On the 14 QAT trace steps this format gives a constant offset of -30 tokens (slope 0.000), while the T4 format (role `tool` turns) drifts -3 tokens per step. The T4 format only matched the bf16 server of KD-0. So the T5 adapter was trained on a history the competition server never sends. This, not over-training, is the leading explanation of the loops (not yet confirmed by a retrain). The packed file also kept earlier thoughts in the context, which the server strips, so it is dropped.

**T5b (prepared, not run): retrain on format B.** `train_data/build_sft_v2.py` -> `data/train/sft_v2.jsonl` (406 per-step samples from 93 trajectories, 2,997,291 tokens, 82,650 supervised; prompt = exact server context, completion = thought + call + `<|tool_response>`), gate `train_data/check_gate_v2.py` (20/20 well formed, 0 of 406 tokenisation-boundary mismatches), trainer `thunder/t6_train.py` (per-step loss on the completion only, lr 1e-4, hold-out by trajectory, `--dry-tokenize` for a CPU check). Estimated cost about $3 plus about $1 to rebuild the environment (estimates; same token volume as T5). Gate: smoke `rich_3718` must not loop before any dev30 run. Variant prepared 2026-10-23, **`sft_v2b.jsonl`** (recommended for the retrain): `build_sft_v2.py --ctx-max 9000 --max-steps 3 --require first,edit --per-instance 2 --extra 0` gives 167 trajectories, 485 samples (167 first, 167 edit, 151 verify), 2,994,606 tokens, 106,484 supervised (v2: 93 trajectories, 406 samples, 82,650 supervised), mean 6.2k tokens per sample; gate 20/20 and 0 of 485 boundary mismatches; `t6_train.py --dry-tokenize` gives about 60 steps per epoch before the hold-out. Rejected: ctx 6,000 requiring only the first step gives 530 trajectories but 537 of 708 samples are the opening step, the pattern the T5 adapter looped on. Caveat: every trajectory contributes its first step, so about a third of the samples are openings; if the retrain still loops, drop `first` for the trajectories past the first N.

## 4b. Optional feature-distillation track (KD-GAE), added 2026-10-23

Teacher confirmed by the user: `gemma-4-31b-it` in bfloat16. Student: `gemma-4-31b-it-qat-w4a16-ct` plus LoRA. The harness registry has no Gemma 4 larger than the 31B (`HARNESS_README.md` lines 171-174), so d_T = d_S. PCA initialisation, the anchored projection and Procrustes of the KD-GAE note do not apply (W would be about the identity). What remains is a feature loss applied to the same-space states: direct `L_hid`, the Gram loss and eRank as a collapse monitor. Reasoning and the component-by-component table are in `Docs/arquivo/KD-GAE/AUDITORIA_adequacao.md`. This track runs only behind these gates and never ahead of T1-T6:

| # | Where | What | Gate |
|---|---|---|---|
| KD-0 | Thunder (or any host that fits the bf16 model), `swegemma eval` | Run dev30 with `gemma-4-31b-it` bf16 as the agent, same submission as the control, 2 runs, against the QAT control. | bf16 beats the QAT control by >= 3 resolved tasks on average. If not, **stop**: there is no signal to distil. |
| KD-1 | Thunder | ~~Read the model config~~ **Done 2026-10-23** (`config.json` of the Kaggle model `google/gemma-4/transformers/gemma-4-31b-it/1`, dtype bfloat16): hidden_size **5376** (d_T = d_S = 5376, the same value the KD-GAE note used as a proxy), **60 layers**, 32 attention heads / 16 KV heads, head_dim 256, intermediate 21504, vocab 262144; 5 sliding-window layers (window 1024) per 1 full-attention layer, global head_dim 512 with 4 KV heads. Measure whether the bf16 teacher (~62 GB, *unverified* for the 31B) fits next to the student, or what a cached-states run costs: N x layers x d_T x 2 bytes. | Teacher forward and student step fit on one host; tokens/s recorded. |
| KD-2 | same as T5 | Extra arm of T5: the SFT loss plus the feature loss, with `loss_geo_dual` (`Docs/arquivo/KD-GAE/kd_gae_geo_dual.py`, checked 17/17 with `test_f0.py`) and eRank as a monitor. No PCA, no W. | At T6 it beats the pure-SFT arm by >= 3 resolved tasks, with no increase in empty patches. |

**KD-0 result (2026-10-23): gate FAILED.** `gemma-4-31b-it` bf16 resolved 5/30 in both runs (the same five tasks: fastapi_14077; rich 3006, 3067, 3454, 3676) against the QAT control's 7, 8 and 6 (needed >= control + 3). There is no capability gap to distil in this harness, so KD-1's remaining part and KD-2 are **not pursued**; the KD-GAE track stops here. Caveats: bf16 is slower (~21 vs ~30 tok/s), runs without the placeholder adapters and with a possibly different test-dependency set. Results: `results/kd0_bf16_r1/`, `results/kd0_bf16_r2/`, rows in `results/runs.md`.

KD-0 spends quota that the pure SFT also needs (section 5). It runs only if a week is left after T1-T6 have a result.

**Actual spend (2026-10-23):** the KD-0 build, KD-0 (2 runs), T1 and T3 on one A100 cost about $5.15 of compute plus $0.2 of disk, leaving about $6.51 of the $20 credit after the instance was deleted. The estimates below were for KD-0 alone and are kept as written.

### KD-0 cost on Thunder (estimate, 2026-10-23)

Prices from `get_pricing` on 2026-10-23: A100 80GB x1 $1.09/h, x2 $2.18/h; H100 unavailable at the time. Snapshot storage $0.0000685 per GB-hour. Credit stated by the user: **$11.66**. I could not tell from the API whether that figure is already net of the $8.34 accrued in the current period (`get_upcoming_invoice`: A100 366 min $6.65, snapshots $1.51, disk $0.18; period ends 2026-11-18). Check it in the dashboard.

Scope: only the bf16 arm, 2 dev30 runs. The QAT control already exists (`ctrl_think1k_r1`, `ctrl_think1k_r2`, `v7_think1k_dev30`: 8, 6 and 7 resolved, same budgets). The time per phase is my estimate, not measured; a QAT dev30 run took about 35 min at concurrency 4.

| Phase | Hours |
|---|---|
| Rebuild the environment (snapshot deleted 2026-10-23, see below), obtain the bf16 weights, start vLLM, fix problems | 2-3 |
| 2 dev30 runs (bound by the 4 min per-task cap, ~40 min each) | 1.3-1.5 |
| Margin for one retried start or run | 0.5-1 |
| **Total** | **~3.8-5.5** |

| Host | Normal case | With problems (~6 h) | Fits the $11.66 credit? |
|---|---|---|---|
| A100 x1 | ~$4.1-6.0 | ~$8.2 | Yes, with little room for a retry |
| A100 x2 (tp=2) | ~$8.3-12.0 | ~$16 | No: the normal case is at or above the credit |

Points that decide which host:
- The 31B bf16 is 62.5 GB (verified 2026-10-23 from the model's `model.safetensors.index.json`: `total_size` 62,546,177,752 bytes, 32.68 B parameters). On one 80 GB card that leaves roughly 10 GB for the KV cache, which may not hold concurrency 4. This is only known by trying. `thunder/serve.py` uses tp=1; x2 needs tp=2.
- **Result (2026-10-23): the bf16 teacher fits on one A100** with LoRA off and `gpu_memory_utilization` 0.95 (concurrency 3.05x at 32k; use `--concurrency 3`). Measured speed ~21 tok/s per request vs ~30 for QAT, so the confound below is real. The environment build cost about 0.75 h so far (~$0.9). A x2 host is not needed.
- Recommended order: try x1 first. If it does not start with a usable KV cache, move to x2 only if the credit still covers about $9.
- **Snapshot deleted (2026-10-23, by the user's order).** `gemma4-swe-env-2026-10-18` (200 GB) cost about $0.33/day, ~$13 to the 2 Dec deadline. It was the only snapshot; no instances, SSH keys or sandboxes existed. The environment (vLLM 0.19.1 venv, wheelhouse v31 wheels, system-Python test deps, sandbox patch) must now be rebuilt on a fresh instance from `PLAN.md` ("Thunder Compute: setup and first measurements" and "two bugs that invalidated the first dev30 attempts") and `thunder/`. Rebuild time is my estimate from the 366 A100 minutes billed in the period: roughly 1.5-2 h, ~$2. Keep one instance alive for a whole session instead of rebuilding per run.
- The $11.66 does not cover KD-1, T5 or any later Thunder use. KD-0 alone can take most of it.
- Confound: the bf16 model generates slower per token, so under the 4 min cap it takes fewer steps. A bf16 result below the QAT control may reflect speed, not capability. To isolate capability, run both arms at the same wall-time and call cap, which needs a new control run (extra cost, not included above).
- If `gemma-4-31b-it` bf16 cannot be downloaded (section 6, open item), KD-0 cannot start and costs only the time spent trying.

## 5. Quota (estimate, one week)

| Item | GPU hours |
|---|---|
| T1 + T2 (feasibility, overfit) | 3-4 |
| T3 (serve smoke) | 1 |
| T5 (one training session) | 9-10 |
| T6 (4 dev30 runs; ~1.5-2 h each with concurrency, *estimate*) | 6-8 |
| **Total** | **~20-23 of 30** |

Dataset building (T4) runs on CPU and does not use the GPU quota. A second training round does not fit in the same week.

**Calendar to the deadline (2026-10-23).** Final submission 2 Dec 2026 (entry and team merger 25 Nov; optional research paper 12 Nov). That leaves 40 days, about 5.7 weeks. At one train-plus-measure cycle per week (the quota above) there are at most 3-5 cycles, fewer if T1-T3 take a week. Submissions are limited to one per day, and the last useful submission must leave time for the scoring run. The KD-GAE note's own 7-week plan ends after the deadline, so it is not followed. Order: T1-T6 first; KD-0 only if a week is free; the KD-GAE material can go into the 12 Nov paper as research even if it adds no score. This is an estimate, not measured.

## 6. Open items (decide before T1)

- Is a bf16/other Gemma 4 31B checkpoint available as a Kaggle model input, and which exact name? Without it, the QAT checkpoint must be trained as-is (unclear how).
- Does Kaggle offer a GPU with more than 24 GB (single 80-96 GB card) in this account? It would remove the pipeline-split slowdown.
- Real session-length limit and the competition runtime limit (Code Requirements page, not read yet).
- Whether adapters change inference speed enough to matter for the scoring timeout (measure in T3/T6: mean seconds per task with vs. without).
- Decide whether `tool_lora` (analyzer) is dropped: v2/v3 removed the analyzer, so only `main_lora` is trained and the second placeholder can be deleted from the submission.
- **Teacher for the SFT trajectories (added 2026-10-23).** No document defines which model produces them or what it costs (`Docs/arquivo/KD-GAE/AUDITORIA_adequacao.md`, section 4, gap 6). The KD-GAE teacher (`gemma-4-31b-it` bf16) is a different question: it supplies hidden states, not trajectories. Decide the trajectory teacher before T4; the public `SWE-smith` trajectories of section 3 are the only source fixed so far.
- Is `gemma-4-31b-it` bf16 available as a Kaggle model input? Same question as the first item; KD-0 and KD-1 depend on it. Hidden size and layer count of the 31B are not in any project file.
- The trajectory-to-tools mapping covers 5 of 9 tools (`Docs/Trajectories.md`); decide whether `get_status` and the graph tools stay untrained.
- The audit's figures for training speed and the ~62 GB teacher footprint are estimates until KD-1 and T1 measure them.

## 7. What this plan does not claim

No result has been measured. The gain from SFT on teacher trajectories for this model is unknown; the failures on dev30 are partly environment (30 of 129 tasks cannot run: missing `inline_snapshot`/`dirty_equals`), partly timeouts and wrong patches, and only the last category is something an adapter can plausibly fix. The error analysis of v3 (`PLAN.md`, notebook `v3_failures`) should tell what fraction that is before T5 is started.

**T5b / T6b result (2026-10-24, run).** Retrain on `sft_v2b` (format B, per-step): held-out NLL 1.0853 -> 0.1538. Smoke `rich_3718`: no loop (12 distinct calls, 10 edits, no test run), 0/1. dev30: **3/30** against control 6-8/30, 11 empty patches, 22 timeouts of 4 min. Format B fixed the looping, so the format hypothesis holds, but SFT on SWE-smith steps does not improve the agent over the untrained adapter (it edits blindly and never verifies). Not submitted. Adapter SHA-256 `4e614df8...4485`. Options: drop the adapter and iterate on prompt/config (`v7_think1k` = 0.08 official); or retrain with more verification-heavy samples and a lower lr; both unproven.

Adapter and logs copied to `results/t6b_train/` (export/, train_log.jsonl, smoke/dev30 task_results). Thunder instance 0 deleted 2026-10-24 on the user's order; no instances left, about $7.3 credit (estimate).
