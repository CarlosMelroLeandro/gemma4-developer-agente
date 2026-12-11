"""Paired-by-task comparison of a candidate arm against the control (v7_think1k r1-r3).

usage: python -I compare_arms.py --control DIR [DIR ...] --cand DIR [DIR ...] [--label NAME]
Each DIR holds task_results.jsonl and traces/trace_<id>.json (a Kaggle `results_<name>_runnable_rN` folder).
Tasks are compared by their mean over the runs of each arm; only tasks present in both arms are used.
Intervals are 95 % bootstrap over tasks (10 000 draws, seed 0). The control's three run totals show
the run-to-run noise (21, 24, 22 on the 97 tasks).

Predictions that `v12_think256` (thinking budget 256, otherwise v7_think1k) should satisfy if
tokens/time per step are what keeps the agent from editing (REPORT.md, "What differs between the agent's
edit step and the single-turn prompt"). They are checked below, not decided here:
  P1  edit attempts rise on the never-edit tasks (control: 0 of 108 runs);
  P2  resolved rises on the never-edit tasks the single-turn test could solve (9 of the 26 verified);
  P3  the share of session time in steps with >= 1000 completion tokens falls (control, mean per run: 36 % on
      never-edit tasks, 19 % on always-edit tasks) and steps per run rise (control means: 15.4 and 19.5);
  P4  resolved on the always-edit tasks does not fall;
  P5  total resolved per run rises, outside the control's run-to-run noise.
The project rule for a submission is a paired gain over three runs, not a single run.
"""
import argparse
import csv
import json
import random
import statistics as st
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
EDIT = {"edit_file", "write_file"}
SKIP = {"submit_patch", "get_status"}
random.seed(0)

ap = argparse.ArgumentParser()
ap.add_argument("--control", nargs="+", required=True)
ap.add_argument("--cand", nargs="+", required=True)
ap.add_argument("--label", default="candidate")
ap.add_argument("--prefix", default="", help="keep only tasks whose id starts with this (e.g. rich_)")
a = ap.parse_args()

groups = {r["id"]: r["task_group"] for r in csv.DictReader(open(HERE / "noedit_tasks.csv", encoding="utf-8"))}
solvable = {r["id"] for r in csv.DictReader(open(HERE / "single_turn_ctx" / "nothink_ctx_tasks.csv", encoding="utf-8"))
            if r["group"] == "never" and int(r["resolved"]) > 0}


def load(dirs):
    """-> list of per-run dicts."""
    runs = []
    for d in map(Path, dirs):
        for line in open(d / "task_results.jsonl", encoding="utf-8"):
            r = json.loads(line)
            p = d / "traces" / f"trace_{r['id']}.json"
            if not p.exists():
                continue
            prev, steps, edit_t, ncalls = 0.0, [], None, 0
            for s in json.load(open(p, encoding="utf-8"))["steps"]:
                if s.get("source") != "agent":
                    continue
                e = float(s["extra"]["elapsed_s"])
                c = (s.get("metrics") or {}).get("completion_tokens", 0)
                steps.append((e - prev, c))
                prev = e
                for tc in s.get("tool_calls") or []:
                    if tc["function_name"] in SKIP:
                        continue
                    ncalls += 1
                    if tc["function_name"] in EDIT and edit_t is None:
                        edit_t = e
            heavy = [x for x in steps if x[1] >= 1000]
            tot = sum(x[0] for x in steps) or 1.0
            runs.append(dict(run=d.name, id=r["id"], resolved=int(bool(r["resolved"])), edited=int(edit_t is not None),
                             edit_t=edit_t, timeout=int("timeout" in str(r.get("error") or "").lower()),
                             steps=len(steps), calls=ncalls, heavy=len(heavy), heavy_share=sum(x[0] for x in heavy) / tot,
                             comp=sum(x[1] for x in steps), end=prev))
    return runs


def per_task(runs, key):
    d = defaultdict(list)
    for r in runs:
        d[r["id"]].append(r[key])
    return {t: sum(v) / len(v) for t, v in d.items()}


