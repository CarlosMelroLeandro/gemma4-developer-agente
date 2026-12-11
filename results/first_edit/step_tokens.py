"""Prompt and completion tokens per agent step in the control traces, around the point where an edit would be written.

usage: python -I step_tokens.py NOEDIT_RUNS_CSV OUT.csv RUN_DIR [RUN_DIR ...]
NOEDIT_RUNS_CSV is noedit_runs.csv (first_full_call = index of the first call after which a whole gold hunk had
been read). Steps are the agent steps of the ATIF trace (one tool call each in practice); metrics are the
vLLM usage numbers recorded per step (prompt_tokens includes the whole history; completion_tokens includes
any thinking).
Per run: first_prompt (first step), prompt_at_hunk (prompt tokens of the step after the hunk was read),
last_prompt, total_completion, median_completion, long_steps (>= 300 completion tokens) and the tokens in them,
first_edit_step prompt/completion for editing runs.
"""
import csv
import json
import statistics as st
import sys
from pathlib import Path

SKIP = {"submit_patch", "get_status"}
EDIT = {"edit_file", "write_file"}
hunk = {}
for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
    hunk[(r["run"], r["id"])] = (int(r["first_full_call"]) if r["first_full_call"] else None, r["task_group"])

rows = []
for rd in map(Path, sys.argv[3:]):
    res = {json.loads(l)["id"]: json.loads(l) for l in open(rd / "task_results.jsonl", encoding="utf-8")}
    for tid, r in res.items():
        p = rd / "traces" / f"trace_{tid}.json"
        if not p.exists():
            continue
        steps = []  # (n_calls_before, prompt, completion, names)
        k = 0
        for s in json.load(open(p, encoding="utf-8"))["steps"]:
            if s.get("source") != "agent":
                continue
            names = [tc["function_name"] for tc in s.get("tool_calls") or [] if tc["function_name"] not in SKIP]
            m = s.get("metrics") or {}
            steps.append((k, m.get("prompt_tokens", 0), m.get("completion_tokens", 0), names))
            k += len(names)
        if not steps:
            continue
        comp = [c for _, _, c, _ in steps]
        h, grp = hunk.get((rd.name, tid), (None, "mixed"))
        after = next(((pr, c) for k0, pr, c, _ in steps if h is not None and k0 >= h), ("", ""))
        fe = next(((pr, c) for _, pr, c, n in steps if set(n) & EDIT), ("", ""))
        rows.append(dict(run=rd.name, id=tid, group=grp, resolved=int(bool(r["resolved"])), steps=len(steps),
                         first_prompt=steps[0][1], prompt_at_hunk=after[0], completion_at_hunk=after[1],
                         last_prompt=steps[-1][1], total_completion=sum(comp), median_completion=st.median(comp),
                         long_steps=sum(c >= 300 for c in comp), long_tokens=sum(c for c in comp if c >= 300),
                         edit_prompt=fe[0], edit_completion=fe[1]))
with open(sys.argv[2], "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "runs")
