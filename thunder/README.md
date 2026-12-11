# Thunder measurement scripts (2026-10-18)

Copies of the scripts used on the Thunder A100 instance. They need the environment described in `PLAN.md` ("Thunder Compute: setup and first measurements" and "two bugs that invalidated the first dev30 attempts"), in particular the wheelhouse `vllm` build and the patch that keeps the vLLM venv out of the sandbox.

- `serve.py`: starts vLLM with the harness settings (tp=1).
- `evalrun.py`: runs `Evaluator` on dev ids or `--dev N`, resumable, one JSON line per task.
- `queue2.sh`: the three dev30 runs of 2026-10-18.
- `queue3.sh` (alternating control/v8 runs, 2026-10-18/19) is not saved separately: it is `queue2.sh` with the run list `"v7_think1k ctrl_think1k_r1" "v8_explore v8_r1" "v7_think1k ctrl_think1k_r2" "v8_explore v8_r2"`.
- `collect_stats.py`: per-run and per-task statistics (loops, first edit, rule violations) from `results/<run>/` on the instance.

## KD-0 environment (2026-10-23)

- `setup_env.sh`: the steps that rebuilt the environment after the snapshot was deleted (vLLM venv, Kaggle downloads, wheelhouse v31, sandbox patch). The system-Python test dependencies were installed by hand: `sudo /usr/bin/python3 -m pip install --break-system-packages --ignore-installed blinker --find-links <data>/wheels pytest==9.1.1 requests rich pydantic==2.13.4 starlette==0.52.1 httpx anyio sqlmodel flask jinja2`.
- `serve_bf16.py`, `evalrun_bf16.py`: copies of `serve.py` and `evalrun.py` pointing at the bf16 teacher (`google/gemma-4/transformers/gemma-4-31b-it/1`, a Kaggle model), with LoRA off and `gpu_memory_utilization` 0.95 so 62.5 GB of weights fit on one 80 GB card. Use with a submission copy without `adapter:` and without `adapters/` (here `v7_think1k_bf16`, made on the instance).

## Replay probe (2026-10-25) and C5 (prepared 2026-11-01)

- `replay_probe.py` (conditions c1-c5), `run_replay.sh` (C1-C3), `run_c4.sh`, `run_c5.sh`, `single_turn_common.py`, `single_turn_verify.py`, `serve_base.py`.
- C5 (heredoc with a quoted delimiter): rule and cost in `results/first_edit/C5_DECISION_RULES.md`; run `run_c5.sh` (never-edit prefixes; `ALL=1` for all).
