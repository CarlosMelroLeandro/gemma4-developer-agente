"""Generate NoteBooks/baseline_dev.ipynb from the official starter notebook.

Reuses the starter's install (cell 2) and vLLM (cell 8) cells verbatim; adds
parameters, validation, a resumable per-task evaluation loop and a summary.
"""
import base64
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

# Usage: python3 make_baseline_notebook.py                      -> NoteBooks/baseline_dev.ipynb (submission read from a Kaggle input)
#        python3 make_baseline_notebook.py submissions/<name>   -> NoteBooks/run_<name>.ipynb (submission embedded in the notebook)
_args = [a for a in sys.argv[1:] if not a.startswith("--")]
EMBED = Path(_args[0]).resolve() if _args else None
# Optional presets: --only=id1,id2 (run just these tasks), --name=RUN_NAME, --conc=N (CONCURRENCY), --full (SMOKE = False)
_opt = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "1") for a in sys.argv[1:] if a.startswith("--"))
ONLY = _opt["only"].split(",") if "only" in _opt else None
if _opt.get("tasks") == "runnable":   # all tasks of tasks.jsonl that the local sandbox can run (not env-blocked)
    _scan = json.loads(Path("results/env_blocked_scan.json").read_text())
    ONLY = sorted(k for k, v in _scan.items() if not v["blocked"])

def _patch_vllm_cell(t):
    # wheelhouse v31 removed swegemma.models.discovery.validate_single_declared_model; build the registry as thunder/evalrun.py does
    t = t.replace("from swegemma.models.discovery import validate_single_declared_model\n", "from adk_submission import ModelRegistry\nfrom adk_submission.resolvers.generation import install_litellm_reasoning_patch\nfrom google.adk.models.lite_llm import LiteLlm\n")
    t = t.replace("declared_model = validate_single_declared_model(AGENT_DIR)\n", "declared_model = TARGET_MODEL_NAME\n")
    i = t.index("models = server_instance.create_model_registry(")
    return t[:i] + '''install_litellm_reasoning_patch()
models = ModelRegistry()
_alias = {TARGET_MODEL_NAME: str(MODEL_PATH)}
for _n in adapters.adapters:
    _alias[_n] = _n
    _alias[f'adapter:{_n}'] = _n
for _k, _v in _alias.items():
    models.register(_k, LiteLlm(model=f'openai/{_v}', api_base=server_instance.base_url, api_key=INFERENCE_API_KEY))
'''

starter = json.loads(Path("NoteBooks/getting-started-gemma-4-developer-agent.ipynb").read_text())
src = lambda i: "".join(starter["cells"][i]["source"])
vllm_cell = _patch_vllm_cell(src(8))

