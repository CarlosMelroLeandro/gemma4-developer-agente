# T5 training output (2026-10-23)

- `export/adapter_model.safetensors` (244,982,384 bytes, bf16, 820 tensors) and `export/adapter_config.json`: the adapter in the form vLLM loaded in T3 (explicit 7-module `target_modules`, base `google/gemma-4-31b-it-qat-w4a16-ct`). SHA-256 values are in `results/runs.md` (row `T5_train`).
- `train_log.jsonl`: data, model, held-out (step 0 and 39), 39 step records, export.
- Trainer: `thunder/t5_train.py`. Data: `data/train/sft_v1_packed.jsonl` (not in the repo, rebuild with `train_data/`).
- Not measured on dev30 yet (T6).
