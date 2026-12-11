# Kaggle code competitions: how reruns and errors work

Source: Kaggle's "Code Competitions - Errors & Debugging Tips" help text, pasted by the user on 2026-10-03 (summarised, not verbatim).

## Pipeline of every submission

1. Kaggle privately executes the selected notebook version **end to end**, with the competition dataset replaced by a hidden version with different data (it can be larger, smaller or different).
2. It validates that execution against the competition constraints and extracts the submission file from the notebook's output directory (here: `submission.zip`).
3. It scores that file.

Each step can fail. **A submission that errors still counts toward the daily submission limit** (1 per day in this competition), because otherwise errors could be used to probe the hidden data. Kaggle gives only a general error class, never a stack trace.

## Error classes

| Class | Meaning |
|---|---|
| Notebook Timeout | The end-to-end notebook execution exceeded the runtime in the competition's Code Requirements page. |
| Notebook Threw Exception | Unhandled error during the rerun (for example, reading something that does not exist in the hidden dataset). |
| Notebook Exceeded Allowed Compute | A code requirement was violated (RAM/disk, input data source type or size, ...). |
| Notebook Inference Server Error / Never Started | Only for competitions that use an inference server. Not applicable here as far as we know. |
| Submission file not found | The rerun finished but the expected output file was not in the output directory. |
| Submission Scoring / Format Error | The output file has the wrong format. |
| Kaggle Error | "A rare system error": resubmit, and contact Kaggle Support if it persists. |

Two notebooks with the same error class do not necessarily share the same root cause.

## Tips from the help text that apply to us

- Use a submission to verify fundamentals; do not discover them at the end.
- Make the pipeline fail gracefully and always produce the expected output file.
- Anytime a file is read, consider that it may not exist in the hidden dataset.
- Start from something that is known to score, add one component at a time.

## What happened to us

- `submit_v2_noanalyzer` (lightweight, CPU, seconds): "Kaggle Error". By this definition it is a rare system error, so the notebook was probably fine and the right response is to resubmit it.
- `starter_v3_ctxfix` (official starter with the submission embedded): "Notebook Timeout". The notebook itself ran past the allowed runtime; see `PLAN.md`.
