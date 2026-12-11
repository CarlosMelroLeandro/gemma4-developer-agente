"""Paired-by-task comparison of control (v7_think1k r1-r3) and v11_min (r1-r2).

usage: python -I paired_by_task.py            (run from results/first_edit/)
Reads the two per-run CSV files written by first_edit.py.
"""
import csv
import random
import statistics as st
from collections import defaultdict

random.seed(0)
CTRL = "control_v7_think1k_r1-r3.csv"
V11 = "v11_min_r1-r2.csv"


def per_task(path):
    d = defaultdict(list)
    for r in csv.DictReader(open(path, encoding="utf-8")):
        d[r["id"]].append(r)
    out = {}
    for t, rs in d.items():
        n = len(rs)
        edit = sum(1 for r in rs if r["first_attempt_call"] != "") / n
        res = sum(int(r["resolved"]) for r in rs) / n
        out[t] = dict(n=n, edit=edit, res=res, repo=rs[0]["repo"])
    return out


c, v = per_task(CTRL), per_task(V11)
tasks = sorted(set(c) & set(v))
print(f"tasks in both arms: {len(tasks)} (control only {len(set(c) - set(v))}, v11 only {len(set(v) - set(c))})")


def mean(xs):
    return sum(xs) / len(xs)


def boot(xs, k=10000):
    ms = sorted(mean([random.choice(xs) for _ in xs]) for _ in range(k))
    return ms[int(0.025 * k)], ms[int(0.975 * k)]


for name, key in (("resolved per run", "res"), ("edit attempted per run", "edit")):
    diffs = [v[t][key] - c[t][key] for t in tasks]
    lo, hi = boot(diffs)
    print(f"{name}: control {mean([c[t][key] for t in tasks]) * len(tasks):.1f} tasks, "
          f"v11_min {mean([v[t][key] for t in tasks]) * len(tasks):.1f} tasks, "
          f"mean paired diff per task {mean(diffs):+.3f} (95% bootstrap CI {lo:+.3f}..{hi:+.3f}) "
          f"= {mean(diffs) * len(tasks):+.1f} tasks per run")

# groups by how often the control edits that task
groups = {"control rarely edits (<=1/3)": lambda e: e <= 1 / 3,
          "control sometimes edits (1/3..2/3)": lambda e: 1 / 3 < e < 2 / 3,
          "control mostly edits (>=2/3)": lambda e: e >= 2 / 3}
print("\ngroup by control edit rate: tasks | edit/run ctrl->v11 | resolved/run ctrl->v11 | resolved given edit ctrl->v11")
for g, f in groups.items():
    ts = [t for t in tasks if f(c[t]["edit"])]
    if not ts:
        continue
    ec, ev = sum(c[t]["edit"] for t in ts), sum(v[t]["edit"] for t in ts)
    rc, rv = sum(c[t]["res"] for t in ts), sum(v[t]["res"] for t in ts)
    print(f"{g:36s} {len(ts):3d} | {ec:5.1f} -> {ev:5.1f} | {rc:5.1f} -> {rv:5.1f} | "
          f"{rc / ec if ec else float('nan'):.2f} -> {rv / ev if ev else float('nan'):.2f}")

# solved status per task
def solved_set(d, thr=0.5):
    return {t for t in d if d[t]["res"] >= thr}


ever_c = {t for t in tasks if c[t]["res"] > 0}
ever_v = {t for t in tasks if v[t]["res"] > 0}
print(f"\nsolved at least once: control {len(ever_c)}, v11_min {len(ever_v)}, both {len(ever_c & ever_v)}, "
      f"only control {len(ever_c - ever_v)}, only v11_min {len(ever_v - ever_c)}")
print("only control:", ", ".join(f"{t}({c[t]['res']:.2f}->{v[t]['res']:.2f})" for t in sorted(ever_c - ever_v)))
print("only v11_min:", ", ".join(f"{t}({c[t]['res']:.2f}->{v[t]['res']:.2f})" for t in sorted(ever_v - ever_c)))
print("\nlargest per-task drops (resolve rate ctrl -> v11, edit rate ctrl -> v11):")
for t in sorted(tasks, key=lambda t: v[t]["res"] - c[t]["res"])[:8]:
    print(f"  {t:16s} {c[t]['res']:.2f} -> {v[t]['res']:.2f}   edit {c[t]['edit']:.2f} -> {v[t]['edit']:.2f}")

# tasks where v11 edits more than control: how do the added edits fare
more = [t for t in tasks if v[t]["edit"] > c[t]["edit"]]
fewer = [t for t in tasks if v[t]["edit"] < c[t]["edit"]]
same = [t for t in tasks if v[t]["edit"] == c[t]["edit"]]
print(f"\ntasks where v11 edits more: {len(more)}, fewer: {len(fewer)}, same: {len(same)}")
for name, ts in (("more", more), ("same", same), ("fewer", fewer)):
    if ts:
        print(f"  {name:6s} resolved/run ctrl {sum(c[t]['res'] for t in ts):5.1f} -> v11 {sum(v[t]['res'] for t in ts):5.1f}")