def boot(xs, k=10000):
    ms = sorted(sum(random.choice(xs) for _ in xs) / len(xs) for _ in range(k))
    return ms[int(0.025 * k)], ms[int(0.975 * k)]


C, N = load(a.control), load(a.cand)
if a.prefix:
    C = [r for r in C if r["id"].startswith(a.prefix)]
    N = [r for r in N if r["id"].startswith(a.prefix)]
nc, nn = len({r["run"] for r in C}), len({r["run"] for r in N})
tasks = sorted(set(r["id"] for r in C) & set(r["id"] for r in N))
print(f"control: {len(C)} runs in {nc} run folders; {a.label}: {len(N)} runs in {nn}; tasks in both: {len(tasks)}")
for lab, runs in (("control", C), (a.label, N)):
    tot = defaultdict(int)
    for r in runs:
        tot[r["run"]] += r["resolved"]
    print(f"  resolved per run folder, {lab}: " + ", ".join(f"{k.split('_')[-1]}={v}" for k, v in sorted(tot.items())))


def diff_line(name, key, ts):
    pc, pn = per_task(C, key), per_task(N, key)
    ts = [t for t in ts if t in pc and t in pn]
    if not ts:
        return
    d = [pn[t] - pc[t] for t in ts]
    lo, hi = boot(d)
    print(f"  {name:34s} control {sum(pc[t] for t in ts):6.2f} -> {a.label} {sum(pn[t] for t in ts):6.2f} per run "
          f"| paired {sum(d):+6.2f} tasks/run (per task {sum(d) / len(d):+.3f}, CI {lo:+.3f}..{hi:+.3f}, n={len(ts)})")


sets = {"all tasks": tasks,
        "never-edit tasks (36)": [t for t in tasks if groups.get(t) == "never"],
        "  of which single-turn solvable": [t for t in tasks if t in solvable],
        "always-edit tasks (35)": [t for t in tasks if groups.get(t) == "always"],
        "other tasks": [t for t in tasks if t not in groups]}
for key, title in (("resolved", "resolved"), ("edited", "edit attempted"), ("timeout", "ended by the 4-minute cap")):
    print(f"\n{title}:")
    for name, ts in sets.items():
        diff_line(name, key, ts)

print("\nmechanism (per run, mean over runs):")
for lab, runs in (("control", C), (a.label, N)):
    for name, f in (("never-edit tasks", lambda r: groups.get(r["id"]) == "never"),
                    ("always-edit tasks", lambda r: groups.get(r["id"]) == "always"), ("all", lambda r: True)):
        s = [r for r in runs if f(r)]
        if not s:
            continue
        et = [r["edit_t"] for r in s if r["edit_t"] is not None]
        print(f"  {lab:12s} {name:18s} steps {st.mean(r['steps'] for r in s):5.1f} | steps >=1000 tok {st.mean(r['heavy'] for r in s):4.2f} "
              f"| time share in them {st.mean(r['heavy_share'] for r in s):4.0%} | completion tokens {st.mean(r['comp'] for r in s):6.0f} "
              f"| first edit at {st.median(et) if et else float('nan'):5.0f}s (n={len(et)})")

pc, pn = per_task(C, "resolved"), per_task(N, "resolved")
ch = sorted(tasks, key=lambda t: pn[t] - pc[t])
print("\nlargest per-task changes in resolved rate (control -> candidate):")
for t in ch[:6] + ch[-6:]:
    print(f"  {t:16s} {pc[t]:.2f} -> {pn[t]:.2f}   edit {per_task(C, 'edited')[t]:.2f} -> {per_task(N, 'edited')[t]:.2f}   [{groups.get(t, '-')}]")
ever_c = {t for t in tasks if pc[t] > 0}
ever_n = {t for t in tasks if pn[t] > 0}
print(f"\nsolved at least once: control {len(ever_c)}, {a.label} {len(ever_n)}, both {len(ever_c & ever_n)}, "
      f"only control {len(ever_c - ever_n)}, only {a.label} {len(ever_n - ever_c)}")
