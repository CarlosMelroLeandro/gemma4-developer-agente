"""Build, per task and control run, the code the agent itself had looked at before it gave up or edited.

usage: python -I build_agent_contexts.py TASKS_JSONL IDS_CSV OUT.jsonl RUN_DIR [RUN_DIR ...]
IDS_CSV has an `id` column (single_turn_tasks.csv). For each (task, run) the context is the
read_file results returned before the first edit_file/write_file call (all of them if the run
never edits), in order, skipping reads whose lines were all seen before, up to MAX_CHARS.
Output line: id, run, context (text blocks), files, reads, chars, edited, gold_hunk_seen
(a whole gold hunk, as in the @@ header, was covered by the reads), gold_file_seen.
The gold patch is used for analysis flags only; the context itself is the agent's own.
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "thunder"))
from single_turn_common import gold_hunks  # noqa: E402

MAX_CHARS = 24000
EDIT = {"edit_file", "write_file"}


def norm(p):
    p = str(p).strip().strip("\"'")
    for pre in ("/workspace/", "./"):
        if p.startswith(pre):
            p = p[len(pre):]
    return p


ids = [r["id"] for r in csv.DictReader(open(sys.argv[2], encoding="utf-8"))]
gold = {}
for line in open(sys.argv[1], encoding="utf-8"):
    t = json.loads(line)
    if t["instance_id"] in ids:
        gold[t["instance_id"]] = gold_hunks(t["patch"])

out = []
for rd in map(Path, sys.argv[4:]):
    for tid in ids:
        p = rd / "traces" / f"trace_{tid}.json"
        if not p.exists():
            continue
        tr = json.load(open(p, encoding="utf-8"))
        seen, blocks, chars, edited, nreads = {}, [], 0, False, 0
        for st in tr["steps"]:
            if st.get("source") != "agent":
                continue
            for tc in st.get("tool_calls") or []:
                if tc["function_name"] in EDIT:
                    edited = True
            if edited:
                break
            for tc in st.get("tool_calls") or []:
                if tc["function_name"] != "read_file":
                    continue
                try:
                    o = json.loads((st.get("observation") or {}).get("content", ""))
                except Exception:
                    continue
                if o.get("status") != "ok":
                    continue
                f = norm(o.get("filepath", ""))
                s, e = int(o.get("start_line", 1)), int(o.get("end_line", 1))
                nreads += 1
                new = set(range(s, e + 1)) - seen.setdefault(f, set())
                if not new:
                    continue
                seen[f] |= new
                block = f"File: {f} (lines {s}-{e} of {o.get('total_lines', '?')})\n```\n{o.get('content', '')}\n```"
                if chars + len(block) <= MAX_CHARS:
                    blocks.append(block)
                    chars += len(block)
        G = gold.get(tid, {})
        hunk_seen = any(all(x in seen.get(f, set()) for x in range(a, a + max(b, 1)))
                        for f, hs in G.items() for a, b in hs)
        out.append(dict(id=tid, run=rd.name, context="\n\n".join(blocks), files=sorted(seen), reads=nreads,
                        chars=chars, edited=int(edited), gold_hunk_seen=int(hunk_seen),
                        gold_file_seen=int(any(f in seen for f in G))))
with open(sys.argv[3], "w", encoding="utf-8") as f:
    for r in out:
        f.write(json.dumps(r) + "\n")
print(len(out), "contexts;", sum(r["gold_hunk_seen"] for r in out), "with a whole gold hunk seen;",
      sum(r["gold_file_seen"] for r in out), "with the gold file seen;", sum(not r["context"] for r in out), "empty")
