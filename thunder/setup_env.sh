#!/usr/bin/env bash
# Rebuild the Thunder measurement environment (A100 80GB, template `base`, Python 3.12). Written 2026-10-23
# from what was actually run for KD-0; see PLAN.md "Thunder Compute: setup and first measurements".
# Prerequisites done by hand: ~/.kaggle/access_token on the instance (scp by the user), and
# this repo's thunder/ and proj/ (dev_set.json, validate_submission.py, the submission) under ~.
set -euo pipefail
cd ~
mkdir -p run proj data

# 1. vLLM venv. Order matters: google-adk pins mcp<2, so mcp>=2 goes last (litellm needs it).
uv venv ~/venv-vllm --python 3.12
. ~/venv-vllm/bin/activate
uv pip install vllm==0.19.1
uv pip install 'google-adk==1.36.1' docker litellm pandas accelerate pyyaml kagglehub huggingface_hub
uv pip install 'mcp>=2'

# 2. Kaggle downloads into ~/data (paths used by thunder/serve.py and thunder/evalrun.py).
export KAGGLEHUB_CACHE=$HOME/data
python -c "import kagglehub;print(kagglehub.competition_download('gemma-4-developer-agent'))"
python -c "import kagglehub;print(kagglehub.dataset_download('metric/gemma-4-developer-agent-wheelhouse'))"
python -c "import kagglehub;print(kagglehub.model_download('google/gemma-4/other/gemma-4-31b-it-qat-w4a16-ct/2'))"

# 3. Wheelhouse v31 on top, including its own vllm wheel (PyPI vllm lacks SupportsLoRA for Gemma 4).
W=$KAGGLEHUB_CACHE/datasets/metric/gemma-4-developer-agent-wheelhouse/versions/31
uv pip install --no-deps --force-reinstall "$W"/*.whl

# 4. Sandbox patch: keep the vLLM venv's site-packages out of the task venvs' _host_env.pth
#    (otherwise starlette 1.x from this venv shadows the test dependencies).
F=$HOME/venv-vllm/lib/python3.12/site-packages/swegemma/sandbox/subprocess.py
cp -n "$F" "$F.orig"
python - <<'E'
import os
F = os.path.expanduser('~/venv-vllm/lib/python3.12/site-packages/swegemma/sandbox/subprocess.py')
s = open(F).read()
a = "if 'site-packages' in p and Path(p).exists() and Path(p).is_dir():"
b = "if 'site-packages' in p and not p.startswith(sys.prefix) and Path(p).exists() and Path(p).is_dir():"
if b not in s:
    assert s.count(a) == 1
    open(F, 'w').write(s.replace(a, b))
E

# 5. Test dependencies go into the SYSTEM Python (task venvs use it), from the competition wheels/ only.
#    inline_snapshot and dirty_equals are deliberately NOT installed (matches the earlier measurements).
#    The exact package set used on 2026-10-18 was not saved; see the step run on 2026-10-23 in PLAN.md.
