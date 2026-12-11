"""Can the C5 snippet form express the gold patch? (no model involved; CPU)

usage: python3 c5_form_check.py TASKS_JSONL NOEDIT_TASKS_CSV WORKDIR OUT.csv
For each gold hunk of the 71 never/always-edit tasks, write the snippet the C5 nudge asks for (heredoc with quoted
delimiter, old and new text in raw triple-quoted strings, assert that the old text is present), run it with python3 in a
scratch copy of the base-commit file, one hunk after another, and compare the final file with the file produced by
applying the gold diff with `patch`. A hunk fails the form if its text contains ''' or ends in an odd number of
backslashes (raw triple-quoted limits) or if the snippet does not reproduce the gold file. This measures the form only,
not whether the model emits it.
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

tasks_path, groups_csv, work, out = sys.argv[1:5]
work = Path(work)
SNAP = Path(__file__).resolve().parents[2] / "data/competitions/gemma-4-developer-agent/snapshots"
groups = {r["id"]: r["task_group"] for r in csv.DictReader(open(groups_csv, encoding="utf-8"))}


def split_patch(patch):
    out, cur = {}, None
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


def snippet(path, old, new):
    return ("python3 - <<'PYEOF'\nfrom pathlib import Path\n"
            f"p = Path('{path}')\ns = p.read_text()\nold = r'''{old}'''\nnew = r'''{new}'''\n"
            "assert old in s, 'old text not found'\np.write_text(s.replace(old, new, 1))\nPYEOF")


def bad_raw(t):
    n = len(t) - len(t.rstrip("\\"))
    return "'''" in t or n % 2 == 1


rows = []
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
    r = subprocess.run(["tar", "-xzf", str(SNAP / f"{tid}.tgz"), "-C", str(d), *["./" + f for f in files]],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(tid, "tar failed:", r.stderr[:120])
        continue
    for f, (diff, hunks) in files.items():
        path = d / f
        base = path.read_text(encoding="utf-8", errors="replace")
        ref = d / ("ref_" + f.replace("/", "__"))
        ref.write_text(base, encoding="utf-8")
        pr = subprocess.run(["patch", "-s", "-p1", str(ref), "-i", "-"], input=diff, capture_output=True, text=True)
        gold = ref.read_text(encoding="utf-8") if pr.returncode == 0 else None
        for k, (old_l, new_l) in enumerate(hunks, 1):
            old_s, new_s = "\n".join(old_l), "\n".join(new_l)
            raw_bad = bad_raw(old_s) or bad_raw(new_s)
            err = ""
            if not raw_bad:
                run = subprocess.run(["bash", "-c", snippet(f, old_s, new_s)], cwd=d, capture_output=True, text=True, timeout=20)
                if run.returncode != 0:
                    err = "snippet failed: " + run.stderr.strip()[-100:]
            rows.append(dict(id=tid, task_group=groups[tid], file=f, hunk=k, raw_string_unusable=int(raw_bad), snippet_error=err,
                             _last=int(k == len(hunks)), _gold_ok=int(gold is not None),
                             _equal=int(not raw_bad and not err and gold is not None and path.read_text(encoding="utf-8", errors="replace") == gold)))

# a file is judged after its last hunk
files_ok = [r for r in rows if r["_last"]]
n_h = len(rows)
print(f"hunks {n_h}; raw string unusable {sum(r['raw_string_unusable'] for r in rows)}; snippet errors {sum(bool(r['snippet_error']) for r in rows)}")
print(f"files {len(files_ok)}; file equals gold after the snippets {sum(r['_equal'] for r in files_ok)}"
      f"; gold reference not built (patch failed) {sum(1 - r['_gold_ok'] for r in files_ok)}")
for g in ("never", "always"):
    fs = [r for r in files_ok if r["task_group"] == g]
    print(f"  {g}: files {len(fs)}, equal gold {sum(r['_equal'] for r in fs)}")
with open(out, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
