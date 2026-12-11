"""Step 0 of TRAINING_PLAN_T7.md (CPU, no GPU): rebuild the T6b held-out split and write the token ids to probe.

T6b held out 5 whole trajectories (seed 0) = 14 sequences of data/train/sft_v2b.jsonl (train_log.jsonl: held_seqs 14,
held-out NLL 1.0853 before, 0.1538 after). This script repeats the split of t6_train.py exactly and writes, for the
sequences of that split, the token ids and the index where the supervised completion starts:
  heldout_v2b.jsonl  prompts as T6b was trained on them (old template): comparable with 0.1538
  heldout_v3b.jsonl  the same steps rendered with the served template (sft_v3b.jsonl): secondary reading
Usage (repo root): .venv/bin/python -I thunder/step0_make_heldout.py [--tokenizer-dir DIR]
"""
import argparse, json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from t6_train import load_samples
from tokenizers import Tokenizer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument('--tokenizer-dir', default=os.path.join(ROOT, 'data/models/google/gemma-4/transformers/gemma-4-31b-it-qat-q4_0-unquantized/2'))
ap.add_argument('--holdout', type=int, default=5)
ap.add_argument('--seed', type=int, default=0)
a = ap.parse_args()
tok = Tokenizer.from_file(os.path.join(a.tokenizer_dir, 'tokenizer.json'))
out_dir = os.path.join(ROOT, 'thunder/step0'); os.makedirs(out_dir, exist_ok=True)

held_ids = None
for name in ('v2b', 'v3b'):
    seqs = load_samples(os.path.join(ROOT, f'data/train/sft_{name}.jsonl'), tok)
    trajs = sorted({s['id'].rsplit('#', 1)[0] for s in seqs})
    random.Random(a.seed).shuffle(trajs)
    held_t = set(trajs[:a.holdout])
    held = [s for s in seqs if s['id'].rsplit('#', 1)[0] in held_t]
    if held_ids is None:
        held_ids = [s['id'] for s in held]
    assert [s['id'] for s in held] == held_ids, 'v2b and v3b splits differ'
    with open(os.path.join(out_dir, f'heldout_{name}.jsonl'), 'w') as f:
        for s in held:
            k = next(i for i, l in enumerate(s['labels']) if l != -100)
            f.write(json.dumps({'id': s['id'], 'ids': s['ids'], 'sup_start': k}) + '\n')
    print(name, 'held sequences', len(held), 'tokens', sum(len(s['ids']) for s in held),
          'supervised', sum(s['train_tokens'] for s in held), 'max_len', max(len(s['ids']) for s in held))
print('T6b log says held_seqs 14')
