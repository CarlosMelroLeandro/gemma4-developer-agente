# Time to first edit, measured on the traces (2026-10-25)

Question: how long does the agent take to make its first edit, and how does that relate to resolution?

Data: ATIF traces and `task_results.jsonl` of the 97-task runnable protocol on Kaggle L4x4 (concurrency 4, 4 min cap): control `v7_think1k` r1-r3 (291 runs) and `v11_min` r1-r2 (194 runs; r3 not run). Script: `first_edit.py` (run with `python -I first_edit.py OUT.csv RUN_DIR...`); per-run tables: the two CSV files here.

Definitions. A call is any tool call except `submit_patch` and `get_status`. "First attempt" is the first `edit_file` or `write_file` call, whether or not it succeeded; "first ok" is the first one whose observation has `status: ok`. Times are the traces' `elapsed_s` (session clock, includes model and tool latency). Counts reproduce `runs.md`: control resolved 67 = 21+24+22, `v11_min` 38 = 21+17.

## Results

| | control `v7_think1k` (291 runs) | `v11_min` (194 runs) |
|---|---|---|
| runs with an edit attempt | 142 (49 %) | 130 (67 %) |
| runs with no edit at all | **149 (51 %)** | 64 (33 %) |
| resolved | 67 (23 %) | 38 (20 %) |
| **resolved given an edit attempt** | **67/142 (47 %)** | **38/130 (29 %)** |
| resolved given no edit | 1/149 | 2/64 |
| first attempt, resolved runs: median call (IQR) / median s (IQR) | 8 (6-12) / 121 s (77-147) | 4 (3-6) / 59 s (32-98) |
| first attempt, edited-not-resolved: median call / s | 7.5 / 135 s | 6 / 76 s |
| median seconds per call (runs >= 5 calls) | 13.5 (IQR 8.5-19.5) | 13.3 (8.9-19.5) |
| no-edit runs per run of 97 | 49, 50, 50 | 33, 31 |

Resolve rate by time of the first attempt (edited runs only):

| first attempt at | control | `v11_min` |
|---|---|---|
| < 60 s | 11/26 (42 %) | 20/55 (36 %) |
| 60-120 s | 22/41 (54 %) | 12/46 (26 %) |
| 120-180 s | 22/42 (52 %) | 3/22 (14 %) |
| 180-240 s | 10/32 (31 %) | 1/7 (14 %) |

By repo (control; runs, no-edit, resolved): rich 144 / 78 / 34, fastapi 105 / 59 / 30, requests 39 / 12 / 3.

## What this says

