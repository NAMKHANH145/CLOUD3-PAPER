#!/bin/bash
# E8 -- pre-registered blind feasibility test (docs/CANONICAL-TESTS.md appendix).
# Eleven vectors x six interleaved randomized runs, E6 spool configuration.
# Measurement: per-run means of the weight vector, stage shares, transform cost and rates,
# plus commits and Q lateness. The prediction rule is applied afterwards, never here.
set -u
cd "$(dirname "$0")/../.." || exit 1

for b in /tmp/gw-x86 /tmp/lg-x86 /tmp/acksvc; do
  [ -x "$b" ] || { echo "missing $b -- run validation/hil/build_x86.sh /tmp"; exit 1; }
done

OUT=validation/hil/data/e8-blind.jsonl; : > "$OUT"
CA=/tmp/x3ca/ca.crt
ARMS="fair yield adaptive greedy max_weight edf strict_priority backlog semantic both adaptive_q0"
rm -f /tmp/e8.log /tmp/e8.done
for rep in $(seq 1 6); do
  order=$(python3 -c "import random;random.seed($rep);a='$ARMS'.split();random.shuffle(a);print(' '.join(a))")
  for arm in $order; do
    tag="$arm-r$rep"
    killall gw-x86 lg-x86 2>/dev/null; sleep 1
    rm -rf /tmp/spool; mkdir -p /tmp/spool; rm -f /tmp/e8-$tag.csv /tmp/e8-$tag.db*
    if [ "$arm" = "adaptive_q0" ]; then P=adaptive; Q=0; else P=$arm; Q=20; fi
    (setsid taskset -c 0 /tmp/gw-x86 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
       -ca $CA -gateway gw-test -policy $P -q-rate $Q -ccpu 1 -ce 0.011 -egzip 9 -esign \
       -spool /tmp/spool -duration 55s -epoch-out /tmp/e8-$tag.csv -db /tmp/e8-$tag.db \
       -fsync=false >/tmp/e8-$tag.log 2>&1 </dev/null &)
    sleep 3
    for i in 0 1 2 3; do
      (setsid taskset -c 1 /tmp/lg-x86 -broker ssl://127.0.0.1:8883 -ca $CA -gateway gw-test \
         -sensor sensor-0$i -rate 40 -samples 65536 -interval-us 1000 -duration 45s \
         >/tmp/e8lg$i.log 2>&1 </dev/null &)
    done
    sleep 30; CPU=$(ps -o pcpu= -C gw-x86 | head -1 | tr -d ' ')
    sleep 27; killall gw-x86 lg-x86 2>/dev/null; sleep 2
    python3 "$(dirname "$0")/e8_agg.py" "$tag" "$arm" "$rep" "$CPU" >> "$OUT"
    rm -f /tmp/e8-$tag.db*; rm -rf /tmp/spool
    echo "E8 $tag done" >> /tmp/e8.log
  done
done
echo E8_DONE > /tmp/e8.done