# The wheelhouse is built for CPython 3.12 (9 of 41 wheels are cp312-only). On a newer Kaggle image (3.13+) the
# starter's `pip install` aborts on the first of them. Install only the wheels this interpreter supports, list the
# rest, and warn when the image does not provide them (vLLM startup then decides whether it matters).
_OLD_INSTALL = """subprocess.run(
    [sys.executable, '-m', 'pip', 'install', '-q', '--no-deps', '--force-reinstall', *wheels],
    check=True,
)"""
_NEW_INSTALL = """try:
    from packaging.tags import sys_tags
    from packaging.utils import parse_wheel_filename
except ImportError:
    from pip._vendor.packaging.tags import sys_tags
    from pip._vendor.packaging.utils import parse_wheel_filename
_supported = set(sys_tags())
try:
    from packaging.version import Version
except ImportError:
    from pip._vendor.packaging.version import Version
# cp313 builds of the cp312-only wheels, from an extra dataset (see kaggle_datasets/gemma4-wheels-cp313). The
# competition's own wheels/ folder also holds cp313 wheels (e.g. pydantic_core 2.46.4): never take those.
_extra = sorted({w for pat in ('/kaggle/input/*/*.whl', '/kaggle/input/*/*/*.whl', '/kaggle/input/*/*/*/*.whl',
                               '/kaggle/input/*/*/*/*/*.whl')
                 for w in glob.glob(pat) if 'cp313' in os.path.basename(w) and '/competitions/' not in w})
# Keep, per distribution, only the newest wheel this interpreter can use (the wheelhouse may hold two versions of
# the same package, e.g. adk_submission 0.2.11 and 0.2.12); everything unusable is reported as skipped.
_best, _unusable = {}, []
for _w in wheels + _extra:
    _fn = Path(_w).name
    try:
        _n, _v, _b, _tags = parse_wheel_filename(_fn)
        _usable = any(t in _supported for t in _tags)
    except Exception:
        _n, _v, _b, _usable = _fn, Version('0'), (), True
    if not _usable:
        _unusable.append((_n, _w))
        continue
    if _n not in _best or (_v, _b) > _best[_n][0]:
        _best[_n] = ((_v, _b), _w)
_ok = [v[1] for v in _best.values()]
_skipped = [w for n, w in _unusable if n not in _best]
print(f'Python {sys.version.split()[0]}: {len(_ok)} wheels to install, {len(_skipped)} skipped; '
      f'{len(_extra)} cp313 wheels found in other inputs' + (' (attach the gemma4-wheels-cp313 dataset!)' if not _extra else ''))
print('  key versions:', sorted(Path(w).name.rsplit('-', 3)[0] for w in _ok
                                if Path(w).name.startswith(('adk_submission', 'adk_eval_core', 'swegemma', 'vllm', 'pydantic_core'))))
subprocess.run(
    [sys.executable, '-m', 'pip', 'install', '-q', '--no-deps', '--force-reinstall', *_ok],
    check=True,
)
import importlib.metadata as _md
for _w in _skipped:
    _dist = Path(_w).name.split('-')[0]
    try:
        print(f'  skipped {Path(_w).name}: image has {_dist} {_md.version(_dist)}')
    except _md.PackageNotFoundError:
        print(f'  WARNING skipped {Path(_w).name}: {_dist} is NOT installed in this image')
# What vLLM still needs and this image lacks (the server would fail on the first one)
try:
    from packaging.requirements import Requirement
except ImportError:
    from pip._vendor.packaging.requirements import Requirement
_missing = []
for _r in (_md.requires('vllm') or []):
    _req = Requirement(_r)
    if _req.marker is not None and not _req.marker.evaluate({'extra': ''}):
        continue
    try:
        _md.version(_req.name)
    except _md.PackageNotFoundError:
        _missing.append(_req.name)
print('vLLM requirements missing from this image:', sorted(set(_missing)) or 'none')
# vLLM's compiled kernels are tied to one torch version: a different torch gives "undefined symbol" in vllm._C
for _r in (_md.requires('vllm') or []):
    _req = Requirement(_r)
    if _req.name in ('torch', 'torchvision', 'torchaudio'):
        try:
            _have = _md.version(_req.name)
        except _md.PackageNotFoundError:
            _have = None
        _fine = _have is not None and _req.specifier.contains(_have, prereleases=True)
        print(f'{_req.name} {_have} (vllm needs {_req.specifier})', '(ok)' if _fine else '<-- MISMATCH: vllm._C will not import')
_gpu = subprocess.run(['nvidia-smi', '--query-gpu=name,driver_version', '--format=csv,noheader'],
                      capture_output=True, text=True)
print('GPU:', _gpu.stdout.strip().replace(chr(10), ' | ') or _gpu.stderr.strip()[:120])
# pydantic needs the exact pydantic-core it was built with (the 3.13 image had a mismatch: SystemError at import)
for _r in (_md.requires('pydantic') or []):
    _req = Requirement(_r)
    if _req.name.replace('_', '-') == 'pydantic-core' and (_req.marker is None or _req.marker.evaluate({'extra': ''})):
        _have = _md.version('pydantic-core')
        _ok_core = _req.specifier.contains(_have, prereleases=True)
        print(f'pydantic {_md.version("pydantic")} needs pydantic-core {_req.specifier}; installed {_have}',
              '(ok)' if _ok_core else '<-- MISMATCH, restart the session after installing the matching wheel')"""
_install_cell = src(2)
assert _OLD_INSTALL in _install_cell, "starter install cell changed; update _OLD_INSTALL"
_OLD_MKDIR = "tmp_whl.mkdir(parents=True, exist_ok=True)"
assert _OLD_MKDIR in _install_cell, "starter install cell changed; update _OLD_MKDIR"
# start from an empty /tmp/wheelhouse: links left by an earlier run (another wheelhouse version) break pip
install_cell = (_install_cell.replace(_OLD_INSTALL, _NEW_INSTALL)
                .replace(_OLD_MKDIR, "shutil.rmtree(tmp_whl, ignore_errors=True)\n" + _OLD_MKDIR))
