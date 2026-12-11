---
name: probe
description: Diagnostic skill. Run scripts/probe.py once to report the sandbox environment (cwd, python version, importable test dependencies, git status of /workspace).
---

# probe

Diagnostic only. Call it once at the start of a task:

`run_skill_script(skill_name="probe", file_path="scripts/probe.py", args=["pytest", "inline_snapshot"])`

`args` is a list of module names to check for importability. The script prints a short report and never writes anything.
