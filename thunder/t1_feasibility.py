"""T1 (TRAINING_PLAN.md section 4): can the 31B be trained as a LoRA on one A100 80GB?

Loads the bf16 checkpoint in NF4 (bitsandbytes), adds a LoRA (r=16, all language-model linear layers),
runs 2 optimizer steps at each sequence length and reports tokens/s and peak GPU memory, then saves the
adapter and prints its tensor names (to compare with the names vLLM expects).

Usage (in ~/venv-train): python t1_feasibility.py [--lens 8192,16384] [--keep 2048] [--steps 2]
The loss is computed on the last --keep positions only (logits_to_keep) so the 262144-token vocabulary
does not materialise a (L, V) logits tensor; training on real data would select assistant tokens instead.
"""
import argparse, json, os, time
import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, BitsAndBytesConfig
from peft import LoraConfig, get_peft_model

ap = argparse.ArgumentParser()
ap.add_argument('--model', default='/home/ubuntu/data/models/google/gemma-4/transformers/gemma-4-31b-it/1')
ap.add_argument('--lens', default='8192,16384')
ap.add_argument('--keep', type=int, default=2048)
ap.add_argument('--steps', type=int, default=2)
ap.add_argument('--out', default='/home/ubuntu/t1_adapter')
a = ap.parse_args()

def gb(x): return round(x / 2**30, 2)

t0 = time.time()
bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_use_double_quant=True,
                         bnb_4bit_compute_dtype=torch.bfloat16)
model = AutoModelForCausalLM.from_pretrained(a.model, quantization_config=bnb, device_map={'': 0},
                                             dtype=torch.bfloat16)
print('LOADED class', type(model).__name__, 'in', round(time.time() - t0), 's; GPU alloc GiB', gb(torch.cuda.memory_allocated()), flush=True)

model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant': False})
model.enable_input_require_grads()
cfg = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, task_type='CAUSAL_LM',
                 target_modules=r'.*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)')
model = get_peft_model(model, cfg)
model.print_trainable_parameters()
params = [p for p in model.parameters() if p.requires_grad]
opt = torch.optim.AdamW(params, lr=1e-4)
model.train()
V = model.config.get_text_config().vocab_size if hasattr(model.config, 'get_text_config') else model.config.vocab_size

results = []
for L in [int(x) for x in a.lens.split(',')]:
    torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats()
    g = torch.Generator(device='cpu').manual_seed(L)
    ids = torch.randint(1000, 50000, (1, L), generator=g).cuda()
    idx = torch.arange(L - a.keep, L, device='cuda')
    times = []
    try:
        for s in range(a.steps):
            torch.cuda.synchronize(); t = time.time()
            out = model(input_ids=ids, logits_to_keep=idx, use_cache=False)
            logits = out.logits.float()
            loss = F.cross_entropy(logits[0, :-1], ids[0, idx[1:]])
            loss.backward()
            opt.step(); opt.zero_grad(set_to_none=True)
            torch.cuda.synchronize(); times.append(time.time() - t)
            print(f'L={L} step {s} loss={loss.item():.3f} time={times[-1]:.1f}s peak={gb(torch.cuda.max_memory_allocated())} GiB', flush=True)
        r = dict(L=L, ok=True, step_s=[round(x, 1) for x in times], tok_s_last=round(L / times[-1]), peak_gib=gb(torch.cuda.max_memory_allocated()))
    except torch.cuda.OutOfMemoryError as e:
        r = dict(L=L, ok=False, error='OOM', peak_gib=gb(torch.cuda.max_memory_allocated()))
        opt.zero_grad(set_to_none=True)
    print('RESULT', json.dumps(r), flush=True)
    results.append(r)

model.save_pretrained(a.out)
tot = sum(os.path.getsize(os.path.join(a.out, f)) for f in os.listdir(a.out))
print('SAVED', a.out, os.listdir(a.out), 'bytes', tot, flush=True)
from safetensors import safe_open
with safe_open(os.path.join(a.out, 'adapter_model.safetensors'), 'pt') as f:
    ks = list(f.keys())
print('N_TENSORS', len(ks)); print('KEYS_SAMPLE', ks[:4], ks[-2:])
print('ALL', json.dumps(results))