dev = json.loads(Path("dev_set.json").read_text())
scan = json.loads(Path("results/env_blocked_scan.json").read_text())
blocked_dev = sorted(i for i in dev["dev"] if scan[i]["blocked"])


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip().splitlines(True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(True)}



if EMBED:
    RUN_NAME = EMBED.name
    SUBMISSION_SRC = "/kaggle/working/embedded_submission"
    SMOKE = "False" if ("full" in _opt or ONLY) else "True"   # default to the cheap 2-task check
    OUT = Path("NoteBooks") / (f"run_{EMBED.name}_{_opt['name']}.ipynb" if "name" in _opt else f"run_{EMBED.name}.ipynb")
    if "name" in _opt:
        RUN_NAME = _opt["name"]
else:
    RUN_NAME = "baseline_sample_asis"
    SUBMISSION_SRC = "/kaggle/input/competitions/gemma-4-developer-agent/sample_submission"
    SMOKE = "False"
    OUT = Path("NoteBooks/baseline_dev.ipynb")

params = f'''
# ---- Parameters (edit these between runs) ----
RUN_NAME = "{RUN_NAME}"
# Where the submission under test lives. Baseline = the unmodified sample shipped with the competition.
# For another submission, attach it as a dataset/input and point to its directory.
SUBMISSION_SRC = "{SUBMISSION_SRC}"
# None = use the submission's own eval_config.yaml. A dict overrides it, e.g. to give the
# baseline the same budgets as v1_prompts so that only the prompts differ.
EVAL_OVERRIDE = None
# EVAL_OVERRIDE = dict(timeout_seconds=300, max_tool_calls=60, max_time_minutes=30, max_turns=200)
SMOKE = {SMOKE}          # True: only the first 2 dev tasks (cheap check that everything runs)
# Tasks run in parallel on the same vLLM server. 1 = sequential (as in all runs so far); 3 is a reasonable start.
# Per-task time budgets are wall-clock, so higher values can make slow tasks hit them sooner.
CONCURRENCY = {int(_opt.get('conc', 3))}
MAX_WALL_HOURS = 8.0   # stop starting new tasks after this long (results so far are kept)
# None = whole dev set. A list of ids runs only those (e.g. the tasks that failed in the previous run).
ONLY_IDS = {ONLY!r}
# ONLY_IDS = ["rich_3105", "rich_3130", "rich_3180", "rich_3718"]

# Fixed dev set (from dev_set.json, seed {dev["seed"]}); do not edit.
DEV_IDS = {json.dumps(dev["dev"])}

# Dev tasks whose tests import `inline_snapshot`, which is not installed in the sandbox (heuristic scan,
# results/env_blocked_scan.json). pytest cannot collect them, so they cannot resolve whatever the agent does.
BLOCKED_IDS = {json.dumps(blocked_dev)}
'''

setup = '''
from swegemma.models import load_tasks

DATA_DIR = Path('/kaggle/input/competitions/gemma-4-developer-agent')
WORKING_DIR = Path('/kaggle/working')
RESULTS_DIR = WORKING_DIR / 'results' / RUN_NAME
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

AGENT_DIR = WORKING_DIR / 'submission_under_test'
if AGENT_DIR.exists():
    shutil.rmtree(AGENT_DIR)
shutil.copytree(SUBMISSION_SRC, AGENT_DIR)   # copied unchanged, nothing is rewritten

TASKS_PATH = DATA_DIR / 'tasks.jsonl'
all_tasks = {t.instance_id: t for t in load_tasks(TASKS_PATH)}
missing = [i for i in DEV_IDS if i not in all_tasks]
assert not missing, f'dev ids not in tasks.jsonl: {missing}'
tasks = [all_tasks[i] for i in DEV_IDS]
if SMOKE:
    tasks = tasks[:2]
if ONLY_IDS:
    assert all(i in all_tasks for i in ONLY_IDS), 'unknown id in ONLY_IDS'
    tasks = [all_tasks[i] for i in ONLY_IDS]
print(f'Run {RUN_NAME!r}: {len(tasks)} tasks, submission from {SUBMISSION_SRC}')
'''

validate = '''
try:
    from adk_submission.discovery import validate_directory
except ImportError:   # wheelhouse v31 (swegemma 0.2.11 / adk_submission 0.2.13) dropped it
    validate_directory = None
from swegemma.config import build_submission_limits

limits, gen_constraints = build_submission_limits()
if validate_directory is not None:
    sub = validate_directory(AGENT_DIR, limits)
    print(f'Submission valid: {len(sub.all_files)} files')
else:
    print('validate_directory not available in this wheelhouse; skipped (the submission is embedded and hash-checked)')
'''

