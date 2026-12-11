#!/usr/bin/env bash
# Step 0 of TRAINING_PLAN_T7.md on the Thunder instance (after step0_setup.sh). Prepared 2026-11-07, not run.
#   nohup bash ~/run_step0.sh > ~/run/step0.log 2>&1 &
# Serves the w4a16-ct model with the T6b adapter as LoRA `t6b` (like the harness: tp=1, bf16, max_len 32768, LoRA rank <= 128),
# probes the 14 held-out sequences of T6b with and without the adapter, prints the reading. Delete the instance afterwards.
set -u
. ~/venv-vllm/bin/activate
cd ~
MODEL=$HOME/data/models/google/gemma-4/other/gemma-4-31b-it-qat-w4a16-ct/2
ADAPTER=$HOME/t6b_export
for p in "$MODEL" "$ADAPTER/adapter_model.safetensors" step0/heldout_v2b.jsonl step0/heldout_v3b.jsonl step0_nll.py; do
  [ -e "$p" ] || { echo "MISSING $p"; exit 1; }
done
export HF_HUB_OFFLINE=1
# --max-num-batched-tokens 1024 keeps the prompt-logprob tensors (tokens x 262144 vocab) small.
vllm serve "$MODEL" --port 8000 --host 127.0.0.1 --dtype bfloat16 --max-model-len 32768 --gpu-memory-utilization 0.65 \
  --tensor-parallel-size 1 --enable-lora --max-loras 2 --max-lora-rank 128 --lora-modules t6b="$ADAPTER" \
  --max-num-batched-tokens 1024 > run/vllm_step0.log 2>&1 &
SRV=$!
for i in $(seq 1 240); do
  curl -sf http://127.0.0.1:8000/v1/models > /dev/null && break
  kill -0 $SRV 2>/dev/null || { echo "vLLM died, see run/vllm_step0.log"; tail -20 run/vllm_step0.log; exit 1; }
  sleep 5
done
curl -sf http://127.0.0.1:8000/v1/models > /dev/null || { echo "vLLM not ready after 20 min"; kill $SRV; exit 1; }
echo "SERVER READY"
python step0_nll.py --held step0/heldout_v2b.jsonl --selftest || { echo "SELFTEST FAILED: stop here, see 'If the probe fails' in the plan"; kill $SRV; exit 1; }
python step0_nll.py --held step0/heldout_v2b.jsonl --models base,t6b --out step0_out_v2b.json
python step0_nll.py --held step0/heldout_v3b.jsonl --models base,t6b --out step0_out_v3b.json
python - <<'PY'
import json
r = json.load(open('step0_out_v2b.json')); r3 = json.load(open('step0_out_v3b.json'))
base, ad = r['base']['nll'], r['t6b']['nll']
print(f'\nbf16 reference (T6b log): base 1.0853, base+adapter 0.1538')
print(f'served w4a16, prompts as trained (v2b): base {base:.4f}, base+adapter {ad:.4f}')
print(f'served w4a16, prompts as served (v3b):  base {r3["base"]["nll"]:.4f}, base+adapter {r3["t6b"]["nll"]:.4f}')
if abs(base - 1.0853) > 0.3:
    print('PROBE SUSPECT: the base NLL is far from the bf16 value (1.0853); check the probe before reading the adapter number.')
if ad <= 0.25:
    print('READING: adapter transfers to the served weights (<= 0.25). Mismatch is not the cause. STOP T7.')
elif ad >= 0.50:
    print('READING: mismatch is real (>= 0.50). The training stage of TRAINING_PLAN_T7.md is justified.')
else:
    print('READING: ambiguous (0.25-0.50). Decide with the user; default stop.')
PY
kill $SRV
echo STEP0_DONE
