"""Gate for data/train/<file> (default sft_v2.jsonl; pass sft_v2b.jsonl as argument), format B, per-turn samples. CPU only.

  1. structure of 20 random samples (control tokens, thought channel, one call, stop token, tool declarations)
  2. no leftovers of the old format (`<|turn>tool`) and the prompt tail matches the step (first: `<|turn>model\\n`; later: `<tool_response|>`)
  3. tokenising prompt and completion separately gives the same ids as tokenising them joined (the loss mask boundary is clean) - all samples
  4. the thought history is stripped: earlier steps carry no `<|channel>` in the prompt
"""
import json, os, random, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R

TOOLS = {t['function']['name']: t['function']['parameters'] for t in R.TOOLS}
rows = [json.loads(l) for l in open(os.path.join(R.ROOT, 'data/train', sys.argv[1] if len(sys.argv) > 1 else 'sft_v2.jsonl'))]
print('samples:', len(rows))
bad = 0
for s in random.Random(1).sample(rows, 20):
    pr, co, errs = s['prompt'], s['completion'], []
    if not pr.startswith('<bos><|turn>system\n<|think|>'): errs.append('prompt head')
    if pr.count('<|tool>declaration:') != 9: errs.append('tool declarations != 9')
    if '<|turn>tool' in pr: errs.append('old tool turn')
    if pr.count('<|channel>') or pr.count('<channel|>'): errs.append('thought in history')
    want_tail = '<|turn>model\n' if s['turn'] == 0 else '<tool_response|>'
    if not pr.endswith(want_tail): errs.append('prompt tail')
    if s['turn'] and pr.count('<|tool_call>') != s['turn']: errs.append('history calls != turn')
    if not co.startswith('<|channel>thought\n') or '<channel|>' not in co: errs.append('thought channel')
    m = re.search(r'<\|tool_call>call:(\w+)\{(.*)\}<tool_call\|>', co, re.S)
    if not m or co.count('<|tool_call>') != 1: errs.append('call syntax')
    elif m.group(1) not in TOOLS: errs.append('unknown tool ' + m.group(1))
    if not co.endswith('<|tool_response>'): errs.append('stop token')
    bad += bool(errs)
    print('  ', s['id'][:50], s['kind'], s['prompt_tokens'], s['completion_tokens'], errs or 'ok')
print('samples with errors:', bad, '/ 20')
mism = 0
for s in rows:
    a = R.TOK.encode(s['prompt'], add_special_tokens=False).ids + R.TOK.encode(s['completion'], add_special_tokens=False).ids
    b = R.TOK.encode(s['prompt'] + s['completion'], add_special_tokens=False).ids
    mism += a != b
print('boundary mismatches (separate vs joined tokenisation):', mism, '/', len(rows))
