"""Shared helpers for the single-turn generation test (hypotheses 1 and 2 of results/first_edit/HYPOTHESES.md).

The test asks the model, with no agent loop, to write the fix for a task when it is shown the
relevant code. The relevant code is the windows around the gold hunks (oracle localisation: the
gold patch is used here for analysis only, never in the agent). A patch is built from the model's
SEARCH/REPLACE blocks with swegemma.edit.apply_replacement (the function behind edit_file).
"""
import difflib
import re
import subprocess
from pathlib import Path

from swegemma.edit import apply_replacement

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
BLOCK = re.compile(
    r"(?ms)^[ \t]*(?P<path>[^\n<>=]+?)[ \t]*\n[ \t]*<{5,9} SEARCH[ \t]*\n(?P<old>.*?)\n?[ \t]*={5,9}[ \t]*\n(?P<new>.*?)\n?[ \t]*>{5,9} REPLACE")

SYSTEM = ("You are an expert software engineer. You are given a GitHub issue and excerpts of the "
          "files that need to change. Reply with the edits that fix the issue and nothing else.")

FORMAT = """Reply with one or more edit blocks, in exactly this format:

path/to/file.py
<<<<<<< SEARCH
exact lines currently in the file
=======
the lines that should replace them
>>>>>>> REPLACE

Rules: the SEARCH text must match the file exactly (indentation included) and be unique in the file;
include a few unchanged lines around the change; do not edit tests; do not add line numbers; no explanation."""


def gold_hunks(patch):
    """-> {file: [(old_start, old_len)]} for files the gold patch modifies (new files are skipped)."""
    out, cur, old = {}, None, None
    for ln in patch.split("\n"):
        if ln.startswith("--- "):
            old = ln[4:].strip()
        elif ln.startswith("+++ "):
            cur = None if old == "/dev/null" else ln[4:].strip().removeprefix("b/")
            if cur:
                out.setdefault(cur, [])
        else:
            m = HUNK.match(ln)
            if m and cur:
                out[cur].append((int(m.group(1)), int(m.group(2)) if m.group(2) is not None else 1))
    return out


def extract_files(snapshots_dir, tid, files, dest):
    """Unpack the given files of the task snapshot (base commit) into dest."""
    dest.mkdir(parents=True, exist_ok=True)
    snap = next(p for p in (Path(snapshots_dir) / f"{tid}.tgz", Path(snapshots_dir) / f"{tid}.tar.gz") if p.exists())
    r = subprocess.run(["tar", "-xzf", str(snap), "-C", str(dest), *["./" + f for f in files]],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"tar failed for {tid}: {r.stderr[:200]}")


def windows(n_lines, hunks, margin):
    spans = sorted((max(1, a - margin), min(n_lines, a + max(b, 1) - 1 + margin)) for a, b in hunks)
    merged = []
    for s, e in spans:
        if merged and s <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    return merged


def build_prompt(problem, workdir, hunks_by_file, margin=40, max_chars=40000):
    """User message: the issue, then the excerpts around the gold hunks; shrinks the margin if too long."""
    for m in (margin, 25, 15, 8):
        parts = []
        for f, hunks in hunks_by_file.items():
            lines = (workdir / f).read_text(encoding="utf-8", errors="replace").split("\n")
            for s, e in windows(len(lines), hunks, m):
                parts.append(f"File: {f} (lines {s}-{e} of {len(lines)})\n```\n" + "\n".join(lines[s - 1:e]) + "\n```")
        text = f"Issue:\n{problem[:6000]}\n\nRelevant code:\n\n" + "\n\n".join(parts) + "\n\n" + FORMAT
        if len(text) <= max_chars:
            break
    return text


def parse_blocks(text):
    return [(m["path"].strip().strip("`"), m["old"], m["new"]) for m in BLOCK.finditer(text)]


def make_patch(workdir, blocks):
    """Apply the blocks in order and return (patch text, number of blocks applied, first error)."""
    cur, applied, err = {}, 0, ""
    for f, old, new in blocks:
        p = workdir / f
        if f not in cur:
            if not p.exists():
                err = err or f"no such file {f}"
                continue
            cur[f] = p.read_text(encoding="utf-8", errors="replace")
        try:
            cur[f] = apply_replacement(cur[f], old, new, filepath=f).new_content
            applied += 1
        except Exception as e:  # noqa: BLE001
            err = err or f"{f}: {str(e)[:120]}"
    out = []
    for f, new in cur.items():
        old = (workdir / f).read_text(encoding="utf-8", errors="replace")
        if new == old:
            continue
        diff = list(difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{f}", f"b/{f}"))
        diff = [d if d.endswith("\n") else d + "\n\\ No newline at end of file\n" for d in diff]
        out.append(f"diff --git a/{f} b/{f}\n" + "".join(diff))
    return "".join(out), applied, err
