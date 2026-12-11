"""Start vLLM like the competition harness (tp=1, one A100), base QAT model, no adapters. Run in venv-vllm with HF_HUB_OFFLINE=1."""
import time
import litellm
from adk_submission import VllmConfig, VllmServer

litellm.drop_params = True
MODEL_PATH = '/home/ubuntu/data/models/google/gemma-4/other/gemma-4-31b-it-qat-w4a16-ct/2'
cfg = VllmConfig(model=MODEL_PATH, port=8000, host='127.0.0.1', tool_call_parser='gemma4',
                 reasoning_parser='gemma4', max_model_len=32768, dtype='bfloat16',
                 gpu_memory_utilization=0.90, enable_auto_tool_choice=True, enable_lora=False,
                 tensor_parallel_size=1, startup_timeout=60 * 25)
srv = VllmServer(cfg)
srv.start()
print('READY', srv.base_url, flush=True)
while True:
    time.sleep(60)
