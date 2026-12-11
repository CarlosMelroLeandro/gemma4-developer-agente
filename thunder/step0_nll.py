"""Step 0 of TRAINING_PLAN_T7.md: held-out NLL of the SERVED model (vLLM, w4a16-ct) with and without the T6b adapter.

Run in ~/venv-vllm on the instance with the vLLM server up (see run_step0.sh). For each held-out sequence it sends the
token ids to /v1/completions with `prompt_logprobs=0` and `max_tokens=1`, and sums -logprob of the actual tokens at the
supervised positions (the completion), the same quantity t6_train.py printed as held-out NLL (bf16 + adapter 0.1538,
bf16 base 1.0853). Usage:
  python step0_nll.py --held step0/heldout_v2b.jsonl --models base,t6b --out step0_out_v2b.json [--selftest]
`base` is the served base-model id (auto-detected from /v1/models, the id that starts with '/').
"""
import argparse, json, sys, httpx

ap = argparse.ArgumentParser()
ap.add_argument('--held', required=True)
ap.add_argument('--models', default='base,t6b', help='comma list; "base" = the served base model id')
ap.add_argument('--url', default='http://127.0.0.1:8000')
ap.add_argument('--out', default=None)
ap.add_argument('--selftest', action='store_true', help='probe one sequence and check the response shape, then exit')
a = ap.parse_args()

c = httpx.Client(timeout=600)
ids_served = [m['id'] for m in c.get(a.url + '/v1/models').json()['data']]
BASE = next(i for i in ids_served if i.startswith('/'))
rows = [json.loads(l) for l in open(a.held)]


def probe(model, ids):
    r = c.post(a.url + '/v1/completions', json={'model': model, 'prompt': ids, 'max_tokens': 1, 'temperature': 0,
                                                'prompt_logprobs': 0})
    r.raise_for_status()
    pl = r.json()['choices'][0]['prompt_logprobs']
    assert len(pl) == len(ids), f'prompt_logprobs has {len(pl)} entries for {len(ids)} tokens'
    return pl


def nll(model, row):
    ids, k = row['ids'], row['sup_start']
    pl = probe(model, ids)
    tot = 0.0
    for j in range(k, len(ids)):
        e = pl[j][str(ids[j])]            # the entry of the actual token (top-0 list always holds it)
        tot += -e['logprob']
    return tot, len(ids) - k


if a.selftest:
    r0 = rows[0]
    pl = probe(BASE, r0['ids'][:200])
    print('served ids:', ids_served)
    print('entries', len(pl), 'first', pl[0], 'entry 5', json.dumps(pl[5])[:200])
    assert pl[0] is None and str(r0['ids'][5]) in pl[5], 'unexpected prompt_logprobs shape'
    print('SELFTEST OK')
    sys.exit(0)

res = {}
for name in a.models.split(','):
    model = BASE if name == 'base' else name
    if model != BASE and model not in ids_served:
        sys.exit(f'model {model} is not served: {ids_served}')
    tot, n, per = 0.0, 0, {}
    for row in rows:
        t, k = nll(model, row); tot += t; n += k; per[row['id']] = round(t / k, 4)
    res[name] = {'nll': round(tot / n, 4), 'tokens': n, 'per_seq': per}
    print(f'{name:6s} held-out NLL {tot / n:.4f} over {n} supervised tokens ({a.held})', flush=True)
if a.out:
    json.dump(res, open(a.out, 'w'), indent=1)
