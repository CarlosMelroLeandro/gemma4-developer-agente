"""T4b: conversations.jsonl -> per-turn (prompt, completion) SFT samples in the server's format B (2026-10-23).

Same selection filters as build_sft.py (v1), but the prompt of every sample is what the QAT server of the competition
sends before that step (render.step_b: native tool_responses inside one model turn, thoughts of earlier steps stripped),
so training sees the exact serving context. completion = thought channel + tool call + `<|tool_response>` (the stop
token, which is also the opening of the response block). Loss belongs on the completion only.
No packed variant: a packed sequence keeps earlier thoughts in the context, which the server never does.
"""
import argparse, collections, json, os, random, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R
from build_sft import tree_from, first_edit_idx, STOP, CTX_MAX

ROOT = R.ROOT


def eligible(c, max_first_edit):
    fe = first_edit_idx(c['turns'])
    if fe is None:
        return None, 'no_edit'
    if fe > max_first_edit:
        return None, 'late_first_edit'
    if not any(t['tool'] == 'run_command' for t in c['turns'][fe + 1:]):
        return None, 'no_verify_after_edit'
    return fe, None


def pick_steps(c, fe, rng, extra):
    import re
    turns = c['turns']; n = len(turns)
    kinds = {0: 'first', fe: 'edit'}
    for j in range(fe + 1, n - 1):
        if turns[j]['tool'] == 'run_command' and re.search(r'pytest|python|unittest', turns[j]['args'].get('command', '')):
            kinds.setdefault(j, 'verify'); break
    kinds.setdefault(n - 1, 'submit')
    rest = [i for i in range(1, n - 1) if i not in kinds]
    for i in rng.sample(rest, min(extra, len(rest))):
        kinds[i] = 'extra'
    return dict(sorted(kinds.items()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--conv', default=os.path.join(ROOT, 'data/train/conversations.jsonl'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'data/train/sft_v2.jsonl'))
    ap.add_argument('--budget', type=int, default=3_000_000, help='total prompt+completion tokens to keep')
    ap.add_argument('--max-first-edit', type=int, default=12)
    ap.add_argument('--per-instance', type=int, default=2)
    ap.add_argument('--extra', type=int, default=1, help='random extra steps per trajectory besides first/edit/verify/submit')
    ap.add_argument('--ctx-max', type=int, default=CTX_MAX, help='drop samples longer than this many tokens (prompt+completion)')
    ap.add_argument('--max-steps', type=int, default=0, help='keep at most this many steps per trajectory, in priority order first, edit, verify, submit, extra (0 = all picked)')
    ap.add_argument('--require', default='first,edit', help='comma list of kinds a trajectory must still have after the context filter')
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
            fe, why = eligible(c, a.max_first_edit)
            if why:
                st[why] += 1; continue
            st['eligible'] += 1; pool.append((c, fe))
    print(dict(st))
    rng.shuffle(pool)
    per_inst = collections.Counter(); kept, tok = [], 0
    for c, fe in pool:
        if tok >= a.budget:
            break
        if per_inst[c['instance_id']] >= a.per_instance:
            continue
        tree = tree_from(c); steps = pick_steps(c, fe, rng, a.extra); rows = []
        try:
            for t, kind in steps.items():
                prompt, call = R.step_b(c['repo'], c['problem'], tree, c['turns'], t)
                completion = f"<|channel>thought\n{c['turns'][t]['text']}<channel|>" + call + STOP
                rows.append({'id': f"{c['traj_id']}#{t}", 'instance_id': c['instance_id'], 'repo': c['repo'], 'turn': t,
                             'n_turns': len(c['turns']), 'kind': kind, 'prompt': prompt, 'completion': completion,
                             'prompt_tokens': R.n_tokens(prompt), 'completion_tokens': R.n_tokens(completion)})
        except AssertionError as e:
            st['render_assert:' + str(e)[:40]] += 1; continue
        rows = [r for r in rows if r['prompt_tokens'] + r['completion_tokens'] <= a.ctx_max]
        if a.max_steps:
            prio = {'first': 0, 'edit': 1, 'verify': 2, 'submit': 3, 'extra': 4}
            rows = sorted(sorted(rows, key=lambda r: prio[r['kind']])[:a.max_steps], key=lambda r: r['turn'])
        need = [k for k in a.require.split(',') if k]
        if any(not any(r['kind'] == k for r in rows) for k in need):
            st['required_kind_missing'] += 1; continue
        cost = sum(r['prompt_tokens'] + r['completion_tokens'] for r in rows)
        if tok + cost > a.budget:
            continue
        per_inst[c['instance_id']] += 1; tok += cost; kept.extend(rows)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, 'w') as fo:
        for r in kept:
            fo.write(json.dumps(r, ensure_ascii=False) + '\n')
    lens = [r['prompt_tokens'] + r['completion_tokens'] for r in kept]
    comp = [r['completion_tokens'] for r in kept]
    summary = {'kept_trajectories': len({r['id'].rsplit('#', 1)[0] for r in kept}), 'kept_samples': len(kept), 'total_tokens': tok,
               'supervised_tokens': sum(comp), 'by_kind': dict(collections.Counter(r['kind'] for r in kept)),
               'sample_tokens': {'min': min(lens), 'mean': round(statistics.mean(lens)), 'median': statistics.median(lens), 'max': max(lens)},
               'completion_tokens': {'min': min(comp), 'mean': round(statistics.mean(comp)), 'max': max(comp)},
               'filters': dict(st), 'args': vars(a)}
    print(json.dumps(summary, indent=1))
    json.dump(summary, open(a.out.replace('.jsonl', '_summary.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
