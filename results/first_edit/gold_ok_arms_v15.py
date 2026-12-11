import json,glob,random,statistics as st
from pathlib import Path
R=Path('.')
def L(p): return [json.loads(l) for l in open(p) if l.strip()]
g={}
for r in L('gold_docker/gold129.jsonl'): g[r['id']]=r['resolved']
for r in L('gold_docker/gold_fastapi_ti.jsonl'): g[r['id']]=r['resolved']
ok={t for t,v in g.items() if v}
print('gold ok',len(ok))
def arm(pat):
    runs=[]
    for d in sorted(x for x in glob.glob(pat) if Path(x).is_dir()):
        runs.append({r['id']:r['resolved'] for r in L(d+'/task_results.jsonl')})
    return runs
arms={'v7 control':arm('runnable97/r*/results_*'),'v11_min':arm('runnable97_v11/r*/results_*'),
'v12 sub71':arm('runnable97_v12/sub71_r1'),'v13 sub71':arm('/home/zsio2/Downloads/results_v13_heredoc_sub71_r1'),'v14 sub71':arm('/home/zsio2/Downloads/results_v15_budgetwarn_sub71_r1')}
for k,runs in arms.items():
    allids=set().union(*[set(r) for r in runs])
    rows=[]
    for r in runs:
        rows.append((sum(v for t,v in r.items()),sum(v for t,v in r.items() if t in ok),len(r)))
    print(k,'runs(total,gold-ok,n):',rows)
# paired on gold-ok tasks, same task set per comparison
random.seed(0)
ctl=arms['v7 control']
def mean(runs,t): 
    x=[r[t] for r in runs if t in r]; return sum(x)/len(x) if x else None
for k in ['v14 sub71']:
    ids=[t for t in ok if mean(arms[k],t) is not None and mean(ctl,t) is not None]
    d=[mean(arms[k],t)-mean(ctl,t) for t in ids]
    bs=sorted(sum(random.choice(d) for _ in d)/len(d) for _ in range(10000))
    print(k,'gold-ok tasks',len(ids),'paired per run %+.2f'%sum(d),'per task CI %+.3f..%+.3f'%(bs[250],bs[9750]))
print('control tasks ever solved:',len({t for r in ctl for t,v in r.items() if v}),'of which gold-ok',len({t for r in ctl for t,v in r.items() if v and t in ok}))
