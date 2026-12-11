# PLAN.md

Working protocol for the `gemma-4-developer-agent` competition. See `CLAUDE.md` for the harness facts this plan relies on.

## Principle

Each stage must pass its gate before moving to the next one. Thunder Compute (billed hourly) is for failing cheaply. **Training is now planned on Kaggle only: see `TRAINING_PLAN.md`, which replaces stages 1-2 below** (Thunder was still used for the T5/T6b training runs and for the single-turn tests of 2026-10-25). Kaggle (30 h/week GPU quota, offline, competition hardware) is for the measurements that count.

## Where we are (2026-11-01 update below; the 2026-10-25 text follows)

- 2026-11-01: v12_think256 sub71 r1 flat (18/71 vs 18.33), r2/r3 not run. C5 replay (edit via `run_command` heredoc) passes its pre-registered rule on the never-edit group (P(patch) 69%, C5-C2 +0.130, CI +0.014..+0.261), but the gain is mostly fastapi; rich only +0.103 (unclear). Next: decide whether to build the C5 route as a submission candidate and test it on always-edit tasks. Thunder instance deleted, credit nearly spent. See `results/first_edit/C5_DECISION_RULES.md`.

**Next step (2026-11-01): `submissions/v13_heredoc/` and `results/first_edit/V13_DECISION_RULES.md` are created (rules fixed, not run). The notebook `NoteBooks/run_v13_heredoc_v13_heredoc_sub71_r1.ipynb` and `results/first_edit/patch_emission.py` exist. Remaining: confirm the Kaggle quota, run r1 on the 71 tasks, read it with `compare_arms.py` and `patch_emission.py`. Original proposal:**
1. Build one candidate, `v13_heredoc` (copy of `v7_think1k`, so the only difference is the edit instruction): the prompt tells the agent to make edits with `run_command` and `python3 - <<'PYEOF'` with raw triple-quoted old/new strings and an assert, after a few exploration calls. The nudge text to reuse is `NUDGE_C5` in `thunder/replay_probe.py`. Two hunks in the gold set (`rich_3454`, `rich_3067`) cannot be written in raw triple quotes; keep `edit_file` available as the fallback.
2. Test on the 71 never/always-edit tasks, Kaggle L4x4, r1 first (no Thunder credit is left). Read with `compare_arms.py` (and `--prefix rich_`).
3. Rules, to be written in `results/first_edit/V13_DECISION_RULES.md` before the run, in the style of `V12_DECISION_RULES.md`: reject if always-edit resolved <= 15 (control 18.0); continue only if always-edit >= 17 and the never-edit group gains, with the rich-only view reported next to the full one because the grader may not count fastapi.
4. Expectation to hold: the replay gain is clear only on fastapi (rich only +0.103, CI +0.000..+0.256) and C5 did not beat the text route; the always-edit effect is unknown. A flat or negative r1 ends this line, and the remaining budget goes to the official 0.08 vs local 0.23 gap and to the documentation debt.
5. Kaggle quota: confirm the weekly reset before launching; one official submission per day, final 2 Dec 2026.

## Where we were (2026-10-25)

Written in English per the project language rule (`CLAUDE.md`). The sections below this one are the chronological record (older ones in Portuguese or English, not rewritten). Detail and numbers for everything here: `results/first_edit/REPORT.md`, `results/first_edit/HYPOTHESES.md`, `results/runs.md`.

**Scores.**

| Candidate | Official | Local, 97 runnable tasks (Kaggle L4x4, 4 min cap) |
|---|---|---|
| `v6_bundle` | 0.06 | not run in this protocol |
| `v7_think1k` (control) | 0.08 | 21, 24, 22 resolved (mean 22.3) |
| `v11_min` (short prompt) | not submitted | 21, 17 (mean 19.0); paired -3.3 per run, per-task CI -0.076..+0.003 |
| T6b adapter (SFT LoRA) | not submitted | dev30 3/30 against 6-8 for the control |
| `v12_think256` (thinking budget 256) | not submitted | prepared, not run |

`v7_think1k` is still the best measured candidate. No candidate has a paired gain over it.

