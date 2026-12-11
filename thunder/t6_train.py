"""T6 (retrain, prepared 2026-10-23, NOT yet run): LoRA SFT of the 31B (bf16 checkpoint quantised to NF4) on
data/train/sft_v2.jsonl, the per-step samples in the server's format B (train_data/build_sft_v2.py).

One sequence per sample = prompt (exactly what the QAT server sends before that step) + completion (thought + tool call
+ stop token); loss only on the completion. T5 (sft_v1_packed.jsonl, old tool-turn format) is kept as `t5_train.py`.
Memory trick from T1: logits are computed only at the supervised positions (`logits_to_keep`), because a full
(L, 262144) logits tensor does not fit.

Usage (in ~/venv-train on the Thunder A100): python t6_train.py --data ~/proj/sft_v2.jsonl --out ~/t6_out
CPU check (no GPU, no model): python t6_train.py --data sft_v2.jsonl --tokenizer <dir with tokenizer.json> --dry-tokenize
The adapter is exported in the T3-proven form (bf16, explicit target_modules list, base name = competition alias).
"""
import argparse, json, math, os, random, shutil, time

MODEL = '/home/ubuntu/data/models/google/gemma-4/transformers/gemma-4-31b-it/1'
TARGETS = ['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']
ALIAS = 'google/gemma-4-31b-it-qat-w4a16-ct'


def load_samples(path, tok):
    seqs = []
    for line in open(path):
        p = json.loads(line)
        pi = tok.encode(p['prompt'], add_special_tokens=False).ids
        ci = tok.encode(p['completion'], add_special_tokens=False).ids
        seqs.append({'id': p['id'], 'ids': pi + ci, 'labels': [-100] * len(pi) + ci, 'train_tokens': len(ci)})
    return seqs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', default=os.path.expanduser('~/t6_out'))
    ap.add_argument('--model', default=MODEL)
    ap.add_argument('--epochs', type=float, default=1.0)
    ap.add_argument('--grad-accum', type=int, default=8)
    ap.add_argument('--tokenizer', default=None, help='dir with tokenizer.json (default: the model dir)')
    ap.add_argument('--dry-tokenize', action='store_true', help='tokenise, print counts and one loss mask, then exit (CPU)')
    ap.add_argument('--lr', type=float, default=1e-4)
    ap.add_argument('--warmup', type=int, default=3)
    ap.add_argument('--rank', type=int, default=16)
    ap.add_argument('--holdout', type=int, default=5, help='number of trajectories held out')
    ap.add_argument('--max-hours', type=float, default=3.4, help='stop, save and export when this wall time is reached')
    ap.add_argument('--ckpt-every', type=int, default=10)
    ap.add_argument('--seed', type=int, default=0)
    a = ap.parse_args()

    if a.dry_tokenize:
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(os.path.join(a.tokenizer or a.model, 'tokenizer.json'))
        seqs = load_samples(a.data, tok)
        tr = [s for s in seqs]
        print('samples', len(seqs), 'tokens', sum(len(s['ids']) for s in seqs), 'supervised', sum(s['train_tokens'] for s in seqs),
              'max_len', max(len(s['ids']) for s in seqs), 'steps/epoch (before hold-out, grad-accum', a.grad_accum, ') =', len(tr) // a.grad_accum)
        s = seqs[0]; k = next(i for i, x in enumerate(s['labels']) if x != -100)
        print('first sample: prompt tokens', k, '| supervised', s['train_tokens'], '| last prompt token', tok.id_to_token(s['ids'][k - 1]),
              '| first supervised', tok.id_to_token(s['ids'][k]), '| last supervised', tok.id_to_token(s['ids'][-1]))
        assert all(l == -100 for l in s['labels'][:k]) and all(l == i for l, i in zip(s['labels'][k:], s['ids'][k:]))
        return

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
    tok = Tokenizer.from_file(os.path.join(a.tokenizer or a.model, 'tokenizer.json'))
    seqs = load_samples(a.data, tok)
    # hold out whole trajectories (ids look like <trajectory>#<step>), so no step of a held-out trajectory is trained on
    trajs = sorted({s['id'].rsplit('#', 1)[0] for s in seqs})
    random.Random(a.seed).shuffle(trajs)
    held_t = set(trajs[:a.holdout])
    held = [s for s in seqs if s['id'].rsplit('#', 1)[0] in held_t]
    train = [s for s in seqs if s['id'].rsplit('#', 1)[0] not in held_t]
    random.Random(a.seed).shuffle(train)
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
