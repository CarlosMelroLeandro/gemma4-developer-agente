"""Per-run and per-task statistics from the Thunder dev30 runs (results/<run>/task_results.jsonl + traces/trace_<id>.json).

Run on the instance: python collect_stats.py. Edit RUNS for the runs to compare.
Columns: resolved, cap hits, empty patches, runs with an edit, median call number of the first edit, mean calls and time,
runs with >=4 identical consecutive tool calls (loops), and "viol": runs that broke the v8 Commit Rule
(more than 8 exploration calls without an edit, or a first edit after call 9).
"""
import json,os,statistics as st
RUNS=[('think1k_old','v7_think1k_dev30'),('ctrl_r1','ctrl_think1k_r1'),('ctrl_r2','ctrl_think1k_r2'),('v8_r1','v8_r1'),('v8_r2','v8_r2')]
def runlen(c):
    b=k=1
    for x,y in zip(c,c[1:]): k=k+1 if x==y else 1; b=max(b,k)
    return b if c else 0
D={}
for label,run in RUNS:
    p=os.path.expanduser(f'~/results/{run}/task_results.jsonl')
    if not os.path.exists(p): continue
    D[label]={}
    for l in open(p):
        r=json.loads(l); tid=r['id']; calls=[];fe=None
        f=os.path.expanduser(f'~/results/{run}/traces/trace_{tid}.json')
        if os.path.exists(f):
            for s in json.load(open(f))['steps']:
                if s.get('source')=='agent':
                    for c in (s.get('tool_calls') or []):
                        a=c.get('arguments') or {}; n=c['function_name']; cmd=a.get('command','') if n=='run_command' else ''
                        calls.append((n,json.dumps(a,sort_keys=True)))
                        if fe is None and (n in('edit_file','write_file') or (n=='run_command' and ('write_text' in cmd or 'sed -i' in cmd))): fe=len(calls)
        D[label][tid]=dict(res=int(r['resolved']),empty=int(not r.get('patch_chars')),cap=int('timeout' in str(r.get('error'))),n=len(calls),fe=fe,loop=runlen(calls),t=r.get('duration_s') or 0)
print('RUN        n  res cap empty edit/runs fe_med meanCalls meanT loops>=4 viol(>8 explor. w/o edit)')
for label,_ in RUNS:
    if label not in D: continue
    x=D[label].values(); n=len(x); fes=[v['fe'] for v in x if v['fe']]
    viol=sum(1 for v in x if (v['fe'] is None and v['n']>8) or (v['fe'] and v['fe']>9))
    print(f"{label:11}{n:3} {sum(v['res'] for v in x):3} {sum(v['cap'] for v in x):3} {sum(v['empty'] for v in x):4} {len(fes):3}/{n:<3} {st.median(fes) if fes else '-':>6} {st.mean(v['n'] for v in x):9.1f} {st.mean(v['t'] for v in x):5.0f} {sum(v['loop']>=4 for v in x):6} {viol:4}")
labels=[l for l,_ in RUNS if l in D]
ids=sorted(D[labels[0]])
print('\nTASK MATRIX (R resolved, - not; suffix e = empty patch, p = patch, L = loop>=4)   cols: '+' '.join(labels))
for i in ids:
    cells=[]
    for l in labels:
        v=D[l].get(i)
        cells.append('   ?   ' if not v else f"{'R' if v['res'] else '-'}{'e' if v['empty'] else 'p'}{'L' if v['loop']>=4 else ' '}")
    print(f"{i:15}"+'  '.join(cells))
print('\nresolved at least once:',len([i for i in ids if any(D[l].get(i,{}).get('res') for l in labels)]),
      '; resolved in every completed run:',[i for i in ids if all(D[l].get(i,{}).get('res') for l in labels if i in D[l])])