**Resources and dates.**
- Kaggle GPU quota: 34:01 / 30 h used on 2026-10-25. Weekly reset expected Saturday 2026-10-31 around 00:00 UTC (Kaggle's "floating quota" announcement; not confirmed on the account, hover over the "Quota" text inside a notebook).
- Thunder: no instance. Invoice preview before the first replay session: 25.57 of 30 USD used (4.43 USD left); the replay session (1.3 h) and the C4 session (0.65 h) then cost about 2.1 USD by my estimate, leaving about 2.3 USD (check the dashboard).
- Official submissions: one per day, from a CPU notebook, which does not use the GPU quota. Final submission 2 Dec 2026; optional paper 12 Nov.

**What the analysis of 2026-10-25 established** (traces of 291 control runs and 194 `v11_min` runs):
- 51 % of control runs never attempt an edit (1 of 149 of them resolves). It is task-level: 36 tasks never edit in 3 of 3 runs, 35 always do.
- Not the cause: file localisation (79 % of never-edit runs read a whole gold hunk, median call 3), time of the first edit, re-reading, the edit logic (all 239 gold hunks apply with `apply_replacement`), context length (6.4k against 6.2k tokens at the hunk step), a shell workaround (none), the time budget at the moment the hunk is read (a median 220 s left, against 21 s that resolved runs need after their first edit).
- Single-turn test (no agent loop, Thunder, 52 gold-verified tasks): with the code the agent itself read, the model writes a passing fix in 19 % of samples on the never-edit tasks and for 9 of 26 of them; thinking does not help and cuts 20 % of samples at the token limit. So capability and localisation are not sufficient explanations for about a third of those tasks.
- Trace comparison: never-edit runs spend more output per exploration step (`grep` 248 against 177 tokens), 9 % of their steps hit the 1024-token thinking cap and hold 35 % of the session time (21 % in editing runs), and they make fewer steps (median 11 against 16). This is the only difference found; it motivates `v12_think256`.
- `edit_file` fails to parse in 39 % of calls (arguments split at colons) but only in 17 of 142 editing runs; rough upper gain +1.3 tasks per run. Not addressed yet.
- Replay probe (2026-10-25; the control agent's history rebuilt at the step after the first whole gold hunk was read, 123 prefixes, request token counts match the recorded ones up to a constant -29): the agent's choices are reproduced (edit_file 1 % on never-edit prefixes, 6 % on always-edit; recorded 0 % and 7 %). With the same history the model writes the fix as SEARCH/REPLACE text in 78 % to 93 % of samples and as often right as the single-turn reference; asked to call `edit_file` it produces an edit in 22 % to 51 % (the rest call other tools, and 19 % to 24 % of its `edit_file` calls arrive with missing arguments). In the 291 control traces `edit_file` is rejected for missing parameters in 39 % of calls, `run_command` in 0 of 2803 (586 are code heredocs with colons). So the barrier is the `edit_file` route, not capability, localisation or context. Caveat: the text instruction forbade tools, the `edit_file` one did not.
- Replay C4 (edit through a python snippet in `run_command`): no gain over `edit_file` (never-edit tasks: patch rate 0.38 against 0.22, mean pass@1 per task 0.082 against 0.087; C4 - C2 -0.005, CI -0.077..+0.077). 31-37 % of the snippets fail to run (Python quoting errors in `python3 -c "..."`), 14-22 % change nothing. A defect in my command guard refused 13 samples (the word `shutdown`); with them credited at the single-turn rate the gain is still below the +0.10 required. Every tool-call route loses edits the model writes as text (patch rate `edit_file` 22-51 %, snippet 38-47 %, text 78-93 %).
- `v11_min` moves the never-edit tasks (0.33 to 1.50 resolved per run) and loses on the always-edit ones (18.0 to 14.0): forcing edits trades one for the other.
- Literature (`Docs/referencias/`, `referencias_r2/`, `referencias_r3/`): no study of NF4 to QAT w4a16 adapter transfer and none explaining the official-against-local gap. Nothing that gives a candidate on its own.

**Next steps, in order.**
1. Replay condition C5 (Thunder, about 0.7 USD plus 35 min of setup; credit about 2.3 USD): the same edit through `run_command` but in the form that removes the escaping problem, a heredoc with a quoted delimiter (`python3 - <<'EOF'` with the old and new text in raw triple-quoted strings, failing if the old text is not found). Rule to fix before the run, on the never-edit tasks: worth building only if P(patch) >= 0.60 and C5 - C2 >= +0.10 with the interval above zero. If not, the tool-call routes are exhausted as a lever and the remaining candidates are the budget levers (below).
2. `v12_think256` on the 71 never/always-edit tasks: `NoteBooks/run_v12_think256_v12_think256_sub71_r1.ipynb` (about 1.5 h GPU), after the Kaggle quota resets. Read with `results/first_edit/compare_arms.py` (header lists the predictions P1-P5). It tests time and tokens per step, a different lever from the edit route; if P1-P3 hold without loss in P4, run r2 and r3 on the same 71, then the full 97.
3. A candidate from C5 (only if it passes the rule in 1), built as a copy of `v7_think1k` with only the prompt change, measured on the same 71 tasks, then the 97, paired against `v7_think1k` over at least three runs.
4. Not supported by the replay: the `edit_file` prompt rule against colons as a standalone fix (the model often does not call the tool), the python `-c` snippet (C4).
5. Unexplained: official 0.08 against local about 0.23. No official trace is available; hardware speed was ruled out on 2026-10-24 (7/8 on Kaggle L4x4).

**Decision rules (unchanged).** A candidate is judged by a paired comparison by task over at least three runs on the 97 runnable tasks, bootstrap over tasks; the run-to-run noise of the control is about 1.5 tasks (21, 24, 22). Single-turn or trace analyses suggest candidates, they do not replace the agent measurement. One official submission per day is a coarse check (a 2-3 task difference is inside the noise), not a comparison.

**Documentation debt.** `results/REVIEW_2026-10-24.md` section 3 still carries the superseded "first edit at call ~5" statement; the Portuguese documents (`Docs/tecnicas.md`, `Docs/metodo.md`, this file's older sections) are not translated; `Docs/metodo.md` Flex-KD description is still unverified.

## Stages

| # | Where | What | Gate to continue |
|---|---|---|---|
| 0 | Local (no GPU) | Validate submission files (YAML parses, allowed extensions, size < 3 GiB, one base model). Build and check training-data pipelines on small samples. | Validator passes; `.jsonl` output matches the `swegemma` chat format. |
| 1 | Thunder Compute | Smoke test: serve the model with vLLM, load adapters, run 2–3 tasks. | Valid tool calls, no truncated `<\|tool_call>`, non-empty patches, no harness errors. |
| 2 | Thunder Compute | QLoRA training (rank 16–32, all linear projections). Save adapter checkpoints. | Loss decreases; adapters total well under 3 GiB. |
| 3 | Kaggle | Official starter notebook, offline: fixed task subset first, then all 129 tasks. | Resolution rate beats the baseline. |
| 4 | Kaggle | Build `submission.zip` and submit. | Only after stage 3 shows an improvement. |

## Working rules

- **Versioned submissions:** every candidate lives in `submissions/<version>/` and is never edited after it has been measured. Changes go in a new directory.
- **Log every run** in `results/runs.md` (date, submission version, where it ran, task set, resolved/total, tool calls, notes). Always compare against the baseline.
- **Fixed dev set:** `dev_set.json` holds 30 dev IDs (fastapi 15, rich 11, requests 4, stratified by gold-patch size within each repo; httpx has a single task, so it is held out) and 99 held-out IDs. Seed and allocation are fixed in `build_dev_set.py`; do not regenerate after runs are logged. Use the dev set for iteration and the full 129 for the final decision. With 30 tasks, a difference of 2–3 resolved tasks is noise.
- **Measurement protocol since 2026-10-24:** the 97 tasks the local sandbox can run (`results/env_blocked_scan.json`), on Kaggle L4x4, concurrency 4, 4-minute cap, at least three runs per arm, compared paired by task with `results/first_edit/compare_arms.py`. Dev30 is no longer used to choose between variants (its expected noise is about 2.4 tasks). Extract each Kaggle result zip into `results/runnable97*/rN/`.
- **Language:** new documents, scripts, comments, commit messages and logs are in English (`CLAUDE.md`, "Language").
- **Changes per candidate:** prompts and budgets first (free), then adapters. Originally one change at a time; since 2026-10-05 changes are bundled (one submission a day and ~4 h per dev30 run leave no room to isolate each). A bundled candidate must say what it bundles, which signal each change should move, and which change to undo first if the score drops (see `v6_bundle`).
- **Thunder is online, Kaggle is offline.** A run that works on Thunder can still fail on Kaggle, so stage 3 is never skipped.
- **Stop Thunder instances when idle.**
- Never commit `data/`, `.venv/`, credentials or large weights.

## Task set facts (from `tasks.jsonl`)

- 129 tasks: fastapi 67, rich 48, requests 13, httpx 1. No task has `hints_text`.
- Median problem statement is ~420 chars; it is usually a PR title and body, not a bug report.
- Gold `patch` and `test_patch` are present in the local training tasks. They are for analysis and training only, never for the agent.
- Many FastAPI tests exercise `docs_src/` example code, so those files must be edited, not only `fastapi/`.

## Status

- **2026-10-23: competition dates (from the user): final submission 2 Dec 2026, entry and team merger 25 Nov, optional research paper 12 Nov.** 40 days left on 23 Oct.
- **2026-10-23: KD-GAE archived in `Docs/KD-GAE/` (moved to `Docs/arquivo/KD-GAE/` on 2026-10-25) and audited** (`AUDITORIA_adequacao.md`). Conclusion: its projection/PCA machinery does not apply to a LoRA on the fixed 31B; `TRAINING_PLAN.md` stays the training path, gated by T1 (is the checkpoint trainable?).
- **2026-10-23: first official score: `v6_bundle` = 0.06** (Succeeded, submitted 2026-10-18). The notebook-timeout problem is solved by the 4 min cap. Reference point for all later versions. Next candidate: `v7_think1k` (dev30 7/8/6 vs 5 for v6, within noise), so expect at most a small gain; the gap between dev30 (0.17-0.27) and 0.06 hidden is the thing to understand (21 of 30 dev30 tasks end at the 4 min cap with an empty patch).
- **2026-10-18: all 4 submissions failed (2x Kaggle Error, 2x Notebook Timeout, all v2/v3). No official score exists.** Next step: submit `dist/v6_bundle/submission.zip` directly (sha256 `80b056cd...296a1`, 175980 bytes, built 2026-10-18 from `submissions/v6_bundle`, validated with `.venv-harness`). Read the competition Code Requirements page for the real time limit first. The vLLM-on-3.13 measurement blocker does not stop a submission.

- [x] Data and wheelhouse downloaded (`data/`).
- [x] Baseline submission read and documented (`data/.../sample_submission`).
- [x] Stage 0: `submissions/v1_prompts` written (prompts, budgets). Passes offline validation (`validate_submission.py`: directory limits, single base model, adapters, `eval_config`, `compile_submission` with stub tools). **Never run against a model.**
- [x] `swegemma` 0.2.7 installed in `.venv-harness/` (no torch/vLLM; validation only).
- [x] Fixed dev set: `dev_set.json` (30 dev + 99 held-out IDs), built by `build_dev_set.py`.
- [x] Kaggle notebook `NoteBooks/baseline_dev.ipynb` (generated by `make_baseline_notebook.py`). Setup, validation and parameter cells dry-run locally; the vLLM and evaluation cells have **never been run**.
- [ ] Baseline measurement on Kaggle, two runs: `baseline_sample_asis` (sample as shipped: 10 calls, 1 min) and `baseline_sample_v1budget` (sample prompts with v1's budgets via `EVAL_OVERRIDE`), so the prompt effect is separated from the budget effect. Without them, v1 cannot be judged.
- [x] `v1_prompts` staged as a Kaggle dataset directory `kaggle_datasets/gemma4-swe-v1-prompts/` (identical copy, validated). **Not uploaded yet**: `.venv/bin/python upload_submission.py <kaggle-username> submissions/v1_prompts`. Then attach it to the notebook and set `SUBMISSION_SRC = '/kaggle/input/gemma4-swe-v1-prompts'` (check the exact mount path under Input).
- [x] Submission is made from a notebook. `NoteBooks/submit_v2_noanalyzer.ipynb` (made by `make_submit_notebook.py`) writes `submission.zip` and verifies per-file hashes against `submissions/v2_noanalyzer`; dry-run locally OK. **Run on Kaggle and submitted on 2026-10-02**: the notebook produced `submission.zip` with all checks and hashes passing (~22 s). The official evaluation status/score has not been seen yet; fill it in `results/runs.md`.
- [ ] Stage 1: Thunder smoke test of `v1_prompts`.
- [ ] Open question: Thunder budget and account/credits.

## v1_smoke findings (2026-10-01, 2 tasks, L4x4) and `v1_ctx`

- `fastapi_11194` died with `ContextWindowExceededError`: input 16385 + `max_output_tokens` 16384 > 32768. It happened inside the `code_analyzer` sub-agent, which runs through `AgentTool` (a plain `Runner`, so no context compaction). The analyzer also wasted many calls: `search_similar_code` returned nothing for short names (`APIRoute`, `get_type_hints`) because graph nodes are qualified (`fastapi.routing.APIRoute`).
- `fastapi_11355`: the agent found the same two functions as the gold patch but used `typing.get_type_hints` instead of `inspect.signature(..., eval_str=True)`, could not reproduce the bug (its repro "still works") and shipped a speculative patch. pytest exit code 2: cause still unknown (no test log yet). `write_file('/tmp/...')` is rejected (path outside `/workspace`); the agent recovered via `run_command`.
- `submissions/v1_ctx` (copy of v1 with): analyzer-specific `sampling_analyzer.yaml` (`max_output_tokens` 6144, `thinking_budget` 2048); analyzer capped at 5 calls, narrow reads, qualified names; root prompt: prefer `grep`/`find`, qualified names for graph tools, create `/tmp` scripts with `run_command`, import check after editing, do not ship a change that a repro does not confirm. Notebook `compaction_interval` 15 -> 5 to match the README. Validated offline, never run. Staged in `kaggle_datasets/gemma4-swe-v1-ctx/` (needs manual upload).
- Next experiment candidates: give the analyzer `run_command` for grep, or drop the analyzer.

## v1ctx_smoke findings and `v2_noanalyzer`

- `v1_ctx` smoke: both patches empty. `fastapi_11194` overflowed the analyzer's context again (26625 in + 6144 out); lowering `max_output_tokens` only moves the limit because an `AgentTool` has no compaction. `fastapi_11355` used 60/60 calls with no edit. pytest `exit_code` was 2 both with a patch (v1) and with none (v1_ctx), so it probably does not depend on the patch. Hypothesis, unverified: test dependencies such as `inline_snapshot` (imported by `tests/utils.py`) are missing in the sandbox, so collection fails. **Needs `test_outputs/fastapi_11355.log`**; if confirmed, no task can resolve in this notebook until fixed.
- `submissions/v2_noanalyzer` = `v1_ctx` without the analyzer sub-agent (no `agent_tool`, `sub_agents/`, analyzer prompt/sampling). Prompt changes: the "do not ship a speculative change" rule is replaced by best-effort (first edit within ~20 calls, submit by ~40, force an edit and `submit_patch` at ~45). The now-unused `tool_lora` adapter is still present. Validated offline, never run. Staged in `kaggle_datasets/gemma4-swe-v2-noanalyzer/` (manual upload).
- Run it with `NoteBooks/run_v2_noanalyzer.ipynb` (submission embedded; no dataset needed). Dry-run locally: unpacked files identical to `submissions/v2_noanalyzer`, validator passes; vLLM and evaluation cells not run.
- Risk: the root agent now does all exploration and its own context is still bounded only by compaction (interval 5, threshold 14336) with `max_output_tokens` 16384; if compaction lags, the same arithmetic error can recur.

## v2_smoke result and the `inline_snapshot` environment issue

- `v2_noanalyzer` smoke: 1/2. `fastapi_11194` **resolved** (33 calls, 544 s; patch changes `first_field_info` to `field.field_info` in `_extract_form_body`). No context overflow, no empty patches. Removing the analyzer fixed the crash.
- `fastapi_11355`: pytest exit 2 is `ModuleNotFoundError: No module named 'inline_snapshot'` while collecting (`tests/utils.py` imports it). Same code with any patch, so this task cannot resolve in this sandbox. The agent's patch is also probably wrong (it uses `get_type_hints`; the gold patch uses `inspect.signature(call, eval_str=True)`), but that is not what failed.
- Heuristic scan (`results/env_blocked_scan.json`): 21 of 129 tasks (all fastapi) import `inline_snapshot` directly or via `tests/utils.py` / conftest; 7 of the 30 dev tasks. The generated notebooks now report `resolved_runnable` / `runnable_tasks_run` next to the raw count. `dev_set.json` is unchanged so runs stay comparable.
- Unknown: whether the official grader has `inline_snapshot` available. If it does not, those 21 tasks are unsolvable for everyone; if it does, the Kaggle subprocess sandbox here under-reports. Worth checking on the competition forum or by testing a `docker` sandbox run.

## v2 on the 30 dev tasks (2026-10-01): 9 / 30 resolved

- Resolved: fastapi 11194, 13537, 14077, 14794; rich 3006, 3067, 3454, 3676; requests 6644. No baseline has been measured yet, so this is an absolute number, not a comparison.
- **5 tasks lost to `ContextWindowExceededError`, now in the root agent** (only 4 are recoverable: fastapi_14512 is env-blocked anyway) (16385 in + 16384 out): fastapi_14512, rich_3105, 3130, 3180, 3718. The compaction (interval 5, threshold 14336) does not keep a single request below 16384 tokens; any step that crosses it fails. `v3_ctxfix` lowers root `max_output_tokens` to 8192 (limit becomes ~24.5k input tokens). Single change vs v2. Never run.
- The sandbox lacks `inline_snapshot` **and** `dirty_equals` (neither is in `wheels/`). Wider scan (imports in target test files, `tests/utils.py`, conftest): **32 of 129 tasks** are blocked (28 `inline_snapshot`, 9 `dirty_equals`, some both); **9 of 30 dev tasks**: fastapi 11355, 13713, 14371, 14459, 14482, 14485, 14512, 14964, 15745. So v2 resolved 9 of the 21 runnable dev tasks (43%). The scan's `httpbin` flag is not diagnostic (it marks requests_6644, which resolved); `requests_6589` / `6629` ERRORs remain unexplained.
- Wrong or incomplete patches, not environment: fastapi 13920 (PEP 695 type aliases: still 422), 14258 (raising on self-include breaks the test), rich 3468, 3938 (60 calls, no edit), 4076, requests 7205 (returns `('', '')`, test expects `None`).
- Time: 451 s per task on average, ~3.8 h for 30 tasks run sequentially. Tasks are independent, so running several at once on the same vLLM server should cut wall time (not implemented yet).

## Starter-style submission notebook

- `submit_v2_noanalyzer` (lightweight, CPU, competition input only) ended in "Kaggle Error"; cause unknown. The organizers' own workflow is the starter notebook (evaluation + "6. Package Submission Archive" in one notebook, 926 s run), so `NoteBooks/starter_v2_noanalyzer.ipynb` reproduces it: all 13 starter cells verbatim except the data cell (unpacks the embedded v2 instead of copying `sample_submission`). Generated by `make_starter_style_notebook.py`. Dry-run of the data and packaging cells locally: the zip is content-identical to `submissions/v2_noanalyzer.zip`. The install, vLLM and evaluation cells were not run here.
- Before using the next submission (resets daily): accelerator GPU L4 x4, internet off, inputs competition + wheelhouse + Gemma 4 model; Run All once and confirm `Created .../submission.zip`.

## v3_overflow4 result (2026-10-02)

- On the 4 rich tasks that hit `ContextWindowExceededError` in v2: **0 errors, 0 empty patches, 1 resolved (rich_3718)**; 3 patches were produced but fail their tests (exit 1, real failures). Lowering root `max_output_tokens` to 8192 removed the overflow on these tasks. Four tasks is a small sample and overflow depends on the trajectory, so it is not proof; watch the full run for `error` values and truncated tool calls.
- Next: full dev set with `v3_ctxfix` (`NoteBooks/run_v3_ctxfix.ipynb`, `SMOKE = False`, `RUN_NAME = "v3_dev30"`, about 4 h run sequentially). Compare with v2: 9/30 (9/21 runnable).

## How Kaggle reruns submissions (from the Kaggle help text, see `Docs/kaggle_code_competition_errors.md`)

- Kaggle executes the **notebook end to end** with the dataset replaced by a hidden one, then extracts `submission.zip` from the output directory, then scores it. **Errored submissions count toward the daily limit (1 per day)**, so both failed attempts so far (2026-10-02 "Kaggle Error", 2026-10-03 "Notebook Timeout") each used one.
- "Notebook Timeout" refers to the notebook's own execution, which makes cause (A) below (the demo evaluation cell) the likely one and cause (B) (the scoring of our agent) less likely for this error. Still not proven, because the time limit is unknown.
- "Kaggle Error" is defined as a rare system error: resubmit. So the lightweight notebook (`submit_*`) was probably fine, and my earlier suggestion that the starter-style notebook would avoid that error had no support. The lightweight notebook has an advantage: it runs in seconds and cannot time out.
- Plan for the next attempt: use the lightweight `NoteBooks/submit_v3_ctxfix.ipynb` (or the v2 one). Use the starter-style notebook only if the lightweight one is rejected for a reason that points to the missing GPU/inputs.

## Direct zip upload "accepted" (2026-10-03) — CORRECTED 2026-10-18: it then timed out

- The user submitted `dist/v3_ctxfix/submission.zip` (a zip uploaded directly, not a notebook output) and Kaggle reported it as **accepted**. I had assumed submissions only go through a notebook; that was wrong, or at least incomplete. Still unknown: how it was uploaded (web form or `kaggle competitions submit`), whether "accepted" means only upload validation, and the eventual score/status. Record both in `results/runs.md` once seen.
- **Correction (Kaggle dashboard, 2026-10-18):** "accepted" was only upload validation. That submission ended in Notebook Timeout (15d ago), like the 2026-10-04 one (16d ago); the two notebook submissions were Kaggle Error (17d ago). 4 submissions, 4 failures, **no score ever obtained**, and nothing submitted since 2026-10-04.
- If direct zip upload works, the `submit_*` / `starter_*` notebooks are not needed for submitting; keep `dist/<version>/submission.zip` (built from `submissions/<version>/`) as the artifact.

## Submission of v3 (2026-10-03): "Notebook Timeout"

- Kaggle: "Your submission notebook exceeded the allowed runtime. Review the competition's Code Requirements page for the time limits. Note that the hidden dataset can be larger/smaller/different than the public dataset". Earlier: the lightweight `submit_v2` ended in "Kaggle Error" (cause unknown). **The Code Requirements page (time limits) has not been read yet; do this first.**
- Two candidate causes, not distinguishable yet: (A) the starter-style notebook's demo cell evaluates 2 hidden tasks with the submission's budgets (30 min, 60 calls each) instead of the sample's 1 min / 10 calls (the starter ran 926 s in total); (B) the scoring run of our agent over the hidden set with our budgets: v3 averaged 567 s/task, 4.7 h for 30 tasks run in sequence, and 62% of that time is spent in the 10 tasks above 600 s, none of which resolved.
- Done for (A): `make_starter_style_notebook.py` now overrides the demo budgets (60 s, 10 calls, 1 min, 50 turns) inside the notebook only; the packaged `eval_config.yaml` is unchanged. Starter notebooks for v2 and v3 regenerated.
- For (B) (not done): a tighter `eval_config.yaml`. On v3_dev30, a 450 s cap keeps all 8 resolved tasks (max 444 s, 27 calls) and cuts the mean from 567 s to 355 s; 600 s: 414 s; 300 s loses 1. One run only: v2 resolved `requests_6644` in 1189 s.

## v3_dev30 result (2026-10-02): 8 / 30 (8 / 21 runnable) vs v2 9 / 30

- The overflow is gone: 0 `ContextWindowExceededError` in 30 tasks (v2: 5). But the score did not improve: gained rich_3718, lost rich_3454 and rich_3676, both by "Agent exceeded session timeout (30.0 min)" (rich_3454: 6 tool calls in 1803 s, so something stalled; cause not seen, needs the session log or trace).
- Same prompts and sampling except `max_output_tokens`, so a +/-1-2 difference is run-to-run noise (temperature 0.2). Decisions should rest on larger or repeated runs, not on single dev30 runs.
- Runnable failures: patch produced but tests fail (fastapi 13920, 14258; rich 3105, 3130, 3180, 3468, 4076; requests 6589, 6629, 7205), no edit in 60 calls (rich_3938), or timeout (rich 3454, 3676).
- Next: error analysis of those failures against the gold patches (needs `results_v3_dev30.zip`: `patches/`, `test_outputs/`, `logs/`), then decide between prompt changes and training adapters.

## Next run: `v3_ctxfix`

- Notebook: `NoteBooks/run_v3_ctxfix.ipynb` (embedded submission, identical to `submissions/v3_ctxfix`; setup/validation dry-run locally with `ONLY_IDS` set to the 4 rich tasks).
- Step 1 (about 30-40 min): set `ONLY_IDS = ["rich_3105", "rich_3130", "rich_3180", "rich_3718"]`, `SMOKE = False`, `RUN_NAME = "v3_overflow4"`. These are the recoverable `ContextWindowExceeded` tasks from v2. Check: no `ContextWindowExceeded` in `error`, patches non-empty, no truncated tool calls.
- Step 2 (about 4 h): if step 1 is clean, `ONLY_IDS = None`, `SMOKE = False`, `RUN_NAME = "v3_dev30"`. Compare with v2 (9/30; 9/21 runnable).
- Submission to the competition: `submit_v2_noanalyzer` ended in "Kaggle Error" (no detail seen yet); today's submission is used.

## `v1_prompts` hypotheses (untested)

Changes relative to the sample submission; each is a guess to be confirmed by measurement, not a known improvement.

1. Tell the agent the task text is a PR description (feature, version bump or docs change, not only a bug).
2. Put docs/prose last and executable `docs_src/` code first, since tests import it.
3. Scratch files go to `/tmp`; run `git status --short` before `submit_patch`.
4. Prefer small `edit_file` calls and short reasoning, to avoid truncated tool calls.
5. Submit partial work when the budget is low.
6. Delegate localization to the analyzer sub-agent when no symbol is named, and cap its exploration.
7. Larger budgets in `eval_config.yaml` (60 calls, 30 min, 200 turns) than the sample's 10 calls and 1 minute. The sample values only test the format.
8. Adapters are unchanged placeholders, so v1 isolates the effect of the prompts.

## Error-analysis notebook for v3_dev30 (2026-10-03)

- `results_v3_dev30.zip` was lost (`/kaggle/working` is deleted when the session ends), so the failures are re-run: `NoteBooks/run_v3_ctxfix_v3_failures.ipynb` (`python3 make_baseline_notebook.py submissions/v3_ctxfix --name=v3_failures --full --only=<13 runnable failures>`). Ids: fastapi 13920, 14258; rich 3105, 3130, 3180, 3468, 3938, 3454, 3676, 4076; requests 6589, 6629, 7205. Expected ~1.5-2 h.
- New last cell (section 7, in `make_baseline_notebook.py`, so every generated notebook has it) prints per failed task: gold vs agent files, call sequence, first edit, longest stalled step, failing tests, test output tail, gold patch, agent patch, log tail on errors. It also writes `analysis_<RUN>.md` into the zip.
- The run is a re-run (temperature 0.2): trajectories will differ from the lost one, so a task may now resolve or fail differently; the timeouts (rich 3454, 3676) may not reproduce. **Use "Save Version" > "Save & Run All" so the printed analysis persists in the notebook output**, and paste it or download the zip before the session ends.
- The analysis cell was tested locally against `results_v2_noanalyzer` (mock data); the vLLM and evaluation cells were not run here.

## v3 timeout again (2026-10-04) and `v4_budget`

- The user submitted `dist/v3_ctxfix/submission.zip` again and got "Notebook Timeout" after ~10 h of execution. If this was the zip submitted directly (no notebook with a demo cell), cause (A) is excluded and cause (B) is the likely one: the scoring run of our agent over the hidden set. v3 averaged 567 s/task on dev30 (~20 h for 129 tasks run in sequence), so a ~10 h limit cannot hold. Not proven: the hidden-set size, the concurrency of the scoring run and the exact limit (Code Requirements page) are unknown.
- `submissions/v4_budget` = v3_ctxfix with only `eval_config.yaml` changed: 5 min per task (was 30), 40 tool calls (was 60), 120 s per command (was 300), 100 turns (was 200). Target: mean well under 280 s/task (10 h / 129). On v3_dev30 a 300 s cap lost 1 of 8 resolved tasks (one run, noisy), the 450 s cap kept all 8. Validated offline, never run. Zip: `dist/v4_budget/submission.zip`.
- Trade-off: v4 may lose slow-but-successful tasks (v2 resolved requests_6644 in 1189 s). A submission that times out scores nothing, so this is the cheaper risk.

## Concurrency in the dev notebooks (2026-10-04)

- `make_baseline_notebook.py`: the evaluation cell now runs tasks `CONCURRENCY` at a time (default 3; 1 = sequential as in all earlier runs) with an asyncio semaphore on the shared `Evaluator`, the same pattern as `Evaluator.evaluate_all`. Still resumable (finished ids are skipped). Tested here only with a mock evaluator (6 tasks x 1 s, concurrency 3: 2.0 s; rerun: 0 s). **Never run against vLLM.**
- Not verified on Kaggle: that 3 parallel agents on 2 vCPUs/4 GiB sandboxes do not distort results. Per-task time budgets are wall-clock, so contention can make tasks hit `max_time_minutes` sooner than sequentially. Compare the first parallel run with the sequential numbers before trusting it; if many tasks error or time out, lower `CONCURRENCY`.
- Generated `NoteBooks/run_v4_budget_v4_dev30.ipynb` (v4_budget embedded, `SMOKE = False`, whole dev30). Older generated notebooks (`run_v3_ctxfix*.ipynb`) are sequential until regenerated. This does not change what the competition scorer does.

## Forum and public-notebook findings, and `v5_skilltest` / `v6_bundle` (2026-10-05)

Sources: `Docs/forum.md` (forum topics 743573 and the double-JSON-encoding thread) and three public notebooks read from `~/Downloads` (code only; no scores appear in any of them).

- **Skills:** custom Python tools are not possible. Official answer: put them as scripts in a skill. In code, `run_skill_script` writes the whole skill into a temp dir in the sandbox, `chdir`s there and runs it; there is no fixed path, `run_command python3 <path>` cannot reach it, `cwd` is not `/workspace`, only `.py`/`.sh`. Unverified: whether it counts toward `max_tool_calls`, and the context cost of the 4 `SkillToolset` tool declarations.
- `submissions/v5_skilltest` = `v4_budget` + skill `probe` (`skills/probe/scripts/probe.py`, read-only: cwd, python, importable modules, git status) + a temporary prompt section that makes the agent call it first. It is a diagnostic for the mechanism, not a candidate. Validated offline, local wrapper run OK, **never run on Kaggle**. It would also answer whether `pytest`/`inline_snapshot` import in the sandbox.
- **Double JSON encoding:** fixed in the wheelhouse (our v28 has it: dict tool results, `unescaped` edit fallback). Our runs already used it. In the `v2_noanalyzer` dev30 traces, 95 of 172 `edit_file` calls (55 %) failed with `mandatory input parameters ... old_string`: the call is split by the parser (stray keys, values ending in a backtick or `<|"|>`). Only 6 of 172 were real "old_string not found". 7 of 28 tasks had such failures (3/7 resolved vs 6/21 without; not significant).
- **Public notebooks (Pathfinder, kit, baseline-v2):** the 0.12 comes from another notebook (*GEMMA: EDA, Baseline for a start*); Pathfinder v1 got 0.08 with a hard 4 min cap plus an 8-call analyzer, v2 pending. `gemma4-agent-baseline-v2` is a single agent, no adapter, 4 min / 60 calls, `include_thoughts: true`, with a startup-plus-per-task budget assert (`130 * (4 + 0.5) + 20 = 605 min`, 84 % of 12 h); its prompt asks for the first edit before half the time because edits on disk are kept when the session stops. The "kit" notebook is a template with no results. Claimed scores (0.13) not verifiable from the files.
- README says `include_thoughts: false` **disables** thinking (line 148), contradicting the Pathfinder claim that the model still thinks. Pathfinder uses `false`, baseline-v2 uses `true`.
- `submissions/v6_bundle` = `v4_budget` with three bundled changes (never run):
  1. `configs/sampling.yaml`: `include_thoughts: false`. Expected signal: shorter context, lower time and calls per task, fewer context errors. Undo **last** if the score drops (the evidence for it is weakest).
  2. `eval_config.yaml`: 4 min / 60 calls / 120 s per command / 100 turns (v4: 5 min / 40 calls). 4 min is the largest integer cap inside 12 h in the worst case (605 min = 84 %; 5 min = 735 min = 102 %; assumes ~130 tasks, 0.5 min setup, 20 min vLLM start, sequential tasks). Expected signal: mean time per task, number of tasks stopped by the cap, patches still produced at the cap. Undo **first** if many resolved tasks are cut.
  3. `prompts/system.md`: `edit_file` argument rule (no backticks or `<|"|>`, single-line `old_string`, fall back to `python3`/`sed` after two failures), `py_compile` after each edit, quick repro when a behavior is named, and a time-based budget rule (first edit before half the time allowance, `get_status` every ~8 calls, wrap up under 25 %, `submit_patch` again after later changes). Expected signal: fewer `edit_file` invocation failures (count `Invoking edit_file() failed` in traces), earlier first edit.
- To judge a bundled run without isolating changes, log per task: duration, tool calls, first-edit call index, `edit_file` invocation failures, empty patches, tasks stopped by the time cap.
- Open: our own leaderboard scores for v2 and v3 are not recorded (v3 timed out as a notebook, a zip upload was "accepted" on 2026-10-03); public simple agents are at 0.08 to 0.13, while our dev30 gave 8-9/30 (7 of 30 env-blocked). Ask the user for the scores.
- Next: generate `NoteBooks/run_v6_bundle*.ipynb` with `python3 make_baseline_notebook.py submissions/v6_bundle`, run dev30 (CONCURRENCY as before), add the per-task log above, then decide on a submission.

## Python 3.13 in the Kaggle container (2026-10-05)

- The Kaggle container used for tests runs Python 3.13.15; the wheelhouse (v28) is built for 3.12: 9 of 41 wheels are `cp312`-only (`apache_tvm_ffi`, `cbor2`, `ijson`, `msgspec`, `nvidia_cudnn_frontend`, `outlines_core`, `pybase64`, `setproctitle`, `xgrammar`). The starter's `pip install --no-deps --force-reinstall <all wheels>` aborts with "is not a supported wheel on this platform" on the first one (reproduced locally with Python 3.13.3 via `pip install --dry-run`), and `check=True` kills the notebook.
- `make_baseline_notebook.py` now installs only the wheels the running interpreter supports (`packaging.tags`), prints the skipped ones, and warns when the image does not already provide that package. Checked offline: 3.13 gives 32 compatible and 9 skipped, 3.12 gives 41 and 0. `make_starter_style_notebook.py` and `make_submit_notebook.py` are unchanged (the starter-style one keeps the cells verbatim, so it has the same problem on 3.13).
- **Not verified:** whether the 3.13 image already has the 9 skipped packages (vLLM needs `msgspec`, `cbor2`, `pybase64`, `setproctitle`, `xgrammar`, `outlines_core`), nor whether its torch matches vLLM 0.19.1. The new install cell prints this at the start of the next run; if a package is reported missing, the vLLM cell will probably fail.
- `.venv-harness312/` (Python 3.12.15) exists locally for validation with the Kaggle 3.12 version; the container is 3.13.15, so `.venv-harness` (3.13) is the closer match for the interpreter, 3.12 for the wheels.

### Result of the first 3.13 run: `cbor2` missing (2026-10-05)

- `run_v6_bundle_v6_dev30` section 4: vLLM exited with code 1, `ModuleNotFoundError: No module named 'cbor2'` (the image has Python 3.13, `vllm` comes from our wheelhouse install, and the cp312 `cbor2` wheel had been skipped). So the 3.13 image does not provide at least `cbor2`; the other 8 skipped packages are unknown.
- All 9 cp312-only wheels exist on PyPI as cp313 at the same versions. Staged in `kaggle_datasets/gemma4-wheels-cp313/` (55 MB, `xgrammar` alone is 48 MB, too big to embed in a notebook): 8 import fine under Python 3.13.3 locally, `xgrammar` needs `torch` (the image should have it). **Needs a manual upload as a Kaggle dataset and attaching it to the notebook**; the install cell installs any `*cp313*.whl` found under `/kaggle/input` (up to 4 levels deep).
- The install cell now also prints `vLLM requirements missing from this image: [...]`, computed from vllm's metadata, so the next run reveals every missing package at once instead of one per failed start. If the list is not empty after attaching the dataset, those packages have no offline source yet (a fallback is to download their cp313 wheels the same way).

### Second 3.13 failure: pydantic / pydantic-core mismatch (2026-10-05)

- `SystemError: The installed pydantic-core version (2.46.4) is incompatible with the current pydantic version, which requires 2.46.5.` Only the message was seen (cell and traceback not recorded). The wheelhouse (v28) contains neither `pydantic` nor `pydantic_core`, so the mismatch comes from the 3.13 image (or from something installed with dependencies in that session), not from our `--no-deps` install.
- Added `pydantic_core-2.46.5-cp313` to `kaggle_datasets/gemma4-wheels-cp313/` (re-upload the dataset; the install cell picks up any `*cp313*.whl`). The install cell now prints `pydantic X needs pydantic-core Y; installed Z (ok | MISMATCH)`. The kernel must be restarted after installing a new core if `pydantic` was already imported.
- If it persists: need the full traceback and `pip list | grep -i pydantic` from the container.

### Third 3.13 failure: pip could not find a wheel (2026-10-05)

- Output seen: `Installing 42 wheels ... 46 compatible wheels, 9 skipped; 13 cp313 wheels found in other inputs`, then pip: `'/tmp/wheelhouse/adk_submission-0.2.12-py3-none-any.whl' ... file does not exist`. The list passed to pip had **both** `adk_submission-0.2.11` and `0.2.12`, and four `cp313` wheels from `/kaggle/input/competitions/gemma-4-developer-agent/wheels/` (charset_normalizer, markupsafe, `pydantic_core-2.46.4`, sqlalchemy).
- Causes, both from my install cell: (1) `/tmp/wheelhouse` kept links from an earlier run (the attached wheelhouse version had changed, so one link pointed to a file that no longer existed); (2) the search for `cp313` wheels also matched the competition's own `wheels/` folder, which would have reinstalled `pydantic_core` 2.46.4, the version that mismatches `pydantic`.
- Fix in `make_baseline_notebook.py`: `/tmp/wheelhouse` is emptied first; extras are never taken from `/competitions/`; only the newest usable wheel per distribution is installed; the cell prints the chosen versions of `adk_submission`, `adk_eval_core`, `swegemma`, `vllm` and `pydantic_core`. Offline test with a copy of that layout on Python 3.13: 42 wheels to install, 0 skipped, `adk_submission-0.2.12` and `pydantic_core-2.46.5` chosen.
- Observation: the competition's `wheels/` folder holds cp313 wheels, so the competition environment may itself be Python 3.13 now while the wheelhouse (v28 locally) is built for 3.12. Not confirmed.
- Open: the Kaggle wheelhouse version attached (42 files seen, with two `adk_submission` versions) may differ from our local v28 (41 files). The harness version in use is printed by the cell; compare with `swegemma 0.2.7`, `adk-submission 0.2.12`.

### Install cell works on Python 3.13.15 (2026-10-05)

- Fresh session output: `41 wheels to install, 0 skipped; 9 cp313 wheels found in other inputs`; key versions `adk_eval_core-0.1.0`, `adk_submission-0.2.12`, `swegemma-0.2.7`, `vllm-0.19.1` (same as the local v28); `pydantic 2.13.5 needs pydantic-core ==2.46.5; installed 2.46.5 (ok)`.
- **Correction of the earlier diagnosis:** the `pydantic-core 2.46.4` mismatch was caused by us, not by the image. The extra `cp313` search (added for `cbor2`) also matched the competition's `wheels/` folder and force-reinstalled its `pydantic_core-2.46.4`; after the restart the image's own 2.46.5 is back. The `pydantic_core` wheel in `kaggle_datasets/gemma4-wheels-cp313/` is not needed (the uploaded dataset does not include it) and is harmless.
- Still reported missing: `mcp` and `nvidia-cutlass-dsl`. Checked in the vLLM 0.19.1 sources (wheelhouse): `mcp` is imported only under `TYPE_CHECKING` or inside functions of the MCP tool server; `cutlass` only inside `vllm_flash_attn/cute/` (FlashAttention 4 path, imported lazily from `flash_attn_interface.py`). The starter notebook also removes cutlass hooks on purpose. Expected harmless for vLLM startup on L4; **not yet confirmed by a run**.
- Next: run section 4 (vLLM start); paste the result.

### vLLM does not start on the 3.13 image: `vllm._C` undefined symbol (2026-10-05)

- Section 4 now fails later: `ImportError: .../vllm/_C.abi3.so: undefined symbol: _ZN3c1013MessageLoggerC1EPKciib` (a `c10::MessageLogger` constructor from libtorch). This points to a **torch version mismatch** (not yet confirmed): vllm 0.19.1 is built for `torch==2.10.0`, `torchvision==0.25.0`, `torchaudio==2.10.0`; the wheelhouse does not contain torch (it relied on the 3.12 image having torch 2.10.0), so the 3.13 image's torch is probably a different version. This only blocks our local measurement notebook: the official scorer uses the organizers' environment.
- Added to the install cell (not yet run): `torch/torchvision/torchaudio X (vllm needs ==...) (ok | MISMATCH)` and `GPU: name | driver`.
- If the image torch is not 2.10.0, options: (A) a Kaggle dataset with the cp313 wheels `torch-2.10.0` (916 MB), `torchvision-0.25.0` (8 MB), `torchaudio-2.10.0` (2 MB) and `triton==3.6.0`, installed before vLLM. torch 2.10.0 pins CUDA 12.8 libraries (`nvidia-cudnn-cu12==9.10.2.21`, `nvidia-nccl-cu12==2.27.5`, ... a few GB more); the image's own may or may not be compatible, so try the torch trio first. (B) a vllm release built for the image's torch (changes the vLLM version, so measurements drift from the scorer). (C) a notebook environment pinned to the older image (3.12), if Kaggle offers it. A pip dry-run of the full dependency tree was interrupted (it downloads every wheel).

## Thunder Compute: setup and first measurements (2026-10-18)

- Account OK, MCP server `thunder-compute` added at user scope (`claude mcp add --scope user --transport http ...`), authorized with `/mcp`. Instance 0: A100 80GB x1, 8 vCPU, 64 GB, 200 GB disk, template `base`, ~$1.09/h + disk. **No stop command: snapshot, delete, restore.** Billing is per minute while running; nothing auto-stops, so delete when idle. Not yet snapshotted or deleted at the time of writing.
- File transfer: the MCP has no upload tool and `get_scp_command` is for the user to run. Done with a dedicated key `~/.ssh/thunder_gemma4` (no passphrase), added with `add_ssh_key_to_instance`, and `scp -i ... -P <port> file ubuntu@<ip>:~/` run by the user. The Kaggle token was copied by the user with `scp` (Claude's attempt to read it was blocked by the permission classifier, correctly). **Revoke the Kaggle token and remove the Thunder key when done.**
- Environment that works on Thunder (Python 3.12.13): `uv venv ~/venv-vllm`, `uv pip install vllm==0.19.1` (pulls torch 2.10.0), then wheelhouse **v31** wheels with `--no-deps --force-reinstall`, **including its own `vllm` wheel**: the PyPI vllm 0.19.1 fails with `Gemma4ForConditionalGeneration does not support LoRA yet`; the wheelhouse build adds `SupportsLoRA`. Extra packages needed: `google-adk==1.36.1`, `docker`, `litellm`, `mcp>=2` (litellm needs `mcp.types.CacheableResult`), `pandas`, `accelerate`.
- Wheelhouse v31 vs the local v28: `swegemma 0.2.11` (was 0.2.7), `adk_submission 0.2.13` (was 0.2.12). API changes: `setup_gemma_model_registry` and `swegemma.models.discovery.validate_single_declared_model` are gone (use `swegemma.cli._build_cli_model_registry` and `adk_submission.discovery.discover_declared_models`). `validate_submission.py` patched on the instance only; the local `.venv-harness` still has 0.2.7. `v6_bundle` and `v3_ctxfix` both validate under 0.2.11.
- `HARNESS_README.md` changed (not yet re-read in full; diff by line hashes): `include_thoughts: false` now keeps reasoning on and only strips thoughts from the response and history (the old text said it disables thinking; v6's intent is met); `compaction_interval` is **15** (was 5; our dev runs used 5); `gpu_memory_utilization` 0.90; the 12b/e4b/e2b qat models are also allowed as the single base model; `tasks.jsonl` is identical (129).
- Subprocess sandbox does not install test dependencies; it relies on the host Python. On Thunder they were installed into the system Python from the competition `wheels/` plus PyPI for missing deps; `inline_snapshot` and `dirty_equals` deliberately NOT installed (to match the `wheels/` set and our earlier measurements).
- vLLM serves the base model under its disk path, adapters as `main_lora`/`tool_lora`; the model registry must map the alias `gemma-4-31b-it-qat-w4a16-ct` to `openai/<path>`. Scripts on the instance: `~/run/serve.py`, `~/run/evalrun.py` (copies of the notebook logic, not in this repo yet).
- Throughput: ~30 tok/s per request on one A100; 4 concurrent requests give ~122 tok/s total, so concurrency scales almost linearly. KV cache allows 10x 32k-token requests.
- Smoke results in `results/runs.md` (v6 1/2 with the 4 min cap, 0/2 with a 10 min cap): n=2, the same task flips between 123 s success and a 10 min timeout, so this says nothing about the cap. A dev30 run with concurrency 4 (~35 min, ~$1) is the next measurement.

### Thunder measurement environment: two bugs that invalidated the first dev30 attempts (2026-10-18)

- The `subprocess` sandbox writes `_host_env.pth` into each task venv with **every `site-packages` of the Python that launches the harness** (`swegemma/sandbox/subprocess.py` ~line 390). On Thunder that is `venv-vllm`, whose `starlette` became 1.9.0 (pulled by `mcp>=2` for litellm). It shadowed the system `starlette 0.52.1`, so every fastapi task failed at collection with `Router.__init__() got an unexpected keyword argument 'on_startup'` (starlette 1.0 removed it). Result: two dev30 attempts were discarded (`~/results/v6_dev30_INVALID_starlette1`, `..._INVALID_hostpth` on the instance). Fix, on the instance only: the line that collects host site-packages now skips `sys.prefix` (original kept as `subprocess.py.orig`). **Anyone reproducing on Thunder must apply it.** On Kaggle the host is the notebook Python, which holds the test dependencies, so this does not apply there.
- Test dependencies live in the system Python (`/usr/local/lib/python3.12/dist-packages`): pytest 9.1.1 and requests/rich/etc. from `wheels/`, `starlette 0.52.1`, `pydantic 2.13.4`. One global version set cannot match every fastapi task (the official Docker resolves per task from `wheels/`, which holds starlette 0.19 to 1.6), so a few fastapi tasks may still fail for environment reasons; compare variants run in this same environment, not against the old Kaggle numbers.
- `inline_snapshot` and `dirty_equals` are not installed, as in `wheels/`.

### Thunder wrap-up (2026-10-18, evening)

- Queue of three dev30 runs finished 20:17 UTC (see `results/thunder_dev30_2026-10-18.md`: v6 5/30, think1k 7/30, cap8 7/30, plus trace statistics). Kaggle token shredded on the instance; snapshot `gemma4-swe-env-2026-10-18` (id `9GJQa1W0FinlBwMsT0CR`, 200 GB disk, ~58 GB used: model, data, venv, results, traces) is READY; **instance 0 deleted** at the end. Snapshot creation took ~25-30 min. Restore: `create_instance` with `template` = the snapshot name (docs: up to 8 min per 100 GB), then re-run `thunder/serve.py` and `thunder/evalrun.py` (they live in this repo under `thunder/`). Remove the dedicated key `~/.ssh/thunder_gemma4` locally and revoke the Kaggle token if no longer needed. Not verified: that the system-Python test packages and the patched `swegemma/sandbox/subprocess.py` survive a restore.
- Total Thunder cost this session ~ $5 (about 4 h of A100 + disk).

## `v8_explore` (written 2026-10-18, NOT yet measured)

`submissions/v8_explore` = `v6_bundle` + `thinking_budget` 1024 (the measured `v7_think1k` control) + three prompt edits. Zip: `dist/v8_explore/submission.zip` (176392 bytes, sha256 `769e474f...b48ef`), validated offline with `.venv-harness` (swegemma 0.2.7). Do not edit it after it is measured. `eval_config.yaml` is unchanged and its comment still mentions the old half-time rule; the prompt no longer does.

**Single hypothesis (H1):** tasks fail mainly because the agent does not commit to an edit within the ~20 calls that fit in the 4 min cap, not because of capacity or generation speed. Evidence (correlational): of 90 dev30 runs on Thunder, 50 ended with an empty patch and in 46 the agent never called `edit_file`/`write_file`; resolved runs make their first edit at call ~5 (7.8 calls before it), never-edited runs spend ~23 calls exploring. The old time-based rule was not followed because the model cannot measure time.

Changes (minimal diff, only `configs/sampling.yaml` and `prompts/system.md`):
1. `thinking_budget` 4096 -> 1024; stale comment about `include_thoughts` corrected.
2. New "Commit Rule" before "Core Objective": at most 8 exploration calls (grep/find/read/scripts/tests; `get_status` and `submit_patch` excluded), call 9 must be an edit; edit the most likely place if unsure.
3. "Budget discipline" line: only the "first edit before half of the time" clause was replaced by a pointer to the Commit Rule.
4. `edit_file` fallback after **one** failure (was two), with a `python3` + `pathlib` snippet (4 of 90 runs looped on failing `edit_file`, 127 calls, 79 invocation failures; second-order effect).
The limit is global, not per tool type: resolved runs spend 3.5 of their first 7.8 calls on repro scripts and quick checks. The value 8 is above the resolved mean and far below the failed ones; to be tuned (6 or 10) in v9.

Measurement protocol: restore snapshot `gemma4-swe-env-2026-10-18` on an A100 x1, verify the environment (system-Python pytest and starlette 0.52.1, patched `swegemma/sandbox/subprocess.py`, `venv-vllm`), copy `v8_explore` over with `scp`, then dev30 (concurrency 4, compaction 15) alternating control (`think1k` copy `~/proj/submissions/v7_think1k` in the snapshot), `v8`, control, `v8`. Log per run: runs with an edit call, empty patches, tasks stopped by the cap, median call of the first edit, `edit_file` invocation failures, resolved set.

Decision rules (fixed before seeing results; mean of 2 repeats vs control; noise reference +-2 per run, only 21 of 30 tasks runnable):
- Runs with an edit go from ~11-17/30 to >=25/30 **and** resolved >= +2: H1 confirmed; v9 tunes the number (6 or 10).
- Runs with an edit go up but resolved <= +1: editing is not the bottleneck; v9 targets localization (graph tools with qualified names, examples, bounded read-only sub-agent).
- Runs with an edit barely change: prompts do not control the behavior; v9 moves to adapter training (successful short trajectories; ~19 already in the traces).
- Resolved drops on tasks that used to pass: undo the Commit Rule first, then the `edit_file`-after-one-failure rule.
Reserved for later: final cap versus the scorer's concurrency, smaller base models (12b, e4b, e2b are allowed), per-task test-environment calibration.

### `v8_explore` result (2026-10-19): H1 not supported; v8 is worse than the control

Measured on Thunder, alternating, dev30, 2 repeats each (full tables in `results/thunder_dev30_2026-10-18.md`): control (`think1k`) resolved **7, 8, 6**; `v8_explore` resolved **4, 4**. Runs with an edit did not rise (v8 14 and 12 of 30, control 15 and 14; target was >=25) and the Commit Rule was broken as often as in the control (21 and 23 vs 15-21 runs). By the pre-registered table: outcome **C** (the prompt does not control the behavior) and **D** (regression on tasks that used to pass). Per the stated undo order, drop the Commit Rule first, then the `edit_file`-after-one-failure change (the two were bundled, so which one hurts is not isolated). **Do not submit `v8_explore`; the zip `dist/v8_explore/submission.zip` is superseded.** The control configuration (`v6_bundle` + `thinking_budget` 1024) is the best measured candidate so far (mean 7/30 on Thunder, 5/30 with 4096), but that is a prompt-and-sampling difference of +-2 with three runs, not a proven gain, and it does not exist as a directory in `submissions/` yet.

Facts to carry into the next version:
- Only 8 of 30 dev tasks were ever resolved in 5 runs and 3 always (fastapi_13537, fastapi_14077, rich_3718). 13 of the 21 runnable tasks are never solved, most of them never produce a patch. With the 30 min cap on Kaggle, v2/v3 solved some of them (fastapi_11194 in ~9 min), so the 4 min cap probably blocks them. The real trade-off is cap versus the scorer's total time, which is still unknown (concurrency of the scorer, Code Requirements page not read).
- Loops of >=4 identical consecutive tool calls happen in 1-8 of 30 runs in every version, mostly ending in an empty patch. Prompt rules do not stop them.
- Untested idea from the harness README: the `budget_warning` appended to every tool response only fires when `max_tool_calls >= 20` and <= 10 calls remain; with 60 calls it never appears in 4 min (~20 calls fit). A lower `max_tool_calls` (about 24) would make the harness itself warn inside the real window.
- Prompt-only behavioral rules gave no measurable effect here; the remaining levers are structural (budgets the harness enforces, a different base model size, adapter training on short successful trajectories), or accepting a longer cap if the scorer allows it.
- Thunder: instance deleted 2026-10-19 ~00:30 UTC without a new snapshot; the snapshot `gemma4-swe-env-2026-10-18` still holds the environment and the first runs.

## v7_think1k ready to submit (2026-10-19)
`submissions/v7_think1k/` = `v6_bundle` with `thinking_budget` 1024 (only `configs/sampling.yaml` differs). Measured on Thunder dev30: 7, 8, 6 resolved (v6_bundle: 5). Validated on harness 0.2.7 locally.
Zip: `dist/v7_think1k/submission.zip` (176033 bytes), sha256 a6bb5b2d0143beb1f629320ad8fa94571bb27ddbce116a5ac3ee5ce6268aa6d8.
Purpose: first official Kaggle score, a baseline for all later versions. Do not edit after it has been measured.

## KD-0 environment rebuilt on Thunder (2026-10-23)

- The snapshot was deleted on 2026-10-23 (to save ~$0.33/day), so the environment was rebuilt on a new instance (id 0, A100 80GB x1, 250 GB disk, template `base`, created 11:13 UTC). Build took about 40 min of wall time, mostly downloads (~40 MB/s shared for the competition data and the QAT model; ~120 MB/s alone for the bf16 model). Script: `thunder/setup_env.sh`; extra notes in `thunder/README.md`.
- Differences from the 2026-10-18 recipe: `google-adk==1.36.1` pins `mcp<2`, so `mcp>=2` must be installed in a separate last step (one `uv pip install` with both fails to resolve). `flask` needed `--ignore-installed blinker` in the system Python. The sandbox patch (skip `sys.prefix` when writing `_host_env.pth`) was applied again. The system-Python test set is the one in `thunder/README.md`; the 2026-10-18 set was not saved, so it may differ slightly (pytest 9.1.1, starlette 0.52.1, pydantic 2.13.4 as before; no `inline_snapshot`, no `dirty_equals`).
- The repo's `validate_submission.py` fails under swegemma 0.2.11 (it imports `setup_gemma_model_registry`, which was removed); it was not run. `evalrun.py` does not use it.
- Verified: QAT serves with LoRA enabled (KV concurrency 10.27x at 32k) and resolves `rich_3718` in ~2.1 min.
- bf16 teacher: Kaggle model `google/gemma-4/transformers/gemma-4-31b-it/1` (62.5 GB, 2 shards, dtype bfloat16) downloads with the same token, no extra gating. Config read: hidden_size 5376, 60 layers, 32 heads / 16 KV heads, head_dim 256, 5 sliding (window 1024) : 1 full layers, vocab 262144. It serves on one A100 with LoRA off and `gpu_memory_utilization` 0.95 (weights 58.9 GiB, KV 14.79 GiB, concurrency 3.05x at 32k). A one-task smoke ran at ~21 tok/s per request against ~30 for the QAT model.
- Kaggle token shredded on the instance after the downloads. Still to do by the user: revoke the Kaggle token and remove the local key `~/.ssh/thunder_gemma4` when done. The instance was created with an auto-generated key whose private half was printed in the tool output; the instance holds only data and wheels, but delete it when finished.
- State at the end of the build: instance 0 running and idle (vLLM stopped), billing $1.09/h. No dev30 run of KD-0 has been executed yet.
- **KD-0 launched 2026-10-23 12:50 UTC** on instance 0: `~/run/kd0_queue.sh` serves the bf16 model (`serve_bf16.py`) and runs `evalrun_bf16.py --dev 30 --concurrency 3` twice (`kd0_bf16_r1`, `kd0_bf16_r2`) with `v7_think1k_bf16`. Run 1 started 12:53:34. Expected about 45 min per run (30 tasks / 3 parallel x ~4.5 min), so both done around 14:30 UTC (estimate). Results land in `~/results/kd0_bf16_r*/` on the instance; copy them out (and the traces) before deleting it. The control for the gate is the QAT arm already measured: 7, 8 and 6 resolved (`results/runs.md`), with the caveats listed in `TRAINING_PLAN.md` section 4b (bf16 ~21 tok/s vs ~30, no placeholder adapters, test-dependency set possibly different from 18 Oct).
- **T1 and T3 run 2026-10-23 on the same instance** (see `TRAINING_PLAN.md` section 4 and `results/runs.md`): T1 passes (NF4 + LoRA r=16 trains at 314 tok/s at 8k tokens, 203 tok/s at 16k, peak 45 GiB), T3 passes (vLLM loads the adapter on the QAT model, 2/2 smoke). KD-0 gate failed (bf16 5/30 twice vs QAT 7, 8, 6). Next in the plan: T4 (trajectory dataset, CPU) and the choice of the trajectory teacher; T2 (overfit test) was skipped. The instance is still running and idle; adapter files `~/t1_adapter` and `~/proj/v7_t1adapter` exist only there.
- **Instance 0 deleted 2026-10-23 (~15:40 UTC) at the user's order.** All results were copied first (`results/kd0_bf16_r1`, `kd0_bf16_r2`, `t1_feasibility`, `t3_smoke`). Thunder now has no instances, snapshots or sandboxes, so nothing accrues. Billing this period (`get_upcoming_invoice`): $13.49 accrued (A100 638 min $11.59, snapshot storage $1.51, disk $0.39), `current_credit` 20. Reading: remaining credit = `current_credit` − accrued subtotal ≈ **$6.51**. This matches the $11.66 the user reported earlier (20 − 8.34), which settles the earlier doubt about whether the credit figure was net. The Kaggle token should be revoked and `~/.ssh/thunder_gemma4` removed by the user. Rebuilding the environment from `thunder/setup_env.sh` costs about 40 min (~$0.7).
- **Format cause found and retrain prepared 2026-10-23 (CPU, no spend).** The QAT server renders tool results natively inside one model turn; the T4 data used separate `tool` turns (see `TRAINING_PLAN.md`, 'Cause found'). New: `train_data/check_format.py`, `render.py` format-B functions, `build_sft_v2.py`, `check_gate_v2.py`, `thunder/t6_train.py`; data `data/train/sft_v2.jsonl` (not committed). Not run on a GPU. Awaiting the official score of `v7_think1k` (submitted 2026-10-23) before spending credit.
- **Official score of `v7_think1k` (submitted 2026-10-23): 0.08** (v6_bundle: 0.06). The gain is about one task in ~60 on the public half, inside the noise. Dev30 had suggested more (6-8 vs 5 of 30). Public leaderboard 2026-10-23: top 0.24, median 0.13. `results/runs.md` row `submit_v7_prepared` has the score.
- **T4 done 2026-10-23** (CPU only, no Thunder spend; credit still about $6.5): dataset A built and gated, see `results/t4_dataset/REPORT.md` and the T4 result in `TRAINING_PLAN.md`. Open: the constant 74-token static-prefix offset vs vLLM's prompt-token counts; whether completions end with `<|tool_response>`; which of the two files (per-turn or packed) trains better. Next: T5, which needs a GPU (this machine has none): about 2.8 h on a Thunder A100 for 3 M tokens (~$3, plus ~$0.7 to rebuild the environment), or Kaggle's free quota.
- **T5 done 2026-10-23** (Thunder instance 0 created 16:49 UTC, training about 17:33-20:22 UTC): LoRA r=16 on the packed SWE-smith file, 39 steps, 2.8 h. Held-out NLL 0.8117 -> 0.2571; train loss flat at about 0.2 from step 15. Adapter (233.6 MiB, bf16) copied to `results/t5_train/export/` with matching SHA-256 (see `results/runs.md`, row `T5_train`). **No dev30 measurement yet**: the next gate is T6 (adapter vs. control 7/8/6, two runs, pass if >= +3 resolved). Credit reported by the user after adding $10: $12.58 (not checked in the dashboard). The instance is still running at $1.09/h until deleted; delete only on the user's order. Unverified before T6: whether an adapter trained on the NF4-quantised bf16 model helps when served on the QAT w4a16 model (T3 only showed it loads and shifts logits); the completion-end token `<|tool_response>` and the 74-token offset are still open.
- **T6 smoke failed 2026-10-23 (~20:46 UTC)**: with the T5 adapter as `main_lora` (`submissions/v9_sft1`), `rich_3718` loops on one `find` call (about 58 repeats, 60 calls, empty patch), where the control resolves it in ~2 min. dev30 was NOT run (the queue was stopped at once to save credit). The vLLM environment was rebuilt on instance 0 first (venv-vllm, wheelhouse v31, sandbox patch, system-Python test deps; QAT model and competition data downloaded; token shredded). Still running and billing. Data facts checked locally: the packed training set has thoughts of median 86 characters (5% empty) and no repeated consecutive calls, so the loop is not copied from the data.
- **Instance 0 deleted 2026-10-23 (~21:15 UTC) at the user's order.** Before that: the checkpoints `ckpt_20`/`ckpt_30` also loop in the smoke (empty patches), and the raw-token probe showed the end token is right but the adapter restarts the SWE-smith opening at every step (`results/runs.md` rows `T6_smoke_ckpts`, `T6_raw_probe`). Lost with the instance: the checkpoints and the smoke traces (the final adapter is in `results/t5_train/`). Thunder now has no instances or snapshots. Billing this period: subtotal $18.35 (A100 901 min $16.37, snapshot storage $1.51, disk $0.47), `current_credit` 30, so remaining credit by the formula = **about $11.65**. Decision: submit the no-adapter control `v7_think1k` to Kaggle first (public leaderboard of 2026-10-23: 3,561 teams, top 0.24, median 0.13, ours 0.06 at ranks ~2,900-3,055; CSV in `results/leaderboard_public_2026-10-23.csv`); retraining on the per-turn file (about $3) only afterwards, if useful.

**2026-10-24 T6b:** retrain on format-B data finished (NLL 1.0853 -> 0.1538). Smoke no loop, dev30 3/30 vs control 6-8/30. Adapter not submitted. See `results/runs.md` rows `T6b_*` and TRAINING_PLAN.md.

**2026-10-24 revisão:** ver `results/REVIEW_2026-10-24.md`. Conclusão: SFT LoRA pequeno (T5/T6b) não compensa face ao controlo; dev30 não distingue variantes (EP ≈ 2.4 tarefas); prioridade = protocolo de medição (97 tarefas executáveis, emparelhado, ≥3 corridas) e teste da hipótese de velocidade/teto no hardware do avaliador antes de novas variantes de prompt.

**2026-10-24 Kaggle speed test prepared:** `NoteBooks/run_v7_think1k_v7_think1k_kaggle_speed.ipynb` (8 tasks, conc 4, v7_think1k embedded; `make_baseline_notebook.py` gained `--conc=N`). To be run by the user on Kaggle (GPU L4x4, internet off); results go to `results/kaggle_speed/`.

**2026-10-24 Kaggle speed test done:** 7/8 on L4x4 (control A100: 6–7/8), so hardware speed does not explain the official-vs-dev30 gap. Results in `results/kaggle_speed_run/`. See `results/REVIEW_2026-10-24.md` section 9.

**2026-10-24 97-task protocol prepared:** control arm notebooks `NoteBooks/run_v7_think1k_v7_think1k_runnable_r{1,2,3}.ipynb` (97 runnable tasks, conc 4). Run them on Kaggle L4x4; extract each result zip to `results/runnable97/rN/`. Generator gained `--tasks=runnable`.

- 2026-10-24: controlo `v7_think1k` nas 97 tarefas executáveis: r1 21, r2 24 (r3 = 22; controlo completo, média 22.3). Traços: 51 % das corridas nunca editam, tempo por passo = tokens de saída (prompt irrelevante). `submissions/v11_min` (prompt curto) + 3 notebooks prontos; correr depois da r3, `v11_min` r1 primeiro (parar se < 16). Seguinte alavanca a testar: `thinking_budget` 256/0. Detalhes em `results/REVIEW_2026-10-24.md` §10.

- 2026-10-25: avaliada a ideia de ferramentas/skills mais eficientes (REVIEW §11): localização a nível de ficheiro já funciona (ficheiro ouro lido na chamada ~2), skill de localização não recomendada. Preparado `submissions/v12_think256` (v7_think1k com `thinking_budget` 256) e notebooks `NoteBooks/run_v12_think256_v12_think256_runnable_r{1,2,3}.ipynb`; correr depois de `v11_min` r2/r3.

- 2026-10-25: avaliado paralelizar (várias chamadas por passo): poupança estimada 19–38 s por corrida (≈ 8–17 %), conversão ≲ +0.7 tarefas, abaixo do ruído; não se constrói `v13_multicall` agora (REVIEW §12). Ordem: `v11_min` r2/r3, depois `v12_think256`.

- 2026-10-25: avaliado best-of-n em paralelo (REVIEW §13): teto simulado +5 tarefas (21.7 → 27.0 com 3 ramos), mas exige ramos isolados sem `edit_file`, não há cancelamento no `ParallelAgent`, e um atraso de 10 % dos ramos anula o ganho; concorrência oficial desconhecida. Não construir agora; ordem `v11_min` r2/r3 → `v12_think256`.
