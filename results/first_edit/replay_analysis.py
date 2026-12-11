"""Analysis of the replay probe (thunder/replay_probe.py + single_turn_verify.py).

usage: python -I replay_analysis.py PREFIXES.jsonl DIR
DIR holds gen_c1.jsonl, gen_c2.jsonl, gen_c3.jsonl and verify_c1.jsonl, verify_c2.jsonl, verify_c3.jsonl
(a missing condition is skipped). C4 (nudge to edit with a python snippet through run_command, snippet executed on a scratch copy)
is compared with B, C2 and C3 as well. The reference B (single-turn, same code, thinking off) is read from
single_turn_ctx/gen_nothink_ctx.jsonl + verify_nothink_ctx.jsonl, restricted to the same (task, control run) pairs.

Prints, per group (never-edit / always-edit tasks):
  C1  action mix of the first tool call at the decision point, edit share, well-formed share, truncated share,
      and whether the vLLM prompt-token count equals the recorded one (fidelity on the server)
  C1, C2, C3  samples that make an edit, edits that apply, pass@1 (resolved / samples), tasks with at least one pass
  paired by task (bootstrap over tasks, 10 000 draws, seed 0) C2 - B, C3 - B, C2 - C3 with the labels fixed before
  the run: "near B" = CI contains 0 and |diff| < 0.10; "much lower" = CI excludes 0 and diff <= -0.10; else "unclear".
  C1 edit share: "mostly exploration" < 25 %, "edits often" >= 50 %.
Rules for C4 (fixed before the C4 run, on the never-edit group; P(patch) = share of samples whose command changed a file):
  shell route works     P(patch) >= 0.50 and (C4 - C2 CI above 0 with diff >= +0.10, or C4 - B "near")
  partial               P(patch) between 0.30 and 0.50, or the pass@1 gain over C2 is "unclear"
  does not help         P(patch) <= 0.30 (C2 had 0.22), or C4 - C2 "near" with C4 below C3
Rule for C5 (fixed before the C5 run, see C5_DECISION_RULES.md; edit through run_command with a heredoc with a quoted
delimiter and raw triple-quoted strings), on the never-edit group: build the route if P(patch) >= 0.60 and C5 - C2 >= +0.10
with the CI above 0; otherwise the tool-call routes are exhausted as a lever. The same quantities are printed for the rich-only
subset of each group ("rich only"), as information, not as the rule.
"""
import collections
import json
import random
import sys
from pathlib import Path

random.seed(0)
HERE = Path(__file__).resolve().parent
prefixes = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
D = Path(sys.argv[2])
pairs = {(p["id"], p["run"]) for p in prefixes}
group_of = {p["id"]: p["group"] for p in prefixes}


def jl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8")] if Path(path).exists() else []


def resolved_samples(ver):
    out = set()
    for v in ver:
        if v["resolved"]:
            for s in v["samples"]:
                out.add((v["id"], s))
    return out


def per_task(rows, res):
    """task -> mean over its samples of 'the sample resolved'"""
    d = collections.defaultdict(list)
    for r in rows:
        d[r["id"]].append(int((r["id"], r["sample"]) in res))
    return {t: sum(v) / len(v) for t, v in d.items()}


def boot(xs, k=10000):
    ms = sorted(sum(random.choice(xs) for _ in xs) / len(xs) for _ in range(k))
    return ms[int(0.025 * k)], ms[int(0.975 * k)]


def label(diffs):
    m = sum(diffs) / len(diffs)
    lo, hi = boot(diffs)
    if lo <= 0 <= hi and abs(m) < 0.10:
        tag = "near"
    elif hi < 0 and m <= -0.10:
        tag = "much lower"
    elif lo > 0 and m >= 0.10:
        tag = "much higher"
    else:
        tag = "unclear"
    return m, lo, hi, tag


# reference B, restricted to the same (task, run) pairs
bg = [r for r in jl(HERE / "single_turn_ctx" / "gen_nothink_ctx.jsonl") if (r["id"], r["run"]) in pairs]
bres = resolved_samples(jl(HERE / "single_turn_ctx" / "verify_nothink_ctx.jsonl"))
B = per_task(bg, bres)

conds = {}
for c in ("c1", "c2", "c3", "c4", "c5"):
    g, v = jl(D / f"gen_{c}.jsonl"), jl(D / f"verify_{c}.jsonl")
    if g:
        conds[c] = (g, resolved_samples(v))