evaluate = '''
import asyncio, concurrent.futures, json, time
import pandas as pd
import yaml
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps._configs import EventsCompactionConfig
from swegemma.config import EvalConfig
from swegemma.evaluate import Evaluator


def run_sync(fn, *args, **kwargs):
    """Run an async function from a notebook, with or without a running loop."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is not None and loop.is_running():
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(lambda: asyncio.run(fn(*args, **kwargs))).result()
    return asyncio.run(fn(*args, **kwargs))


raw = yaml.safe_load((AGENT_DIR / 'eval_config.yaml').read_text(encoding='utf-8'))
ev = dict(raw.get('evaluation', raw))
if EVAL_OVERRIDE:
    ev.update(EVAL_OVERRIDE)
print('Effective budgets:', ev)
(RESULTS_DIR / 'run_config.json').write_text(json.dumps(
    dict(run_name=RUN_NAME, submission_src=str(SUBMISSION_SRC), budgets=ev, smoke=SMOKE,
         n_tasks=len(tasks)), indent=2))

turns_raw = ev.get('max_turns', ev.get('max_llm_calls'))
eval_config = EvalConfig(
    tasks_path=TASKS_PATH,
    snapshots_dir=DATA_DIR / 'snapshots',
    results_dir=RESULTS_DIR,
    submission_dir=AGENT_DIR,
    models=models,
    sandbox='subprocess',
    timeout_seconds=int(ev.get('timeout_seconds', 300)),
    max_time_minutes=float(ev.get('max_time_minutes', 60.0)),
    max_tool_calls=int(ev.get('max_tool_calls', 100)),
    max_turns=int(turns_raw) if turns_raw is not None else None,
    limits=limits,
    generation_constraints=gen_constraints,
    adapter_manifest=adapters,
    context_cache_config=ContextCacheConfig(min_tokens=2048, ttl_seconds=1800, cache_intervals=10),
    events_compaction_config=EventsCompactionConfig(
        compaction_interval=@@COMPACTION@@, overlap_size=2, token_threshold=14336, event_retention_size=5),
    graph_dir=str(DATA_DIR / 'graphs'),
    embeddings_dir=str(DATA_DIR / 'embeddings'),
    wheels_dir=DATA_DIR / 'wheels',
    verbose=False,
)
evaluator = Evaluator(eval_config)

# Resumable: one JSON line per finished task; re-running the cell skips finished ids.
# Tasks run CONCURRENCY at a time on the same vLLM server (same pattern as Evaluator.evaluate_all).
LOG = RESULTS_DIR / 'task_results.jsonl'
done = {json.loads(l)['id'] for l in LOG.read_text().splitlines() if l.strip()} if LOG.exists() else set()
t0 = time.time()


async def run_one(sem, idx, task):
    async with sem:
        if (time.time() - t0) / 3600 > MAX_WALL_HOURS:
            print(f'Wall-clock cap of {MAX_WALL_HOURS} h reached; skipping {task.instance_id}')
            return
        print(f'[{idx}/{len(tasks)}] start {task.instance_id} ({task.repo})')
        rec = dict(id=task.instance_id, repo=task.repo)
        try:
            r = await evaluator.evaluate_task(task=task, task_index=idx, total_tasks=len(tasks))
            rec.update(resolved=bool(r.resolved), exit_code=r.test_exit_code, tool_calls=r.tool_calls,
                       duration_s=round(r.duration_seconds, 1), patch_chars=len(r.agent_patch or ''),
                       error=getattr(r, 'error_message', None) or getattr(r, 'error', None),
                       patch=r.agent_patch or '', test_output=(r.test_output or '')[-4000:])
        except Exception as e:  # one crashing task must not lose the run
            rec.update(resolved=False, error=f'{type(e).__name__}: {e}', patch='', patch_chars=0)
        with LOG.open('a') as f:  # single event loop: appends do not interleave
            f.write(json.dumps(rec) + '\\n')
        print(f"  <- {task.instance_id} resolved={rec['resolved']} patch_chars={rec['patch_chars']} "
              f"tool_calls={rec.get('tool_calls')} err={str(rec.get('error'))[:120]}")


async def run_all():
    sem = asyncio.Semaphore(max(1, CONCURRENCY))
    await asyncio.gather(*(run_one(sem, i, t) for i, t in enumerate(tasks, start=1)
                           if t.instance_id not in done))

print(f'Running {len(tasks) - len(done & {t.instance_id for t in tasks})} tasks, {CONCURRENCY} at a time')
run_sync(run_all)
'''

