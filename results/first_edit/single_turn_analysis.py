"""Summarise the single-turn generation test (thunder/single_turn_gen.py + single_turn_verify.py).

usage: python single_turn_analysis.py GEN.jsonl VERIFY.jsonl OUT_TASKS.csv
Per task: samples, samples with a parsed block, samples whose patch applied, resolved samples
(a verified patch counts for every sample that produced it), pass@1 (resolved/samples), pass@k (any).
Then the same per group ('never' = control never edits the task in 3/3 runs, 'always' = edits in 3/3).
"""
import csv
import json
import sys
from collections import defaultdict

gen = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
ver = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
resolved = defaultdict(set)  # id -> sample ids whose patch resolved
for v in ver:
    if v["resolved"]:
        resolved[v["id"]] |= set(v["samples"])
tasks = defaultdict(list)
for r in gen:
    tasks[r["id"]].append(r)

rows = []
for tid, rs in sorted(tasks.items()):
    n = len(rs)
    rows.append(dict(id=tid, group=rs[0]["group"], samples=n,
                     parsed=sum(r["blocks"] > 0 for r in rs),
                     applied=sum(r["applied"] > 0 and bool(r["patch"]) for r in rs),
                     truncated=sum(r["finish"] != "stop" for r in rs),
                     resolved=len(resolved[tid]), pass1=round(len(resolved[tid]) / n, 3),
                     pass_k=int(bool(resolved[tid]))))
with open(sys.argv[3], "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

print("group tasks | samples parsed applied truncated | mean pass@1 | tasks with pass@k | tasks never solved")
for g in ("never", "always", "all"):
    s = [r for r in rows if g == "all" or r["group"] == g]
    ns = sum(r["samples"] for r in s)
    print(f"{g:6s} {len(s):3d} | {ns} {sum(r['parsed'] for r in s)} {sum(r['applied'] for r in s)} "
          f"{sum(r['truncated'] for r in s)} | {sum(r['resolved'] for r in s) / ns:.3f} | "
          f"{sum(r['pass_k'] for r in s)}/{len(s)} | {sum(1 for r in s if not r['pass_k'])}")

# stratification by what the agent had seen (only when the generation used agent contexts)
seen_rows = [r for r in gen if r.get("gold_hunk_seen") not in ("", None)]
if seen_rows:
    ok = defaultdict(lambda: [0, 0])
    res_by_sample = {(v["id"], s) for v in ver if v["resolved"] for s in v["samples"]}
    for r in seen_rows:
        k = (r["group"], "hunk seen" if r["gold_hunk_seen"] else "hunk not seen")
        ok[k][0] += 1
        ok[k][1] += (r["id"], r["sample"]) in res_by_sample
    print("group / agent context | samples | resolved samples | share")
    for k in sorted(ok):
        n, m = ok[k]
        print(f"{k[0]:6s} {k[1]:13s} | {n} | {m} | {m / n:.3f}")
