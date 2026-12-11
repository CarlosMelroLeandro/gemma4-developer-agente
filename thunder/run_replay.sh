#!/usr/bin/env bash
# Replay probe on the Thunder instance (after serve_base.py answers on :8000). Run from ~/thunder:
#   nohup bash run_replay.sh > ~/run/replay.log 2>&1 &
# C2 and C3 first (short, no thinking); their verification runs on the CPU while C1 (thinking) generates.
set -u
cd ~/thunder
. ~/venv-vllm/bin/activate
P=$HOME/thunder/replay_prefixes.jsonl
T=$HOME/thunder/tools_schema.json
R=$HOME/results
for c in c2 c3; do
  python replay_probe.py --prefixes "$P" --tools "$T" --cond $c --out "$R/gen_$c.jsonl" > ~/run/gen_$c.log 2>&1
  echo "GEN_$c exit=$?"
done
(
  for c in c2 c3; do
    python single_turn_verify.py --gen "$R/gen_$c.jsonl" --out "$R/verify_$c.jsonl" --sub ~/proj/v7_think1k --concurrency 3 > ~/run/verify_$c.log 2>&1
    echo "VERIFY_$c exit=$?"
  done
) &
python replay_probe.py --prefixes "$P" --tools "$T" --cond c1 --out "$R/gen_c1.jsonl" > ~/run/gen_c1.log 2>&1
echo "GEN_c1 exit=$?"
wait
python single_turn_verify.py --gen "$R/gen_c1.jsonl" --out "$R/verify_c1.jsonl" --sub ~/proj/v7_think1k --concurrency 3 > ~/run/verify_c1.log 2>&1
echo "VERIFY_c1 exit=$?"
echo REPLAY_DONE
