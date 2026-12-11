"""Report the environment a skill script runs in. Read-only; output stays small."""
import importlib.util
import os
import subprocess
import sys

print("argv:", sys.argv)
print("cwd:", os.getcwd())
print("file:", globals().get("__file__"))
print("python:", sys.version.split()[0], sys.executable)
print("cwd entries:", sorted(os.listdir(".")))
print("workspace exists:", os.path.isdir("/workspace"))

for name in sys.argv[1:]:
    try:
        found = importlib.util.find_spec(name) is not None
    except Exception as exc:
        found = f"error: {exc}"
    print(f"module {name}:", found)

if os.path.isdir("/workspace"):
    r = subprocess.run(["git", "status", "--short"], cwd="/workspace",
                       capture_output=True, text=True, timeout=30)
    print("git status (/workspace):", (r.stdout or r.stderr).strip()[:500] or "clean")
