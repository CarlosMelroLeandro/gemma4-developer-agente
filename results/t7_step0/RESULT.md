# T7 Step 0 result (2026-11-07): does the bf16-trained T6b adapter transfer to the served w4a16 weights?

Held-out NLL over the 3134 supervised tokens of the 14 T6b hold-out sequences (`thunder/step0/`), measured with vLLM 0.19.1 serving `gemma-4-31b-it-qat-w4a16-ct` v2 and the T6b adapter as LoRA (`thunder/run_step0.sh`, A100 80GB, `--gpu-memory-utilization 0.65 --max-num-batched-tokens 1024`; the first attempt with 0.90 / 2048 ran out of memory on the first 9 k-token prompt, log kept on the instance only).

| | base | base + T6b adapter |
|---|---|---|
| bf16 (T6b training log) | 1.0853 | 0.1538 |
| served w4a16, prompts as T6b trained (old template, `heldout_v2b`) | 0.9759 | **0.1669** |
| served w4a16, prompts with the served template (`heldout_v3b`) | 0.9684 | 0.1671 |

Rule fixed in `TRAINING_PLAN_T7.md` section 3: adapter NLL <= 0.25 means the adapter transfers and the mismatch is not the cause, **stop T7**. Result 0.1669 (+0.013 over bf16, a 7 % relative increase on a 0.15 scale; base NLL within 0.11 of the bf16 value, so the probe is sane). The template difference moves nothing (0.1669 vs 0.1671). Per-sequence adapter NLL ranges 0.05 to 0.29 in both renderings; no sequence is near the base NLL.

Reading: the adapter does its job on the served weights. T6b's 3/30 on dev30 (control 7, 8, 6) is not explained by a bf16-train / w4a16-serve mismatch or by the template difference. Retraining on the QAT-unquantized checkpoint is not expected to fix it. Not tested: the behaviour of the adapter in the agent loop on the served model is what dev30 already measured.

Per-sequence numbers (copied from the instance output): in this file's git-less history only; raw JSON `step0_out_v2b.json` / `step0_out_v3b.json` stayed on the instance.
