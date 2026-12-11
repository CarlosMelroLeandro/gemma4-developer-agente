# T4 report: SFT dataset from SWE-smith trajectories (2026-10-23)

Code: `train_data/` (`convert_smith.py`, `render.py`, `build_sft.py`, `check_gate.py`, `tools_schema.json`, `user_template.txt`). Large outputs are in `data/train/` (not in the repo): `conversations.jsonl` (343 MB, 8,603 converted trajectories), `sft_v1.jsonl` (per-turn samples), `sft_v1_packed.jsonl` (whole trajectories). Regenerate: `.venv/bin/python -I train_data/convert_smith.py && .venv/bin/python -I train_data/build_sft.py && .venv/bin/python -I train_data/check_gate.py`.

## Source and conversion

`SWE-bench/SWE-smith-trajectories`, split `xml` (26,076 rows; Claude 3.7 Sonnet and 3.5 Sonnet), resolved only: 11,503. Converted to the harness tools (run_command, read_file, edit_file, write_file, submit_patch) with the response envelopes of HARNESS_README section 6: **8,603** kept.

Dropped (counts): edits or writes a test file 1,383 (writes 1,249 + edits 134); `view` error observations 1,061 (invalid `view_range`); `insert`/`undo_edit` 22; multiple or no call in a turn 52; no `<pr_description>` 73; str_replace with unknown observation 64; more than 60 turns 164; unparsed views 45 + too-short abbreviated views 33.

Choices, all to fit what the agent sees at inference:
- `/testbed` becomes `/workspace`; paths become workspace-relative; `cd /testbed &&` is removed.
- Scratch scripts the agent created at the repo root (reproduce*, test_*, edge*, ...) are moved to `/tmp` (anything untracked in `/workspace` lands in the patch).
- The trajectory is cut at the first `submit` and ends with `submit_patch()`; the review-stage second submit and cleanup steps are dropped.
- Directory `view` becomes `run_command find ... -maxdepth 2`. A file `view` becomes `read_file`; SWE-agent's abbreviated view of large files is converted to its leading contiguous run (a real prefix of the file), capped at 150 lines / 10,000 characters as in the harness.
- Claude's text before the call becomes the thought channel (capped at 600 characters); the history keeps only the calls, as the served model does.
- Task prompt: the real harness user template (`train_data/user_template.txt`, taken from a real trace) with the PR description; system prompt: `submissions/v7_think1k/prompts/system.md` plus the ADK identity line.

## Selection

Eligible: first edit within the first 13 calls, a command after the edit, first and edit samples within 12,000 tokens: **5,564** trajectories. Per-trajectory samples: `first`, `edit`, `verify`, `submit` (the ones that fit 12,000 tokens). Budget 3.0 M tokens, at most 2 trajectories per `instance_id`, random order (seed 0).

| File | Content | Tokens | Supervised tokens |
|---|---|---|---|
| `sft_v1.jsonl` | 407 per-turn (prompt, completion) samples from 114 trajectories, 65 repos | 2.99 M (mean 7,352 per sample, max 11,996) | about 72 k (mean completion 177) |
| `sft_v1_packed.jsonl` | 329 whole trajectories, 87 repos, mean 12.4 calls | 3.00 M (mean 9,105) | **601,758** |

The per-turn file is faithful to inference (history without earlier thoughts, one supervised call per sample) but spends compute re-reading the same context for about 177 supervised tokens. The packed file supervises every turn in one pass (8x more supervised tokens for the same compute) at the cost of keeping earlier thoughts in the context. Which is better is a T5/T6 question; both are provided.

Hygiene: SWE-smith has 125 repos and none is fastapi, rich, requests or httpx (the 129 competition tasks); no dev task or gold patch is in the data.

## Gate (`results/t4_dataset/gate_output.txt`)

- **A. Token ground truth.** 120 prompts from 62 real traces (vLLM records `prompt_tokens` per step). Our rendering is lower by a constant **74 tokens** (62 in one trace after a context compaction), the same at every step of a trace and across traces. A constant offset means every message pair (assistant call + tool response) renders to the same number of tokens as in vLLM; the offset lives in the static system/tools prefix. 17 of the original 91 tokens were the ADK identity line, now included; **74 are unexplained** (candidates: something ADK or LiteLLM adds to the tool declarations). Outliers up to +2,512 are steps after ADK compacted the history, which we do not reproduce.
- **B. Structure.** Tools, argument keys and response keys of the converted data are a subset of those seen in real traces; the shapes for `edit_file` ok/error, `read_file` ok, `run_command` ok/error, `write_file` ok and `submit_patch` ok are identical. Not covered by the data: `get_status`, `read_file`/`write_file` errors, the graph tools, and the `budget_warning` key.
- **C. 20 random samples:** 20 of 20 pass (prompt starts `<bos><|turn>system\n<|think|>`, nine tool declarations, ends `<|turn>model\n`; completion has the thought channel, exactly one call with valid tool and arguments, ends with the stop token; special-token ids 105, 106, 48, 49, 100, 101 confirmed).

Verdict: pass for the format; the 74-token static offset is documented, not closed.

## Assumptions to verify at the start of T5 (needs a GPU)

1. Completions end with `<|tool_response>` (eos id 50). The base model might end with `<turn|>` (id 106) instead; both are stop tokens. Check the base model's next-token distribution after `<tool_call|>`.
2. The raw prompt vLLM builds: capture it once (request logging) to explain the 74 tokens.
3. Thought channel: assumed `<|channel>thought\n...<channel|>` before the call, as the vLLM reasoning parser documents.

## Approximations in the data

Bash exit codes are not in the dataset; non-zero is inferred from the output text (Traceback, "No such file", failing pytest lines). The `edit_file` diff is regenerated with difflib from old/new strings, not from the file. `read_file` `total_lines` is a lower bound for abbreviated views. SWE-smith bugs are synthetic and the repos are not the competition's, so this teaches the interaction pattern (early edit, correct tool arguments, scratch files in /tmp, verify, submit), not repo knowledge.


## Addendum 2026-10-23: the rendering is wrong for the QAT server

The 74-token offset of the gate was not noise: the T4 format (role `tool` turns) is what the bf16 server of KD-0 used, but the competition's QAT server renders each response natively inside the same model turn (format B). `train_data/check_format.py` shows a constant -30 token offset for B on QAT traces (slope 0.000) against a -3 token/step drift for the T4 format. `sft_v1*.jsonl` are therefore obsolete for training; `sft_v2.jsonl` (`build_sft_v2.py`, gate `check_gate_v2.py`) replaces them. The static -30 (QAT) and -74 (bf16) offsets remain unexplained. Details: `results/runs.md`, row `T4b_format_oracle`.
