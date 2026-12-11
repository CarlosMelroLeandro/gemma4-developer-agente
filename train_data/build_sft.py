"""T4 step 2: conversations.jsonl -> per-turn (prompt, completion) SFT samples, token-counted and budgeted.

One sample = one assistant turn. prompt = the chat-template rendering of everything before the turn (system turn with
tools and <|think|>, task, previous calls and tool responses, then `<|turn>model\\n`); completion = the thought channel
plus the tool call plus the stop token. Loss belongs on the completion only (prompt/completion format).
"""
import argparse, collections, hashlib, json, os, random, re, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R

ROOT = R.ROOT
STOP = '<|tool_response>'
CTX_MAX = 12000


def tree_from(c):
    if c['layout']:
        return c['layout'][:400]
    paths = set()
    for t in c['turns']:
        a = t['args']
        for k in ('filepath',):
            p = a.get(k)
            if p and not p.startswith('/tmp'):
                paths.add(p)
        if t['tool'] == 'run_command':
            for ln in (t['response'].get('stdout') or t['response'].get('details', {}).get('stdout', '')).split('\n'):
                ln = ln.strip()
                if re.match(r'^(\./)?[\w.-]+(/[\w.-]+)*\.\w+$', ln) and ' ' not in ln:
                    paths.add(ln[2:] if ln.startswith('./') else ln)
    ents = set()
    for p in paths:
        parts = p.split('/')
        for d in range(1, min(len(parts), 3) + 1):
            ents.add('./' + '/'.join(parts[:d]))
    return sorted(ents) or ['./README.md']


def first_edit_idx(turns):
    for i, t in enumerate(turns):
        if t['tool'] in ('edit_file', 'write_file') and not t['args'].get('filepath', '').startswith('/tmp'):
            return i
    return None


def build(c):
    tree = tree_from(c)
    msgs = R.to_messages(c['repo'], c['problem'], tree, c['turns'])
    full, offs = R.split_turns(msgs)
    # token counts: segments start at '<|turn>' special tokens, so they are additive
    cuts = [i for i in range(len(full)) if full.startswith('<|turn>', i)]
    segs = [full[a:b] for a, b in zip([0] + cuts, cuts + [len(full)])]
    seg_tok = [R.n_tokens(s) for s in segs if s]
    starts, acc = [], 0
    pos = 0
    bounds = []
    for s in segs:
        if not s:
            continue
        bounds.append((pos, pos + len(s))); pos += len(s)
    cum = [0]
    for n in seg_tok:
        cum.append(cum[-1] + n)

    def prefix_tokens(char_end):
        # number of tokens of full[:char_end]; char_end falls inside the model segment (after '<|turn>model\n')
        for k, (a, b) in enumerate(bounds):
            if a <= char_end <= b:
                return cum[k] + R.n_tokens(full[a:char_end])
        return cum[-1]
    samples = []
    for t, (p_end, call_end) in enumerate(offs):
        call = full[p_end:call_end]
        thought = c['turns'][t]['text']
        completion = f'<|channel>thought\n{thought}<channel|>' + call + STOP
        prompt = full[:p_end]
        ptok = prefix_tokens(p_end)
        ctok = R.n_tokens(completion)
        samples.append({'turn': t, 'prompt': prompt, 'completion': completion, 'prompt_tokens': ptok, 'completion_tokens': ctok})
    return samples, cum[-1], full, offs


def pick_turns(c, samples):
    turns = c['turns']; n = len(turns)
    fe = first_edit_idx(turns)
    kinds = {0: 'first'}
    if fe is not None:
        kinds.setdefault(fe, 'edit')
        for j in range(fe + 1, n - 1):
            if turns[j]['tool'] == 'run_command' and re.search(r'pytest|python|unittest', turns[j]['args'].get('command', '')):
                kinds.setdefault(j, 'verify'); break
    kinds.setdefault(n - 1, 'submit')
    return {i: k for i, k in kinds.items() if samples[i]['prompt_tokens'] + samples[i]['completion_tokens'] <= CTX_MAX}


