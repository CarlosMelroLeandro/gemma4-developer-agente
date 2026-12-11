"""T4 step 1: SWE-smith `xml` trajectories -> harness-format conversations (TRAINING_PLAN.md section 3, track A).

Reads data/hf/smith/data/xml-*.parquet, keeps resolved trajectories that can be converted without guessing
(one tool call per turn; only bash / str_replace_editor view|create|str_replace / submit), rewrites them to the
`swegemma` tool set (run_command, read_file, edit_file, write_file, submit_patch) with the harness response
envelopes of HARNESS_README.md section 6, and writes data/train/conversations.jsonl.

Decisions (see results/t4_dataset/REPORT.md for the counts):
  * /testbed -> /workspace; file paths become workspace-relative.
  * Scratch scripts the agent created at the repo root (reproduce*.py, test_*.py, ...) are moved to /tmp, because
    anything untracked in /workspace ends up in the submitted patch.
  * The trajectory is cut at the FIRST `submit` (SWE-agent's second, review-stage submit and the cleanup steps
    before it are dropped) and ends with submit_patch(), whose response is computed from the dataset's `patch` field.
  * Trajectories that edit test files, use `insert`/`undo_edit`, view-with-note "too large", or have a turn that
    cannot be mapped are dropped, not repaired.
Approximations (flagged in the report): bash exit codes are not in the data, so non-zero is inferred from the
output text; the edit_file diff is regenerated from old/new strings with difflib, not from the file.
"""
import argparse, difflib, glob, json, os, re, sys
import pyarrow.parquet as pq

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FN_RE = re.compile(r'<function=(\w+)>(.*?)</function>', re.S)
PARAM_RE = re.compile(r'<parameter=(\w+)>(.*?)</parameter>', re.S)
SCRATCH_RE = re.compile(r'^(repro|reproduce|test_|tests?\.py|edge|check|debug|verify|demo|example|try|temp|tmp|script)', re.I)
MAX_FILE_LINES, MAX_FILE_CHARS, MAX_OUT = 150, 10000, 5000
TEXT_CAP = 600


def strip_nl(v):
    if v.startswith('\n'):
        v = v[1:]
    if v.endswith('\n'):
        v = v[:-1]
    return v


def parse_assistant(content):
    ms = list(FN_RE.finditer(content))
    if len(ms) != 1:
        return None
    m = ms[0]
    text = content[:m.start()].strip()
    args = {k: strip_nl(v) for k, v in PARAM_RE.findall(m.group(2))}
    return text, m.group(1), args


