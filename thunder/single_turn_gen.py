"""Single-turn generation: k samples of the fix per task, no agent loop (run in venv-vllm, vLLM serving the QAT model).

usage: python single_turn_gen.py --groups noedit_tasks.csv --out gen.jsonl [--k 8] [--ids a,b] [--think]
Groups: CSV with id,task_group (results/first_edit/noedit_tasks.csv: 'never' = 36 tasks the control never edits,
'always' = 35 it always edits). Resumable by id. Writes one line per (task, sample).
"""
import argparse
import asyncio
import csv
import json
import tempfile
from pathlib import Path

from openai import AsyncOpenAI

from single_turn_common import FORMAT, SYSTEM, build_prompt, extract_files, gold_hunks, make_patch, parse_blocks

ap = argparse.ArgumentParser()
ap.add_argument("--groups", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--k", type=int, default=8)
ap.add_argument("--temperature", type=float, default=0.8)
ap.add_argument("--max-tokens", type=int, default=4096)
ap.add_argument("--ids", default="")
ap.add_argument("--think", action="store_true", help="enable thinking as the harness does (chat_template_kwargs + thinking_token_budget)")
ap.add_argument("--think-budget", type=int, default=1024)
ap.add_argument("--contexts", default="", help="JSONL from results/first_edit/build_agent_contexts.py: use the code the agent itself read instead of the oracle window")
ap.add_argument("--concurrency", type=int, default=6)
ap.add_argument("--data", default="/home/ubuntu/data/competitions/gemma-4-developer-agent")
ap.add_argument("--model", default="/home/ubuntu/data/models/google/gemma-4/other/gemma-4-31b-it-qat-w4a16-ct/2")
a = ap.parse_args()

DATA = Path(a.data)
groups = {r["id"]: r["task_group"] for r in csv.DictReader(open(a.groups, encoding="utf-8"))}
want = [i for i in a.ids.split(",") if i] or sorted(groups)
tasks = {}
for line in open(DATA / "tasks.jsonl", encoding="utf-8"):
    t = json.loads(line)
    if t["instance_id"] in want:
        tasks[t["instance_id"]] = t
out = Path(a.out)
done = {json.loads(l)["id"] for l in out.read_text().splitlines() if l.strip()} if out.exists() else set()
client = AsyncOpenAI(base_url="http://127.0.0.1:8000/v1", api_key="EMPTY", timeout=1800)


ctx_by_task = {}
if a.contexts:
    for l in open(a.contexts, encoding="utf-8"):
        c = json.loads(l)
        ctx_by_task.setdefault(c["id"], []).append(c)


async def sample(tid, t, wd, prompt, base, ctx=None):
    extra = ({"chat_template_kwargs": {"enable_thinking": True}, "thinking_token_budget": a.think_budget}
             if a.think else {})
    r = await client.chat.completions.create(
        model=a.model, n=a.k, temperature=a.temperature, top_p=0.95, max_tokens=a.max_tokens,
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        extra_body=extra)
    per = (r.usage.completion_tokens // max(1, len(r.choices))) if r.usage else 0
    rows = []
    for j, c in enumerate(r.choices):
        text = c.message.content or ""
        blocks = parse_blocks(text)
        patch, applied, err = make_patch(wd, blocks)
        reasoning = getattr(c.message, "reasoning_content", None) or getattr(c.message, "reasoning", None) or ""
        rows.append(dict(id=tid, group=groups[tid], sample=base + j, finish=c.finish_reason, blocks=len(blocks),
                         applied=applied, error=err, patch=patch, text=text[:8000], prompt_chars=len(prompt),
                         run=(ctx or {}).get("run", ""), gold_hunk_seen=(ctx or {}).get("gold_hunk_seen", ""),
                         gold_file_seen=(ctx or {}).get("gold_file_seen", ""),
                         reasoning_chars=len(reasoning), mean_completion_tokens=per))
    return rows


async def one(sem, tid, t):
    async with sem:
        hunks = gold_hunks(t["patch"])
        if not hunks:
            return
        rows = []
        with tempfile.TemporaryDirectory() as td:
            wd = Path(td)
            if not a.contexts:
                extract_files(DATA / "snapshots", tid, list(hunks), wd)
                prompt = build_prompt(t["problem_statement"], wd, hunks)
                rows = await sample(tid, t, wd, prompt, 0)
            else:
                # one prompt per control run: the issue, the code that run had read, the format
                ctxs = ctx_by_task.get(tid, [])
                allf = sorted({f for c in ctxs for f in c["files"]})
                if allf:
                    extract_files(DATA / "snapshots", tid, allf, wd)
                prompts = [f"Issue:\n{t['problem_statement'][:6000]}\n\nCode you have looked at:\n\n"
                           f"{c['context'] or '(no code was read)'}\n\n{FORMAT}" for c in ctxs]
                got = await asyncio.gather(*(sample(tid, t, wd, pr, i * 100, c)
                                             for i, (pr, c) in enumerate(zip(prompts, ctxs))))
                rows = [r for g in got for r in g]
        with out.open("a") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
        ok = sum(1 for x in rows if x["patch"])
        print(f"<- {tid} ({groups[tid]}) patches {ok}/{len(rows)}", flush=True)


async def main():
    sem = asyncio.Semaphore(a.concurrency)
    res = await asyncio.gather(*(one(sem, i, t) for i, t in tasks.items() if i not in done), return_exceptions=True)
    for tid, r in zip([i for i in tasks if i not in done], res):
        if isinstance(r, Exception):
            print(f"!! {tid} skipped: {type(r).__name__}: {str(r)[:150]}", flush=True)

asyncio.run(main())
