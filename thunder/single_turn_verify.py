"""Verify single-turn patches with the harness Phase 2 (hidden tests), subprocess sandbox. Run in venv-vllm on the instance.

usage: python single_turn_verify.py --gen gen.jsonl --out verify.jsonl [--gold] [--ids a,b] [--concurrency 3]
--gold verifies the gold patch of each task instead (control: which tasks this environment can resolve at all).
Identical patches of one task are verified once. Samples of one task run one after another.
"""
import argparse
import asyncio
import hashlib
import json
import time
from pathlib import Path

from adk_submission import ModelRegistry
from swegemma.config import EvalConfig, build_submission_limits
from adk_eval_core.tracing import SessionTrace
from swegemma.evaluate import Evaluator
from swegemma.models import load_tasks

ap = argparse.ArgumentParser()
ap.add_argument("--gen", default="")
ap.add_argument("--out", required=True)
ap.add_argument("--gold", action="store_true")
ap.add_argument("--ids", default="")
ap.add_argument("--concurrency", type=int, default=3)
ap.add_argument("--data", default="/home/ubuntu/data/competitions/gemma-4-developer-agent")
ap.add_argument("--sub", default="/home/ubuntu/proj/v7_think1k")
a = ap.parse_args()

DATA = Path(a.data)
alltasks = {t.instance_id: t for t in load_tasks(DATA / "tasks.jsonl")}
limits, gen = build_submission_limits()
cfg = EvalConfig(tasks_path=DATA / "tasks.jsonl", snapshots_dir=DATA / "snapshots",
                 results_dir=Path.home() / "results" / "single_turn_verify", submission_dir=Path(a.sub),
                 models=ModelRegistry(), sandbox="subprocess", timeout_seconds=300, max_time_minutes=60.0,
                 max_tool_calls=100, limits=limits, generation_constraints=gen,
                 graph_dir=str(DATA / "graphs"), embeddings_dir=str(DATA / "embeddings"),
                 wheels_dir=DATA / "wheels", verbose=False)
cfg.results_dir.mkdir(parents=True, exist_ok=True)


class PatchOnly(Evaluator):
    """Evaluator whose Phase 1 returns a fixed patch, so only Phase 2 (hidden tests) runs."""
    patch_by_task: dict = {}

    async def _run_agent_sandbox(self, task, snapshot_path, task_index, total_tasks, **kw):
        return self.patch_by_task[task.instance_id], None, SessionTrace()


ev = PatchOnly(cfg)
work = {}  # task id -> list of (sample ids, patch)
if a.gold:
    for tid, t in alltasks.items():
        work[tid] = [([0], t.patch)]
else:
    seen = {}
    for l in open(a.gen, encoding="utf-8"):
        r = json.loads(l)
        if not r["patch"]:
            continue
        h = hashlib.sha1(r["patch"].encode()).hexdigest()[:10]
        seen.setdefault(r["id"], {}).setdefault(h, ([], r["patch"]))[0].append(r["sample"])
    work = {tid: list(v.values()) for tid, v in seen.items()}
want = [i for i in a.ids.split(",") if i]
if want:
    work = {k: v for k, v in work.items() if k in want}
out = Path(a.out)
done = {(json.loads(l)["id"], json.loads(l)["patch_hash"]) for l in out.read_text().splitlines() if l.strip()} if out.exists() else set()


async def per_task(sem, tid, items):
    async with sem:
        for samples, patch in items:
            h = hashlib.sha1(patch.encode()).hexdigest()[:10]
            if (tid, h) in done:
                continue
            ev.patch_by_task[tid] = patch
            t0 = time.time()
            try:
                r = await ev.evaluate_task(task=alltasks[tid], task_index=1, total_tasks=1)
                rec = dict(resolved=bool(r.resolved), exit_code=r.test_exit_code, error=r.error or "",
                           test_tail=(r.test_output or "")[-1500:])
            except Exception as e:  # noqa: BLE001
                rec = dict(resolved=False, exit_code=None, error=f"{type(e).__name__}: {e}", test_tail="")
            rec.update(id=tid, patch_hash=h, samples=samples, secs=round(time.time() - t0, 1))
            with out.open("a") as f:
                f.write(json.dumps(rec) + "\n")
            print(f"<- {tid} {h} resolved={rec['resolved']} samples={len(samples)} {rec['secs']}s {rec['error'][:80]}", flush=True)


async def main():
    sem = asyncio.Semaphore(a.concurrency)
    await asyncio.gather(*(per_task(sem, tid, items) for tid, items in work.items()))

asyncio.run(main())