def cap_text(t):
    t = re.sub(r'\n{3,}', '\n\n', t).strip()
    if len(t) <= TEXT_CAP:
        return t
    cut = t[:TEXT_CAP]
    k = max(cut.rfind('. '), cut.rfind('\n'))
    return (cut[:k + 1] if k > TEXT_CAP // 2 else cut).strip()


def obs_body(o):
    o = o.replace('\r\n', '\n')
    if o.startswith('OBSERVATION:\n'):
        o = o[len('OBSERVATION:\n'):]
    return o


def to_ws(s):
    return s.replace('/testbed', '/workspace')


def rel(path):
    p = to_ws(path)
    if p.startswith('/workspace/'):
        return p[len('/workspace/'):]
    if p == '/workspace':
        return '.'
    return p


def fmt(d):
    return json.dumps(d)  # same separators as the harness traces


def is_test_path(p):
    q = p.lower()
    return '/tests/' in '/' + q or '/test/' in '/' + q or os.path.basename(q).startswith('test_') or os.path.basename(q).endswith('_test.py') or 'conftest' in q


def cmd_failed(out):
    first = out.lstrip().split('\n', 1)[0]
    if out.lstrip().startswith('Traceback (most recent call last)'):
        return True
    if re.search(r'(No such file or directory|command not found|: not found|SyntaxError|ModuleNotFoundError|ImportError)', first):
        return True
    if re.search(r'^(FAILED|ERROR) ', out, re.M) or re.search(r'=+ .*\b(failed|error)\b.* =+\s*$', out.strip().split('\n')[-1] if out.strip() else '', re.I):
        return True
    return False


def clip(s):
    return s if len(s) <= MAX_OUT else s[:MAX_OUT]


def convert(rec, stats):
    msgs = json.loads(rec['messages'])
    if len(msgs) < 4 or msgs[0]['role'] != 'system' or msgs[1]['role'] != 'user':
        stats['bad_shape'] += 1; return None
    um = msgs[1]['content']
    m = re.search(r'<pr_description>\n?(.*?)\n?</pr_description>', um, re.S)
    if not m:
        stats['no_pr_description'] += 1; return None
    problem = to_ws(m.group(1).strip())
    created, scratch = set(), {}
    turns, layout = [], None
    i = 2
    while i + 1 < len(msgs) + 1 and i < len(msgs):
        a = msgs[i]
        if a['role'] != 'assistant':
            stats['bad_order'] += 1; return None
        p = parse_assistant(a['content'])
        if p is None:
            stats['multi_or_no_call'] += 1; return None
        text, fn, args = p
        o = obs_body(msgs[i + 1]['content']) if i + 1 < len(msgs) else ''
        if fn == 'submit':
            break  # cut at first submit
        if i + 1 >= len(msgs):
            stats['no_submit'] += 1; return None
        # ---- map the call ------------------------------------------------
        if fn == 'bash':
            cmd = args.get('command', '')
            for nm, tmp in scratch.items():
                cmd = re.sub(r'(?<![\w/.-])(?:/testbed/)?' + re.escape(nm) + r'(?![\w.-])', tmp, cmd)
            cmd = re.sub(r'^\s*cd /testbed\s*(&&|;)\s*', '', cmd)
            cmd = re.sub(r'(&&|;)\s*cd /testbed\s*(?=(&&|;))', '', cmd)
            cmd = to_ws(cmd).strip()
            if not cmd:
                stats['empty_cmd'] += 1; return None
            body = to_ws(o)
            if body.startswith('Your command ran successfully and did not produce any output'):
                body = ''
            if '<response clipped>' in body:
                body = body.replace('<response clipped>', '').rstrip()
            if cmd_failed(body):
                resp = {'status': 'error', 'error_type': 'CommandError', 'error_message': '',
                        'details': {'stdout': clip(body), 'stderr': '', 'exit_code': 1}}
            else:
                resp = {'status': 'ok', 'stdout': clip(body), 'stderr': '', 'exit_code': 0}
            call = ('run_command', {'command': cmd})
        elif fn == 'str_replace_editor':
            c = args.get('command')
            path = args.get('path', '')
            if c == 'view':
                if o.startswith("Here's the files and directories"):
                    d = rel(path)
                    cmd = f"find {d} -maxdepth 2 -not -path '*/.*' | sort"
                    listing = to_ws(o.split('\n', 1)[1] if '\n' in o else '')
                    lines = [l.strip() for l in listing.split('\n') if l.strip()]
                    out = '\n'.join(l[len('/workspace/'):] if l.startswith('/workspace/') else l for l in lines)
                    resp = {'status': 'ok', 'stdout': clip(out + '\n'), 'stderr': '', 'exit_code': 0}
                    call = ('run_command', {'command': cmd})
                    if layout is None and d == '.':
                        layout = [('./' + l) for l in out.split('\n') if l and l != '.']
                elif o.startswith("Here's the result of running `cat -n`") or o.startswith('<NOTE>This file is too large'):
                    abbreviated = o.startswith('<NOTE>This file is too large')
                    body = o.split('\n', 1)[1] if '\n' in o else ''
                    lines = []
                    for ln in body.split('\n'):
                        if abbreviated:
                            if 'eliding lines' in ln:
                                break  # keep only the leading contiguous run: it is a real prefix of the file
                            mm = re.match(r'^\s*(\d+)(?:\t| )(.*)$', ln)
                        else:
                            mm = re.match(r'^\s*(\d+)\t(.*)$', ln)
                        if mm:
                            lines.append((int(mm.group(1)), mm.group(2)))
                        elif ln.strip() == '' and not lines:
                            continue
                        elif lines and ln == '' and not abbreviated:
                            lines.append((lines[-1][0] + 1, ''))
                    if abbreviated:
                        if len(lines) < 10:
                            stats['view_abbrev_short'] += 1; return None
                        stats['view_abbrev_prefix'] += 1
                    if not lines:
                        stats['view_unparsed'] += 1; return None
                    start, end_orig = lines[0][0], lines[-1][0]
                    kept, chars = [], 0
                    for n, t in lines:
                        if len(kept) >= MAX_FILE_LINES or chars + len(t) + 1 > MAX_FILE_CHARS:
                            break
                        kept.append((n, t)); chars += len(t) + 1
                    trunc = len(kept) < len(lines) or abbreviated
                    rng = args.get('view_range')
                    a_ = {'filepath': rel(path)}
                    if rng:
                        try:
                            s_, e_ = [int(x) for x in json.loads(rng)]
                            a_['start_line'] = s_
                            if e_ != -1:
                                a_['end_line'] = e_
                        except Exception:
                            stats['bad_view_range'] += 1; return None
                    resp = {'status': 'ok', 'filepath': rel(path), 'content': '\n'.join(t for _, t in kept) + '\n',
                            'start_line': start, 'end_line': kept[-1][0], 'total_lines': end_orig, 'is_truncated': trunc}
                    call = ('read_file', a_)
                else:
                    stats['view_error'] += 1; return None
            elif c == 'create':
                ft = args.get('file_text', '')
                rp = rel(path)
                name = os.path.basename(rp)
                if '/' not in rp and SCRATCH_RE.match(name):
                    tmp = '/tmp/' + name
                    scratch[name] = tmp
                    rp = tmp
                elif is_test_path(rp):
                    stats['writes_tests'] += 1; return None
                created.add(rp)
                resp = {'status': 'ok', 'filepath': rp, 'size': len(ft.encode())}
                call = ('write_file', {'filepath': rp, 'content': to_ws(ft)})
            elif c == 'str_replace':
                rp = rel(path)
                name = os.path.basename(rp)
                if name in scratch:
                    rp = scratch[name]
                elif is_test_path(rp) and rp not in created:
                    stats['edits_tests'] += 1; return None
                old, new = args.get('old_str', ''), args.get('new_str', '')
                if o.startswith('No replacement was performed'):
                    err = 'multiple' if 'Multiple occurrences' in o or 'multiple occurrences' in o else 'not_found'
                    msg = ('Found multiple occurrences of old_string; set allow_multiple=True or add more context.'
                           if err == 'multiple' else 'old_string was not found in the file.')
                    resp = {'status': 'error', 'error_type': 'FileEditError', 'error_message': msg}
                elif 'has been edited' in o:
                    diff = ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), f'a/{rp}', f'b/{rp}', n=2))
                    resp = {'status': 'ok', 'filepath': rp, 'occurrences': 1, 'strategy': 'exact',
                            'diff': diff[:MAX_OUT], 'is_truncated': len(diff) > MAX_OUT}
                else:
                    stats['str_replace_unknown_obs'] += 1; return None
                call = ('edit_file', {'filepath': rp, 'old_string': to_ws(old), 'new_string': to_ws(new)})
            else:
                stats[f'editor_{c}'] += 1; return None
        else:
            stats[f'tool_{fn}'] += 1; return None
        turns.append({'text': cap_text(to_ws(text)), 'tool': call[0], 'args': call[1], 'response': resp})
        i += 2
    else:
        pass
    if i >= len(msgs) or not turns:
        stats['no_submit_or_empty'] += 1; return None
    patch = rec['patch'] or ''
    nfiles = max(1, patch.count('diff --git'))
    turns.append({'text': 'The change is implemented and verified; submitting the patch.', 'tool': 'submit_patch', 'args': {},
                  'response': {'status': 'ok', 'patch_size': len(patch.encode()), 'files_changed': nfiles}})
    if len(turns) > 60:
        stats['too_many_turns'] += 1; return None
    stats['converted'] += 1
    return {'instance_id': rec['instance_id'], 'traj_id': rec['traj_id'], 'repo': rec['instance_id'].split('.')[0].replace('__', '/'),
            'problem': problem, 'layout': layout, 'turns': turns}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=os.path.join(ROOT, 'data/hf/smith/data'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'data/train/conversations.jsonl'))
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    from collections import Counter
    stats = Counter()
    n = 0
    with open(a.out, 'w') as fo:
        for f in sorted(glob.glob(a.src + '/xml-*.parquet')):
            pf = pq.ParquetFile(f)
            for g in range(pf.num_row_groups):
                for rec in pf.read_row_group(g).to_pylist():
                    stats['total'] += 1
                    if not rec['resolved']:
                        stats['unresolved'] += 1; continue
                    stats['resolved'] += 1
                    c = convert(rec, stats)
                    if c:
                        fo.write(json.dumps(c, ensure_ascii=False) + '\n'); n += 1
                    if a.limit and stats['resolved'] >= a.limit:
                        break
                if a.limit and stats['resolved'] >= a.limit:
                    break
            if a.limit and stats['resolved'] >= a.limit:
                break
    print(json.dumps(stats, indent=1, sort_keys=True)); print('written', n, '->', a.out)


if __name__ == '__main__':
    main()
