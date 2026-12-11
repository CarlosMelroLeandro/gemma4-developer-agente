"""Time and call index of the first edit, per run, from ATIF traces.

usage: python -I first_edit.py OUT.csv RUN_DIR [RUN_DIR ...]
RUN_DIR holds task_results.jsonl and traces/trace_<id>.json.
"""
import csv
import json
import sys
from pathlib import Path

EDIT_TOOLS = {"edit_file", "write_file"}


def obs_ok(obs):
    try:
        return json.loads(obs["content"]).get("status") == "ok"
    except Exception:
        return False


def analyse(trace):
    """Return (calls_total, first_attempt, first_ok, last_elapsed)."""
    n = 0
    first_attempt = first_ok = None
    last = 0.0
    for s in trace["steps"]:
        if s.get("source") != "agent" or not s.get("tool_calls"):
            continue
        for tc in s["tool_calls"]:
            name = tc["function_name"]
            if name in ("submit_patch", "get_status"):
                continue  # not counted against the budget
            n += 1
            t = tc.get("extra", {}).get("elapsed_s", s.get("extra", {}).get("elapsed_s", 0.0))
            last = max(last, t)
            if name in EDIT_TOOLS:
                if first_attempt is None:
                    first_attempt = (n, t)
                if first_ok is None and obs_ok(s.get("observation") or {}):
                    first_ok = (n, t)
    return n, first_attempt, first_ok, last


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
        n, fa, fo, last = analyse(json.load(open(p, encoding="utf-8")))
        rows.append(dict(
            run=rd.name, id=tid, repo=r["repo"].split("/")[0], resolved=int(bool(r["resolved"])),
            duration_s=round(r.get("duration_s") or 0, 1), calls_total=n,
            patch_chars=r.get("patch_chars") or 0, error=int(bool(r.get("error"))),
            first_attempt_call=fa[0] if fa else "", first_attempt_s=round(fa[1], 1) if fa else "",
            first_ok_call=fo[0] if fo else "", first_ok_s=round(fo[1], 1) if fo else "",
            last_step_s=round(last, 1)))

with open(sys.argv[1], "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows")
