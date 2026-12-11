"""T4 gate (TRAINING_PLAN.md section 3): rendered samples vs. real harness traces.

Three checks against `results/*/traces/*.json` (ATIF traces from real vLLM runs of the harness):
  A. prompt-token ground truth: every agent step in a trace records the prompt token count vLLM saw
     (`metrics.prompt_tokens`). We rebuild the same conversation prefix, render it with the Gemma 4 template and
     compare our token count with vLLM's.
  B. structure: tool names, argument keys and response-envelope keys used by the converted samples vs. those seen in
     the real traces.
  C. format of 20 random samples from sft_v1.jsonl (control tokens, thought channel, one call, stop token).
"""
import collections, glob, json, os, random, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R

ROOT = R.ROOT
TOOLS = {t['function']['name']: t['function']['parameters'] for t in R.TOOLS}


def load_trace(path):
    t = json.load(open(path))
    steps = t['steps']
    system, user = steps[0]['message'], steps[1]['message']
    turns, ptoks = [], []
    for s in steps[2:]:
        if s.get('source') != 'agent' or not s.get('tool_calls') or 'observation' not in s:
            continue
        tc = s['tool_calls'][0]
        if len(s['tool_calls']) != 1:
            return None
        turns.append({'tool': tc['function_name'], 'args': tc['arguments'], 'raw_obs': s['observation']['content'],
                      'text': ''})
        ptoks.append((s.get('metrics') or {}).get('prompt_tokens'))
    return system, user, turns, ptoks


def msgs_from(system, user, turns, n):
    m = [{'role': 'system', 'content': system.strip() + '\n\n' + R.IDENTITY}, {'role': 'user', 'content': user}]
    for k in range(n):
        t = turns[k]; cid = f'call_{k}'
        m.append({'role': 'assistant', 'content': '', 'tool_calls': [{'id': cid, 'type': 'function', 'function': {'name': t['tool'], 'arguments': t['args']}}]})
        m.append({'role': 'tool', 'tool_call_id': cid, 'content': t['raw_obs']})
    return m


def check_a(paths, per_trace=4):
    rows = []
    for p in paths:
        lt = load_trace(p)
        if not lt:
            continue
        system, user, turns, ptoks = lt
        idx = [k for k in range(len(turns)) if ptoks[k]]
        for k in sorted(random.Random(k_seed(p)).sample(idx, min(per_trace, len(idx)))):
            prompt = R.render(msgs_from(system, user, turns, k), add_generation_prompt=True)
            rows.append((os.path.basename(p), k, ptoks[k], R.n_tokens(prompt)))
    return rows


def k_seed(p):
    return sum(map(ord, os.path.basename(p)))


def keysig(d):
    return tuple(sorted(d.keys())) if isinstance(d, dict) else ('<non-dict>',)


def check_b(paths):
    real_args, real_resp = collections.defaultdict(set), collections.defaultdict(set)
    for p in paths:
        lt = load_trace(p)
        if not lt:
            continue
        for t in lt[2]:
            real_args[t['tool']].add(keysig(t['args']))
            try:
                r = json.loads(t['raw_obs'])
            except Exception:
                continue
            real_resp[(t['tool'], r.get('status'), r.get('error_type'))].add(keysig(r))
    ours_args, ours_resp = collections.defaultdict(set), collections.defaultdict(set)
    with open(os.path.join(ROOT, 'data/train/conversations.jsonl')) as f:
        for i, line in enumerate(f):
            if i >= 3000:
                break
            c = json.loads(line)
            for t in c['turns']:
                ours_args[t['tool']].add(keysig(t['args']))
                r = t['response']
                ours_resp[(t['tool'], r.get('status'), r.get('error_type'))].add(keysig(r))
    return real_args, real_resp, ours_args, ours_resp


def check_c(n=20):
    out, rows = [], []
    with open(os.path.join(ROOT, 'data/train/sft_v1.jsonl')) as f:
        rows = [json.loads(l) for l in f]
    for s in random.Random(1).sample(rows, n):
        pr, co = s['prompt'], s['completion']
        errs = []
        if not pr.startswith('<bos><|turn>system\n<|think|>'): errs.append('prompt head')
        if not pr.endswith('<|turn>model\n'): errs.append('prompt tail')
        if pr.count('<|tool>declaration:') != 9: errs.append('tool declarations != 9')
        if not co.startswith('<|channel>thought\n') or '<channel|>' not in co: errs.append('thought channel')
        m = re.search(r'<\|tool_call>call:(\w+)\{(.*)\}<tool_call\|>', co, re.S)
        if not m or co.count('<|tool_call>') != 1: errs.append('call syntax')
        else:
            if m.group(1) not in TOOLS: errs.append('unknown tool ' + m.group(1))
            keys = set(re.findall(r'(?:^|,)(\w+):', re.sub(r'<\|"\|>.*?<\|"\|>', '""', m.group(2), flags=re.S)))
            if not keys <= set(TOOLS.get(m.group(1), {}).get('properties', {})): errs.append('arg keys ' + str(keys))
        if not co.endswith('<|tool_response>'): errs.append('stop token')
        ids = R.TOK.encode(pr + co, add_special_tokens=False).ids
        for tok, want in (('<|turn>', 105), ('<turn|>', 106), ('<|tool_call>', 48), ('<tool_call|>', 49), ('<|channel>', 100), ('<channel|>', 101)):
            if R.TOK.token_to_id(tok) != want: errs.append('token id ' + tok)
        out.append((s['id'], s['kind'], s['prompt_tokens'], s['completion_tokens'], errs))
    return out


def main():
    paths = sorted(glob.glob(os.path.join(ROOT, 'results/kd0_bf16_r*/traces/*.json')) + glob.glob(os.path.join(ROOT, 'results/t3_smoke/traces/*.json')))
    print('real traces:', len(paths))
    rows = check_a(paths[:30])
    diffs = [r[3] - r[2] for r in rows]
    print('\nA. prompt tokens, vLLM (real) vs our render: n=%d' % len(rows))
    for r in rows[:12]:
        print('  %-28s step %2d  vllm=%6d  ours=%6d  diff=%+d' % (r[0][:28], r[1], r[2], r[3], r[3] - r[2]))
    print('  diff min/median/max:', min(diffs), sorted(diffs)[len(diffs) // 2], max(diffs))
    ra, rr, oa, orr = check_b(paths)
    print('\nB. structure')
    for tool in sorted(set(ra) | set(oa)):
        print(f'  args {tool:20s} real={sorted(ra.get(tool, []))}  ours={sorted(oa.get(tool, []))}')
    for k in sorted(set(rr) | set(orr), key=str):
        print(f'  resp {str(k):55s} real={sorted(rr.get(k, []))}  ours={sorted(orr.get(k, []))}')
    print('\nC. 20 samples')
    bad = 0
    for sid, kind, pt, ct, errs in check_c():
        bad += bool(errs)
        print('  ', sid[:48], kind, pt, ct, errs or 'ok')
    print('  samples with errors:', bad, '/ 20')


if __name__ == '__main__':
    main()
