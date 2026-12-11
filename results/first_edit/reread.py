"""Re-reading and repetition per run, from ATIF traces.

usage: python -I reread.py OUT.csv RUN_DIR [RUN_DIR ...]
Needs task_results.jsonl and traces/trace_<id>.json in each RUN_DIR.

Per run:
  reads                 read_file calls
  redundant_reads       reads whose line span is fully covered by earlier reads of the same file
                        (no new line seen; an edit to the file does not reset the coverage)
  exact_repeat_reads    reads with the same (file, start, end) as an earlier read
  dup_commands          run_command calls whose command string equals an earlier one
  max_streak            longest run of consecutive identical calls (same tool, same arguments)
  repeat_share          (redundant_reads + dup_commands) / calls
A read without end_line is taken as start..start+149 (read_file returns at most 150 lines);
without start_line, as 1..150. Keys with a stray quote (start_line") are normalised.
"""
import csv
import json
import sys
from pathlib import Path

EDIT = {"edit_file", "write_file"}
SKIP = {"submit_patch", "get_status"}


def norm(args):
    return {k.strip('"\''): v for k, v in args.items()}


def span(a):
    try:
        s = int(a.get("start_line", 1) or 1)
        e = int(a["end_line"]) if a.get("end_line") not in (None, "") else s + 149
    except (TypeError, ValueError):
        return None
    return s, max(e, s)


def analyse(trace):
    calls = []
    for st in trace["steps"]:
        if st.get("source") != "agent":
            continue
        for tc in st.get("tool_calls") or []:
            if tc["function_name"] not in SKIP:
                calls.append((tc["function_name"], norm(tc["arguments"])))
    covered, seen_exact, seen_cmd = {}, set(), set()
    reads = redundant = exact = dupcmd = streak = best = 0
    prev = None
    first_edit = None
    for i, (name, a) in enumerate(calls, 1):
        key = (name, json.dumps(a, sort_keys=True, default=str))
        streak = streak + 1 if key == prev else 1
        best = max(best, streak)
        prev = key
        if name in EDIT and first_edit is None:
            first_edit = i
        if name == "read_file":
            reads += 1
            sp = span(a)
            f = a.get("filepath")
            if sp and f:
                if (f, sp) in seen_exact:
                    exact += 1
                seen_exact.add((f, sp))
                lines = covered.setdefault(f, set())
                new = set(range(sp[0], sp[1] + 1)) - lines
                if not new:
                    redundant += 1
                lines |= new
        elif name == "run_command":
            c = a.get("command")
            if c in seen_cmd:
                dupcmd += 1
            seen_cmd.add(c)
    n = len(calls)
    return dict(calls=n, reads=reads, redundant_reads=redundant, exact_repeat_reads=exact,
                dup_commands=dupcmd, max_streak=best,
                repeat_share=round((redundant + dupcmd) / n, 3) if n else 0.0,
                first_edit_call=first_edit if first_edit else "")


rows = []
for rd in map(Path, sys.argv[2:]):
    tr = {}
    for line in open(rd / "task_results.jsonl", encoding="utf-8"):
        r = json.loads(line)
        tr[r["id"]] = r
    for tid, r in tr.items():
        p = rd / "traces" / f"trace_{tid}.json"
        if not p.exists():
            continue
        m = analyse(json.load(open(p, encoding="utf-8")))
        rows.append(dict(run=rd.name, id=tid, repo=r["repo"].split("/")[0],
                         arm="v11_min" if "v11" in rd.name else "control",
                         resolved=int(bool(r["resolved"])), duration_s=round(r.get("duration_s") or 0, 1), **m))

with open(sys.argv[1], "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows")
