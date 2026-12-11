"""Patch emission and heredoc adoption for v13_heredoc (see V13_DECISION_RULES.md, "Stage 1" and "Descriptive checks").

usage: python -I patch_emission.py --control DIR [DIR ...] --cand DIR [DIR ...] [--prefix rich_]
Each DIR holds task_results.jsonl and traces/trace_<id>.json (a Kaggle results folder), as for compare_arms.py.

Prints, per group (never-edit / always-edit, from noedit_tasks.csv) and for all tasks:
  - resolved and non-empty patches per run (control runs and candidate runs)
  - "new patches": tasks whose patch was empty in ALL control runs and is non-empty in at least one candidate run
    (the Stage 1 'Continue' rule needs >= 4 of the 36 never-edit tasks)
  - adoption: share of runs with at least one run_command whose command contains PYEOF; share of runs whose
    edits all went through edit_file/write_file; heredoc commands that failed (non-zero exit or the assert message)
  - mean fraction of runs with an empty patch
Only task ids present in the candidate are used. No decisions are taken here.
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--control", nargs="+", required=True)
ap.add_argument("--cand", nargs="+", required=True)
ap.add_argument("--prefix", default="")
a = ap.parse_args()
group = {r["id"]: r["task_group"] for r in csv.DictReader(open(HERE / "noedit_tasks.csv", encoding="utf-8"))}


def load(dirs, traces=False):
    runs = []
    for d in map(Path, dirs):
        for line in open(d / "task_results.jsonl", encoding="utf-8"):
            r = json.loads(line)
            if not r["id"].startswith(a.prefix):
                continue
            row = dict(run=d.name, id=r["id"], resolved=int(bool(r["resolved"])),
                       nonempty=int((r.get("patch_chars") or len(r.get("patch") or "")) > 0),
                       heredoc=0, heredoc_fail=0, editfile=0)
            p = d / "traces" / f"trace_{r['id']}.json"
            if traces and p.exists():
                for s in json.load(open(p, encoding="utf-8"))["steps"]:
                    if s.get("source") != "agent":
                        continue
                    tcs = s.get("tool_calls") or []
                    obs = json.dumps(s.get("observation") or "")
                    for tc in tcs:
                        fn, args = tc["function_name"], tc.get("arguments") or {}
                        if fn in ("edit_file", "write_file"):
                            row["editfile"] += 1
                        if fn == "run_command" and "PYEOF" in str(args.get("command", "")):
                            row["heredoc"] += 1
                            if "old text not found" in obs or "Traceback" in obs or '\\"exit_code\\": 1' in obs:
                                row["heredoc_fail"] += 1
            runs.append(row)
    return runs


ctl, cand = load(a.control), load(a.cand, traces=True)
ids = {r["id"] for r in cand}
ctl = [r for r in ctl if r["id"] in ids]
nctl = len({r["run"] for r in ctl}) or 1
ncand = len({r["run"] for r in cand}) or 1
empty_ctl = defaultdict(lambda: True)
for r in ctl:
    empty_ctl[r["id"]] = empty_ctl[r["id"]] and not r["nonempty"]

for g in ("never", "always", None):
    sel = lambda rs: [r for r in rs if g is None or group.get(r["id"]) == g]
    c, k = sel(ctl), sel(cand)
    tasks = sorted({r["id"] for r in k})
    print(f"\n== {g or 'all'} ({len(tasks)} tasks) ==")
    print(f"control : resolved/run {sum(r['resolved'] for r in c) / nctl:.2f}, non-empty patches/run {sum(r['nonempty'] for r in c) / nctl:.2f}, "
          f"empty share {1 - sum(r['nonempty'] for r in c) / max(len(c), 1):.2f}")
    print(f"cand    : resolved/run {sum(r['resolved'] for r in k) / ncand:.2f}, non-empty patches/run {sum(r['nonempty'] for r in k) / ncand:.2f}, "
          f"empty share {1 - sum(r['nonempty'] for r in k) / max(len(k), 1):.2f}")
    new = sorted(t for t in tasks if empty_ctl[t] and any(r["nonempty"] for r in k if r["id"] == t))
    print(f"new patches (empty in all control runs, non-empty in a candidate run): {len(new)} of {sum(1 for t in tasks if empty_ctl[t])} tasks")
    if new:
        print("   " + ", ".join(new))
    hd = [r for r in k if r["heredoc"]]
    only_ef = [r for r in k if r["editfile"] and not r["heredoc"]]
    print(f"adoption: runs with a PYEOF command {len(hd)}/{len(k)}, runs editing only through edit_file/write_file {len(only_ef)}/{len(k)}")
    nh = sum(r["heredoc"] for r in k)
    print(f"heredoc commands {nh}, failed {sum(r['heredoc_fail'] for r in k)}")