def packed_segments(c, full, offs):
    """One sequence per trajectory: every assistant turn is a supervised segment (thought + call + stop); the history
    between them keeps the template rendering. Earlier thoughts are NOT stripped from the context here (the served
    model strips them), which is the fidelity trade-off against the per-turn samples."""
    segs, prev = [], 0
    for t, (p_end, call_end) in enumerate(offs):
        segs.append({'text': full[prev:p_end], 'train': False})
        segs.append({'text': f"<|channel>thought\n{c['turns'][t]['text']}<channel|>" + full[p_end:call_end] + STOP, 'train': True})
        prev = call_end
    segs.append({'text': full[prev:], 'train': False})
    segs = [x for x in segs if x['text']]
    for x in segs:
        x['tokens'] = R.n_tokens(x['text'])
    return segs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--conv', default=os.path.join(ROOT, 'data/train/conversations.jsonl'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'data/train/sft_v1.jsonl'))
    ap.add_argument('--budget', type=int, default=3_000_000, help='total prompt+completion tokens to keep')
    ap.add_argument('--max-first-edit', type=int, default=12)
    ap.add_argument('--per-instance', type=int, default=2)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--seed', type=int, default=0)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    st = collections.Counter(); pool = []
    with open(a.conv) as f:
        for ln, line in enumerate(f):
            if a.limit and ln >= a.limit:
                break
            c = json.loads(line); st['conversations'] += 1
            fe = first_edit_idx(c['turns'])
            if fe is None:
                st['no_edit'] += 1; continue
            if fe > a.max_first_edit:
                st['late_first_edit'] += 1; continue
            if not any(t['tool'] == 'run_command' for t in c['turns'][fe + 1:]):
                st['no_verify_after_edit'] += 1; continue
            samples, total, full, offs = build(c)
            picks = pick_turns(c, samples)
            if 0 not in picks or fe not in picks:
                st['first_or_edit_turn_too_long'] += 1; continue
            if total > CTX_MAX:
                st['full_over_ctx_but_used_partially'] += 1
            st['eligible'] += 1
            pool.append((c, samples, picks, total, full, offs))
    print(dict(st))
    rng.shuffle(pool)
    per_inst = collections.Counter(); kept, tok = [], 0
    for c, samples, picks, total, _f, _o in pool:
        if per_inst[c['instance_id']] >= a.per_instance:
            continue
        cost = sum(samples[i]['prompt_tokens'] + samples[i]['completion_tokens'] for i in picks)
        if tok + cost > a.budget:
            continue
        per_inst[c['instance_id']] += 1; tok += cost
        for i, kind in sorted(picks.items()):
            s = samples[i]
            kept.append({'id': f"{c['traj_id']}#{i}", 'instance_id': c['instance_id'], 'repo': c['repo'], 'turn': i,
                         'n_turns': len(c['turns']), 'kind': kind, 'prompt': s['prompt'], 'completion': s['completion'],
                         'prompt_tokens': s['prompt_tokens'], 'completion_tokens': s['completion_tokens']})
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, 'w') as fo:
        for s in kept:
            fo.write(json.dumps(s, ensure_ascii=False) + '\n')
    # ---- packed variant: whole trajectories, every assistant turn supervised ----
    per_inst2 = collections.Counter(); ptok, pkept = 0, []
    rng2 = random.Random(a.seed + 1)
    cand = [x for x in pool if x[3] <= CTX_MAX - 1500]  # headroom for the thought blocks and stop tokens
    rng2.shuffle(cand)
    for c, samples, picks, total, full, offs in cand:
        if per_inst2[c['instance_id']] >= a.per_instance:
            continue
        segs = packed_segments(c, full, offs)
        n = sum(x['tokens'] for x in segs)
        if n > CTX_MAX or ptok + n > a.budget:
            continue
        per_inst2[c['instance_id']] += 1; ptok += n
        pkept.append({'id': c['traj_id'], 'instance_id': c['instance_id'], 'repo': c['repo'], 'n_turns': len(c['turns']),
                      'tokens': n, 'train_tokens': sum(x['tokens'] for x in segs if x['train']), 'segments': segs})
    pout = a.out.replace('.jsonl', '_packed.jsonl')
    with open(pout, 'w') as fo:
        for x in pkept:
            fo.write(json.dumps(x, ensure_ascii=False) + '\n')
    print('packed:', len(pkept), 'trajectories,', ptok, 'tokens,', sum(x['train_tokens'] for x in pkept), 'supervised tokens ->', pout)
    trajs = {s['id'].rsplit('#', 1)[0] for s in kept}
    lens = [s['prompt_tokens'] + s['completion_tokens'] for s in kept]
    comp = [s['completion_tokens'] for s in kept]
    summary = {
        'pool_eligible_trajectories': len(pool), 'kept_trajectories': len(trajs), 'kept_samples': len(kept), 'total_tokens': tok,
        'by_kind': dict(collections.Counter(s['kind'] for s in kept)),
        'sample_tokens': {'min': min(lens), 'mean': round(statistics.mean(lens)), 'median': statistics.median(lens), 'max': max(lens)},
        'completion_tokens': {'min': min(comp), 'mean': round(statistics.mean(comp)), 'max': max(comp)},
        'top_repos': collections.Counter(s['repo'] for s in kept if s['kind'] == 'first').most_common(12),
        'filters': dict(st),
        'packed': {'trajectories': len(pkept), 'tokens': ptok, 'supervised_tokens': sum(x['train_tokens'] for x in pkept),
                   'mean_tokens': round(ptok / max(1, len(pkept)))},
    }
    print(json.dumps(summary, indent=1))
    json.dump(summary, open(os.path.join(os.path.dirname(a.out), 'sft_v1_summary.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