1. **The bottleneck is runs that never edit, not edits that come late.** Half of the control runs make no edit attempt (median 12 calls, 242 s, i.e. they spend the whole cap exploring), and only 1 of those 149 resolved. Among runs that do edit, the resolve rate is 47 %.
2. **A resolved run in the control makes its first edit at about call 8 and 121 s**, not "around call 5 / 58 s". The earlier figure came from the bf16 dev30 traces (`REVIEW` section 3) and does not describe the QAT control on the 97 tasks. `PROBLEMA.md` and `BRIEFING_LITERATURA.md` have been corrected.
3. **`v11_min` moves the first edit much earlier** (median 59-76 s instead of 121-135 s) and cuts no-edit runs from 51 % to 33 %, **but does not raise resolution** (20 % vs 23 %, within the noise of the control's SD 1.5 tasks/run) because the edits it adds are worse: resolve rate given an edit falls from 47 % to 29 %. Making the agent edit earlier converts no-edit runs into edited runs that mostly fail. This is the same pattern as `v8_explore` ("commit rule", which also did worse).
4. **Within `v11_min`, earlier is better** (36 % under 60 s, 14 % after 120 s), but in the control the curve is flat from 0 to 180 s and drops only after 180 s (31 %, little time left to finish). Together these suggest that time to first edit is not a cause by itself; what separates runs is whether the agent has located the right place.
5. **Speed is not the lever.** Seconds per call are the same in both arms (~13.4 s); the arms differ in what they do with the calls.

## Caveats

- Observational. Runs differ by task difficulty; the comparison control vs `v11_min` is by arm, not paired by task. A paired analysis (same task in both arms) would be the next step.
- `v11_min` has two runs, not three; the third was not run.
- `elapsed_s` is the trace clock under concurrency 4; absolute times depend on hardware and load.
- "No edit" includes runs that hit the cap and runs that submitted an empty patch early; they are not separated here.

## Paired by task (`paired_by_task.py`)

Same 97 tasks in both arms. Per task: control = mean over 3 runs, `v11_min` = mean over 2 runs. Bootstrap over tasks, 10,000 resamples, seed 0.

| | control | `v11_min` | paired difference per task (95 % CI) | tasks per run |
|---|---|---|---|---|
| resolved per run | 22.3 | 19.0 | -0.034 (-0.076 .. +0.003) | -3.3 (CI -7.4 .. +0.3) |
| edit attempted per run | 47.3 | 65.0 | +0.182 (+0.091 .. +0.270) | +17.7 |

The extra edits are real (the interval excludes zero). The loss in resolution is not significant at 95 %, but its whole interval lies below +0.3 tasks per run.

By how often the control edits a task:

| group | tasks | edits/run ctrl -> v11 | resolved/run ctrl -> v11 | resolved given an edit ctrl -> v11 |
|---|---|---|---|---|
| control rarely edits (edit rate <= 1/3) | 51 | 5.0 -> 26.0 | 1.3 -> 2.0 | 0.27 -> 0.08 |
| control mostly edits (>= 2/3) | 46 | 42.3 -> 39.0 | 21.0 -> 17.0 | 0.50 -> 0.44 |

Tasks where `v11_min` edits more than the control (41 tasks): resolved per run 4.0 -> 4.0. Same edit rate (44 tasks): 15.7 -> 14.5. Edits fewer (12 tasks): 2.7 -> 0.5.

Solved at least once: control 28 tasks, `v11_min` 23; both 22; only control 6 (fastapi_5077, fastapi_9425, rich_2943, rich_3454, rich_3777, rich_3882); only `v11_min` 1 (rich_3470).

## What the paired analysis says

1. **The extra edits do not pay.** `v11_min` adds ~21 edit attempts per run on tasks where the control rarely edits (5 -> 26), and they yield +0.7 resolved per run (1.3 -> 2.0). Edit attempts on those 51 tasks resolve 27 % in the control and 8 % in `v11_min`. The tasks the control avoids editing are mostly ones the model cannot solve; an earlier or more insistent edit does not change that.
2. **The loss is on tasks the control solved reliably.** The tasks that mostly edit lose 4 resolved per run (21.0 -> 17.0). The biggest drops are rich_2943 (1.00 -> 0.00) and rich_3777 (0.67 -> 0.00), where `v11_min` goes from always editing to never editing.
3. **What `v11_min` does on those two tasks** (all four runs, from the traces): it never edits and times out at 241 s with an empty patch, after 31-38 calls of which 19-26 are `read_file`, mostly repeated reads of the same file (rich_2943: `rich/style.py` read 4+ times in a row; rich_3777: `rich/console.py` read many times). The control on rich_2943 greps for `clear_meta`, reads `style.py` and `__hash__` and goes on to edit. **Corrected after the re-reading measurement below:** rich_2943 is a genuine loop (19 and 23 reads whose lines were all seen before, up to 7 identical calls in a row), but rich_3777 is not (2 and 4 redundant reads, no identical streak): there the agent reads `console.py` in new ranges and still does not reach an edit in the time available. Cause not established; one candidate is the new prompt's "reasoning in a few sentences", but this analysis cannot tell prompt wording from run-to-run variance (two runs per task).
4. **Consequence for the plan.** "Edit earlier" is not a lever by itself: it raises the edit rate and lowers the rate of correct edits, with a net change of about -3 tasks per run (not significant). Prefer interventions that improve localisation or stop repeated reads over ones that only move the first edit.

## Caveats (paired)

- Two runs for `v11_min` and three for the control, so per-task rates are coarse (multiples of 1/2 or 1/3); the group split uses the control's edit rate, which regresses toward the mean.
- The "only control / only `v11_min`" lists mix real differences with run-to-run flakiness (the flaky tasks of `runs.md` appear in them).
- The explanation in item 3 is a reading of four traces, not a test.

## Re-reading and repetition (`reread.py`, `reread_per_run.csv`)

All 485 runs. A read is *redundant* when its line span is fully covered by earlier reads of the same file in that run (reading a new range of a file is not redundant). A command is a *duplicate* when the same `run_command` string was issued before (re-running tests counts, so this is not purely waste). `max_streak` is the longest run of identical consecutive calls.

| arm / outcome | runs | calls | reads | redundant reads | duplicate commands | max streak |
|---|---|---|---|---|---|---|
| control, all | 291 | 17.1 | 6.0 | 1.57 | 1.64 | 2.7 |
| control, resolved | 67 | 16.3 | 4.8 | 1.06 | 2.49 | 3.1 |
| control, edited not resolved | 76 | 20.6 | 6.7 | 2.13 | 1.49 | 3.8 |
| control, no edit | 149 | 16.0 | 6.2 | 1.50 | 1.58 | 2.1 |
| `v11_min`, all | 194 | 17.3 | 6.0 | 1.57 | 2.09 | 3.2 |
| `v11_min`, resolved | 38 | 15.2 | 3.4 | 0.34 | 2.92 | 2.2 |
| `v11_min`, edited not resolved | 94 | 19.3 | 5.7 | 1.15 | 2.29 | 4.3 |
| `v11_min`, no edit | 64 | 16.8 | 7.9 | 2.89 | 2.28 | 2.8 |

Permutation tests (20,000 shuffles, seed 0):

| contrast | result | p |
|---|---|---|
| redundant reads per run, `v11_min` vs control, all runs | 1.57 vs 1.57 | 1.00 |
| same, no-edit runs only | 2.89 vs 1.50 | 0.065 |
| same, edited runs only | 0.92 vs 1.64 | 0.071 |
| resolved, runs with >= 3 redundant reads vs fewer (both arms pooled) | 5/68 (7 %) vs 100/417 (24 %) | 0.002 |
| no edit, runs with >= 3 redundant reads vs fewer | 33/68 (49 %) vs 180/417 (43 %) | 0.43 |

## What the re-reading measurement says

1. **Re-reading does not explain the runs that never edit.** In the control, no-edit runs have 1.5 redundant reads (9 % of their calls), the same as other runs. Runs with many redundant reads are no more likely to be no-edit than the rest (49 % vs 43 %, p = 0.43). The 51 % no-edit rate comes from something else: the agent keeps exploring new places (reads are 39 % of calls in no-edit runs, most of them of new lines) and does not converge within ~12 calls.
2. **Heavy re-reading marks a failing run, but only 14 % of runs have it.** With >= 3 redundant reads a run resolves 7 % of the time against 24 % (p = 0.002), pooled over both arms. In `v11_min` none of the 28 such runs resolved (control: 5 of 40).
3. **`v11_min` does not re-read more overall** (1.57 vs 1.57). The difference is confined to its no-edit runs (2.89 vs 1.50, p = 0.065, not significant) and its edited runs read less (0.92 vs 1.64, p = 0.071). Repeated commands are higher (2.09 vs 1.64), but in resolved runs they are mostly test re-runs.
4. **The earlier reading of rich_2943 and rich_3777 as one phenomenon was wrong.** rich_2943 under `v11_min` is a loop; rich_3777 is not. Two tasks cannot stand for the 149 no-edit runs.
5. **For the plan:** a loop-detection rule in the harness would address roughly 14 % of runs (those with >= 3 redundant reads) at most, and those resolve rarely anyway, so the expected gain is small. The larger group, no-edit runs that explore new ground, calls for something that helps localisation, not something that stops repetition.

Caveats: the redundancy rule ignores edits between reads and assumes 150 lines when `end_line` is missing; arguments with a stray quote (`start_line"`) were normalised; p-values are for single contrasts without multiplicity correction.

## What the first 5 calls touch (`first5.py`, `first5_per_run.csv`)

For each run, whether the first calls read or mention a file that the gold patch modifies (gold used for analysis only; files that the gold patch only creates are ignored; every one of the 485 runs has at least one existing gold file). "Touch" = `read_file` of a gold file, or a `run_command` whose text contains a gold path or basename. "Seen" = a tool output within the window contains a gold path. This is **file-level** localisation: reaching the right file does not mean reaching the right function or line. Groups are mutually exclusive in this order: resolved, edited-not-resolved, no edit (so "no edit" here is 148 control runs and 62 `v11_min` runs, after removing the 1 and 2 runs that resolved without an edit).

| control (291 runs) | n | touch a gold file in the first 5 calls | gold path seen in the first 5 | touch ever (whole run) | `read_file` of a gold file in the first 5 |
|---|---|---|---|---|---|
| resolved | 67 | 62 (93 %) | 62 (93 %) | 65 (97 %) | 90 % |
| edited, not resolved | 76 | 66 (87 %) | 72 (95 %) | 67 (88 %) | 87 % |
| no edit | 148 | 117 (79 %) | 123 (83 %) | 129 (87 %) | 74 % |

`v11_min` (194 runs) shows the same pattern with slightly lower values (touch in the first 5: 87 %, 82 %, 77 %).

Fisher exact tests (control): touching a gold file in the first 5 calls, resolved 62/67 vs no-edit 117/148, p = 0.017; touching it at any point, 65/67 vs 129/148, p = 0.025.

Style of the first 5 calls (control, share of calls): grep 40-45 % and `read_file` 39-41 % in all three groups; `cat`/`sed` 12 % in resolved, 16 % in edited-not-resolved and 8 % in no-edit runs. The first call is a grep in 84 %, 75 % and 86 % of the runs, respectively. The first calls of the three groups are hard to tell apart by tool mix.

Per-task consistency of "never edits" (control, 97 tasks, 3 runs each): number of runs without an edit per task = 0: 35 tasks, 1: 11, 2: 15, 3: 36. Under independence with the overall rate (51 %) one expects about 11, 36, 37, 13.

## What the first-5-calls comparison says

1. **Most runs that never edit do reach the right file, and early.** 79 % of them touch a gold file within 5 calls and 87 % at some point; only 19 of 148 never touch one. File-level localisation is therefore not what separates them from the rest, and my earlier suggestion that the larger group "calls for something that helps localisation" was too strong. The difference exists (79 % against 93 %, p = 0.017) but is modest, and the first calls look alike in tool mix.
2. **"Never edits" is mostly a property of the task, not of the run.** 36 tasks have no edit in any of the 3 control runs and 35 tasks have an edit in all 3, against about 13 and 11 expected if each run decided independently. The 51 % no-edit rate comes from about a third of the tasks where the agent, having found the file, does not produce an edit within the budget in any attempt.
3. **Consequence.** The gap is between finding the file and deciding what to change, on a subset of tasks, rather than between slow and fast starts. Interventions that act on the first calls (earlier edit, different search style) have little room. What could matter is what happens after the right file is open: how the agent reads it (150 lines per call), how it decides where the change goes, and whether the task statement says what to implement. This analysis does not test any of that.

Caveats: file-level only; "touch" by command text is loose (a mention of a basename counts); the gold patch can include files the issue does not name, which makes some "touches" lucky and some misses unavoidable; the first-5 window is a fixed call count, not a fixed time.

## The 36 tasks that never edit (`noedit_tasks.py`, `noedit_runs.csv`, `noedit_tasks.csv`)

The 36 tasks with no edit in any of the 3 control runs (108 runs) are compared with the 35 tasks with an edit in all 3 (105 runs). A *hunk region* is the old-file line range of a gold-patch hunk, context included. A hunk counts as *read* when the line range that `read_file` actually returned (start, end, from its observation) covers it entirely; it counts as *seen* when a read overlapped it or a `grep -n` output listed a line inside it. A first version of the script parsed `grep` output wrongly (it reported 0 matches); this was found and fixed before the numbers below.

| | never-edit tasks (36) | always-edit tasks (35) |
|---|---|---|
| repos | rich 19, fastapi 16, requests 1 | rich 16, fastapi 13, requests 5, httpx 1 |
| changed lines in the gold patch, median | 32 | 7 |
| hunks in the gold patch, median | 2 | 1 |
| gold file length, median (lines) | 1013 | 797 |
| runs that hit the 4-min cap | 107 / 108 | n/a |
| median calls per run | 11 | 14 |
| runs where a gold hunk was *seen* (read or grep) | 94 / 108 (87 %) | 99 / 105 (94 %) |
| runs that *read* a whole gold hunk with `read_file` | 85 / 108 (79 %) | 95 / 105 (90 %) |
| tasks where at least one run read a whole hunk | 33 / 36 | n/a |
| tasks where no run saw the hunk region | 3 / 36 (rich_3105, fastapi_15661, fastapi_13920 in part) | n/a |
| median call index of the first whole-hunk read | 3 | n/a |
| calls left after that read, median (mean) | 8 (10.6) | n/a |

What the calls after the whole-hunk read are (control, share of calls): never-edit tasks, 899 calls: grep 40 %, `read_file` 38 %, `cat`/`sed` 18 %, python/pytest 4 %, edit 0 %. Always-edit tasks, 1,337 calls: `read_file` 32 %, `edit_file` 22 %, grep 15 %, `cat`/`sed` 14 %, python/pytest 12 %.

Generation per step (all agent steps with a tool call): completion tokens median 128 vs 96, mean 280 vs 194, 90th percentile 933 vs 515; seconds between steps median 6.0 vs 4.0, mean 14.1 vs 9.0. Heredoc script writes (`cat > file <<EOF`) are 13 % of calls in never-edit tasks and 15 % in the others, but longer in the first (median 542 vs 242 completion tokens), and account for 29 % vs 25 % of all generated tokens.

`v11_min` on the same 36 tasks (72 runs): 29 runs edited (40 %), 24 of them after reading a whole hunk, and only 1 of those 29 resolved (3 of the 72 resolved in total, 2 without an edit).

Size of the gold patch, smallest first (changed lines): rich_3278 1, rich_3105 2, rich_3470 2, fastapi_13920 4, fastapi_15589 4, fastapi_5624 4, rich_3063 4, rich_3472 4, fastapi_11194 7, fastapi_9753 7, ... up to fastapi_15800 654 and rich_3930 12,714 (an outlier; use medians).

## What the 36 tasks say

1. **The agent usually has the right region in front of it and still does not edit.** In 79 % of the runs it has read a whole gold hunk, at about call 3, with about 8 calls left. This is not a failure to find the place (87 % saw it). Combined with the earlier finding, localisation at file and region level is not the bottleneck on these tasks.
2. **After seeing the region it keeps looking instead of changing.** In the never-edit tasks 96 % of the calls after the read are further reading and searching, none are edits; in the always-edit tasks a fifth are edits and an eighth are tests.
3. **These tasks are bigger changes, but not only that.** The gold patch median is 32 changed lines against 7 and 2 hunks against 1, and the files are longer. Yet 10 of the 36 are 7 lines or fewer (rich_3278 is a one-line regex change and all 3 runs read the hunk and never edited). Size explains part of the pattern, not all of it.
4. **They cost more per step.** Longer completions (median 128 vs 96 tokens, p90 933 vs 515) make each step slower, so these runs fit fewer calls in the 4 minutes (11 vs 14). The cap, not an early decision to stop, ends them (107 of 108).
5. **Forcing an edit does not fix them.** With `v11_min`, 40 % of these runs edit, but 1 of 29 edited runs resolves. The tasks are hard, not merely slow to start.
6. **One example, not a test.** In rich_3278 the three runs alternate heredoc repro scripts with regex/escape-sequence quoting, `sed -n` views of the same lines and more repro scripts, and never reach `edit_file`. Whether regex or escape-heavy content makes the `edit_file` call itself harder is a hypothesis the data cannot confirm.
7. **What would test it.** (a) Read the problem statements of the 10 smallest never-edit tasks and see whether the required behaviour is stated; (b) check whether those runs ever draft an edit that fails to parse (not logged as a call); (c) run a variant that asks for an edit after the first whole-hunk read and compare the edit's correctness, not only its existence.

Caveats: one trace clock and one model; "whole hunk read" uses the hunk with context, so a large hunk is rarely covered by a single 150-line read (the 79 % may be a floor); `read_file` coverage ignores `cat`/`sed -n` views, which are 14-18 % of the calls; the 36/35 split is defined from 3 runs and has regression to the mean; reading the region says nothing about understanding it.

## The ten smallest never-edit tasks: do the statements say what to implement?

Read by hand: statement (`problem_statement` of `tasks.jsonl`), gold patch and hidden test of the ten never-edit tasks with the smallest gold patches (1-7 changed lines). The verdicts are a judgment, not a measurement.

| task | gold (changed lines) | what the statement says | verdict |
|---|---|---|---|
| rich_3278 | 1 | the ANSI parser must ignore the `\x1b0`-`\x1b?` escape sequences; the stated behaviour is exactly the test | specified |
| fastapi_15589 | 4 | reject underscore header names when `convert_underscores=True` (the default) | specified |
| fastapi_11194 | 7 | a `File` parameter declared after a `Form` parameter gives 422; the order must not matter | specified |
| fastapi_9753 | 7 | dependables must work with `functools.partial()`, including async and callable classes | specified |
| fastapi_13920 | 4 | add support for PEP 695 `TypeAliasType`, and says to vendor `is_typealiastype` (the gold patch instead imports it from `typing_inspection`) | specified; wording and gold differ on how |
| fastapi_5624 | 4 | "fix hierarchical security scope propagation, see defect #5623" | topic only; the bug (a shared list mutated with `.extend`) has to be found |
| rich_3063 | 4 | "fix escaping trailing backslash, fixes #2987" | topic only; inferable from the `escape` function |
| rich_3472 | 4 | "fix for missing field in dataclass, fixes #3417" | topic only; inferable (a dataclass field without the attribute breaks the pretty printer) |
| rich_3105 | 2 | "Fix #3104 ... See #3104" and nothing else; the hidden test compares an exact HTML string containing `<code style="font-family:inherit">` | **not specified, not derivable offline** |
| rich_3470 | 2 | "Fix record and capture, fix issue 2563"; the fix is one extra condition (`not self._buffer_index`) | **not specified** (title names the area) |

Five statements say the behaviour clearly, three give only a topic, two give nothing but an issue number. The sandbox is offline, so the issue text is not available to the agent.

What the agent does in three of the specified tasks (control r1, from the traces):
- fastapi_15589: 8 calls in 191 s; three repro scripts of 517, 1,058 and 403 completion tokens, interleaved with four reads of small windows of the same function (`utils.py` 790-830, 750-780, 700-789, 831-850). No edit.
- fastapi_11194: 24 calls; four repro scripts (the first at 26 s), then a chain of short greps and reads (25-40 completion tokens each) following the call path from the router to `_extract_form_body`, ending with another repro script at 243 s. The edited function (`_extract_form_body`) is read at call 20-21. No edit.
- fastapi_9753: 18+ calls; repro scripts at 85 s, 143 s and 172 s; reads `models.py`, which is where the gold patch changes `_unwrapped_call`. No edit.

The `v7` prompt says a repro is "optional" and "worth one or two calls"; these runs wrote three or four. Across all never-edit control runs, heredoc-script steps take a median 22 % of the session time (always-edit tasks: 20 %), 64 of 108 runs write at least one (always-edit: 83 of 105), and the first script comes later (median 89 s vs 59 s). The share of time on scripts does not separate the two groups.

`v11_min` on these ten tasks (2 runs each, no repro guidance): edited in 12 of 20 runs, resolved 1 (rich_3470, 1 of 2, the task whose statement is only an issue number). On the five "specified" tasks it edited in 5 of 10 runs and resolved none.

## What the ten statements say

1. **Ambiguity of the statement explains at most part of the effect.** Two tasks cannot be solved from the statement offline (rich_3105, rich_3470) and three give a topic only; but five state the behaviour and the agent still produced no edit in three runs each.
2. **The agent has the region and a clear behaviour, and spends its budget on reproducing and on small reads.** In the three traces above the edit location is read, in two of them before half of the time, and the time goes to repro scripts and to re-reading neighbouring windows of the same function. Whether the cause is that the model cannot decide what to change, or that every step is slow, cannot be told from these traces.
3. **Removing the repro guidance (`v11_min`) lets more runs edit (12/20) but does not make them right (1/20 resolved).** This repeats the pattern of the earlier sections: moving the edit earlier, or asking for it, converts the failure from "no edit" to "wrong edit".
4. **So the limit looks like capability on the change itself**, not finding the place, not understanding the request, and not (only) time. A remaining test is to check whether the correct change appears in the agent's completions when it is allowed more time (the 8-minute cap run resolved 7/30, same as the 4-minute control) or more thinking; neither earlier measurement moved the result.

Caveats: ten tasks; the verdicts on the statements are my reading; the three traces are not a sample; `v11_min` has two runs per task.

## Can edit_file express the gold patch? (`gold_edit_test.py`, `gold_edit_hunks.csv`, `gold_edit_tasks.csv`)

No model is involved. For the never-edit and always-edit tasks, the gold patch's files were extracted from the task snapshots, every hunk was turned into an `(old_string, new_string)` pair (hunk text with its context lines, no final newline) and applied one after another with `swegemma.edit.apply_replacement`, the function behind `edit_file`. The result was compared with the same file patched by `patch` using the gold diff. 65 of the 71 tasks were analysed (31 never-edit, 34 always-edit); six large or rename-style patches could not be extracted (fastapi_14099, fastapi_14262, fastapi_15280, fastapi_15661, fastapi_15800, rich_3930).

| | never-edit tasks | always-edit tasks |
|---|---|---|
| tasks / hunks | 31 / 113 | 34 / 126 |
| hunks applied | 113 (100 %), all with the `exact` strategy | 126 (100 %), all `exact` |
| files equal to the gold-patched file | 41 / 41 | 54 / 54 |
| hunks whose strings contain a double quote | 71 (63 %) | 69 (55 %) |
| ... a backslash | 14 (12 %) | 10 (8 %) |
| ... a colon | 96 (85 %) | 105 (83 %) |
| ... a backslash followed by a quote | 1 (1 %) | 3 (2 %) |

## What the edit_file test says

1. **The edit logic is not the barrier.** Every gold hunk is expressible as one `edit_file` call and reproduces the gold file exactly, in the never-edit tasks as much as in the others.
2. **The character features that matter for serialising a tool call do not separate the groups.** Quotes, backslashes and colons are about as common in the never-edit tasks as in the always-edit ones, so the never-edit tasks are not systematically harder to write down as a call.
3. **The model's call path is a separate matter, and it does fail often in the runs that edit** (below). It cannot explain the never-edit runs, which made no `edit_file` call at all, failed or not; only 8 of 1,658 agent steps in them had no tool call.
4. **What this test does not show.** Whether the model, given the right change, emits a well-formed call. That needs the model (a GPU run).

## How edit_file calls fail in the runs that do edit (from all traces)

431 `edit_file` calls in the 142 control runs that used it (366 calls in 83 `v11_min` runs).

| outcome | control | `v11_min` |
|---|---|---|
| ok, exact match | 155 (36.0 %) | 118 (32.2 %) |
| ok, `unescaped` fallback | 84 (19.5 %) | 49 (13.4 %) |
| harness validation error: `old_string` missing | 167 (38.7 %) | 172 (47.0 %) |
| `old_string` and `new_string` identical | 3 (0.7 %) | 23 (6.3 %) |
| old_string not found | 12 (2.8 %) | 2 (0.5 %) |
| ambiguous match | 9 (2.1 %) | 2 (0.5 %) |

- **The missing-`old_string` errors are concentrated.** 17 of the 142 control runs with `edit_file` (12 %) had one or more; 6 of them had 8 or more in a row (up to 33 consecutive failures in one run, rich_3454). In the traces the argument object is split into spurious keys at colons inside the code (for example `': TextType'`, `': Optional[Console'`, a URL regex), so `old_string` never arrives. This is the parsing problem already noted in `Docs/forum.md`.
- **Those runs resolve less.** 4 of 17 (24 %) against 46 % for the 142 runs overall. The first `edit_file` call of a run succeeds in 126 of 142 runs (89 %); failures come from later calls, often in long failing chains.
- **Size of the effect.** About 17/3 = 5.7 such runs per control run of 97 tasks. If they resolved at the average rate instead of 24 %, the gain would be about +1.3 tasks per run (a rough upper figure; some of those tasks are hard anyway).
- **`v11_min`** has a larger share of failing calls (47 %) and many identical-old-and-new calls (6.3 %); on the 36 never-edit tasks its 72 runs made only 8 `edit_file` calls, none failing (the edits there were mostly whole-file `write_file` calls: 61 calls in 26 runs, against 8 `edit_file` calls in 5 runs). Why it switches to `write_file` on these tasks, and whether those rewrites are the cause of its low accuracy when it does edit, has not been examined.

Caveats: the test applies hunk text with context, which is cleaner than what a model sends; the 6 skipped tasks are the largest patches; the character features are proxies for serialisation hazards, not a test of the parser.

## Was the time budget the binding constraint? (`budget_time.py`, `budget_time_control.csv`)

Time is the step `elapsed_s` of the ATIF traces; the session cap is 240 s. Control arm only (291 runs).

- **Time left when the hunk is seen.** In the 85 never-edit-task runs where a whole gold hunk was read, a median 220 s remained (IQR 195-225).
- **Time resolved runs need after their first edit.** Median 21 s (IQR 12-52), 66 resolved runs. First edit of resolved runs: median 121 s.
- **Comparison.** 84 of 85 never-edit runs had more time left at the hunk than the median resolved run needed after its first edit, and 81 of 85 more than its third quartile (52 s).
- **Where the time goes.** No-edit runs (149; 147 end by timeout) have a median step of 10 s against 6 s in editing runs, 1.6 steps over 40 s per run against 0.9, and spend a median 69 s in steps that write or run a script (editing runs 44 s). 52 of 149 end inside a step longer than 40 s.
- **Reading.** Time was not short when the right code was in view; it is spent afterwards on slow steps and scripts. This does not say why the steps are slow: slow generation could itself be the model struggling to form the change, so it does not separate capability from hesitation.
- **Limits.** Selection: the 21 s is measured only on runs that did edit. The step time is the step's end time, so the first step includes startup. No test with a larger cap was run.

## Single-turn generation test (capability vs hesitation), 2026-10-25

Question: shown the right code and nothing else, can the model write a fix that passes the hidden tests, on the tasks where the agent never edits? Scripts: `thunder/single_turn_common.py`, `single_turn_gen.py`, `single_turn_verify.py`, `serve_base.py`; summary `single_turn_analysis.py`; per-task table `single_turn_tasks.csv`.

**Setup.** Thunder A100 80 GB, vLLM 0.19.1 serving the QAT w4a16 model, base model only (no adapter), thinking off, temperature 0.8, top_p 0.95, 4096 max tokens, 8 samples per task. Prompt = issue text + windows of +-40 lines around each gold hunk in the gold files (oracle localisation; the gold patch is used for analysis only) + a SEARCH/REPLACE format. Blocks are applied with `swegemma.edit.apply_replacement`; the patch is checked with the harness Phase 2 (subprocess sandbox, hidden tests).

**Verification environment.** The gold patch resolves 56 of the 71 never/always-edit tasks in this environment (30 of 36 never, 26 of 35 always); the other 15 fail for environment reasons (missing packages or versions, e.g. `inline_snapshot`, `pytest-httpbin`; a `pygments` change did not fix them). Only the 56 were used; 4 of them could not be unpacked (renamed files: fastapi_15661, 15280, 15800, rich_3930). Result: 52 tasks, 26 per group, 416 samples, 205 distinct patches (3 patches that looped in the tests were killed after ~5 min and counted unresolved: rich_3772, rich_4006).

| group | tasks | parsed / applied | mean pass@1 | tasks with pass@8 | control agent, resolved per run (same tasks) |
|---|---|---|---|---|---|
| never-edit | 26 | 208 / 205 of 208 | 0.255 (6.6 tasks) | 9 of 26 | 0.33 |
| always-edit | 26 | 208 / 206 of 208 | 0.611 (15.9 tasks) | 18 of 26 | 17.0 |

- **Reading.** On the never-edit tasks the model writes a passing fix in 25 % of samples and for 9 of 26 tasks in at least one of 8 (4 tasks in 8 of 8), against 0.33 tasks per run for the agent. So the failure on these tasks is not only a lack of capability: the model can write the fix when asked to in one turn. On the always-edit tasks single-turn (15.9) matches the agent (17.0).
- **But most still fail.** 17 of the 26 never-edit tasks have no passing sample in 8 tries, so for those either capability, or the information the oracle window does not give, is the limit. By repo: fastapi 5 of 11 tasks with pass@8 (mean pass@1 0.35), rich 4 of 15 (0.18).
- **Link to `v11_min`.** Forcing edits in the agent gave 1 resolve in 29 edit runs on the 36 never-edit tasks, against 25 % here. What differs: here the code window is given, the output is one block of text, and no tool-call parsing, long context or time budget is involved. The agent's edit step is where the gap opens; this test does not say which of those differences matters.
- **Caveats.** Oracle localisation (the window shows where the change goes, not what it is); temperature 0.8 and pass@8 are optimistic; thinking was off (the agent uses a 1024-token budget); 15 + 4 of 71 tasks excluded (different environment), so results are for the 52; the test environment is not the Kaggle one, and a patch that passes here could differ there; 8 samples per task is a coarse pass@1 per task (bimodal: never-edit 4 tasks at 8/8, 17 at 0/8, 5 mixed).
- **Cost.** About 1.2 h of A100 (~1.3 USD) for the run itself, plus ~0.5 h of environment setup.

## Single-turn test, round 2: agent's own context, with and without thinking (2026-10-25)

Question: does the single-turn result survive when the oracle window is replaced by the code the agent itself had read, and does thinking help? Scripts: `build_agent_contexts.py` (context = the `read_file` results of a control run before its first edit, up to 24 000 chars; 3 control runs per task = 3 contexts), `thunder/single_turn_gen.py --contexts`, `single_turn_analysis.py`, `single_turn_compare.py`; data in `single_turn_ctx/` (gen, verify, per-task tables).

Conditions, same 52 gold-verified tasks (26 never-edit, 26 always-edit), same model and verification as above, temperature 0.8: A = oracle window, thinking off, 8 samples/task (previous section); B = agent context, thinking off, 2 samples x 3 contexts = 6; C = agent context, thinking on as the harness sets it (`enable_thinking`, `thinking_token_budget` 1024), max 6144 tokens, 6 samples.

| group | A | B | C |
|---|---|---|---|
| never-edit, mean pass@1 | 0.255 | 0.186 | 0.173 |
| never-edit, tasks with at least one pass | 9/26 (8 samples) | 9/26 (6) | 10/26 (6) |
| always-edit, mean pass@1 | 0.611 | 0.667 | 0.538 |

Paired by task (tasks resampled, 10 000 draws): never-edit B-A -0.069 (CI -0.159..+0.011), C-B -0.013 (-0.096..+0.051); always-edit B-A +0.056 (-0.006..+0.131), C-B -0.128 (-0.244..-0.038).

- **Agent context vs oracle window.** Dropping the oracle window lowers never-edit pass@1 by 0.07 (interval includes zero) and leaves the number of tasks with a pass at 9 of 26. In 59 of 78 never-edit contexts (76 %) the agent had read a whole gold hunk. Samples from contexts that did contain it pass 23 %, from those that did not 5 % (2 of 38; condition B; C: 21 % and 5 %).
- **Thinking.** No gain on never-edit (C-B -0.013) and a loss on always-edit (-0.128, interval excludes zero). Thinking multiplies output length (median completion tokens per sample, never-edit: 1612 with thinking, 342 without) and 31 of 156 never-edit samples (20 %) end at the token limit, against 5 (3 %) without; 21 had no parseable block. The cost is time and tokens in the agent, where the cap is 4 minutes.
- **Reading.** With only what the agent has already read, the model writes a passing fix for about a third of the tasks the agent never edits (9-10 of 26), at 17-19 % of samples, and the agent itself resolves 0.33 per run on them. This weakens "the model lacks the capability" and "the localisation is the problem" as explanations for those tasks. It does not say why the agent does not write the edit.
- **Caveats.** Thinking was not run with the oracle window, so C-A mixes two changes (B isolates the context change, C-B the thinking change). 6 and 8 samples per task are coarse; intervals are by task and wide. 3 patches that looped in the tests were killed after about 5 minutes and counted unresolved in each round (in round 2 also tests of `test_cells`, `test_traceback`, `test_dependency_*`). The environment is not the Kaggle one. Contexts are the agent's reads only: grep and command outputs are not included.
- **Cost.** Second instance 15:32-16:50 UTC (about 1.3 h, about 1.4 USD at 1.09 USD/h; bill not checked).

## What differs between the agent's edit step and the single-turn prompt (no GPU), 2026-10-25

Question: the single-turn test writes a passing fix for about a third of the never-edit tasks from what the agent had read, yet the agent never edits them. What in the agent's runs differs? Data: the 291 control traces (v7_think1k r1-r3), 108 runs on never-edit tasks and 105 on always-edit tasks. Scripts: `step_tokens.py` (`step_tokens_control.csv`), `fix_in_scratch.py` (`fix_in_scratch.csv`); the per-step time and kind tables were computed inline from the same traces. Traces hold no reasoning text and no assistant messages (every agent step has an empty `message`), only tool calls, observations, token counts and times.

- **Context size does not differ.** Prompt tokens at the step after a whole gold hunk was read: median 6441 (never-edit) against 6161 (always-edit); at the first edit of editing runs 7646; at the end of the run 9562 and 9712. The 14 336-token compaction threshold is not reached. The single-turn prompts are smaller (a few thousand tokens), but editing runs write their edit at a larger context than that.
- **The shell route is not an alternative path.** Among the 108 never-edit-task runs, none has a non-empty patch; one run edited with a shell command and resolved. The prompt tells the agent to fall back to `sed -i` or `python3` after two failed `edit_file` calls, but the never-edit runs make no `edit_file` call at all.
- **The fix is mostly not written elsewhere either.** Counting exact gold added lines found in the agent's own `run_command` text (scripts, heredocs): at least one in 5 % of never-edit runs, half or more in none. This is a strict test (indentation and escaping differ), so it undercounts; one hand-read case (rich_3278 r1) wrote the right regex alternative into `/tmp/test_regex.py` and then did not apply it.
- **Never-edit runs spend more output per exploration step.** Mean completion tokens per step, never-edit against always-edit: `grep` 248 against 177, `read_file` 158 against 103. 9 % of their steps reach 1000 or more completion tokens (the thinking budget is 1024) against 4 %; those steps take a median 46 s and account for 35 % of the session time (21 % in always-edit runs). Steps under 300 tokens take about 3 s. Never-edit runs also have fewer steps (median 11 against 16). Example, rich_3278 r1: a one-line regex change, 7 calls in 222 s, five of them with 747-1113 completion tokens, no edit.
- **Task size.** The never-edit tasks with a passing single-turn sample are small: median 7 changed lines against 35 for those with none; of the 10 never-edit tasks with 7 or fewer changed lines, 5 have a passing sample (mean pass@1 0.25), of the 13 with 21 or more, 3 (0.14).
- **Reading.** Context length, edit-tool failures, a shell workaround and "the fix lives in a scratch script" do not explain the missing edits. What the traces do show is output-token and time use: on the tasks where the single-turn model succeeds, the agent spends its 4 minutes on a few thinking-capped steps and on repro scripts and never reaches `edit_file`. That fits the earlier lever in `REVIEW_2026-10-24.md` (tokens and time per step), and `submissions/v12_think256` (thinking budget 256, otherwise `v7_think1k`) is already prepared to test it. It does not prove it: the traces cannot show what the model was reasoning about, and the correlation of heavy steps with no edit is not a causal test.
- **Limits.** Descriptive comparison of two task groups that also differ in difficulty; step times include the harness overhead; the share of exact gold lines is a lower bound; the 4-minute cap and the Kaggle L4 throughput set the time scale and need not hold for the official run.

## Tool for the next arm: `compare_arms.py` (2026-10-25)

`python -I first_edit/compare_arms.py --control <r1 r2 r3 dirs> --cand <dirs> --label <name>` compares any candidate arm with the control (`runnable97/r{1,2,3}/results_v7_think1k_runnable_rN`) paired by task: resolved, edit attempted and runs ended by the cap, for all tasks and for the never-edit (36), single-turn-solvable (9), always-edit (35) and other tasks; mechanism (steps, steps with 1000 or more completion tokens and their time share, first edit time); per-task changes; tasks solved at least once. The predictions a thinking-budget cut should satisfy are listed in its header (P1-P5) and are checked, not decided, by the output. Example of the control against Kaggle folders of `v12_think256`:

```
cd results
python3 -I first_edit/compare_arms.py \
  --control runnable97/r1/results_v7_think1k_runnable_r1 runnable97/r2/results_v7_think1k_runnable_r2 runnable97/r3/results_v7_think1k_runnable_r3 \
  --cand <dir of v12 r1> <dir of v12 r2> <dir of v12 r3> --label v12_think256
```

Check on `v11_min` r1-r2 (the only other arm with traces): the tool reproduces the known totals (resolved 22.3 against 19.0 per run, paired -3.3; edits +17.7) and adds a split not seen before: the loss is on the always-edit tasks (18.0 -> 14.0 resolved per run, per-task CI -0.205..-0.043), while the never-edit tasks gain (0.33 -> 1.50, CI +0.000..+0.083; the 9 single-turn-solvable ones 0.33 -> 1.50, CI +0.000..+0.296). Edits on the never-edit tasks rise from 0 to 14.5 per run. So forcing edits does move the never-edit tasks, slightly, and costs more on tasks the agent already solves. Two runs only; the interval on the never-edit gain touches zero.


## Replay probe: preparation (2026-10-25, no GPU yet)

Plan: `~/.claude/plans/rippling-nibbling-sky.md` (session plan). Question: at the step where the agent has just read a whole gold hunk, does the model edit when it is the agent (C1: free choice, thinking 1024, T 0.2), when told to call `edit_file` (C2, no thinking, T 0.8), and when asked for SEARCH/REPLACE text inside the same history (C3, no thinking, T 0.8)? Reference B: the single-turn prompt with the same code. Decision rules were fixed before the run (`replay_analysis.py` header).

Built so far (CPU only):
- `build_replay_prefixes.py` writes `replay_prefixes.jsonl`: 123 prefixes (52 from never-edit tasks, 71 from always-edit tasks) from the 52 gold-verified tasks and the 3 control runs; the request is the one the harness sends (system text + the ADK identity line, task message, one assistant tool call and tool message per recorded step, the 9 tool schemas). Excluded: 19 never-edit runs where the hunk is never read, 7 always-edit runs that edited before the hunk was read, 7 never-edit runs whose context had already been compacted before the cut.
- **Fidelity gate passes.** Our token count of the rendered prefix (native Gemma 4 rendering inside one model turn) minus the prompt tokens vLLM recorded is exactly -30 for all 121 cuts with a recorded value and for 246 other steps (spread 0). This needed one correction: the traces store tool results with ASCII escapes (`\u2500`), the model was shown the characters; decoding them (`json.dumps(..., ensure_ascii=False)`) removed the only mismatch (13 prefixes, mostly `rich` tests with box-drawing characters). Four prefixes were then found to follow a context compaction (the prompt shrinks between steps) and are excluded.
- `thunder/replay_probe.py` (conditions c1, c2, c3; `--dry` prints the requests, `--selftest` checks classification and patch building on fabricated calls: exact edit, malformed JSON, missing `old_string`, `old_string` not found, grep, script, SEARCH/REPLACE text), `thunder/run_replay.sh`, `results/first_edit/replay_analysis.py` (tested on fabricated outputs).
- Changes against the plan: C3 keeps the tools offered (so the prefix and system turn are identical in all conditions) and the nudge says not to call any tool; forced `tool_choice` was dropped in favour of `auto` plus a nudge (named tool choice uses guided decoding and would bypass the native syntax and parser).
- `google-adk` 1.36.1 `AgentTool` (read-only check, for the follow-up `v13_editor`): the child runs in a fresh `Runner` with `InMemorySessionService`, the parent state (without `_adk*` keys) is copied into the child session, so `{problem_description}` is available; no context compaction configuration is passed, so a child agent has no compaction (the overflow seen in `v1_ctx`). That the child's `edit_file` calls count against the parent's tool budget is likely (tools are closures over the same `SwegemmaContext`) but not verified by running.
- Thunder credit by the invoice preview: subtotal 25.57 USD against `current_credit` 30 USD, so about 4.43 USD left. Estimated cost of the probe session about 1.9 USD plus disk.

## Replay probe: results (2026-10-25)

Setup as in the preparation section above: 123 prefixes (52 from 23 never-edit tasks, 71 from 25 always-edit tasks), request rebuilt as the harness sends it, same vLLM server and tool parser. Data: `replay/` (gen, verify, logs), `replay_results.tgz`; analysis `replay_analysis.py`, `replay_recorded_next.py`. Thunder session 20:45-22:02 UTC (about 1.3 h, about 1.4 USD at 1.09 USD/h; credit by the invoice preview was 4.43 USD before, about 3.0 USD now, bill not checked). Looping `rich` tests (`test_cells`, `test_traceback`) were killed after 60 s of CPU time by a watchdog and count as unresolved.

**Validity of the replay.** The prompt tokens vLLM reports for the rebuilt requests differ from the recorded ones by a constant -29 in all 484 C1 requests (-30 in the local gate: a static-prefix difference, not a per-step one). At the probed step the recorded runs did: never-edit prefixes grep 36 %, script in `/tmp` 32 %, read_file 28 %, no edit (and no edit within the next 5 steps); always-edit prefixes read_file 41 %, script 27 %, grep 23 %, edit_file 7 %, with an edit within the next 5 steps in 68 %. C1 gives the same mix (below), so the replay reproduces the agent's choices. The check written before the run ("C1 edit share should be high on the always-edit tasks") was wrong: the real agent also edits at this step only 7 % of the time there; the direct comparison with the recorded step replaces it.

| | never-edit (23 tasks) | always-edit (25 tasks) |
|---|---|---|
| C1 next call (agent as is, thinking 1024, T 0.2) | grep 41 %, read_file 26 %, script 25 %, **edit_file 1 %** (2 of 52 prefixes) | read_file 34 %, script 29 %, grep 27 %, **edit_file 6 %** (9 of 71) |
| C2 told "apply the fix now: call edit_file" (no thinking, T 0.8): emits edit_file | 27 % (other tools 73 %: script 28 %, grep 24 %, read_file 20 %) | 69 % (read_file 23 %, script 7 %) |
| C2: share of edit_file calls with missing arguments | 19 % | 24 % |
| C2: P(patch) / P(pass given patch) / pass@1 / tasks with a pass | 0.22 / 0.24 / 0.051 / 4 of 23 | 0.51 / 0.70 / 0.357 / 14 of 25 |
| C3 asked for SEARCH/REPLACE text, "do not call any tool" (T 0.8): text answers | 89 % (a tool call instead 11 %, mostly grep) | 99 % |
| C3: P(patch) / P(pass given patch) / pass@1 / tasks with a pass | 0.78 / 0.21 / 0.160 / 10 of 23 | 0.93 / 0.69 / 0.638 / 19 of 25 |
| B single-turn, same contexts | 0.254 | 0.667 |
| C2 - B (CI) | -0.167 (-0.297..-0.051) | -0.300 (-0.458..-0.151) |
| C3 - B | -0.017 (-0.138..+0.123), near B | -0.036 (-0.116..+0.053), near B |
| C2 - C3 | -0.150 (-0.266..-0.053) | -0.264 (-0.416..-0.124) |

(Intervals: bootstrap over tasks, 10 000 draws; labels as fixed before the run.)

**Reading.**
- **The decision is made as the agent makes it.** At the point where the hunk has just been read, the model explores (C1 edit share 1 % and 6 %, the same as the recorded step). Nothing in the replay suggests a different outcome from the harness.
- **The text route works inside the agent's history.** C3 is close to the single-turn reference B in both groups (-0.017 and -0.036): with the same history, the model writes a SEARCH/REPLACE edit 78 % (never-edit) to 93 % of the time and the edits are as often right as in B.
- **The tool-call route loses the edit.** C2 is much lower than both B and C3. Given that a patch exists, correctness is the same in C2 and C3 (0.24 against 0.21 on never-edit tasks, 0.70 against 0.69 on always-edit), so the whole gap is in how often an edit is produced: 22 % (never-edit) and 51 % (always-edit) as `edit_file`, against 78 % and 93 % as text. Two parts: the model does not call `edit_file` even when asked (73 % and 31 % of samples call another tool), and 19 % to 24 % of the `edit_file` calls it does make arrive with missing arguments.
- **Where the parsing failure sits.** In the 291 control traces `edit_file` is rejected for missing parameters in 168 of 431 calls (39 %); `run_command` in 0 of 2803 calls, including 586 heredoc scripts of more than 200 characters that contain a colon, and `read_file` in 0 of 1752. The failure is tied to `edit_file` (two long string arguments with code), not to code in a `run_command` argument. The control agent writes scripts to `/tmp` freely (25 to 32 % of its steps at this point).
- **Confound.** The C3 instruction forbids tools, the C2 instruction only asks for one. Part of the C2 gap may be a weaker instruction rather than the route. The 73 % of other tool calls in C2 show the model resisting the instruction in a way it does not in C3; they do not show why.
- **Against the pre-registered table.** Row 2 ("C2 much lower than C3, many malformed calls: the native tool-call format is the barrier") fits in form, but the larger part of the loss is that `edit_file` is not called (not that it is malformed). Row 1 (policy, C2 and C3 near B) does not hold because C2 is not near B. Row 3 (history degrades the answer) does not hold: C3 is near B.
- **Limits.** One cut point per run, one next step (C1 does not show later steps); 23 and 25 tasks, intervals wide; the history has the tool calls and results but not the model's own wording; B and C3 use no thinking and T 0.8, C1 thinking 1024 and T 0.2; patches that looped in the tests were killed and counted unresolved; not the Kaggle test environment; tasks excluded as in the single-turn rounds.

## Replay condition C4: edit through `run_command` (prepared 2026-10-25, before the run)

Same 123 prefixes. C4: user nudge "Apply the fix now with one run_command call: a short python3 snippet that reads the file, replaces the exact old text with the new text (fail if the old text is not found) and writes the file back"; tools offered, `tool_choice` auto, thinking off, T 0.8, 3 samples (as C2, so C4 against C2 changes only the route). The command of the sample's `run_command` call is executed in a scratch directory holding the files it names (from the base-commit snapshot; `/workspace` mapped to that directory, 20 s limit, a few destructive or networked patterns refused), the changed files become the patch, and the patch goes to the Phase 2 verification as before. Rules fixed before the run are in the header of `replay_analysis.py` ("shell route works" if P(patch) >= 0.50 on the never-edit tasks and C4 is above C2 by 0.10 with the interval above zero or near B; "does not help" if P(patch) <= 0.30). A snippet is run exactly as the model wrote it; the harness sandbox would run it in `/workspace` with the same effect on the files it names, but this is an emulation (files it creates or reads elsewhere are not reproduced).

## Replay condition C4: results (2026-10-25)

Data: `replay/gen_c4.jsonl`, `replay/verify_c4.jsonl`, `c4_results.tgz`; Thunder session 22:29-23:08 UTC (about 0.65 h, about 0.7 USD; credit about 2.3 USD afterwards, by my estimate). The looping `rich` test was killed once by the watchdog.

| never-edit tasks (23) | C2 (`edit_file`) | C4 (python snippet through `run_command`) | C3 (text) | B |
|---|---|---|---|---|
| emits the route asked | 27 % | 99 % | 89 % | |
| P(patch) | 0.22 | 0.38 | 0.78 | |
| of the commands: failed to run / ran but changed no file | | 31 % / 22 % of all samples | | |
| P(pass given a patch) | 0.24 | 0.12 | 0.21 | |
| mean pass@1 per task | 0.087 | 0.082 | 0.237 | 0.254 |

Always-edit tasks (25): P(patch) 0.51 (C2), 0.47 (C4), 0.93 (C3); mean pass@1 per task 0.367, 0.284, 0.631, B 0.667. (The earlier table gives C2/C3 pass@1 per sample, 0.051 and 0.160 on the never-edit tasks, and B per task; per-task means are the ones the paired comparisons use: C1 0.000 and 0.057, C2 0.087 and 0.367, C3 0.237 and 0.631, B 0.254 and 0.667.)

Paired by task, never-edit: C4 - C2 -0.005 (CI -0.077..+0.077, near), C4 - C3 -0.155 (CI -0.285..-0.048, much lower), C4 - B -0.171 (CI -0.333..-0.017). Always-edit: C4 - C2 -0.082 (CI -0.264..+0.102, near), C4 - C3 -0.347 (much lower).

**Against the rules fixed before the run:** "shell route works" needed P(patch) >= 0.50 and a gain over C2 of at least +0.10 with the interval above zero (or C4 near B). Neither holds. The two lower rules overlap in this case (P(patch) 0.38 is "partial"; C4 near C2 and below C3 is "does not help"); the outcome the test was for, pass@1 against C2, shows no gain, so I read it as **does not help**.

**A defect in my test, and what it changes.** The command guard refused any command containing `shutdown` or `reboot`; FastAPI code has `on_shutdown` and `'shutdown'` event names, so 13 legitimate samples (8 % of the never-edit samples, all in fastapi_14851 and fastapi_14873) were refused and counted as no patch. These are tasks the single-turn reference solves (B 0.67 and 1.00). The Thunder session was deleted before I saw it, so they were not re-run. Bounds: if all 13 had changed a file, P(patch) on the never-edit tasks would be at most 0.46 (below 0.50); crediting the two tasks with their single-turn rate gives mean pass@1 0.155 and C4 - C2 = +0.068 (CI -0.029..+0.179), which still does not meet the +0.10 gain with the interval above zero. The conclusion does not depend on the defect. The guard is fixed in `thunder/replay_probe.py` (words removed), with a comment.

**Why the shell route loses.**
- 31 % (never-edit) and 37 % (always-edit) of the snippets fail to run, mostly Python syntax errors from quoting: "unexpected character after line continuation character" (18 of 48 and 26 of 79 failures), "invalid escape sequence", "invalid syntax". The model writes `python3 -c "..."` with the old and new text inside double quotes and escapes them wrongly. This is the same character-escaping hazard as in `edit_file`, in another form.
- 22 % (never-edit) and 14 % (always-edit) of the samples run without error but change nothing (the old text is not found and the snippet continues, or the replacement is the same text).
- Given a patch, the snippets are right less often on the never-edit tasks (0.12 against 0.24 for `edit_file` and 0.21 for text), with few samples.

**Reading.** Every route that goes through a tool call loses part of the edits the model can write as text: `edit_file` 22 to 51 % of samples produce a patch, the python snippet 38 to 47 %, text 78 to 93 %. The tool routes lose them to escaping (parser splitting at colons in `edit_file`; shell and Python quoting in the snippet), to the model choosing other tools, or to a no-op. The shell route is not a lever as tested. Untested variants that remove the escaping: the snippet written as a heredoc with a quoted delimiter (`python3 - <<'EOF'`, raw triple-quoted strings), or a unified diff applied with `git apply` from a quoted heredoc. The model chose `-c` with double quotes in most samples when only told "a short python3 snippet".

**Limits.** One next step; 23 and 25 tasks; 3 samples per prefix; the snippet is run in a scratch directory holding only the files it names (a snippet that needs other files fails differently from the harness sandbox); the 13 refused samples; the instruction wording was not tuned (a variant naming the heredoc form was not tried).

## Replay condition C5: edit through a `run_command` heredoc (run 2026-11-01)

Rule fixed before the run: `C5_DECISION_RULES.md`. C5 asks for the edit as `python3 - <<'PYEOF'` with raw triple-quoted old and new strings and an assert, to avoid the quoting failures of C4 (form check over the gold hunks: `c5_form_check.py`, 239 hunks, 2 not expressible, 92 of 95 files reproduced).
Run on a Thunder A100 (vLLM 0.19.1), 52 never-edit prefixes x 3 samples, same prefixes and verification as C1-C4 (`replay_analysis.py`).

**A defect, and its correction.** The fresh instance lacked `annotated_doc`, so 30 of the 34 collection errors on the first verification were environment errors on fastapi patches (absent in C2-C4). After installing `annotated-doc` 0.0.5 the 33 fastapi patches were re-verified (12 resolved) and merged by (task, patch hash). The numbers below are the corrected ones; the first pass (pass@1 0.038, 2 of 23 tasks) was contaminated and is not used.

| Never-edit group, 23 tasks | C2 (`edit_file`) | C4 (python snippet) | **C5 (heredoc)** | C3 (text) | B (single turn) |
|---|---|---|---|---|---|
| Samples with a patch | 22 % | 38 % | **69 %** | 78 % | |
| pass@1 per task | 0.051 | 0.045 | **0.173** | 0.160 | 0.254 |
| Tasks with at least one pass | 4 | 4 | 7 | 10 | |

C5 behaviour: 99 % of samples emit `run_command`; the command changes a file in 69 % of all samples; 13 % of commands fail (C4: 31 %); none blocked.
Paired by task (bootstrap over tasks): C5 - C2 **+0.130 (CI +0.014..+0.261)**, C5 - C4 +0.135 (CI +0.034..+0.261), C5 - C3 -0.019 (CI -0.135..+0.082, near), C5 - B -0.036 (CI -0.203..+0.130, near).

**Against the rule fixed before the run:** build the route if P(patch) >= 0.60 and C5 - C2 >= +0.10 with the interval above zero. P(patch) 0.69 and +0.130 (CI above 0) both hold, so the rule says build it.

**Caveats that matter more than the rule.**
- Most of the gain is fastapi. Rich only (13 tasks, not affected by the environment defect): P(patch) 66 %, pass@1 C5 0.067 against C2 0.000, C3 0.089, C4 0.033; C5 - C2 +0.103 (CI +0.000..+0.256, unclear); 2 of 13 tasks with a pass. `results/gold_docker/REPORT.md` suggests the official grader may resolve only rich tasks, which would shrink the expected gain.
- C5 is statistically no better than the text route C3 that already existed (C5 - C3 -0.019); it recovers the edit-as-text capability through a tool call, it does not exceed it.
- Always-edit tasks were not run under C5. C4 lowered them (-0.082, near), so a C5 route could cost the 18 tasks the control resolves reliably; this is untested.
- One next step per prefix, 23 tasks, 3 samples; the snippet is run on a scratch copy, not in the harness sandbox; an agent that must keep the heredoc form over many turns is a different condition.

**Reading.** The quoting failures were the main loss of the shell route: moving from a snippet with arbitrary quoting to a quoted-delimiter heredoc with raw strings lifts P(patch) from 38 % to 69 % and halves the command failures. The tool-call route is therefore not exhausted as a lever, but the evidence for a score gain is weak: it is clear only where the official grader may not count, and untested where the control already wins.
Next step, if pursued: a candidate prompt that offers the heredoc form only after a few exploration calls, tested on the 71 never/always-edit tasks (Kaggle, no Thunder credit left) against the always-edit floor of `V12_DECISION_RULES.md` (reject at always-edit <= 15).
