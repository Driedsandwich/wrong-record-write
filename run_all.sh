#!/bin/zsh
# usage: run_all.sh OUTDIR [MODEL ...]   (PYTHON=path/to/python to pick an interpreter)
A=${0:A:h}; out=$1; shift; mkdir -p $out; (( $# )) || set -- llama3.2:3b qwen2.5:1.5b granite4:micro; export SENTRY_AGENT_HINTS=0
for m in $@; do for v in base named swap rule; do
  ${PYTHON:-python3} $A/bench.py $m $v 3 $out/${v}_${m%%:*}.jsonl held_out >> $out/log.txt 2>&1; echo "rc=$? $m $v $(date +%H:%M)" >> $out/log.txt
done; done
