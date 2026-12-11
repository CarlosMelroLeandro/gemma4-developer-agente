"""T5: LoRA SFT of the 31B (bf16 checkpoint quantised to NF4) on data/train/sft_v1_packed.jsonl.

One sequence per trajectory, loss only on the segments marked `train` (thought + tool call + stop token).
Memory trick from T1: logits are computed only at the supervised positions (`logits_to_keep`), because a full
(L, 262144) logits tensor does not fit.

Usage (in ~/venv-train on the Thunder A100): python t5_train.py --data ~/proj/sft_v1_packed.jsonl --out ~/t5_out
The adapter is exported in the T3-proven form (bf16, explicit target_modules list, base name = competition alias).
"""
import argparse, json, math, os, random, shutil, time

MODEL = '/home/ubuntu/data/models/google/gemma-4/transformers/gemma-4-31b-it/1'
TARGETS = ['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']
ALIAS = 'google/gemma-4-31b-it-qat-w4a16-ct'


def load_packed(path, tok):
    seqs = []
    for line in open(path):
        p = json.loads(line)
        ids, lab = [], []
        for s in p['segments']:
            e = tok.encode(s['text'], add_special_tokens=False).ids
            ids += e
            lab += e if s['train'] else [-100] * len(e)
        seqs.append({'id': p['id'], 'ids': ids, 'labels': lab, 'train_tokens': p['train_tokens']})
    return seqs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', default=os.path.expanduser('~/t5_out'))
    ap.add_argument('--model', default=MODEL)
    ap.add_argument('--epochs', type=float, default=1.0)
    ap.add_argument('--grad-accum', type=int, default=8)
    ap.add_argument('--lr', type=float, default=2e-4)
    ap.add_argument('--warmup', type=int, default=3)
    ap.add_argument('--rank', type=int, default=16)
    ap.add_argument('--holdout', type=int, default=10)
    ap.add_argument('--max-hours', type=float, default=3.4, help='stop, save and export when this wall time is reached')
    ap.add_argument('--ckpt-every', type=int, default=10)
    ap.add_argument('--seed', type=int, default=0)
    a = ap.parse_args()

    import torch, torch.nn.functional as F
    from tokenizers import Tokenizer
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig
    from peft import LoraConfig, get_peft_model

    os.makedirs(a.out, exist_ok=True)
    log = open(os.path.join(a.out, 'train_log.jsonl'), 'a')

    def emit(**kw):
        kw['t'] = round(time.time() - T0, 1)
        print(json.dumps(kw), flush=True); log.write(json.dumps(kw) + '\n'); log.flush()

    T0 = time.time()
    tok = Tokenizer.from_file(os.path.join(a.model, 'tokenizer.json'))
    seqs = load_packed(a.data, tok)
    random.Random(a.seed).shuffle(seqs)
    held, train = seqs[:a.holdout], seqs[a.holdout:]
    emit(event='data', train_seqs=len(train), held_seqs=len(held), train_tokens=sum(len(s['ids']) for s in train),
         supervised=sum(s['train_tokens'] for s in train), max_len=max(len(s['ids']) for s in seqs))

    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_use_double_quant=True,
                             bnb_4bit_compute_dtype=torch.bfloat16)
    model = AutoModelForCausalLM.from_pretrained(a.model, quantization_config=bnb, device_map={'': 0}, dtype=torch.bfloat16)
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant': False})
    model.enable_input_require_grads()
    cfg = LoraConfig(r=a.rank, lora_alpha=2 * a.rank, lora_dropout=0.0, task_type='CAUSAL_LM',
                     target_modules=r'.*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)')
    model = get_peft_model(model, cfg)
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.0)
    emit(event='model', trainable=sum(p.numel() for p in params), gpu_gib=round(torch.cuda.memory_allocated() / 2**30, 2))

    def seq_loss(s, grad):
        ids = torch.tensor(s['ids'], device='cuda').unsqueeze(0)
        lab = torch.tensor(s['labels'], device='cuda')
        tgt = (lab[1:] != -100).nonzero().squeeze(-1)           # positions whose NEXT token is supervised
        out = model(input_ids=ids, logits_to_keep=tgt, use_cache=False)
        logits = out.logits[0].float()
        return F.cross_entropy(logits, lab[1:][tgt], reduction='sum'), int(tgt.numel())

    @torch.no_grad()
    def heldout():
        model.eval(); tot, n = 0.0, 0
        for s in held:
            l, k = seq_loss(s, False); tot += l.item(); n += k
        model.train()
        return tot / n

    model.train()
    emit(event='heldout', step=0, nll=round(heldout(), 4))

    steps_total = int(len(train) * a.epochs) // a.grad_accum
    order = []
    while len(order) < steps_total * a.grad_accum:
        o = list(range(len(train))); random.Random(a.seed + len(order)).shuffle(o); order += o
    order = order[:steps_total * a.grad_accum]

    def lr_at(step):
        if step < a.warmup:
            return a.lr * (step + 1) / a.warmup
        prog = (step - a.warmup) / max(1, steps_total - a.warmup)
        return a.lr * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * prog)))

    stop_reason = 'done'
    for step in range(steps_total):
        t1 = time.time()
        group = [train[i] for i in order[step * a.grad_accum:(step + 1) * a.grad_accum]]
        denom = sum(s['train_tokens'] for s in group)
        for g in opt.param_groups:
            g['lr'] = lr_at(step)
        loss_sum = 0.0
        for s in group:
            l, k = seq_loss(s, True)
            (l / denom).backward()
            loss_sum += l.item()
        gn = torch.nn.utils.clip_grad_norm_(params, 1.0).item()
        opt.step(); opt.zero_grad(set_to_none=True)
        emit(event='step', step=step + 1, of=steps_total, loss=round(loss_sum / denom, 4), grad_norm=round(gn, 3),
             lr=round(lr_at(step), 6), sup_tokens=denom, tokens=sum(len(s['ids']) for s in group),
             sec=round(time.time() - t1, 1), peak_gib=round(torch.cuda.max_memory_allocated() / 2**30, 1))
        if (step + 1) % a.ckpt_every == 0:
            d = os.path.join(a.out, f'ckpt_{step + 1}'); model.save_pretrained(d)
            old = os.path.join(a.out, f'ckpt_{step + 1 - 2 * a.ckpt_every}')
            if os.path.isdir(old):
                shutil.rmtree(old)
        if (time.time() - T0) / 3600 > a.max_hours:
            stop_reason = 'time_limit'; break
    emit(event='heldout', step=step + 1, nll=round(heldout(), 4), stop=stop_reason)

    final = os.path.join(a.out, 'final'); model.save_pretrained(final)
    # export in the form T3 proved loadable by vLLM: bf16, explicit target list, competition base-model alias
    from safetensors.torch import load_file, save_file
    sd = {k: v.to(torch.bfloat16).contiguous() for k, v in load_file(os.path.join(final, 'adapter_model.safetensors')).items()}
    exp = os.path.join(a.out, 'export'); os.makedirs(exp, exist_ok=True)
    save_file(sd, os.path.join(exp, 'adapter_model.safetensors'), metadata={'format': 'pt'})
    c = json.load(open(os.path.join(final, 'adapter_config.json')))
    c['target_modules'] = TARGETS; c['base_model_name_or_path'] = ALIAS
    json.dump(c, open(os.path.join(exp, 'adapter_config.json'), 'w'), indent=2)
    emit(event='exported', path=exp, tensors=len(sd), mb=round(os.path.getsize(os.path.join(exp, 'adapter_model.safetensors')) / 2**20, 1))


if __name__ == '__main__':
    main()
