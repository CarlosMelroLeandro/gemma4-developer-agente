"""Was the time budget the binding constraint in runs that never edit? (existing traces only)

usage: python -I budget_time.py NOEDIT_RUNS_CSV OUT.csv RUN_DIR [RUN_DIR ...]
NOEDIT_RUNS_CSV is noedit_runs.csv (noedit_tasks.py; it holds first_full_call, the index of the
first call after which a whole gold hunk had been returned by read_file). Time is the step
`extra.elapsed_s` of the ATIF trace (seconds since the session started); the session cap is 240 s.
Calls are indexed as in noedit_tasks.py (submit_patch and get_status skipped); a step with several
calls gives them all the step's time.

Per run:
  t_hunk        time of the first call that completed a whole gold hunk (never-edit tasks mostly)
  left_at_hunk  240 - t_hunk
  t_edit        time of the first edit_file/write_file step
  edit_to_end   last step time - t_edit (editing runs)
  step_s        median seconds per step; long_steps = steps over 40 s
  last_step_s   duration of the last step (an unfinished step is cut by the cap)
  repro_s       seconds spent in steps whose command writes or runs a /tmp script
"""
import csv
import json
import statistics as st
import sys
from pathlib import Path

CAP = 240.0
SKIP = {"submit_patch", "get_status"}
EDIT = {"edit_file", "write_file"}

hunk_call = {}
for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
    hunk_call[(r["run"], r["id"])] = int(r["first_full_call"]) if r["first_full_call"] else None


def steps_of(trace):
    out = []  # (elapsed, calls[(name, args)], completion_tokens)
    for s in trace["steps"]:
        if s.get("source") != "agent":
            continue
        calls = [(tc["function_name"], {k.strip('"\''): v for k, v in tc["arguments"].items()})
                 for tc in s.get("tool_calls") or [] if tc["function_name"] not in SKIP]
        out.append((float(s["extra"]["elapsed_s"]), calls, (s.get("metrics") or {}).get("completion_tokens", 0)))
    return out


def is_repro(name, a):
    c = a.get("command") or ""
    return name == "run_command" and ("/tmp/" in c or "cat >" in c or "python" in c.split(" ")[0])


rows = []
for rd in map(Path, sys.argv[3:]):
    res = {json.loads(l)["id"]: json.loads(l) for l in open(rd / "task_results.jsonl", encoding="utf-8")}
    for tid, r in res.items():
        p = rd / "traces" / f"trace_{tid}.json"
        if not p.exists():
            continue
        steps = steps_of(json.load(open(p, encoding="utf-8")))
        if not steps:
            continue
        times = [s[0] for s in steps]
        durs = [times[0]] + [b - a for a, b in zip(times, times[1:])]
        k = 0
        t_hunk = t_edit = None
        repro_s = 0.0
        for (el, calls, _), d in zip(steps, durs):
            if calls and any(is_repro(n, a) for n, a in calls):
                repro_s += d
            for n, a in calls:
                k += 1
                if k == hunk_call.get((rd.name, tid)) and t_hunk is None:
                    t_hunk = el
                if n in EDIT and t_edit is None:
                    t_edit = el
        rows.append(dict(run=rd.name, id=tid, resolved=int(bool(r["resolved"])),
                         edited=int(t_edit is not None), steps=len(steps), end_s=round(times[-1], 1),
                         t_hunk=round(t_hunk, 1) if t_hunk else "", left_at_hunk=round(CAP - t_hunk, 1) if t_hunk else "",
                         t_edit=round(t_edit, 1) if t_edit else "",
                         edit_to_end=round(times[-1] - t_edit, 1) if t_edit else "",
                         step_s=round(st.median(durs), 1), long_steps=sum(d > 40 for d in durs),
                         last_step_s=round(durs[-1], 1), repro_s=round(repro_s, 1),
                         timeout=int("timeout" in str(r.get("error") or "").lower())))

with open(sys.argv[2], "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "runs")
