#!/bin/bash
# Sequential dev30 runs on the Thunder instance (see results/thunder_dev30_2026-10-18.md)
cd ~/run; . ~/venv-vllm/bin/activate; export HF_HUB_OFFLINE=1
rm -f queue.status
for spec in "v6_bundle v6_dev30 eval_v6_dev30.log" "v7_think1k v7_think1k_dev30 eval_v7_think1k.log" "v7_cap8 v7_cap8_dev30 eval_v7_cap8.log"; do
  set -- $spec
  echo "$2 start $(date -u +%H:%M)" >> queue.status
  python evalrun.py --sub ~/proj/submissions/$1 --run $2 --dev 30 --concurrency 4 --compaction 15 > $3 2>&1
  echo "$2 finished $(date -u +%H:%M)" >> queue.status
done
echo QUEUE_DONE >> queue.status
