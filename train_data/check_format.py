"""Format oracle (2026-10-23): which rendering of the tool history does the vLLM server of each model use?

For every agent step of a real trace the harness records the prompt token count vLLM saw (`metrics.prompt_tokens`).
We rebuild the same conversation prefix in three renderings and print (ours - vLLM):
  old    role `tool` turns: `<turn|>\\n<|turn>tool\\n{json}<turn|>\\n<|turn>model\\n` (T4 v1, matches the bf16 server of KD-0)
  A      assistant message with `tool_responses`, one `<|turn>model` per step
  B      like A, but all steps inside ONE model turn (no `<turn|>` / `<|turn>model` between steps)
The right rendering gives an offset that does not depend on the step index (the static prefix offset stays).
Steps from the first context compaction on are skipped (our prefix is then longer than the prompt vLLM saw).

Usage: .venv/bin/python -I train_data/check_format.py [trace_glob ...]   (default: QAT t3_smoke + bf16 kd0 traces)
"""
import glob, json, os, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R
import check_gate as G

ROOT = R.ROOT


def messages(system, user, turns, n, native):
    m = [{'role': 'system', 'content': system.strip() + '\n\n' + R.IDENTITY}, {'role': 'user', 'content': user}]
    for k in range(n):
        t = turns[k]
        call = {'id': f'call_{k}', 'type': 'function', 'function': {'name': t['tool'], 'arguments': t['args']}}
        if native:
            m.append({'role': 'assistant', 'content': '', 'tool_calls': [call],
                      'tool_responses': [{'name': t['tool'], 'response': t['raw_obs']}]})
        else:
            m.append({'role': 'assistant', 'content': '', 'tool_calls': [call]})
            m.append({'role': 'tool', 'tool_call_id': f'call_{k}', 'content': t['raw_obs']})
    return m


def render_b(system, user, turns, n):
    a = R.render(messages(system, user, turns, n, True), add_generation_prompt=True)
    return a.replace('<tool_response|><|turn>model\n', '<tool_response|>')


def slope(xs, ys):
    mx, my = statistics.mean(xs), statistics.mean(ys)
    var = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var if var else 0.0


def main():
    groups = {'QAT (t3_smoke)': glob.glob(os.path.join(ROOT, 'results/t3_smoke/traces/*.json')),
              'bf16 (kd0)': glob.glob(os.path.join(ROOT, 'results/kd0_bf16_r*/traces/*.json'))}
    if len(sys.argv) > 1:
        groups = {'args': [p for a in sys.argv[1:] for p in glob.glob(a)]}
    for name, paths in groups.items():
        rows = []
        for p in sorted(paths):
            lt = G.load_trace(p)
            if not lt:
                continue
            system, user, turns, ptoks = lt
            prev = None
            for k in range(len(turns)):
                if not ptoks[k]:
                    continue
                # a compaction shows up as a prompt that shrinks or jumps by far more than the new observation
                grew = prev is not None and ptoks[k] < prev
                prev = ptoks[k]
                if grew:
                    break
                old = R.n_tokens(R.render(messages(system, user, turns, k, False), add_generation_prompt=True))
                if old - ptoks[k] > 0:   # our full history is longer than what vLLM saw: the harness compacted it
                    break
                a = R.n_tokens(R.render(messages(system, user, turns, k, True), add_generation_prompt=True))
                b = R.n_tokens(render_b(system, user, turns, k))
                rows.append((os.path.basename(p), k, ptoks[k], old - ptoks[k], a - ptoks[k], b - ptoks[k]))
        print(f'\n{name}: {len(rows)} steps from {len({r[0] for r in rows})} traces')
        for fmt, i in (('old', 3), ('A', 4), ('B', 5)):
            d = [r[i] for r in rows]
            if not d:
                continue
            ks = [r[1] for r in rows]
            print(f'  {fmt:4s} offset min/median/max = {min(d)}/{statistics.median(d)}/{max(d)}  slope per step = {slope(ks, d):+.3f}')
        for r in rows[:6]:
            print('   ', r)


if __name__ == '__main__':
    main()
