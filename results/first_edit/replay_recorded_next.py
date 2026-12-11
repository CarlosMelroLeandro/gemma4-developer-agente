"""What the control agent really did at the step the replay probes (validity check for condition C1).

usage: python -I replay_recorded_next.py PREFIXES.jsonl
For each prefix, the recorded step after the cut: kind of its tool call, and whether an edit happens within the next 5 steps.
Run from results/ (reads runnable97/rN/<run>/traces).
"""
import collections
import json
import sys

EDIT = {"edit_file", "write_file"}


def kind(name, a):
    if name != "run_command":
        return name
    c = (a.get("command") or "").strip()
    w = c.split()[0] if c.split() else ""
    if "<<" in c and "/tmp" in c:
        return "run:script_to_tmp"
    if w in ("grep", "rg", "egrep"):
        return "run:grep"
    if w in ("find", "ls", "tree"):
        return "run:find_ls"
    if w in ("cat", "head", "tail", "sed", "nl", "awk"):
        return "run:cat_sed"
    if "pytest" in c or w in ("python", "python3"):
        return "run:python_pytest"
    return "run:other"


pref = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
real, after = collections.defaultdict(collections.Counter), collections.defaultdict(list)
for p in pref:
    rd = f"runnable97/{p['run'].split('_')[-1]}/{p['run']}"
    t = json.load(open(f"{rd}/traces/trace_{p['id']}.json", encoding="utf-8"))
    turns = [s for s in t["steps"][2:] if s.get("source") == "agent" and s.get("tool_calls") and "observation" in s]
    n = p["n_history_turns"]
    if n < len(turns):
        tc = turns[n]["tool_calls"][0]
        real[p["group"]][kind(tc["function_name"], tc["arguments"])] += 1
        after[p["group"]].append(any(x["tool_calls"][0]["function_name"] in EDIT for x in turns[n:n + 5]))
for g in ("never", "always"):
    n = sum(real[g].values())
    print(g, f"recorded next step (n={n}):", {k: round(v / n, 2) for k, v in real[g].most_common()},
          "| edit within the next 5 steps:", round(sum(after[g]) / len(after[g]), 2))