summary = '''
import json, shutil
import pandas as pd

rows = [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]
df = pd.DataFrame(rows).drop(columns=['patch', 'test_output'], errors='ignore')
n_run, n_planned = len(df), len(tasks)
summary = dict(run_name=RUN_NAME, tasks_planned=n_planned, tasks_run=n_run,
               resolved=int(df.resolved.sum()),
               resolution_rate_on_run=round(float(df.resolved.mean()), 4) if n_run else None,
               resolved_runnable=int(df[~df.id.isin(BLOCKED_IDS)].resolved.sum()),
               runnable_tasks_run=int((~df.id.isin(BLOCKED_IDS)).sum()),
               blocked_tasks_run=int(df.id.isin(BLOCKED_IDS).sum()),
               empty_patches=int((df.patch_chars == 0).sum()),
               errors=int(df.error.notna().sum()),
               by_repo=df.groupby('repo').resolved.agg(['sum', 'count']).to_dict('index'),
               mean_tool_calls=round(float(df.tool_calls.mean()), 1) if 'tool_calls' in df else None,
               mean_duration_s=round(float(df.duration_s.mean()), 1) if 'duration_s' in df else None)
(RESULTS_DIR / 'summary.json').write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
display(df)
shutil.make_archive(str(WORKING_DIR / f'results_{RUN_NAME}'), 'zip', RESULTS_DIR)
print('Download /kaggle/working/results_%s.zip and log the run in results/runs.md' % RUN_NAME)
'''

analysis = '''
# Error analysis, printed in full so it survives in the saved notebook version
# (/kaggle/working is deleted when the session ends: use "Save Version" > "Save & Run All" and/or download the zip).
import re

def _files(diff):
    return sorted(set(re.findall(r'^\\+\\+\\+ b/(\\S+)', diff or '', flags=re.M)))

def _tool_summary(step):
    out = []
    for tc in step.get('tool_calls') or []:
        a = tc.get('arguments') or {}
        arg = a.get('command') or a.get('path') or a.get('file_path') or a.get('symbol') or json.dumps(a)
        out.append(f"{tc.get('function_name')}({str(arg).strip().splitlines()[0][:110] if str(arg).strip() else ''})")
    return out

def analyse(rec):
    tid = rec['id']
    task = all_tasks[tid]
    lines = [f"## {tid}  resolved={rec['resolved']}  exit={rec.get('exit_code')}  calls={rec.get('tool_calls')}  "
             f"time={rec.get('duration_s')}s  patch_chars={rec.get('patch_chars')}  blocked_env={tid in BLOCKED_IDS}"]
    if rec.get('error'):
        lines.append(f"ERROR: {str(rec['error'])[:300]}")
    gold_files, agent_files = _files(task.patch), _files(rec.get('patch'))
    lines.append(f"files gold={gold_files}  agent={agent_files}  overlap={sorted(set(gold_files) & set(agent_files))}")
    # trace: call sequence, first edit, repro, longest stall
    tp = RESULTS_DIR / 'traces' / f'trace_{tid}.json'
    if tp.exists():
        steps = json.loads(tp.read_text())['steps']
        seq, first_edit, n_edits, stall = [], None, 0, (0, None)
        for s in steps:
            if s.get('source') != 'agent':
                continue
            ts = _tool_summary(s)
            for t in ts:
                seq.append((s['step_id'], t))
                if t.startswith(('edit_file', 'write_file')):
                    n_edits += 1
                    first_edit = first_edit or len(seq)
            el = (s.get('extra') or {}).get('elapsed_s')
            if el is None:
                for tc in s.get('tool_calls') or []:
                    el = max(el or 0, (tc.get('extra') or {}).get('elapsed_s') or 0) or el
            if el and el > stall[0]:
                stall = (round(el), s['step_id'])
        lines.append(f"trace: {len(seq)} tool calls, first edit at call #{first_edit}, edits={n_edits}, longest step {stall[0]}s (step {stall[1]})")
        lines.append('calls: ' + ' | '.join(f"{t}" for _, t in seq))
        last = [s for s in steps if s.get('source') == 'agent' and s.get('message')]
        if last:
            lines.append('last agent message: ' + last[-1]['message'][-600:].replace('\\n', ' '))
    else:
        lines.append('(no trace file)')
    lg = RESULTS_DIR / 'logs' / f'{tid}.log'
    if lg.exists() and (not rec['resolved']) and rec.get('error'):
        lines.append('log tail: ' + lg.read_text(errors='replace')[-1200:])
    to = rec.get('test_output') or ''
    failed = re.findall(r'^(?:FAILED|ERROR) .*$', to, flags=re.M)[:8]
    lines.append('failing tests: ' + (' ; '.join(failed) if failed else '(none parsed)'))
    lines.append('test output tail:\\n' + to[-1500:])
    lines.append('--- GOLD PATCH ---\\n' + task.patch[:3500])
    lines.append('--- AGENT PATCH ---\\n' + (rec.get('patch') or '(empty)')[:3500])
    return '\\n'.join(lines)

rows = [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]
report = '\\n\\n'.join(analyse(r) for r in rows if not r['resolved'])
(RESULTS_DIR / f'analysis_{RUN_NAME}.md').write_text(report)
shutil.make_archive(str(WORKING_DIR / f'results_{RUN_NAME}'), 'zip', RESULTS_DIR)
print(report)
'''


