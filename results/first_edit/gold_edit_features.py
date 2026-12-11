"""Gold-patch features that make a single `edit_file` call hard to produce (paper, section 5).

For all 129 tasks and for the 36 never-edit / 35 always-edit tasks of `noedit_tasks.csv`: new-file patches, backticks,
triple quotes, backslashes and the literal `<|"|>` in changed lines, and gold patches with at least 30 added lines.
Observational: never-edit gold patches are also larger (median 32 against 7 changed lines), so these counts are confounded
with size. No new-file check is done by file content: a patch counts as creating a file if it has `--- /dev/null`.
Usage (repo root): .venv/bin/python -I results/first_edit/gold_edit_features.py
"""
import csv, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
T = {}
for l in open(ROOT / 'data/competitions/gemma-4-developer-agent/tasks.jsonl'):
    d = json.loads(l); T[d['instance_id']] = d
grp = {r['id']: r['task_group'] for r in csv.DictReader(open(ROOT / 'results/first_edit/noedit_tasks.csv'))}


def feats(p):
    add = [l[1:] for l in p.splitlines() if l.startswith('+') and not l.startswith('+++')]
    rem = [l[1:] for l in p.splitlines() if l.startswith('-') and not l.startswith('---')]
    ch = add + rem
    return dict(add=len(add), new='--- /dev/null' in p, tick=any('`' in l for l in ch),
                tq=any('"""' in l or "'''" in l for l in ch), bs=any('\\' in l for l in ch), pipe=any('<|"|>' in l for l in ch))


F = {t: feats(d['patch']) for t, d in T.items()}
print('all', len(F), {k: sum(f[k] for f in F.values()) for k in ('new', 'tick', 'tq', 'bs', 'pipe')},
      '| >=30 added lines:', sum(f['add'] >= 30 for f in F.values()), '| >=60:', sum(f['add'] >= 60 for f in F.values()))
for g in ('never', 'always'):
    ids = [t for t, x in grp.items() if x == g]
    print(f'{g} ({len(ids)})', {k: sum(F[t][k] for t in ids) for k in ('new', 'tick', 'tq', 'bs')},
          '| >=30 added lines:', sum(F[t]['add'] >= 30 for t in ids))
