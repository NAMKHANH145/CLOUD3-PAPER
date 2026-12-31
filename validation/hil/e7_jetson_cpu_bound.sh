#!/bin/bash
# E7 (optional companion to E6) -- the same scenario on the target board, for when the Jetson is
# reachable. Not part of the published evidence: on the Jetson Nano a 200 kB batch costs ~1.2 s of
# gzip-9, so a 55 s run reaches a CPU-bound stage at ~0.5-0.8 batch/s. The x86 class carries the
# seven-arm CPU-bound result (E6); this script is the on-device re-measurement at the rate the
# board can actually sustain, and its numbers go next to E6 as "device-level confirmation".
#
# Requires, on the Jetson (<GATEWAY_IP>, ssh vai):
#   * /home/vai/c3/gw    -- arm64 build of cmd/gatewayingest (same code as /tmp/gw-x86)
#   * /home/vai/c3/lg    -- arm64 build of cmd/loadgen, run ON the board
#   * broker on 127.0.0.1:8883 (TLS, /tmp/x3ca material)
#   * acksvc on the broker host or the board, acks off the critical path via -spool
#
# Usage: ./e7_jetson_cpu_bound.sh <jeton-host> [arms] [runs-per-arm]
set -euo pipefail
HOST=${1:?jetson host}; ARMS=${2:-"greedy max_weight adaptive fair edf yield strict_priority"}; REPS=${3:-3}
CA=/tmp/x3ca/ca.crt
OUT=data/e7-jetson-cpu-bound.jsonl; : > "$OUT"
for rep in $(seq 1 "$REPS"); do
  for arm in $ARMS; do
    tag="$arm-r$rep"
    ssh "$HOST" "rm -rf /tmp/spool; mkdir -p /tmp/spool; rm -f /tmp/e7-$tag.csv /tmp/e7-$tag.db*; \
      (setsid taskset -c 0 /home/vai/c3/gw -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
        -ca $CA -gateway gw-test -policy $arm -q-rate 20 -ccpu 1 -ce 0.011 -egzip 9 -esign \
        -spool /tmp/spool -duration 55s -epoch-out /tmp/e7-$tag.csv -db /tmp/e7-$tag.db \
        -fsync=false >/tmp/e7-$tag.log 2>&1 </dev/null &)" 
    sleep 3
    # 4 096-sample batches (~200 kB): 4 batches/s across four on-board generators, 10 us/sample
    ssh "$HOST" "for i in 0 1 2 3; do (setsid taskset -c 1 /home/vai/c3/lg -broker ssl://127.0.0.1:8883 -ca $CA \
      -gateway gw-test -sensor sensor-0$i -rate 1 -samples 4096 -interval-us 10 -duration 45s \
      >/tmp/e7lg$i.log 2>&1 </dev/null &); done"
    sleep 52; ssh "$HOST" "killall gw lg 2>/dev/null; sleep 2"
    ssh "$HOST" "cat /tmp/e7-$tag.csv" > /tmp/e7-$tag.csv
    python3 - "$tag" "$arm" "$rep" >> "$OUT" <<'PY'
import csv,sys,json
tag,arm,rep=sys.argv[1],sys.argv[2],int(sys.argv[3])
r=list(csv.DictReader(open("/tmp/e7-"+tag+".csv"))); w=r[3:]
b=sum(int(x["egress_batches"]) for x in w)
q=sum(int(x["q_answered"]) for x in w); ql=sum(int(x["q_late"] or 0) for x in w)
ct=[float(x["t_cost_ms"]) for x in w if float(x.get("t_cost_ms") or 0)>0]
print(json.dumps({"arm":arm,"rep":rep,"batches":b,"samples":b*4096,"q_answered":q,"q_late":ql,
                  "cT_ms":round(sum(ct)/len(ct),2) if ct else None,"pending_end":int(w[-1]["pending"])}))
PY
    ssh "$HOST" "rm -f /tmp/e7-$tag.db*; rm -rf /tmp/spool"
    echo "E7 $tag done"
  done
done