def build_embed_cell(root):
    """Zip a submission directory and return a cell that unpacks it (with an integrity check)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(root.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(root).as_posix())
    raw = buf.getvalue()
    blob = base64.b64encode(raw).decode()
    n_files = sum(1 for f in root.rglob("*") if f.is_file())
    return code(f'''
# Submission "{root.name}" embedded in this notebook ({n_files} files, {len(raw)} bytes zipped).
import base64, hashlib, io, shutil, zipfile
from pathlib import Path

_EMBEDDED_SHA256 = "{hashlib.sha256(raw).hexdigest()}"
_EMBEDDED_B64 = "{blob}"

_raw = base64.b64decode(_EMBEDDED_B64)
assert hashlib.sha256(_raw).hexdigest() == _EMBEDDED_SHA256, "embedded submission is corrupted"
_dst = Path(SUBMISSION_SRC)
if _dst.exists():
    shutil.rmtree(_dst)
_dst.mkdir(parents=True)
with zipfile.ZipFile(io.BytesIO(_raw)) as _zf:
    _zf.extractall(_dst)
print("Unpacked", sum(1 for f in _dst.rglob("*") if f.is_file()), "files to", _dst)
''')

cells = [
    md(f"""
# {"Submission " + EMBED.name if EMBED else "Baseline"} on the fixed dev set ({len(dev["dev"])} tasks)
Runs a submission directory on the tasks in `dev_set.json` and records per-task results.
Generated by `make_baseline_notebook.py` from the official starter notebook; edit the generator, not this file.

1. Set the parameters in the next cell (`RUN_NAME`, `SUBMISSION_SRC`, `EVAL_OVERRIDE`).
2. First run with `SMOKE = True` to check that everything works, then run the full dev set.
3. Download `results_<RUN_NAME>.zip` and log the run in `results/runs.md`.

Needs: the competition data, the wheelhouse dataset, the Gemma 4 model input and a GPU session with internet off.
"""),
    code(params),
    *([md("## 0. Embedded submission"), build_embed_cell(EMBED)] if EMBED else []),
    md("## 1. Environment (starter notebook cell; the wheel install skips wheels the Python version cannot use)"),
    code(install_cell),
    md("## 2. Data and submission under test"),
    code(setup),
    md("## 3. Validate the submission"),
    code(validate),
    md("## 4. Start vLLM (starter notebook cell, unchanged)"),
    code(vllm_cell),
    md("## 5. Evaluate (resumable)"),
    code(evaluate.replace('@@COMPACTION@@', str(int(_opt.get('compaction', 5))))),
    md("## 6. Summary"),
    code(summary),
    md("## 7. Error analysis (failed tasks: gold vs agent patch, test output, tool-call sequence)"),
    code(analysis),
]
nb = {"cells": cells, "metadata": {"kaggle": starter["metadata"]["kaggle"],
                                   "kernelspec": starter["metadata"]["kernelspec"],
                                   "language_info": starter["metadata"]["language_info"]},
      "nbformat": 4, "nbformat_minor": 5}
OUT.write_text(json.dumps(nb, indent=1) + "\n")
print("wrote", OUT, "with", len(cells), "cells")
