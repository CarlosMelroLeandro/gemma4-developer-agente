# TRAINING_PLAN_T7.md: retrain on the QAT-unquantized 31B (prepared 2026-11-07, NOT run)

Nothing in this plan has been launched. No Thunder instance exists. Read `results/t4_dataset/REPORT.md` and `results/runs.md` (rows T5, T6b) first.

## 1. Question and honest prior

**Question.** T6b (`v10_sft2b`, adapter trained on bf16 `gemma-4-31b-it` v1, served on w4a16) scored 3/30 on dev30 against 7, 8, 6 for the control. Is part of that regression caused by training on weights that are not the ones served? T7 retrains on `gemma-4-31b-it-qat-q4_0-unquantized` v2, which the model card describes as the half-precision weights of the QAT pipeline whose compressed-tensors export (w4a16-ct) is what the competition serves.

**Prior: low.** The T6b smoke and dev30 traces point at behaviour, not at quantization noise: 10 of 12 calls were `edit_file`, several failed with `old_string not found` (edits written without reading), 11 empty patches, 22 of 30 runs hit the 4-minute cap. Quantization noise would not usually produce that pattern. The data is also small (167 trajectories, 485 samples, 106 k supervised tokens, from SWE-smith repos, not the competition repos). I put the chance that T7 alone lifts dev30 above the control at about 15 %. That is why Step 0 comes first.

## 2. Verified facts (2026-11-07, Kaggle API and local files)

| Fact | Evidence |
|---|---|
| `gemma-4-31b-it-qat-q4_0-unquantized` v2 exists, bf16, 32,682,372,656 parameters, 62.6 GB in 2 shards | kagglesdk listing, `config.json`, `model.safetensors.index.json` |
| Same 1188 tensor names and same total size as `gemma-4-31b-it` v1 (the T1-T6b base), so `t6_train.py` target modules apply unchanged | index comparison |
| `tokenizer.json` identical across bf16 v1, unquantized and w4a16-ct (SHA-256 `cc8d3a0c...`) | hashes |
| **`chat_template.jinja` of w4a16-ct and unquantized are identical (`94899c0f...`) and differ from the bf16 v1 template (`2dfbfc7d...`)** | hashes. Differences: `<|think|>` is followed by a newline, `get_code_subgraph` declaration formatting, handling of `nullable`/`items` |
| `render.py` (all training data so far) uses the bf16 v1 template | `train_data/render.py:19,29` |
| With the new template the format oracle (`check_format.py`) gives the same constant -30 offset on QAT traces for all three history renderings (old, A, B); the static -30 stays unexplained | run on 2026-11-07 |
| Thunder: A100 80 GB x1 `a100xl_x1` available at 1.09 USD/h; H100 unavailable | `get_pricing`, `get_availability` |
| Model-card statement that unquantized and w4a16-ct are the same QAT weights is not checked tensor by tensor (needs the 62 GB) | model card README |

Consequence of the template row: T1-T6b data was rendered with a template the served model does not use. The effect on token counts looks nil (offset unchanged), but the text of the system turn and of one tool declaration differs. T7 data must be re-rendered with the new template (see 4.1).

## 3. Step 0: decide whether T7 is worth its cost (about 2 to 3 USD)

Idea: measure directly whether the bf16-trained T6b adapter transfers to the served weights. Held-out NLL of the T6b adapter was **0.1538 on bf16** (base 1.0853, `results/t6b_train`). Measure the same held-out samples on the **w4a16-ct model served by vLLM with the T6b adapter** (prompt log-probs through `/v1/completions` with `prompt_logprobs`, as `thunder/raw_probe.py` does for tokens). Use only the supervised positions so the numbers are comparable.

| Result (served w4a16 + T6b adapter, held-out NLL) | Reading | Action |
|---|---|---|
| <= 0.25 | Adapter transfers; mismatch is not the cause | **Stop T7.** Saves about 5 USD. |
| >= 0.50 | Mismatch is real | Run the training stage (section 4) |
| between | Ambiguous | Decide with the user; default stop |

Cost: instance setup (existing `thunder/setup_env.sh`), w4a16-ct (23 GB) download, about 1 h in total at 1.09 USD/h. Risk: vLLM LoRA plus `prompt_logprobs` on the compressed-tensors model may not behave; if it fails in 20 minutes, abandon Step 0 and decide on priors.

## 4. Training stage (only if Step 0 reads >= 0.50)

### 4.1 Data (CPU, free, do before renting)

