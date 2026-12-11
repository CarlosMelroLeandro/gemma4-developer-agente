"""What the first calls of each run touch, compared with the gold patch's files.

usage: python -I first5.py TASKS_JSONL OUT.csv RUN_DIR [RUN_DIR ...]
The gold patch is used for analysis only (never given to the agent).

Per run, for a gold file set G (files the gold patch modifies; files it only creates are
ignored), and for the first k calls (k = 5, 10, all):
  read_k    a read_file of a file in G within the first k calls
  cmd_k     a run_command whose text mentions a path or basename of a file in G
  seen_k    a tool output within the first k calls that contains a path of a file in G
  touch_k   read_k or cmd_k
Also the tool/command category of each of the first 5 calls.
"""
import csv
import json
import re
import sys
from pathlib import Path

SKIP = {"submit_patch", "get_status"}
GRAPH = {"get_code_neighbors", "search_similar_code", "get_code_subgraph"}


def gold_files(patch):
    files, cur_old = set(), None
    for line in patch.split("\n"):
        if line.startswith("--- "):
            cur_old = line[4:].strip()
        elif line.startswith("+++ ") and cur_old is not None:
            if cur_old != "/dev/null":
                files.add(line[4:].strip().removeprefix("b/"))
            cur_old = None
    return files


def norm(p):
    p = str(p).strip().strip('"\'')
    for pre in ("/workspace/", "./"):
        if p.startswith(pre):
            p = p[len(pre):]
    return p


def category(name, a):
    if name in GRAPH:
        return "graph"
    if name == "read_file":
        return "read_file"
    if name in ("edit_file", "write_file"):
        return "edit"
    if name == "run_command":
        c = (a.get("command") or "").strip()
        w = re.split(r"[\s|;&]+", c)[0] if c else ""
        if w in ("grep", "rg", "egrep"):
            return "grep"
        if w in ("find", "ls", "tree", "fd"):
            return "find/ls"
        if w in ("cat", "head", "tail", "sed", "awk", "nl"):
            return "cat/sed"
        if w in ("pytest", "python", "python3") or "pytest" in c:
            return "python/pytest"
        if w == "git":
            return "git"
        return "other_cmd"
    return name


def analyse(trace, G):
    calls = []
    for st in trace["steps"]:
        if st.get("source") != "agent":
            continue
        obs = json.dumps(st.get("observation") or "", default=str)
        for tc in st.get("tool_calls") or []:
            if tc["function_name"] in SKIP:
                continue
            a = {k.strip('"\''): v for k, v in tc["arguments"].items()}
            calls.append((tc["function_name"], a, obs))
    base = {Path(g).name for g in G}
    out = {"calls": len(calls)}
    cats = [category(n, a) for n, a, _ in calls[:5]]
    for i in range(5):
        out[f"cat{i + 1}"] = cats[i] if i < len(cats) else ""
    for k, lab in ((5, "5"), (10, "10"), (10 ** 6, "all")):
        rd = cm = sn = 0
        for n, a, obs in calls[:k]:
            if n == "read_file" and norm(a.get("filepath", "")) in G:
                rd = 1
            if n == "run_command":
                c = a.get("command") or ""
                if any(g in c for g in G) or any(b in c for b in base):
                    cm = 1
            if any(g in obs for g in G):
                sn = 1
        out[f"read_{lab}"], out[f"cmd_{lab}"], out[f"seen_{lab}"] = rd, cm, sn
        out[f"touch_{lab}"] = int(rd or cm)
    return out


tasks = {}
for line in open(sys.argv[1], encoding="utf-8"):
    t = json.loads(line)
    tasks[t["instance_id"]] = gold_files(t["patch"])

rows = []
for rd in map(Path, sys.argv[3:]):
    res = {}
    for line in open(rd / "task_results.jsonl", encoding="utf-8"):
        r = json.loads(line)
        res[r["id"]] = r
    for tid, r in res.items():
        p = rd / "traces" / f"trace_{tid}.json"
        G = tasks.get(tid, set())
        if not p.exists() or not G:
            continue
        m = analyse(json.load(open(p, encoding="utf-8")), G)
        edited = any(tc["function_name"] in ("edit_file", "write_file")
                     for st in json.load(open(p, encoding="utf-8"))["steps"] if st.get("source") == "agent"
                     for tc in (st.get("tool_calls") or []))
        rows.append(dict(run=rd.name, id=tid, arm="v11_min" if "v11" in rd.name else "control",
                         resolved=int(bool(r["resolved"])), edited=int(edited), n_gold=len(G), **m))

with open(sys.argv[2], "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows with an existing gold file")
