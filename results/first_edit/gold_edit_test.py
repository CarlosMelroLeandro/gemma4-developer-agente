"""Can the harness's edit_file logic express the gold patch? (no model involved)

usage: <harness python> -I gold_edit_test.py TASKS_JSONL NOEDIT_TASKS_CSV WORKDIR OUT_PREFIX
For the 36 never-edit and 35 always-edit tasks (NOEDIT_TASKS_CSV from noedit_tasks.py):
  1. extract the gold patch's files from the task snapshot (base commit);
  2. turn every hunk into an (old_string, new_string) pair, hunk text with its context lines and
     without the final newline, as a model would send it, and apply the pairs one after another
     with swegemma.edit.apply_replacement (the function behind edit_file);
  3. compare the result with the file produced by applying the gold diff with `patch`.
Also records, per hunk, features of the strings that matter for how a tool call is serialised:
double quotes, backslashes, colons, and a backslash followed by a quote.
This tests the edit logic only. It does not test whether the model emits a call that survives
parsing (that needs the model).
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

from swegemma.edit import apply_replacement

tasks_path, groups_csv, work, out = sys.argv[1:5]
work = Path(work)
SNAP = Path("/mnt/solaris/Kaggle/Google-Gemma4/data/competitions/gemma-4-developer-agent/snapshots")

groups = {r["id"]: r["task_group"] for r in csv.DictReader(open(groups_csv, encoding="utf-8"))}


def split_patch(patch):
    """-> {file: (diff_text, [hunks])}, hunk = (old_lines, new_lines); existing files only."""
    out, cur, old_name = {}, None, None
    lines = patch.split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("--- "):
            old_name = ln[4:].strip()
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if nxt.startswith("+++ ") and old_name != "/dev/null":
                name = nxt[4:].strip().removeprefix("b/")
                cur = out.setdefault(name, ["", []])
                cur[0] += ln + "\n" + nxt + "\n"
                i += 2
                continue
            cur = None
        elif cur is not None and ln.startswith("@@"):
            cur[0] += ln + "\n"
            cur[1].append(([], []))
        elif cur is not None and cur[1] and ln[:1] in (" ", "-", "+", "\\"):
            cur[0] += ln + "\n"
            if ln[:1] == " ":
                cur[1][-1][0].append(ln[1:])
                cur[1][-1][1].append(ln[1:])
            elif ln[:1] == "-":
                cur[1][-1][0].append(ln[1:])
            elif ln[:1] == "+":
                cur[1][-1][1].append(ln[1:])
        i += 1
    return {k: (v[0], v[1]) for k, v in out.items()}


rows, trows = [], []
for line in open(tasks_path, encoding="utf-8"):
    t = json.loads(line)
    tid = t["instance_id"]
    if tid not in groups:
        continue
    files = split_patch(t["patch"])
    if not files:
        continue
    d = work / tid
    d.mkdir(parents=True, exist_ok=True)
    members = ["./" + f for f in files]
    r = subprocess.run(["tar", "-xzf", str(SNAP / f"{tid}.tgz"), "-C", str(d), *members],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(tid, "tar failed:", r.stderr[:200])
        continue
    ok_files = equal_files = 0
    n_h = n_ok = 0
    for f, (diff, hunks) in files.items():
        path = d / f
        content = path.read_text(encoding="utf-8", errors="replace")
        ref = d / ("ref_" + f.replace("/", "__"))
        ref.write_text(content, encoding="utf-8")
        p = subprocess.run(["patch", "-s", "-p1", str(ref), "-i", "-"], input=diff,
                           capture_output=True, text=True)
        gold_text = ref.read_text(encoding="utf-8") if p.returncode == 0 else None
        cur = content
        all_ok = True
        for k, (old_l, new_l) in enumerate(hunks, 1):
            old_s, new_s = "\n".join(old_l), "\n".join(new_l)
            n_h += 1
            status, strat, err = "ok", "", ""
            try:
                res = apply_replacement(cur, old_s, new_s, filepath=f)
                cur, strat = res.new_content, res.strategy
                n_ok += 1
            except Exception as e:  # noqa: BLE001
                status, err = "error", str(e)[:100]
                all_ok = False
            both = old_s + "\n" + new_s
            rows.append(dict(id=tid, task_group=groups[tid], file=f, hunk=k, status=status,
                             strategy=strat, error=err, old_lines=len(old_l), new_lines=len(new_l),
                             has_dquote=int('"' in both), has_backslash=int("\\" in both),
                             has_colon=int(":" in both), has_bs_quote=int('\\"' in both)))
        ok_files += all_ok
        equal_files += int(all_ok and gold_text is not None and cur == gold_text)
    trows.append(dict(id=tid, task_group=groups[tid], files=len(files), files_all_hunks_ok=ok_files,
                      files_equal_gold=equal_files, hunks=n_h, hunks_ok=n_ok))

with open(out + "_hunks.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
with open(out + "_tasks.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(trows[0]))
    w.writeheader()
    w.writerows(trows)
print(len(trows), "tasks,", len(rows), "hunks")