1. Point `train_data/render.py` `MODEL_DIR` at a scratch dir holding the unquantized `chat_template.jinja` and `tokenizer.json` (hash-identical tokenizer).
2. Rebuild `sft_v2b.jsonl` with the same arguments as before (`--ctx-max 9000 --max-steps 3 --require first,edit --per-instance 2 --extra 0`) into `data/train/sft_v3b.jsonl`. Gates: `check_gate_v2.py` 20/20, `check_format.py` offsets unchanged (-30, slope 0), `t6_train.py --dry-tokenize` ok.
3. Keep the **same 167 trajectories** so the only variables are the base weights and the template. Do not add data in this run.

### 4.2 Training

- Same recipe as T6b: LoRA r=16, alpha 32, 7 projections, lr 1e-4, grad-accum 8, 1 epoch (58 steps), seed 0, held-out 14 sequences. Only `--model` changes, to the unquantized checkpoint (needs the 62.6 GB on the instance, 100 GB disk is enough).
- **Caveat that weakens the premise.** `t6_train.py` loads the base as NF4. NF4 re-quantizes the already QAT-quantized-then-dequantized weights with a different scheme, so training still does not see exactly the served weights. A bf16-weights LoRA (no NF4) would be closer but needs 62.6 GB of weights plus activations on one 80 GB card; T6b peaked at 31.9 GiB with NF4, so bf16 is probably tight or impossible at 9000-token sequences. Do not try both: run NF4 as in T6b and state the caveat in the result.
- Export in the T3-proven form (bf16, explicit `target_modules`, base alias `google/gemma-4-31b-it-qat-w4a16-ct`), record the SHA-256.
- Stop rule: `--max-hours 3.4` as before.

### 4.3 Evaluation and pre-registered rules

Setup identical to T6b_dev30 (Thunder A100, conc 4, 60 calls, 4 min, `--compaction 15`, submission = `v7_think1k` with `main_lora` replaced by the T7 adapter). Control on that setup: 7, 8, 6 of 30. T6b: 3.

| dev30 r1 | Action |
|---|---|
| <= 6 | **Reject.** Mismatch was not the main cause; stop the SFT line. |
| 7 or 8 | Run r2 on the same 30, then decide (two flat runs mean stop). |
| >= 9 | Continue to the 71-task protocol on Kaggle (`V1x_DECISION_RULES.md` style rules, control 18.33, SD 0.58), r1-r3. |

Behaviour checks, reported regardless: share of `edit_file` calls with `old_string not found` (T6b smoke: several of 10), empty patches (T6b 11), runs ending by the 4-minute cap (T6b 22 of 30; control about 19).

## 5. Budget

Credit reported earlier: about 10 USD (the MCP account call does not show the balance; confirm in the Thunder console before renting).

| Item | Time | USD at 1.09/h |
|---|---|---|
| Step 0 (setup, download 23 GB, probe) | about 1.0 h | about 1.1 (up to 3 with a retry) |
| T7 setup and 62.6 GB download | about 0.7 h | about 0.8 |
| T7 training, 58 steps x 148 s | 2.4 h | about 2.6 |
| Export and copy out | 0.2 h | about 0.2 |
| dev30 serving, 30 tasks conc 4, 4 min each | about 1.0 h | about 1.1 |
| **Total if everything runs** | about 5.3 h | **about 5.8 to 8** |

Little slack against 10 USD, so no second training, no extra data and no 71-task run on Thunder. The 71-task run goes to Kaggle.

## 6. Open items

- How to run the adapter on the Kaggle 71-task protocol: the embedded notebook would carry a 234 MB zip (about 312 MB as base64); unknown whether Kaggle accepts a notebook that large, and the dataset upload by API returned 403 earlier.
- Whether the Thunder instance can be restored from a snapshot instead of rebuilding the vLLM environment (snapshot cost 0.00007 USD/GB/h; no snapshot is known to exist).
- Template effect on the already measured submissions: none, since they run on the server's own template; it only concerns training data.
- The static -30 token offset between our rendering and vLLM's `prompt_tokens` is still unexplained.

## 7. What this plan does not claim

It does not claim that mismatch explains T6b, that the unquantized weights equal the served ones tensor by tensor, or that any SFT of this size can fix the decision/time failures measured in the traces. It is a bounded, falsifiable test, ordered so the cheapest step can end it.

## 8. Status 2026-11-07: section 4.1 done (CPU only)

