"""Build the fixed development task set (stratified by repo and patch size).

Writes dev_set.json. Deterministic: re-running gives the same IDs. Do not change
SEED/DEV_SIZE after runs have been logged, or results stop being comparable.
"""
import json
import random
from collections import defaultdict
from pathlib import Path

TASKS = Path("data/competitions/gemma-4-developer-agent/tasks.jsonl")
SEED = 20261001
ALLOC = {"fastapi/fastapi": 15, "Textualize/rich": 11, "psf/requests": 4}  # httpx has 1 task: held out
TIERS = 3  # patch-size terciles within each repo


def size(task):
    """Non-test churn of the gold patch (+/- lines), used only to stratify."""
    return sum(1 for l in task["patch"].splitlines()
               if l[:1] in "+-" and not l.startswith(("+++", "---")))


rows = [json.loads(l) for l in TASKS.read_text().splitlines() if l.strip()]
by_repo = defaultdict(list)
for r in rows:
    by_repo[r["repo"]].append(r)

rng = random.Random(SEED)
dev = []
for repo, n in ALLOC.items():
    tasks = sorted(by_repo[repo], key=lambda t: (size(t), t["instance_id"]))
    buckets = [tasks[i * len(tasks) // TIERS:(i + 1) * len(tasks) // TIERS] for i in range(TIERS)]
    quota = [n // TIERS + (1 if i < n % TIERS else 0) for i in range(TIERS)]
    for b, q in zip(buckets, quota):
        dev += rng.sample(b, q)

dev_ids = sorted(t["instance_id"] for t in dev)
held_out = sorted(r["instance_id"] for r in rows if r["instance_id"] not in set(dev_ids))
out = {
    "seed": SEED,
    "alloc": ALLOC,
    "dev": dev_ids,
    "held_out": held_out,
}
Path("dev_set.json").write_text(json.dumps(out, indent=2) + "\n")

print(f"dev={len(dev_ids)} held_out={len(held_out)} total={len(rows)}")
bysz = {t["instance_id"]: size(t) for t in rows}
for repo in ALLOC:
    ids = [i for i in dev_ids if i.startswith(by_repo[repo][0]["instance_id"].rsplit("_", 1)[0])]
    print(repo, len(ids), "churn:", sorted(bysz[i] for i in ids))
