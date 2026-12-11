"""Start vLLM like the competition harness (tp=1 on one A100). Usage: python serve.py <submission_dir> (run in venv-vllm, HF_HUB_OFFLINE=1)."""
import sys, time
from pathlib import Path
import litellm
from adk_submission import VllmConfig, VllmServer, discover_adapters
from swegemma.config import ALLOWED_ADAPTER_EXTENSIONS

litellm.drop_params = True
agent_dir = sys.argv[1]
MODEL_PATH = '/home/ubuntu/data/models/google/gemma-4/other/gemma-4-31b-it-qat-w4a16-ct/2'
adapters = discover_adapters(agent_dir, adapter_extensions=ALLOWED_ADAPTER_EXTENSIONS)
cfg = VllmConfig(model=MODEL_PATH, port=8000, host='127.0.0.1', tool_call_parser='gemma4',
                 reasoning_parser='gemma4', max_model_len=32768, dtype='bfloat16',
                 gpu_memory_utilization=0.90, enable_auto_tool_choice=True, enable_lora=True,
                 max_loras=8, max_lora_rank=128, tensor_parallel_size=1, startup_timeout=60 * 20)
srv = VllmServer(cfg, adapter_manifest=adapters)
srv.start()
print('READY', srv.base_url, flush=True)
while True:
    time.sleep(60)
