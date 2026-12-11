"""Solvability by gold-patch size (paper, section 5). Control v7_think1k, 97 runnable tasks, runs r1-r3.

Changed lines = lines of the gold `patch` starting with + or - (headers excluded). Reports, per band: tasks, tasks solved
by at least one of the 3 control runs, mean resolved per run, and the same for tasks the gold patch resolves in the public
Docker image. Usage (repo root): .venv/bin/python -I results/first_edit/solvability_by_gold_size.py
"""
import glob, json, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
L = lambda p: [json.loads(l) for l in open(p) if l.strip()]
T = {json.loads(l)['instance_id']: json.loads(l) for l in open(ROOT / 'data/competitions/gemma-4-developer-agent/tasks.jsonl')}
gold_ok = {r['id']: r['resolved'] for r in L(ROOT / 'results/gold_docker/gold129.jsonl')}
gold_ok.update({r['id']: r['resolved'] for r in L(ROOT / 'results/gold_docker/gold_fastapi_ti.jsonl')})
dirs = sorted(d for d in glob.glob(str(ROOT / 'results/runnable97/r*/results_*')) if os.path.isdir(d))
runs = [{r['id']: r for r in L(Path(d) / 'task_results.jsonl')} for d in dirs]
print('control run folders:', len(dirs), '| tasks with a gold patch:', len(T), '| gold-ok tasks:', sum(map(bool, gold_ok.values())))
rows = []
for t, d in T.items():
    ch = sum(1 for l in d['patch'].splitlines() if l[:1] in '+-' and l[:3] not in ('+++', '---'))
    rr = [r[t]['resolved'] for r in runs if t in r]
    rows.append(dict(id=t, ch=ch, runnable=bool(rr), ever=any(rr), rate=sum(rr) / len(rr) if rr else 0, gold=bool(gold_ok.get(t))))
bands = [('<=4', 0, 4), ('5-15', 5, 15), ('16-40', 16, 40), ('>40', 41, 10**9)]
print(f"{'band':7s} {'runnable':>8s} {'ever solved':>11s} {'share':>6s} {'solved/run':>10s} {'per run':>8s} | {'gold-ok runnable':>16s} {'ever':>5s} {'share':>6s}")
for name, lo, hi in bands:
    a = [r for r in rows if r['runnable'] and lo <= r['ch'] <= hi]
    g = [r for r in a if r['gold']]
    ev = sum(r['ever'] for r in a); eg = sum(r['ever'] for r in g)
    print(f"{name:7s} {len(a):8d} {ev:11d} {ev / max(1, len(a)):6.0%} {sum(r['rate'] for r in a):10.1f} {sum(r['rate'] for r in a) / max(1, len(a)):8.0%} | {len(g):16d} {eg:5d} {eg / max(1, len(g)):6.0%}")
ever = [r for r in rows if r['ever']]
print('tasks ever solved:', len(ever), '| with gold <= 13 changed lines:', sum(r['ch'] <= 13 for r in ever), '| max changed lines among them:', max(r['ch'] for r in ever))
