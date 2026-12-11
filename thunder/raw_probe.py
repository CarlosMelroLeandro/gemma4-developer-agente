"""Raw-token probe of one failing step (T6 follow-up, 2026-10-23). Run in venv-vllm on the instance with the vLLM server up.

Rebuilds the conversation of a smoke trace up to step K, asks the server (a) how many prompt tokens it counts via /tokenize
(compare with the prompt_tokens in the trace), (b) for the raw generation, special tokens kept, for the base model and for a LoRA.
Usage: python raw_probe.py <trace.json> <K agent steps in history> <tools_schema.json> <lora_name>
"""
import json, sys, httpx
IDENT = 'You are an agent. Your internal name is "swe_baseline_agent".'
trace, K, tools_p, lora = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
BASE = [m for m in httpx.get('http://127.0.0.1:8000/v1/models').json()['data'] if m['id'].startswith('/')][0]['id']
t = json.load(open(trace)); steps = t['steps']
tools = json.load(open(tools_p))
msgs = [{'role': 'system', 'content': steps[0]['message'].strip() + '\n\n' + IDENT}, {'role': 'user', 'content': steps[1]['message']}]
agent = [s for s in steps[2:] if s.get('source') == 'agent' and s.get('tool_calls') and 'observation' in s]
for k in range(K):
    s = agent[k]; tc = s['tool_calls'][0]; cid = f'call_{k}'
    msgs.append({'role': 'assistant', 'content': '', 'tool_calls': [{'id': cid, 'type': 'function', 'function': {'name': tc['function_name'], 'arguments': json.dumps(tc['arguments'])}}]})
    msgs.append({'role': 'tool', 'tool_call_id': cid, 'content': s['observation']['content']})
want = (agent[K].get('metrics') or {}).get('prompt_tokens')
c = httpx.Client(timeout=300)
r = c.post('http://127.0.0.1:8000/tokenize', json={'model': BASE, 'messages': msgs, 'tools': tools, 'add_generation_prompt': True,
                                                   'chat_template_kwargs': {'enable_thinking': True}}).json()
ids = r['tokens']
print('prompt tokens by /tokenize:', len(ids), ' trace says vLLM saw:', want, ' diff:', len(ids) - (want or 0))
dec = c.post('http://127.0.0.1:8000/detokenize', json={'model': BASE, 'tokens': ids[-60:]}).json()
print('prompt tail (specials kept?):', repr(dec.get('prompt')))
for name, model in (('base', BASE), (lora, lora)):
    out = c.post('http://127.0.0.1:8000/v1/completions', json={'model': model, 'prompt': ids, 'max_tokens': 160, 'temperature': 0,
                 'skip_special_tokens': False, 'logprobs': 5, 'return_token_ids': True}).json()['choices'][0]
    print(f'\n=== {name} ({model[-30:]}) finish={out["finish_reason"]} stop={out.get("stop_reason")}')
    print(repr(out['text']))
    lp = out['logprobs']
    toks = lp['tokens']
    for i, tk in enumerate(toks):   # show the alternatives right after the tool call ends
        if tk.endswith('tool_call|>') or tk == '<tool_call|>':
            print('after <tool_call|> top:', {k: round(v, 2) for k, v in lp['top_logprobs'][i + 1].items()} if i + 1 < len(toks) else lp['top_logprobs'][i])
            break
    print('last generated tokens:', toks[-4:], 'ids', out.get('token_ids', [])[-4:])
