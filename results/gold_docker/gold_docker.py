"""Verify the gold patch of each task in the official Docker sandbox (Phase 2 only, no model).

usage: .venv-harness/bin/python -I results/gold_docker/gold_docker.py --out OUT.jsonl [--ids a,b] [--concurrency 2]
Adapted from thunder/single_turn_verify.py (--gold) with sandbox='docker'. Needs image swebench-sandbox:latest
built from data/.../docker/Dockerfile.public (context must also hold imp.py, telnetlib.py and wheels/).
Resumable: ids already in OUT are skipped.
"""
import argparse
import asyncio
import json
import time
from pathlib import Path

from adk_submission import ModelRegistry
from swegemma.config import EvalConfig, build_submission_limits
from adk_eval_core.tracing import SessionTrace
from swegemma.evaluate import Evaluator
from swegemma.models import load_tasks

ROOT = Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--ids", default="")
ap.add_argument("--concurrency", type=int, default=2)
ap.add_argument("--data", default=str(ROOT / "data/competitions/gemma-4-developer-agent"))
ap.add_argument("--image", default="swebench-sandbox:latest")
ap.add_argument("--wheels", default="")
ap.add_argument("--sub", default=str(ROOT / "submissions/v7_think1k"))
a = ap.parse_args()

DATA = Path(a.data)
tasks = {t.instance_id: t for t in load_tasks(DATA / "tasks.jsonl")}
limits, gen = build_submission_limits()
cfg = EvalConfig(tasks_path=DATA / "tasks.jsonl", snapshots_dir=DATA / "snapshots",
                 results_dir=ROOT / "results/gold_docker/_work", submission_dir=Path(a.sub),
                 models=ModelRegistry(), sandbox="docker", timeout_seconds=300, max_time_minutes=60.0,
                 max_tool_calls=100, limits=limits, generation_constraints=gen,
                 graph_dir=str(DATA / "graphs"), embeddings_dir=str(DATA / "embeddings"),
                 wheels_dir=Path(a.wheels) if a.wheels else DATA / "wheels", image=a.image, verbose=False)
cfg.results_dir.mkdir(parents=True, exist_ok=True)


class PatchOnly(Evaluator):
    patch_by_task: dict = {}

    async def _run_agent_sandbox(self, task, snapshot_path, task_index, total_tasks, **kw):
        return self.patch_by_task[task.instance_id], None, SessionTrace()


ev = PatchOnly(cfg)
out = Path(a.out)
done = {json.loads(l)["id"] for l in out.read_text().splitlines() if l.strip()} if out.exists() else set()
want = [i for i in a.ids.split(",") if i] or list(tasks)
todo = [i for i in want if i not in done]


async def one(sem, tid):
    async with sem:
        ev.patch_by_task[tid] = tasks[tid].patch
        t0 = time.time()
        try:
            r = await ev.evaluate_task(task=tasks[tid], task_index=1, total_tasks=1)
            rec = dict(resolved=bool(r.resolved), exit_code=r.test_exit_code, error=r.error or "",
                       test_tail=(r.test_output or "")[-1500:])
        except Exception as e:  # noqa: BLE001
            rec = dict(resolved=False, exit_code=None, error=f"{type(e).__name__}: {e}", test_tail="")
        rec.update(id=tid, secs=round(time.time() - t0, 1))
        with out.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"<- {tid} resolved={rec['resolved']} exit={rec['exit_code']} {rec['secs']}s {rec['error'][:80]}", flush=True)


async def main():
    sem = asyncio.Semaphore(a.concurrency)
    await asyncio.gather(*(one(sem, t) for t in todo))

asyncio.run(main())
