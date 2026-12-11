#!/usr/bin/env bash
# Replay condition C5 on the Thunder instance (vLLM already serving on :8000). Run from ~/thunder:
#   nohup bash run_c5.sh > ~/run/c5.log 2>&1 &
# Default: the never-edit tasks only (what the decision rule needs, about 42 % of the prefixes). ALL=1 runs all 123 prefixes.
# GROUP=always runs only the always-edit prefixes (71 prefixes from 25 tasks; see results/first_edit/C5_ALWAYS_DECISION_RULES.md).
# C5 = nudge to edit with ONE run_command call whose python snippet comes in a heredoc with a quoted delimiter and raw
# triple-quoted strings (no escaping). Same watchdog as C4: kills any pytest older than 60 s of CPU (looping `rich` tests).
set -u
cd ~/thunder
. ~/venv-vllm/bin/activate
R=$HOME/results
IDS=""
if [ "${ALL:-0}" != "1" ]; then
  export GRP=${GROUP:-never}
  IDS=$(python - <<'PY'
import json, os
g = os.environ["GRP"]
print(",".join(sorted({json.loads(l)["id"] for l in open("replay_prefixes.jsonl") if json.loads(l)["group"] == g})))
PY
)
fi
( while true; do
    ps -eo pid,time,args | awk '/-m pytest/ && !/awk/ {split($2,t,":"); s=t[1]*3600+t[2]*60+t[3]; if (s>60) print $1}' | while read pid; do
      echo "$(date -u +%H:%M:%S) killing $pid" >> ~/run/watchdog_c5.log; kill -9 $pid; done
    sleep 8
  done ) &
WD=$!
python replay_probe.py --prefixes replay_prefixes.jsonl --tools tools_schema.json --cond c5 --ids "$IDS" --out "$R/gen_c5.jsonl" > ~/run/gen_c5.log 2>&1
echo "GEN_c5 exit=$?"
python single_turn_verify.py --gen "$R/gen_c5.jsonl" --out "$R/verify_c5.jsonl" --sub ~/proj/v7_think1k --concurrency 3 > ~/run/verify_c5.log 2>&1
echo "VERIFY_c5 exit=$?"
kill $WD 2>/dev/null
echo C5_DONE