- `train_data/render.py` now reads `GEMMA_TEMPLATE_DIR` (default unchanged, so all earlier outputs reproduce). The unquantized checkpoint's `chat_template.jinja`, `tokenizer.json` and configs are copied to `data/models/google/gemma-4/transformers/gemma-4-31b-it-qat-q4_0-unquantized/2/` (small files only, no weights).
- Built with `GEMMA_TEMPLATE_DIR=<that dir> .venv/bin/python -I train_data/build_sft_v2.py --out data/train/sft_v3b.jsonl --ctx-max 9000 --max-steps 3 --require first,edit --per-instance 2 --extra 0`.
- `data/train/sft_v3b.jsonl`: 485 samples, same ids and order as `sft_v2b.jsonl`; all 485 completions identical; all 485 prompts differ in exactly two places: (1) `<|think|>` is followed by `\n`; (2) in the `get_code_subgraph` declaration the old template emitted a malformed `nodes:{,items:{...}type:...` and the new one emits `nodes:{items:{...},type:...`. Token count per sample is unchanged (min 0, max 0, total 2,994,606; supervised 106,484), because the added newline is offset by `},` merging into one token.
- Gates: `check_gate_v2.py sft_v3b.jsonl` 20/20 ok, 0 boundary mismatches in 485; `t6_train.py --dry-tokenize` 485 samples, max_len 8962, 60 steps/epoch before hold-out, loss mask correct (first supervised `<|channel>`, last `<|tool_response>`); `check_format.py` on the QAT traces unchanged (-30, slope 0).
- Reading: T1-T6b trained on a malformed declaration of one tool and without the newline after `<|think|>`; the served model sees the correct form. This is a real train/serve difference, but small (2 spots in about 5 k prompt characters per sample). It does not by itself explain T6b.

## 9. Step 0 scripts (prepared 2026-11-07, not run)

| File | Where | Role |
|---|---|---|
| `thunder/step0_make_heldout.py` | local CPU, already run | rebuilds the T6b hold-out (14 sequences, 3134 supervised tokens, verified against `train_log.jsonl`) and writes `thunder/step0/heldout_v2b.jsonl` (prompts as T6b was trained) and `heldout_v3b.jsonl` (served template) |
| `thunder/step0_setup.sh` | instance | vLLM 0.19.1 venv + wheelhouse v31 + the w4a16-ct model only |
| `thunder/run_step0.sh` | instance | serves the model with the T6b adapter as LoRA `t6b`, runs selftest, then the NLL probe for base and `t6b` on both held-out files, prints the reading from section 3 |
| `thunder/step0_nll.py` | instance | `/v1/completions` with `prompt_logprobs=0`, sums -logprob over the supervised positions |

Local test: `step0_nll.py` against a mock server returning fixed log-probs gives the expected NLL (2.0000 and 0.5000 on 3134 tokens), so the indexing and the sum are right; the vLLM response shape is only checked by the in-run selftest.

To run: rent A100 x1 (1.09 USD/h), copy `thunder/step0/`, `step0_nll.py`, `step0_setup.sh`, `run_step0.sh` to `~` and `results/t6b_train/export` to `~/t6b_export`, put `~/.kaggle/access_token`, `bash step0_setup.sh`, then `nohup bash run_step0.sh > run/step0.log 2>&1 &`. The reading is printed at the end; delete the instance right after.

If the probe fails (selftest error, `prompt_logprobs` unsupported with LoRA, out of memory on 9 k-token prompts): try `--max-num-batched-tokens 1024` once; if it still fails within 20 minutes, delete the instance and decide on priors (stop T7), since a failed probe says nothing about the mismatch.
Checks built in: the base NLL on w4a16 should be near the bf16 value 1.0853 (`PROBE SUSPECT` if off by more than 0.3). The v3b reading (served template) is secondary; the decision uses v2b because 0.1538 was measured on it.

## 10. Step 0 result 2026-11-07: STOP T7

Served w4a16 + T6b adapter held-out NLL **0.1669** (v2b prompts) and 0.1671 (served-template prompts), against 0.1538 in bf16. Base 0.9759 / 0.9684 against 1.0853 (probe sane). By the rule of section 3 (<= 0.25) the adapter transfers to the served weights, so the mismatch is not the cause of T6b's regression and the training stage (section 4) is **not run**. Details: `results/t7_step0/RESULT.md`. The `sft_v3b` data stays as the correct rendering for any future training (template fix is real but moved no number).
