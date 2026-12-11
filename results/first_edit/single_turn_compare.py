"""Paired-by-task comparison of the three single-turn conditions (A oracle window, B agent context, C agent context + thinking).

usage: python -I single_turn_compare.py A.csv B.csv C.csv
Each CSV is a single_turn_analysis.py per-task table. Mean pass@1 per group, and bootstrap (tasks resampled,
10000 draws, seed 0) 95 % intervals of the mean paired difference.
"""
import csv
import random
import sys

random.seed(0)
tabs = {}
for name, path in zip("ABC", sys.argv[1:4]):
    tabs[name] = {r["id"]: (r["group"], float(r["pass1"])) for r in csv.DictReader(open(path, encoding="utf-8"))}
ids = sorted(set.intersection(*[set(t) for t in tabs.values()]))


def boot(xs, k=10000):
    ms = sorted(sum(random.choice(xs) for _ in xs) / len(xs) for _ in range(k))
    return ms[int(0.025 * k)], ms[int(0.975 * k)]


for g in ("never", "always"):
    s = [i for i in ids if tabs["A"][i][0] == g]
    print(f"{g} ({len(s)} tasks): mean pass@1 " + ", ".join(f"{n} {sum(tabs[n][i][1] for i in s) / len(s):.3f}" for n in "ABC"))
    for a, b in (("A", "B"), ("B", "C"), ("A", "C")):
        d = [tabs[b][i][1] - tabs[a][i][1] for i in s]
        lo, hi = boot(d)
        print(f"  {b} - {a}: {sum(d) / len(d):+.3f} (95% CI {lo:+.3f}..{hi:+.3f}); tasks better {sum(x > 0 for x in d)}, worse {sum(x < 0 for x in d)}, same {sum(x == 0 for x in d)}")
