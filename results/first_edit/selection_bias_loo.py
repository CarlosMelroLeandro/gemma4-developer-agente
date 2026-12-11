"""Selection-bias check for the 71-task protocol (paper, section 4). Control v7_think1k r1-r3, 97 runnable tasks.

The 71 never/always-edit tasks were chosen from the three control runs, and candidates are compared with those same runs.
Leave-one-run-out estimate of the effect of that selection: for each held-out run h, select tasks by the OTHER two runs
(edit in both = always2, in neither = never2) and compare the resolved count on the selecting runs (mean of the two) with
the held-out run, per run, averaged over the three folds. Usage (from results/first_edit): ../../.venv/bin/python -I selection_bias_loo.py
"""
import csv, collections
rows = list(csv.DictReader(open('control_v7_think1k_r1-r3.csv')))
runs = sorted({r['run'] for r in rows})
D = {(r['run'], r['id']): r for r in rows}
ids = sorted({r['id'] for r in rows})
edited = lambda r: r['first_attempt_call'] not in ('', 'None', 'nan')
tot = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
for h in runs:
    oth = [x for x in runs if x != h]
    for t in ids:
        if not all((x, t) in D for x in oth + [h]):
            continue
        eo = [edited(D[(x, t)]) for x in oth]
        g = 'always2' if all(eo) else 'never2' if not any(eo) else 'mixed2'
        a = tot[g]; a[0] += 1
        a[1] += sum(int(D[(x, t)]['resolved']) for x in oth) / 2
        a[2] += int(D[(h, t)]['resolved'])
        a[3] += sum(edited(D[(x, t)]) for x in oth) / 2
        a[4] += edited(D[(h, t)])
print('group    task-draws | per run, mean of 3 folds: resolved on selecting runs -> held-out run | edits on selecting -> held-out')
for g, a in tot.items():
    print(f'{g:8s} {a[0]:5d}      sel {a[1] / 3:6.2f} -> held {a[2] / 3:6.2f}   |   sel {a[3] / 3:6.2f} -> held {a[4] / 3:6.2f}')
s, hd = tot['always2'], tot['never2']
print(f'net on the two groups: selecting runs {(s[1] + hd[1]) / 3:.2f} vs held-out {(s[2] + hd[2]) / 3:.2f} resolved per run')
