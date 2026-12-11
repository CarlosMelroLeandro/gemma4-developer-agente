"""Did the harness budget_warning appear, and did the agent edit after it? (V15_DECISION_RULES.md)

usage: python -I budget_warning_check.py <result dir with traces/ and task_results.jsonl> [--max-calls N]
Counts a budget call as any tool call except submit_patch and get_status (they are free). A run "sees" the warning if any
tool observation contains the text budget_warning. An "edit" is edit_file/write_file or a run_command that rewrites a
non-/tmp file (sed -i, write_text, heredoc to a path). Groups come from noedit_tasks.csv.
"""
import csv, json, re, sys
from pathlib import Path

d = Path(sys.argv[1]).expanduser()
HERE = Path(__file__).resolve().parent
grp = {r["id"]: r["task_group"] for r in csv.DictReader(open(HERE / "noedit_tasks.csv", encoding="utf-8"))}
SKIP = {"submit_patch", "get_status"}
EDITCMD = re.compile(r"sed -i|write_text|open\(.*['\"]w|cat\s*>\s*(?!/tmp)|tee |PYEOF")
res = {json.loads(l)["id"]: json.loads(l) for l in open(d / "task_results.jsonl")}
stats = {}
for tid, r in res.items():
    g = grp.get(tid, "other")
    t = json.load(open(d / "traces" / f"trace_{tid}.json"))
    n = 0; warn_at = None; edits = []
    for s in t["steps"]:
        if s.get("source") != "agent":
            continue
        obs = json.dumps(s.get("observation", ""))
        for tc in s.get("tool_calls") or []:
            f = tc["function_name"]
            if f in SKIP:
                continue
            n += 1
            a = tc.get("arguments", {})
            if f in ("edit_file", "write_file") or (f == "run_command" and EDITCMD.search(a.get("command", "")) and not a.get("command", "").lstrip().startswith(("cat > /tmp", "python3 /tmp"))):
                edits.append(n)
        if warn_at is None and "budget_warning" in obs:
            warn_at = n
    st = stats.setdefault(g, dict(runs=0, calls=0, warned=0, edit_after=0, edit_before=0, edit_none=0, resolved=0, resolved_warned=0, ended_by_calls=0))
    st["runs"] += 1; st["calls"] += n; st["resolved"] += bool(r["resolved"])
    if warn_at is not None:
        st["warned"] += 1; st["resolved_warned"] += bool(r["resolved"])
        if any(e > warn_at for e in edits) and not any(e <= warn_at for e in edits):
            st["edit_after"] += 1
    if edits and (warn_at is None or edits[0] <= (warn_at or 0)):
        st["edit_before"] += 1
    if not edits:
        st["edit_none"] += 1
    if "tool call" in (r.get("error") or "").lower() or "budget" in (r.get("error") or "").lower():
        st["ended_by_calls"] += 1
for g, st in sorted(stats.items()):
    print(f"{g:7s} runs={st['runs']:3d} mean_calls={st['calls']/st['runs']:.1f} saw_warning={st['warned']} "
          f"first_edit_only_after_warning={st['edit_after']} first_edit_before_or_without_warning={st['edit_before']} "
          f"never_edit={st['edit_none']} resolved={st['resolved']} (of which saw warning {st['resolved_warned']}) "
          f"ended_by_call_cap={st['ended_by_calls']}")
