"""Build the request prefixes for the replay probe (hypotheses in HYPOTHESES.md, plan in the 2026-10-25 session).

usage: .venv/bin/python -I build_replay_prefixes.py TASKS_JSONL TASKS_CSV OUT.jsonl RUN_DIR [RUN_DIR ...]
TASKS_CSV has `id` and `group` columns (single_turn_tasks.csv). For every (task, control run) the trace is cut right
after the step whose `read_file` result completes the first whole gold hunk (as in the @@ headers), provided
no edit_file/write_file call happened up to that step and every step up to it has exactly one tool call. The output
line holds the request the harness would send at the next step, in OpenAI form (system with the ADK identity line,
user task message, one assistant tool call + tool message per recorded step), the 9 tool schemas, the cut index and the
prompt-token count vLLM recorded for the next step (`recorded_prompt_tokens`), and group / hunk-seen flags.

Fidelity gate (CPU): our token count of the rendered prefix (native Gemma 4 rendering inside one model turn, "format B",
train_data/render.py) minus the recorded prompt tokens must be constant. The gate is printed for the cuts and for
a sample of other steps of the same traces; a spread above a few tokens means the replay is not the harness's request.
The gold patch is used for the cut point only.
"""
import collections
import json
import os
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "train_data"))
import re  # noqa: E402
import render as R  # noqa: E402

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def gold_hunks(patch):
    """{file: [(old_start, old_len)]} for the files the gold patch modifies (same as thunder/single_turn_common.py,
    repeated here because that module needs swegemma and this script runs in the plain .venv)."""
    out, cur, old = {}, None, None
    for ln in patch.split("\n"):
        if ln.startswith("--- "):
            old = ln[4:].strip()
        elif ln.startswith("+++ "):
            cur = None if old == "/dev/null" else ln[4:].strip().removeprefix("b/")
            if cur:
                out.setdefault(cur, [])
        else:
            m = HUNK.match(ln)
            if m and cur:
                out[cur].append((int(m.group(1)), int(m.group(2)) if m.group(2) is not None else 1))
    return out

EDIT = {"edit_file", "write_file"}


def norm(p):
    p = str(p).strip().strip("\"'")
    for pre in ("/workspace/", "./"):
        if p.startswith(pre):
            p = p[len(pre):]
    return p


def decode_obs(raw):
    """The trace stores tool results as JSON with ASCII escapes (\\u2500); the model was shown the characters.
    Re-serialising with ensure_ascii=False gives the token counts vLLM recorded (checked: exact -30 offset)."""
    try:
        return json.dumps(json.loads(raw), ensure_ascii=False)
    except Exception:
        return raw


def load_turns(trace):
    """-> system, user, turns, ptoks; turns = agent steps with a tool call and an observation, as check_gate.load_trace.
    Returns multi=True when a step has more than one tool call."""
    steps = trace["steps"]
    system, user = steps[0]["message"], steps[1]["message"]
    turns, multi = [], False
    for s in steps[2:]:
        if s.get("source") != "agent" or not s.get("tool_calls") or "observation" not in s:
            continue
        if len(s["tool_calls"]) != 1:
            multi = True
        tc = s["tool_calls"][0]
        turns.append(dict(tool=tc["function_name"], args=tc["arguments"], raw_obs=decode_obs(s["observation"]["content"]),
                          ptoks=(s.get("metrics") or {}).get("prompt_tokens"), elapsed=s["extra"].get("elapsed_s")))
    return system, user, turns, multi


def openai_messages(system, user, turns, n):
    m = [{"role": "system", "content": system.strip() + "\n\n" + R.IDENTITY}, {"role": "user", "content": user}]
    for k in range(n):
        t = turns[k]
        cid = f"call_{k}"
        m.append({"role": "assistant", "content": "", "tool_calls": [
            {"id": cid, "type": "function", "function": {"name": t["tool"], "arguments": json.dumps(t["args"])}}]})
        m.append({"role": "tool", "tool_call_id": cid, "content": t["raw_obs"]})
    return m


def native_messages(system, user, turns, n):
    """The same history as the QAT server renders it (train_data/check_format.py, format B)."""
    m = [{"role": "system", "content": system.strip() + "\n\n" + R.IDENTITY}, {"role": "user", "content": user}]
    for k in range(n):
        t = turns[k]
        m.append({"role": "assistant", "content": "", "tool_calls": [
            {"id": f"call_{k}", "type": "function", "function": {"name": t["tool"], "arguments": t["args"]}}],
            "tool_responses": [{"name": t["tool"], "response": t["raw_obs"]}]})
    return m


