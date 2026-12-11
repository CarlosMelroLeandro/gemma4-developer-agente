# Gold patch in the public Docker sandbox (2026-11-01)

Phase 2 only, no model: the gold `patch` of each of the 129 tasks is applied and the hidden tests run in
`swebench-sandbox:latest`, built from `data/.../docker/Dockerfile.public` (python:3.13-slim + the competition `wheels/`,
network off). Script `gold_docker.py`, raw results `gold129.jsonl`, per-task summary `summary.json`.

| Set | Tasks | Gold resolves in Docker |
|---|---|---|
| runnable (our 97) | 97 | 43 (rich 39/48, requests 3/13, fastapi 1/35, httpx 0/1) |
| blocked by our scan (32, all fastapi) | 32 | 0 |
| all | 129 | 43 |

Failure reasons of the 54 runnable tasks whose gold fails: `ModuleNotFoundError: typing_inspection` 34 (all fastapi),
fixture errors in `requests` 6 (httpbin-style fixtures), test failures 6 (rich 5, requests 1), httpx collection error 1,
`attr` missing 1, `rich_3486` 1 (tests pass but "Required test node did not pass").

Cause of the 34: `wheels/` ships `pydantic-2.13.4` and `annotated_types` but not `typing_inspection`, which pydantic 2.13
imports. Offline, pydantic cannot be imported, so every fastapi test run fails at collection.

## Reading against the control

- The control (`v7_think1k` r1-r3) resolved 21, 24, 22 on the Kaggle subprocess sandbox. Counting only the tasks whose gold
  also passes in this Docker image: **11, 12, 11** (all rich; the fastapi and requests resolutions disappear).
  11.3 / 129 = **0.088**, against the official 0.08 (v7_think1k) and 0.06 (v6_bundle). The un-adjusted 22.3 / 129 would be 0.173.
- 14 of the 28 tasks the control ever solved have a gold patch that fails in this Docker image (13 fastapi, requests_6644).
- This is a coincidence of numbers until shown otherwise. It is not proof that the official grader behaves like this image:
  the Dockerfile says "zero private wheels", so the real grader may carry a larger wheel set; the hidden test set can differ;
  and the public leaderboard covers a part of the tasks only.

## Not yet done

- Add `typing_inspection` (and check what else is missing) to a copy of the image and rerun the 34 fastapi tasks:
  tells whether that one wheel explains all of them, or whether the 1/35 is the whole story for fastapi in a public-wheels
  environment. Needs internet for one wheel on the host, not for the sandbox.
- Check whether `requests` fixture errors (6) and the 5 rich failures are environment or real.

## Addendum, 2026-11-01: adding `typing_inspection`

Test: a copy of `wheels/` with `typing_inspection-0.4.4` (the only pydantic 2.13.4 dependency missing from `wheels/`;
checked with `pip download pydantic==2.13.4`), passed as `--wheels`; all 67 fastapi tasks rerun, gold patch only.
Three traps, kept here so nobody repeats them:
- Putting the wheel in the Docker image does nothing: the harness unpacks wheels from the host `wheels_dir`.
- The harness caches the unpacked small wheels in `/tmp/swegemma_sp_cache_v8/sp_base.tar`, keyed by name only, so a changed
  wheels dir is ignored until that file is deleted. The first two reruns used the stale cache and showed no change.
- `gold_fastapi_imagewheel_NOEFFECT.jsonl` and `gold_fastapi_stalecache.jsonl` are those invalid reruns; the valid one is
  `gold_fastapi_ti.jsonl`.

| fastapi | Tasks | Gold ok before | Gold ok with `typing_inspection` |
|---|---|---|---|
| runnable by our scan | 35 | 1 | **10** |
| blocked by our scan | 32 | 0 | 0 (24 `inline_snapshot`, 5 `dirty_equals`, 3 other) |

So `typing_inspection` explains 9 of the 34, not all. The 25 runnable tasks still failing:
- 16 `TypeError: Router.__init__() got an unexpected keyword argument 'on_startup'`: the harness keeps the highest version
  of each wheel, so tasks from older fastapi versions get starlette 1.x, which removed `on_startup`. The same problem I met on
  Thunder (starlette 1.9). The wheels dir holds starlette 0.19 to 1.6 but only one is injected.
- 2 `inline_snapshot` missing (our scan did not flag them), 7 real test failures or other (not inspected).

Overall gold-passing tasks with this wheel added: 52 of 129 (rich 39, fastapi 10, requests 3, httpx 0).
Control r1-r3 restricted to those tasks: **11, 13, 12** (mean 12.0 / 129 = **0.093**), against the official 0.08 for `v7_think1k`.

Reading: the shipped harness code, run with the public `wheels/`, makes most fastapi tasks unresolvable even for the gold
patch (missing wheel, one starlette version for all tasks). Our Kaggle subprocess runs resolved 14 tasks that fail here.
If the official grader behaves like this code, the reachable score is about 52/129 = 0.40 at best and only rich (39 of 48)
carries real signal for us; the match with 0.08 holds with either wheel set (0.088 and 0.093). Still unproven: the
official grader may ship more wheels or per-task versions ("zero private wheels" is a property of this Dockerfile only).
