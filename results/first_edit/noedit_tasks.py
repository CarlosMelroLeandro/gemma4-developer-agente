"""What happens in the tasks where the control never edits (no edit in all 3 runs).

usage: python -I noedit_tasks.py TASKS_JSONL CONTROL_CSV OUT_PREFIX RUN_DIR [RUN_DIR ...]
CONTROL_CSV is control_v7_think1k_r1-r3.csv (written by first_edit.py).
RUN_DIR: control and v11_min directories; every run of every task is analysed and written to
OUT_PREFIX_runs.csv, one row per task to OUT_PREFIX_tasks.csv.

Gold hunks come from the gold patch (analysis only). A hunk region is the old-file line range of
the hunk, context included. Coverage uses the line range that read_file actually returned
(start_line/end_line in its observation), plus grep -n style output lines "path:LINE:".
"""
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

SKIP = {"submit_patch", "get_status"}
EDIT = {"edit_file", "write_file"}
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
GREPLINE = re.compile(r"(?m)^([\w./-]+\.\w+):(\d+):")


def parse_patch(patch):
    """-> {file: [(start, end)]} for existing files; stats."""
    hunks, cur_old, cur_file = defaultdict(list), None, None
    add = rem = 0
    newfiles = 0
    for line in patch.split("\n"):
        if line.startswith("--- "):
            cur_old = line[4:].strip()
        elif line.startswith("+++ "):
            if cur_old == "/dev/null":
                newfiles += 1
                cur_file = None
            else:
                cur_file = line[4:].strip().removeprefix("b/")
        else:
            m = HUNK.match(line)
            if m and cur_file:
                a = int(m.group(1))
                b = int(m.group(2)) if m.group(2) is not None else 1
                hunks[cur_file].append((a, a + max(b, 1) - 1))
            elif cur_file and line.startswith("+") and not line.startswith("+++"):
                add += 1
            elif cur_file and line.startswith("-") and not line.startswith("---"):
                rem += 1
    return hunks, dict(add=add, rem=rem, files=len(hunks), newfiles=newfiles,
                       hunks=sum(len(v) for v in hunks.values()))


def norm(p):
    p = str(p).strip().strip('"\'')
    for pre in ("/workspace/", "./"):
        if p.startswith(pre):
            p = p[len(pre):]
    return p


def analyse(trace, hunks):
    calls = []
    for st in trace["steps"]:
        if st.get("source") != "agent":
            continue
        obs = (st.get("observation") or {}).get("content", "")
        for tc in st.get("tool_calls") or []:
            if tc["function_name"] in SKIP:
                continue
            a = {k.strip('"\''): v for k, v in tc["arguments"].items()}
            calls.append((tc["function_name"], a, obs))
    # coverage of hunk lines by read_file returns
    need = {f: set() for f in hunks}
    for f, hs in hunks.items():
        for a, b in hs:
            need[f] |= set(range(a, b + 1))
    got = {f: set() for f in hunks}
    first_overlap = first_full = first_grep = None
    reads_gold = lines_gold = 0
    file_total = {}
    for i, (name, a, obs) in enumerate(calls, 1):
        if name == "read_file":
            try:
                o = json.loads(obs)
            except Exception:
                continue
            f = norm(o.get("filepath", a.get("filepath", "")))
            if f in hunks and o.get("status") == "ok":
                reads_gold += 1
                s, e = int(o.get("start_line", 1)), int(o.get("end_line", 1))
                file_total[f] = int(o.get("total_lines", 0))
                lines_gold += e - s + 1
                got[f] |= set(range(s, e + 1))
                if first_overlap is None and got[f] & need[f]:
                    first_overlap = i
                if first_full is None and any(
                        all(x in got[f] for x in range(h0, h1 + 1)) for h0, h1 in hunks[f]):
                    first_full = i
        else:
            try:
                text = json.loads(obs).get("stdout", "") or ""
            except Exception:
                text = obs
            for f, ln in GREPLINE.findall(text):
                f = norm(f)
                if f in hunks and int(ln) in need[f] and first_grep is None:
                    first_grep = i
    post = {}
    if first_full:
        for name, a, _ in calls[first_full:]:
            if name == "run_command":
                c = (a.get("command") or "").strip()
                w = re.split(r"[\s|;&]+", c)[0] if c else ""
                if w in ("grep", "rg", "egrep"):
                    k = "grep"
                elif w in ("find", "ls", "tree"):
                    k = "find/ls"
                elif w in ("cat", "head", "tail", "sed", "awk", "nl"):
                    k = "cat/sed"
                elif "pytest" in c or w in ("python", "python3"):
                    k = "python/pytest"
                else:
                    k = "other_cmd"
            else:
                k = name
            post[k] = post.get(k, 0) + 1
    cov = sum(len(got[f] & need[f]) for f in hunks) / max(1, sum(len(v) for v in need.values()))
    cats = [c[0] for c in calls[-5:]]
    return dict(calls=len(calls), hunk_cov=round(cov, 2), read_overlap=int(first_overlap is not None),
                read_full_hunk=int(first_full is not None), grep_in_hunk=int(first_grep is not None),
                first_overlap_call=first_overlap or "", first_full_call=first_full or "",
                calls_after_full=(len(calls) - first_full) if first_full else "",
                gold_reads=reads_gold, gold_lines_read=lines_gold,
                gold_file_lines=max(file_total.values()) if file_total else "",
                last5=" ".join(cats), post_hunk=json.dumps(post))


tasks, stats, probs = {}, {}, {}
for line in open(sys.argv[1], encoding="utf-8"):
    t = json.loads(line)
    tasks[t["instance_id"]], stats[t["instance_id"]] = parse_patch(t["patch"])
    stats[t["instance_id"]]["problem_chars"] = len(t["problem_statement"])

per = defaultdict(list)
for r in csv.DictReader(open(sys.argv[2], encoding="utf-8")):
    per[r["id"]].append(r["first_attempt_call"] == "")
never = {t for t, v in per.items() if len(v) == 3 and all(v)}
always = {t for t, v in per.items() if len(v) == 3 and not any(v)}
print(len(never), "tasks never edit in 3/3 control runs;", len(always), "always edit")

rows = []
for rd in map(Path, sys.argv[4:]):
    res = {json.loads(l)["id"]: json.loads(l) for l in open(rd / "task_results.jsonl", encoding="utf-8")}
    for tid, r in res.items():
        grp = "never" if tid in never else "always" if tid in always else "mixed"
        p = rd / "traces" / f"trace_{tid}.json"
        if not p.exists() or not tasks.get(tid):
            continue
        tr = json.load(open(p, encoding="utf-8"))
        m = analyse(tr, tasks[tid])
        edited = any(tc["function_name"] in EDIT for st in tr["steps"] if st.get("source") == "agent"
                     for tc in (st.get("tool_calls") or []))
        rows.append(dict(run=rd.name, arm="v11_min" if "v11" in rd.name else "control", id=tid,
                         task_group=grp, edited=int(edited), resolved=int(bool(r["resolved"])),
                         timeout=int("timeout" in str(r.get("error") or "").lower()),
                         duration_s=round(r.get("duration_s") or 0, 1), **m))

with open(sys.argv[3] + "_runs.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
trows = []
for tid in sorted(tasks):
    if tid in never or tid in always:
        trows.append(dict(id=tid, task_group="never" if tid in never else "always",
                          repo=tid.split("_")[0], **stats[tid]))
with open(sys.argv[3] + "_tasks.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(trows[0]))
    w.writeheader()
    w.writerows(trows)
print(len(rows), "runs,", len(trows), "tasks")
