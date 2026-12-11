# Why do 51 % of control runs never attempt an edit? Ordered hypotheses and deciding tests

Date: 2026-10-25. Quick-mode research brief (no literature search; the question is empirical).
All numbers come from `REPORT.md` and its scripts. Hypotheses are untested unless stated.

## Fixed inputs (measured, see `REPORT.md`)
- Localisation, first-edit timing, re-reading and the edit logic do not explain the no-edit runs.
  All 239 gold hunks apply with `apply_replacement`.
- In the 36 never-edit tasks, 79 % of runs read a whole gold hunk early (median call 3) and then make
  0 % edits (40 % grep, 38 % read_file).
- `v11_min` edits more (+17.7 tasks/run) and resolves less (-3.3, CI includes zero). Of its 29 edit
  runs on the never-edit tasks, 1 resolves.

## Hypotheses

| # | Hypothesis | Deciding test | Cost | Status |
|---|---|---|---|---|
| 1 | The model cannot produce the correct change, even with the right hunk in view | Single-turn generation: statement + file, k samples per task, run the hidden tests. Low pass@k on the 36 tasks = capability | One Thunder session (price via `get_pricing`, balance ~7.3 USD); CPU sandbox for tests (image not built locally) | **Run 2026-10-25, partly refuted:** pass@1 0.255 and pass@8 9/26 on the never-edit tasks (oracle window, thinking off), 17/26 still unsolved. See `REPORT.md` |
| 2 | The model can, but does not commit: it keeps verifying until the cap | Same test. High pass@k with no edits in the agent = policy problem (prompt, training, remaining-budget display) | None beyond test 1 | **Supported for 9 of 26 tasks** (agent resolves 0.33 tasks per run on them vs 6.6 expected from pass@1); not for the other 17 |
| 3 | The time budget runs out before the edit | Existing traces: time left when the hunk is seen vs time resolved runs need after their first edit | Free | **Done, not supported** (below) |
| 4 | `edit_file` parsing failures (colons split the arguments) | Does not explain no-edit runs (they never call it). Separate gain: variant avoiding colons in `old_string` or using `write_file`, compare on 97 tasks | One 97-task run | Counted, fix not tested; upper bound +1.3 tasks/run |
| 5 | Ambiguous statement | Read by hand for the 10 smallest never-edit tasks | Done | Not decisive: 5 specify behaviour, 3 topic only, 2 issue number only |

Out of scope here: the gap between official (0.06-0.08) and local (~0.23) scores; needs new data.

## Order of work
1. Hypothesis 3 on existing traces (done).
2. Hypotheses 1 and 2 together with the single-turn test; it is the only one that separates capability from policy.
3. Hypothesis 4 in parallel; it is independent.

## Update 2026-10-25 (single-turn test)
Hypotheses 1 and 2 are both partly true: about a third of the never-edit tasks are within reach of the model when it only has to write the change (hesitation or the agent's edit step is the limit), about two thirds are not (capability, or information beyond the oracle window). Next tests that follow from it: the same single-turn test with thinking on and without the oracle window (code the agent itself found), and an agent variant that hands the edit to a single text turn.

## Update 2026-10-25 (round 2: agent context, thinking)
With the code the agent itself had read instead of the oracle window, 9 of 26 never-edit tasks still have a passing sample in 6 (pass@1 0.186; with thinking 0.173, 10 of 26). Thinking does not help and lengthens the output (20 % of never-edit samples hit the 6144-token limit). So the agent's lack of edits on about a third of these tasks is not explained by missing capability or by localisation. Hypothesis 3 (time) was not supported earlier; what is left is the agent's edit step itself (tool-call format and `edit_file` parsing, context length, a policy of verifying before editing). Next test that follows: the agent with the edit handed to a single text turn (the model writes SEARCH/REPLACE text and the harness applies it), or, with no GPU, an audit of how the failing runs differ from the single-turn prompt (length of context at the point of the edit, tool-call syntax).

## Update 2026-10-25 (trace comparison, no GPU; comparison tool `compare_arms.py` ready)
Against the single-turn prompt, the agent's runs on never-edit tasks do not differ in context size, shell workarounds or hidden fixes; they differ in output use: more tokens per exploration step, 35 % of the time in thinking-capped steps (21 % in always-edit runs), fewer steps. The never-edit tasks that the single-turn model can solve are the small ones (median 7 changed lines). The test that follows from this and needs no new build is `v12_think256` (already prepared) on Kaggle, paired by task against `v7_think1k` r1-r3; the GPU test is the agent with the edit handed to a single text turn.

## Update 2026-10-25 (replay probe)
At the step where the hunk has just been read, the replay reproduces the agent's choices (edit_file 1 % on never-edit prefixes, 6 % on always-edit; the recorded step: 0 % and 7 %). With the same history, an edit written as SEARCH/REPLACE text is produced in 78 % to 93 % of the samples and is as often right as in the single-turn reference (C3 - B = -0.017 and -0.036), while the same request asked as an `edit_file` call produces an edit in 22 % to 51 % (C2 - C3 = -0.150 and -0.264): the model often answers with another tool call, and 19 % to 24 % of its `edit_file` calls arrive with missing arguments. In the control traces `edit_file` is rejected for missing parameters in 39 % of calls and `run_command` in 0 of 2803 (586 of them code heredocs with colons). So the barrier sits in the `edit_file` route, not in the model's ability, the history or the context. Candidate that follows: make the edit through `run_command` (a python snippet that replaces the exact text), a route the agent already uses for scripts; the next replay condition C4 tests it cheaply. Caveat: the C3 instruction forbids tools and the C2 one does not.

## Update 2026-10-25 (replay C4: edit through run_command)
Editing through a python snippet in `run_command` does not beat `edit_file` as asked (C4 - C2 -0.005 on the never-edit tasks, CI -0.077..+0.077; always-edit -0.082, CI -0.264..+0.102): the model follows the instruction (run_command in 99 %), but 31 to 37 % of the snippets fail to run (Python syntax errors from quoting), 14 to 22 % run and change nothing, and the patches that exist are right less often. A defect in my command guard refused 13 legitimate samples (the word `shutdown` in FastAPI code); the bounds computed with them credited to the single-turn rate still leave C4 - C2 at +0.068 (CI -0.029..+0.179), below the +0.10 the rule required. So `v13_shelledit` as described is not supported. Every route that passes through a tool call loses edits the model writes freely as text (patch rate: `edit_file` 22-51 %, snippet 38-47 %, text 78-93 %). Untested variants that remove the escaping problem: a heredoc form with a quoted delimiter (`python3 - <<'EOF'`) or a unified diff applied with `git apply` from a quoted heredoc; that is condition C5 if the credit allows (about 0.7 USD plus setup; credit about 2.3 USD).
