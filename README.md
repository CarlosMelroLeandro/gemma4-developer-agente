# Gemma 4 Developer Agent: a declarative SWE agent on a fixed 31B model

Our entry (team **mellean**) for the Kaggle competition `gemma-4-developer-agent`. The task: submit a *declarative* agent (YAML, prompts and optional LoRA adapters, no Python) that runs on one fixed model (`gemma-4-31b-it-qat-w4a16-ct`) and resolves real GitHub issues, SWE-bench style. The score is the fraction of tasks whose hidden tests pass.

## Result

| | |
|---|---|
| Final private leaderboard | **rank 4609**, score **0.12** (`v7_think1k`; public 0.08) |
| Movement from the public leaderboard | up **1337** places |
| Scored submissions | `v6_bundle` 0.05, `v7_think1k` **0.12**, `v15_budgetwarn` 0.10 (private). Four earlier ones failed with notebook timeouts or Kaggle errors, see `results/runs.md`. |

This is not a winning entry. The value of the repo is the record of what did and did not work, with the measurements behind it.

## What is here

| Path | Contents |
|---|---|
| `paper/paper.md` | Final write-up (2026-12-11): failure decomposition (localise x emit edit x edit correct), paired-by-task evaluation protocol, eight interventions that did not beat the control. `OUTLINE.md` maps every number to a source file. |
| `PROBLEMA.md`, `PLAN.md` | Problem statement and working protocol with stage gates. |
| `results/runs.md` | Chronological log of every run and submission. |
| `results/` | Summaries and decision rules fixed before each run (`first_edit/`, `runnable97*`, ...). Raw traces are not included. |
| `submissions/` | Candidate agents `v1` to `v15` (YAML and prompts; adapters' weights removed). |
| `thunder/`, `train_data/` | Scripts for local probes, SFT data conversion and LoRA training attempts. |
| `docs/` | Strategy notes and the competition forum/error notes. Most are in Portuguese. |
| `validate_submission.py`, `make_*.py` | Offline validation and notebook/zip builders. |

## Main findings

- Emitting an edit within the budget is the dominant loss: about half of the runs never edit, and that is a property of the task (36 of 71 tasks never edit in three of three runs).
- Cheap levers (prompt rules, a lower thinking budget, a shell edit route, the harness budget warning, two adapters) did not beat the control under a paired-by-task protocol with rules fixed in advance.
- The public Docker image resolves the gold patch for only 52 of 129 tasks, which explains much of the gap between local and official scores.
- We did not audit the scorer. The first-place write-up reports that the submitted patch could influence the pytest report the harness reads, so leaderboard positions (ours included) are not a clean measure of agent quality. See section 9 of `paper/paper.md`.
- Run-to-run noise is large (control: 21, 24, 22 resolved on 97 tasks), so one run only shows a large loss; a gain needs three runs.

## Not included

The competition data (`data/`, 21 GB), the harness wheels, model weights and adapters, notebooks with embedded submissions, and the reference repos cloned under `Tools/`. Get the data from the competition page. The third-party "Patchsmith" runtime we tested once is omitted; its source is credited in `results/runs.md`.

## Language

English is the language of record. Some older notes (`PROBLEMA.md`, `docs/`) are in Portuguese.

## License

MIT (see `LICENSE`).
