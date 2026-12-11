#!/usr/bin/env bash
# Replay condition C4 on the Thunder instance (vLLM already serving). Run from ~/thunder:
#   nohup bash run_c4.sh > ~/run/c4.log 2>&1 &
# Starts a watchdog that kills any pytest older than 60 s of CPU (looping `rich` tests), generates C4, verifies it.
set -u
cd ~/thunder
. ~/venv-vllm/bin/activate
R=$HOME/results
( while true; do
    ps -eo pid,time,args | awk '/-m pytest/ && !/awk/ {split($2,t,":"); s=t[1]*3600+t[2]*60+t[3]; if (s>60) print $1}' | while read pid; do
      echo "$(date -u +%H:%M:%S) killing $pid" >> ~/run/watchdog_c4.log; kill -9 $pid; done
    sleep 8
  done ) &
WD=$!
python replay_probe.py --prefixes replay_prefixes.jsonl --tools tools_schema.json --cond c4 --out "$R/gen_c4.jsonl" > ~/run/gen_c4.log 2>&1
echo "GEN_c4 exit=$?"
python single_turn_verify.py --gen "$R/gen_c4.jsonl" --out "$R/verify_c4.jsonl" --sub ~/proj/v7_think1k --concurrency 3 > ~/run/verify_c4.log 2>&1
echo "VERIFY_c4 exit=$?"
kill $WD 2>/dev/null
echo C4_DONE
