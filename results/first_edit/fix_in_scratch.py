"""Do never-edit runs write the fix somewhere other than the source files?

usage: python -I fix_in_scratch.py TASKS_JSONL NOEDIT_RUNS_CSV OUT.csv RUN_DIR [RUN_DIR ...]
For each control run: the gold patch's added lines (stripped, >= 12 characters, de-duplicated, '+' lines of the
code patch) are looked up as substrings in the text the agent wrote in `run_command` calls (scripts, python -c,
heredocs) and, separately, in `edit_file`/`write_file` arguments. coverage_cmd = share of those lines found in
commands. The gold patch is used for analysis only.
"""
import csv
import json
import sys
from pathlib import Path

SKIP = {"submit_patch", "get_status"}
EDIT = {"edit_file", "write_file"}


def added_lines(patch):
    out, seen = [], set()
    for ln in patch.split("\n"):
        if ln.startswith("+") and not ln.startswith("+++"):
            s = ln[1:].strip()
            if len(s) >= 12 and s not in seen:
                seen.add(s)
                out.append(s)
    return out


tasks = {}
for line in open(sys.argv[1], encoding="utf-8"):
    t = json.loads(line)
    tasks[t["instance_id"]] = added_lines(t["patch"])
grp = {(r["run"], r["id"]): r["task_group"] for r in csv.DictReader(open(sys.argv[2], encoding="utf-8"))}

rows = []
for rd in map(Path, sys.argv[4:]):
    res = {json.loads(l)["id"]: json.loads(l) for l in open(rd / "task_results.jsonl", encoding="utf-8")}
    for tid, r in res.items():
        gold = tasks.get(tid)
        p = rd / "traces" / f"trace_{tid}.json"
        if not gold or not p.exists():
            continue
        cmd_text, edit_text = [], []
        first_cmd_idx = None
        n = 0
        for s in json.load(open(p, encoding="utf-8"))["steps"]:
            if s.get("source") != "agent":
                continue
            for tc in s.get("tool_calls") or []:
                if tc["function_name"] in SKIP:
                    continue
                n += 1
                a = {k.strip("\"'"): v for k, v in tc["arguments"].items()}
                if tc["function_name"] == "run_command":
                    cmd_text.append((n, a.get("command") or ""))
                elif tc["function_name"] in EDIT:
                    edit_text.append(" ".join(str(v) for v in a.values()))
        ct = "\n".join(t for _, t in cmd_text)
        et = "\n".join(edit_text)
        hit_c = [g for g in gold if g in ct]
        hit_e = [g for g in gold if g in et]
        first = next((i for i, t in cmd_text if any(g in t for g in gold)), "")
        rows.append(dict(run=rd.name, id=tid, group=grp.get((rd.name, tid), "mixed"), edited=int(bool(edit_text)),
                         resolved=int(bool(r["resolved"])), gold_lines=len(gold), cov_cmd=round(len(hit_c) / len(gold), 2),
                         cov_edit=round(len(hit_e) / len(gold), 2), first_call_with_gold_line=first, calls=n))
with open(sys.argv[3], "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "runs")