def our_tokens(system, user, turns, n):
    return R.n_tokens(R.render_b(native_messages(system, user, turns, n), add_generation_prompt=True))


def main():
    tasks_path, csv_path, out_path, *run_dirs = sys.argv[1:]
    import csv
    groups = {r["id"]: r["group"] for r in csv.DictReader(open(csv_path, encoding="utf-8"))}
    gold = {}
    for line in open(tasks_path, encoding="utf-8"):
        t = json.loads(line)
        if t["instance_id"] in groups:
            gold[t["instance_id"]] = gold_hunks(t["patch"])

    excl = collections.Counter()
    rows, gate, gate_other = [], [], []
    rng = random.Random(0)
    for rd in map(Path, run_dirs):
        for tid, grp in groups.items():
            p = rd / "traces" / f"trace_{tid}.json"
            if not p.exists():
                excl[(grp, "no trace")] += 1
                continue
            system, user, turns, multi = load_turns(json.load(open(p, encoding="utf-8")))
            hunks = gold.get(tid, {})
            seen, cut, edited = {}, None, False
            for k, t in enumerate(turns):
                if t["tool"] in EDIT:
                    edited = True
                    break
                if t["tool"] == "read_file":
                    try:
                        o = json.loads(t["raw_obs"])
                    except Exception:
                        continue
                    if o.get("status") != "ok":
                        continue
                    f = norm(o.get("filepath", ""))
                    s, e = int(o.get("start_line", 1)), int(o.get("end_line", 1))
                    seen.setdefault(f, set()).update(range(s, e + 1))
                    if any(all(x in seen.get(hf, set()) for x in range(a, a + max(b, 1))) for hf, hs in hunks.items() for a, b in hs):
                        cut = k
                        break
            if cut is None:
                excl[(grp, "edit before hunk" if edited else "hunk never read")] += 1
                continue
            if multi:
                # a step with several tool calls anywhere in the trace makes the turn list unreliable
                excl[(grp, "multi-call step")] += 1
                continue
            n = cut + 1                       # history = turns 0..cut, the probed step is the next one
            pt = [x["ptoks"] or 0 for x in turns[:n + 1]]
            if any(b < a for a, b in zip(pt, pt[1:])):
                # the prompt shrank before the cut: the harness compacted the history, so the request is not reproducible
                excl[(grp, "context compacted before the cut")] += 1
                continue
            rec = turns[n]["ptoks"] if n < len(turns) else None
            mine = our_tokens(system, user, turns, n)
            if rec:
                gate.append((mine - rec, n))
            rows.append(dict(id=tid, run=rd.name, group=grp, cut_turn=cut, n_history_turns=n,
                             recorded_prompt_tokens=rec, our_tokens=mine, gold_hunk_seen=1,
                             messages=openai_messages(system, user, turns, n)))
            # gate sample: a few other steps of the same trace
            idx = [k for k in range(1, len(turns)) if turns[k]["ptoks"]]
            first_drop = next((j for j in range(1, len(turns)) if (turns[j]["ptoks"] or 0) < (turns[j - 1]["ptoks"] or 0)), len(turns))
            idx = [k for k in idx if k < first_drop]
            for k in rng.sample(idx, min(2, len(idx))):
                gate_other.append((our_tokens(system, user, turns, k) - turns[k]["ptoks"], k))

    with open(out_path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"prefixes written: {len(rows)} -> {out_path}")
    by = collections.Counter(r["group"] for r in rows)
    print("  by group:", dict(by))
    print("  excluded:", {f"{g}: {why}": c for (g, why), c in sorted(excl.items())})
    for name, g in (("cuts", gate), ("other steps", gate_other)):
        if not g:
            continue
        d = [x for x, _ in g]
        ks = [k for _, k in g]
        mx, my = st.mean(ks), st.mean(d)
        var = sum((k - mx) ** 2 for k in ks)
        slope = sum((k - mx) * (x - my) for k, x in zip(ks, d)) / var if var else 0.0
        print(f"  fidelity gate, {name}: n={len(d)} (ours - recorded) min/median/max = {min(d)}/{st.median(d)}/{max(d)}, "
              f"stdev {st.pstdev(d):.1f}, slope per turn {slope:+.2f}")
    print("  prompt tokens at the cut: median", st.median(r["our_tokens"] for r in rows),
          "max", max(r["our_tokens"] for r in rows))


if __name__ == "__main__":
    main()