for grp in ("never", "always"):
    print(f"\n===== {grp}-edit tasks =====")
    ntask = len({p["id"] for p in prefixes if p["group"] == grp})
    print(f"prefixes {sum(p['group'] == grp for p in prefixes)} from {ntask} tasks")
    if "c1" in conds:
        g = [r for r in conds["c1"][0] if r["group"] == grp]
        kinds = collections.Counter(r["kind"] for r in g)
        n = len(g)
        edit = sum(r["kind"] in ("edit_file", "write_file") for r in g)
        print(f"C1 ({n} samples): " + ", ".join(f"{k} {v / n:.0%}" for k, v in kinds.most_common()))
        print(f"   edit share {edit / n:.0%} -> " + ("mostly exploration" if edit / n < 0.25 else "edits often" if edit / n >= 0.5 else "in between")
              + f"; malformed {sum(not r['well_formed'] for r in g) / n:.0%}; hit the token limit {sum(r['finish'] == 'length' for r in g) / n:.0%}")
        byp = collections.defaultdict(list)
        for r in g:
            byp[(r["id"], r["run"])].append(r["kind"] in ("edit_file", "write_file"))
        print(f"   prefixes where at least one of the samples edits: {sum(any(v) for v in byp.values())}/{len(byp)}")
        pt = [(r["prompt_tokens"], r["recorded_prompt_tokens"]) for r in g if r["prompt_tokens"] and r["recorded_prompt_tokens"]]
        if pt:
            offs = collections.Counter(a - b for a, b in pt)
            print(f"   server prompt tokens minus recorded: {dict(offs.most_common(4))} (a constant offset means the replayed request is the harness's; "
                  f"-29/-30 is the static-prefix difference seen in the local gate)")
    for c in ("c1", "c2", "c3", "c4", "c5"):
        if c not in conds:
            continue
        g = [r for r in conds[c][0] if r["group"] == grp]
        if not g:
            continue
        res = conds[c][1]
        n = len(g)
        ed = [r for r in g if r["patch"]]
        print(f"{c.upper()}: samples {n}; with a patch {len(ed) / n:.0%}; applied cleanly {sum(r['applied'] > 0 for r in g) / n:.0%}; "
              f"pass@1 {sum((r['id'], r['sample']) in res for r in g) / n:.3f}; "
              f"tasks with a pass {len({r['id'] for r in g if (r['id'], r['sample']) in res})}/{len({r['id'] for r in g})}")
        if c == "c2":
            print(f"   edit_file emitted {sum(r['kind'] == 'edit_file' for r in g) / n:.0%}, well formed {sum(r['kind'] == 'edit_file' and r['well_formed'] for r in g) / n:.0%}, "
                  f"text instead {sum(r['kind'] == 'text' for r in g) / n:.0%}, other tool {sum(r['kind'] not in ('edit_file', 'text', 'empty') for r in g) / n:.0%}")
        if c in ("c4", "c5"):
            runs = [r for r in g if r["kind"].startswith("run:")]
            print(f"   run_command emitted {len(runs) / n:.0%}; its command changed a file {sum(r['applied'] > 0 for r in runs) / n:.0%} of all samples; "
                  f"command failed {sum(r['error'].startswith('exit') for r in runs) / n:.0%}; blocked {sum(r['error'] == 'blocked command' for r in runs) / n:.0%}; "
                  f"edit_file instead {sum(r['kind'] == 'edit_file' for r in g) / n:.0%}; other kinds {sum(r['kind'] in ('read_file', 'text', 'empty') for r in g) / n:.0%}")
        if c == "c3":
            print(f"   text blocks {sum(r['kind'] == 'text' for r in g) / n:.0%}, tool call instead {sum(r['kind'] not in ('text', 'empty') for r in g) / n:.0%}")
    bt = {t: v for t, v in B.items() if group_of.get(t) == grp}
    if bt:
        print(f"B (same contexts, single turn): pass@1 {sum(bt.values()) / len(bt):.3f} per task over {len(bt)} tasks")

    tabs = {c: {t: v for t, v in per_task([r for r in conds[c][0] if r["group"] == grp], conds[c][1]).items()} for c in conds if c != "c1"}
    comps = [("c2", "B"), ("c3", "B"), ("c2", "c3"), ("c4", "B"), ("c4", "c2"), ("c4", "c3"), ("c5", "B"), ("c5", "c2"), ("c5", "c4"), ("c5", "c3")]
    for a, b in comps:
        ta = tabs.get(a)
        tb = B if b == "B" else tabs.get(b)
        if not ta or not tb:
            continue
        ts = [t for t in ta if t in tb and group_of.get(t) == grp]
        if not ts:
            continue
        d = [ta[t] - tb[t] for t in ts]
        m, lo, hi, tag = label(d)
        print(f"{a.upper()} - {b.upper() if b != 'B' else 'B'}: {m:+.3f} (CI {lo:+.3f}..{hi:+.3f}, {len(ts)} tasks) -> {tag}")


# ---- rich-only subset (information only) ----
for grp in ("never", "always"):
    print(f"\n===== {grp}-edit tasks, rich only =====")
    for c in conds:
        g = [r for r in conds[c][0] if r["group"] == grp and r["id"].startswith("rich_")]
        if not g:
            continue
        res = conds[c][1]
        n = len(g)
        print(f"{c.upper()}: samples {n}; with a patch {sum(bool(r['patch']) for r in g) / n:.0%}; pass@1 "
              f"{sum((r['id'], r['sample']) in res for r in g) / n:.3f}; tasks with a pass "
              f"{len({r['id'] for r in g if (r['id'], r['sample']) in res})}/{len({r['id'] for r in g})}")
    tabs_r = {c: per_task([r for r in conds[c][0] if r["group"] == grp and r["id"].startswith("rich_")], conds[c][1]) for c in conds if c != "c1"}
    for x, y in (("c5", "c2"), ("c5", "c4"), ("c4", "c2")):
        tx, ty = tabs_r.get(x), tabs_r.get(y)
        if not tx or not ty:
            continue
        ts = [t for t in tx if t in ty]
        if ts:
            d = [tx[t] - ty[t] for t in ts]
            m, lo, hi, tag = label(d)
            print(f"{x.upper()} - {y.upper()}: {m:+.3f} (CI {lo:+.3f}..{hi:+.3f}, {len(ts)} tasks) -> {tag}")
