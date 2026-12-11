# Replay condition C5: rule and cost, fixed before the run

Written 2026-11-01. Do not edit after the run; add a dated note instead.

## What C5 tests

Same 123 replay prefixes as C1-C4 (the control agent's history at the step after it read a whole gold hunk), same
server, no thinking, temperature 0.8, k = 3 samples. The nudge asks for exactly one `run_command` call in this form:

    python3 - <<'PYEOF'
    from pathlib import Path
    p = Path('PATH/TO/FILE.py')
    s = p.read_text()
    old = r'''OLD TEXT'''
    new = r'''NEW TEXT'''
    assert old in s, 'old text not found'
    p.write_text(s.replace(old, new, 1))
    PYEOF

It removes the two failure sources seen in C4 (quoting inside `python3 -c "..."`, and arguments split at colons in
`edit_file`). Snippets run on a scratch copy of the files they name; patches go to the same Phase 2 verification.

## CPU checks already done (2026-11-01, no model)

- `replay_probe.py --cond c5 --selftest`: the C5 form with quotes and colons applies, a missing old text fails the assert.
- `results/first_edit/c5_form_check.py` (all gold hunks of the 71 never/always-edit tasks that exist in the base files):
  239 hunks, 2 not expressible in raw triple quotes (`rich_3454`, `rich_3067`, text with `'''` or a trailing backslash),
  1 snippet error (`fastapi_13920`); 92 of 95 files equal the gold file after the snippets (never-edit 40/41, always-edit 52/54).
  So the form itself is not a limit (about 97 %); whatever C5 loses, the model loses.

## Rule (on the never-edit group, as for C4)

P(patch) = share of samples whose command changed a file. C2 reference (same prefixes): P(patch) 0.22, pass@1 per task 0.087.

| Outcome | Condition | Action |
|---|---|---|
| Build the route | P(patch) >= 0.60 **and** C5 - C2 >= +0.10 with the bootstrap CI above 0 | Build a candidate: copy of `v7_think1k` with only the prompt change; measure on the 71 tasks, then the rich-only comparison below, then the 97, paired against `v7_think1k` over three runs. |
| Exhausted | anything else | The tool-call routes are exhausted as a lever (edit_file, python -c, heredoc). Do not build it. |

Information, not the rule: the same numbers for the rich-only subset (13 never-edit rich tasks in the replay set; C2 0.000,
C3 text 0.089, C4 0.033 there), printed by `replay_analysis.py` as "rich only". If the official grader behaves like the
public Docker harness (`results/gold_docker/REPORT.md`), the rich subset is where a gain would count; with 13 tasks its
interval will be wide, so it can support a decision to build only together with the rule above, never replace it.

## Cost estimate (Thunder A100 80 GB x1, $1.09/h, disk $0.0003 per GB-hour; checked 2026-11-01)

Credit: `current_credit` 30, upcoming-invoice subtotal 27.65, so about **$2.35 left** (same formula as before; the card is on file,
so charges beyond the credit would be billed, not blocked). A100 was available at the time of the check.

| Step | Time | Cost at $1.165/h (A100 + 250 GB disk) |
|---|---|---|
| Create instance, rebuild environment (`thunder/setup_env.sh`, README), copy scripts, start vLLM | 35-40 min (0.65 h) | about $0.76 |
| C5 on never-edit prefixes only (52 prefixes; generation + Phase 2 verification) | about 0.3 h (C4 on all 123 took 0.65 h) | about $0.35 |
| **Default run total** | **about 1.0 h** | **about $1.2** |
| Add the always-edit prefixes (`ALL=1`, 123 prefixes) | +0.35 h | +$0.40 (total about $1.6) |
| Hard ceiling: delete the instance at 1.8 h whatever the state | 1.8 h | $2.10 |

Margin against the credit at the hard ceiling: about $0.25. Setup is the largest and least certain item (it was 40 min on
2026-10-23 and again on 10-25); a failed environment step eats the margin, so: if vLLM is not serving by 0.9 h after creation, stop
and delete. Disk storage after deletion costs nothing; no snapshot is taken (snapshot storage costs about $0.0000685 per GB-hour
and the last one was deleted to save it).

## Session checklist (needs the user for the file copy; the MCP has no upload tool)

1. `create_instance`: A100 x1 (`a100xl_x1`), template `base`, 250 GB disk. Note the time.
2. `thunder/setup_env.sh` and `thunder/README.md` (env, sandbox patch, system-Python test deps without `inline_snapshot`/`dirty_equals`),
   QAT model and competition data from Kaggle (token shredded afterwards).
3. User copies (`scp`) to `~/thunder/`: `thunder/replay_probe.py`, `thunder/run_c5.sh`, `thunder/single_turn_common.py`,
   `thunder/single_turn_verify.py`, `thunder/serve_base.py`, `train_data/tools_schema.json`, `results/first_edit/replay_prefixes.jsonl`;
   and `submissions/v7_think1k` to `~/proj/v7_think1k`.
4. `python serve_base.py` (about 6 min to READY); then `nohup bash run_c5.sh > ~/run/c5.log 2>&1 &`.
5. Copy back `~/results/gen_c5.jsonl`, `verify_c5.jsonl`, `~/run/*.log`; **delete the instance**; the user removes the key and token.
6. Analysis (CPU): extract `replay_results.tgz` and `c4_results.tgz` plus the C5 files into one directory and run
   `replay_analysis.py results/first_edit/replay_prefixes.jsonl <dir>`.

Decision to take before step 1: the replay prefixes include fastapi tasks; the never-edit set has 22 fastapi and 30 rich prefixes.
If fastapi does not count officially, the fastapi share of the run is wasted generation, but the rule is on the whole group, as for C2-C4.

## Dated note, 2026-11-01 (after the C5 run and the fastapi re-verification)

Rule text above is unchanged. Run on Thunder A100 (instance created 13:53Z, deleted about 16:20Z; generation 156 samples, 52 never-edit prefixes, finished 14:48Z).
Defect: the fresh instance lacked `annotated_doc`, so 30 of 34 collection errors were environment errors on fastapi patches. After installing `annotated-doc` 0.0.5,
the 33 fastapi patches were re-verified (`c5_fix.tgz`, 12 resolved) and merged by (task, patch_hash) into `verify_c5.jsonl`.

Never-edit group, 23 tasks: P(patch) C2 22%, C4 38%, **C5 69%**; pass@1 C2 0.051, C4 0.045, **C5 0.173**, C3 0.160, B 0.254; tasks with a pass 4, 4, 7, 10 of 23.
C5 - C2 = +0.130 (CI +0.014..+0.261). **Verdict by the rule: build the route** (both conditions hold).
Caveat, not part of the rule: rich only (13 tasks) C5 - C2 = +0.103 (CI +0.000..+0.256, "unclear"), C5 pass@1 0.067 below C3 0.089; most of the gain is fastapi,
which the official grader may not resolve (`results/gold_docker/REPORT.md`). C5 is statistically close to the single-turn text route (C5 - C3 -0.019, CI -0.135..+0.082).
Always-edit tasks were not run under C5, so the effect on them is unknown (C4 lowered them, -0.082, "near").
