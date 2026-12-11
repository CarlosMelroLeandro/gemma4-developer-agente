"""Run the harness Evaluator on dev tasks against the local vLLM server (Thunder instance).

Usage: python evalrun.py --sub <submission_dir> --run <name> (--dev N | --ids a,b) [--concurrency 4] [--compaction 15]
Resumable: finished ids in results/<run>/task_results.jsonl are skipped.
"""
import argparse, asyncio, json, os, shutil, time
from pathlib import Path
import litellm, yaml
os.environ.setdefault('LOCAL_INFERENCE_URL', 'http://127.0.0.1:8000/v1')
litellm.drop_params = True
from adk_submission import discover_adapters
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps._configs import EventsCompactionConfig
from adk_submission import ModelRegistry
from adk_submission.resolvers.generation import install_litellm_reasoning_patch
from google.adk.models.lite_llm import LiteLlm
from swegemma.config import ALLOWED_ADAPTER_EXTENSIONS, EvalConfig, build_submission_limits
from swegemma.evaluate import Evaluator
from swegemma.models import load_tasks

ap = argparse.ArgumentParser()
ap.add_argument('--sub', required=True); ap.add_argument('--run', required=True)
ap.add_argument('--ids', default=''); ap.add_argument('--dev', type=int, default=0)
ap.add_argument('--concurrency', type=int, default=1)
ap.add_argument('--compaction', type=int, default=15)
a = ap.parse_args()

DATA = Path('/home/ubuntu/data/competitions/gemma-4-developer-agent')
OUT = Path('/home/ubuntu/results') / a.run; OUT.mkdir(parents=True, exist_ok=True)
AGENT = Path(a.sub).resolve()
alltasks = {t.instance_id: t for t in load_tasks(DATA / 'tasks.jsonl')}
dev = json.load(open('/home/ubuntu/proj/dev_set.json'))
dev_ids = dev['dev'] if isinstance(dev, dict) else dev
ids = [i for i in a.ids.split(',') if i] or dev_ids[:a.dev]
tasks = [alltasks[i] for i in ids]

raw = yaml.safe_load((AGENT / 'eval_config.yaml').read_text()); ev = dict(raw.get('evaluation', raw))
limits, gen = build_submission_limits()
adapters = discover_adapters(str(AGENT), adapter_extensions=ALLOWED_ADAPTER_EXTENSIONS)
MP = '/home/ubuntu/data/models/google/gemma-4/other/gemma-4-31b-it-qat-w4a16-ct/2'
install_litellm_reasoning_patch()
# vLLM serves the base model under its disk path and the adapters under their names
models = ModelRegistry()
al = {'gemma-4-31b-it-qat-w4a16-ct': MP}
for n in adapters.adapters: al[n] = n; al[f'adapter:{n}'] = n
for k, v in al.items():
    models.register(k, LiteLlm(model=f'openai/{v}', api_base='http://127.0.0.1:8000/v1', api_key='EMPTY'))
turns = ev.get('max_turns', ev.get('max_llm_calls'))
cfg = EvalConfig(
    tasks_path=DATA / 'tasks.jsonl', snapshots_dir=DATA / 'snapshots', results_dir=OUT,
    submission_dir=AGENT, models=models, sandbox='subprocess',
    timeout_seconds=int(ev.get('timeout_seconds', 300)),
    max_time_minutes=float(ev.get('max_time_minutes', 60.0)),
    max_tool_calls=int(ev.get('max_tool_calls', 100)),
    max_turns=int(turns) if turns is not None else None,
    limits=limits, generation_constraints=gen, adapter_manifest=adapters,
    context_cache_config=ContextCacheConfig(min_tokens=2048, ttl_seconds=1800, cache_intervals=10),
    events_compaction_config=EventsCompactionConfig(
        compaction_interval=a.compaction, overlap_size=2, token_threshold=14336, event_retention_size=5),
    graph_dir=str(DATA / 'graphs'), embeddings_dir=str(DATA / 'embeddings'),
    wheels_dir=DATA / 'wheels', verbose=False)
evaluator = Evaluator(cfg)
LOG = OUT / 'task_results.jsonl'
done = {json.loads(l)['id'] for l in LOG.read_text().splitlines() if l.strip()} if LOG.exists() else set()
print('budgets', ev, 'tasks', len(tasks), 'compaction', a.compaction, flush=True)

async def one(sem, i, t):
    async with sem:
        t0 = time.time(); rec = dict(id=t.instance_id, repo=t.repo)
        try:
            r = await evaluator.evaluate_task(task=t, task_index=i, total_tasks=len(tasks))
            rec.update(resolved=bool(r.resolved), exit_code=r.test_exit_code, tool_calls=r.tool_calls,
                       duration_s=round(r.duration_seconds, 1), patch_chars=len(r.agent_patch or ''),
                       error=getattr(r, 'error_message', None) or getattr(r, 'error', None),
                       patch=r.agent_patch or '', test_output=(r.test_output or '')[-3000:])
        except Exception as e:
            rec.update(resolved=False, error=f'{type(e).__name__}: {e}', patch='', patch_chars=0,
                       duration_s=round(time.time() - t0, 1))
        with LOG.open('a') as f: f.write(json.dumps(rec) + '\n')
        print(f"<- {t.instance_id} resolved={rec['resolved']} calls={rec.get('tool_calls')} "
              f"t={rec.get('duration_s')}s patch={rec['patch_chars']} err={str(rec.get('error'))[:100]}", flush=True)

async def main():
    sem = asyncio.Semaphore(max(1, a.concurrency))
    await asyncio.gather(*(one(sem, i, t) for i, t in enumerate(tasks, 1) if t.instance_id not in done))
asyncio.run(main())
print('SUMMARY', sum(json.loads(l)['resolved'] for l in LOG.read_text().splitlines()), '/', len(tasks), flush=True)
