#!/usr/bin/env bash
# Minimal Thunder setup for Step 0 of TRAINING_PLAN_T7.md (A100 80GB x1, template `base`, Python 3.12). Prepared 2026-11-07, not run.
# Only what serving the w4a16-ct model with LoRA needs (steps 1-3 of setup_env.sh): no sandbox patch, no test dependencies,
# no competition data. Prerequisite by hand: ~/.kaggle/access_token on the instance. Then copy to the instance:
#   thunder/step0/ (heldout_v2b.jsonl, heldout_v3b.jsonl), thunder/step0_nll.py, thunder/step0_setup.sh, thunder/run_step0.sh,
#   and the adapter dir results/t6b_train/export  ->  ~/t6b_export
set -euo pipefail
cd ~
mkdir -p run data
uv venv ~/venv-vllm --python 3.12
. ~/venv-vllm/bin/activate
uv pip install vllm==0.19.1
uv pip install 'google-adk==1.36.1' docker litellm pandas accelerate pyyaml kagglehub huggingface_hub httpx
uv pip install 'mcp>=2'
export KAGGLEHUB_CACHE=$HOME/data
python -c "import kagglehub;print(kagglehub.dataset_download('metric/gemma-4-developer-agent-wheelhouse'))"
python -c "import kagglehub;print(kagglehub.model_download('google/gemma-4/other/gemma-4-31b-it-qat-w4a16-ct/2'))"
# wheelhouse v31 on top, including its own vllm wheel (PyPI vllm lacks SupportsLoRA for Gemma 4)
W=$KAGGLEHUB_CACHE/datasets/metric/gemma-4-developer-agent-wheelhouse/versions/31
uv pip install --no-deps --force-reinstall "$W"/*.whl
echo SETUP_DONE
