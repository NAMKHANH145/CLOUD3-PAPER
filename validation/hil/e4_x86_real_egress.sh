#!/bin/bash
# E4: seven-arm comparison on the x86 class with a REAL egress transform.
# Local mosquitto over TLS + an ack service that stands in for the IoT backend.
# 65 536-sample batches (~900 kB) compressed at gzip level 9 on one pinned core.
# The payload/rate pair is the largest the local ack path carries (~40 MB/s), which
# makes the egress stage the most expensive stage for the first time in this work.

for b in /tmp/gw-x86 /tmp/lg-x86 /tmp/acksvc; do
  [ -x "$b" ] || { echo "missing $b -- run validation/hil/build_x86.sh /tmp"; exit 1; }
done

OUT=validation/hil/data/e4-real-egress.jsonl; : > "$OUT"
CA=/tmp/x3ca/ca.crt
for rep in 1 2 3 4 5 6; do
 for arm in fair yield max_weight adaptive edf strict_priority greedy; do
  tag="$arm-r$rep"
  killall gw-x86 lg-x86 2>/dev/null; sleep 2; rm -f /tmp/e4-$tag.db* /tmp/e4-$tag.csv
  (setsid taskset -c 0 /tmp/gw-x86 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
     -ca $CA -gateway gw-test -policy $arm -q-rate 40 -ccpu 1 -ce 0.011 -egzip 9 \
     -duration 65s -epoch-out /tmp/e4-$tag.csv -db /tmp/e4-$tag.db -fsync=false >/tmp/e4-$tag.log 2>&1 </dev/null &)
  sleep 3
  for i in 0 1 2 3; do
   (setsid taskset -c 1 /tmp/lg-x86 -broker ssl://127.0.0.1:8883 -ca $CA -gateway gw-test \
      -sensor sensor-0$i -rate 25 -samples 65536 -interval-us 1000 -duration 50s >/tmp/e4lg$i.log 2>&1 </dev/null &)
  done
  sleep 30; CPU=$(ps -o pcpu= -C gw-x86|head -1)
  sleep 32; killall gw-x86 lg-x86 2>/dev/null; sleep 3
  python3 - "$tag" "$arm" "$rep" "$CPU" >> "$OUT" <<'PY'
import csv,sys,json
tag,arm,rep,cpu=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4].strip()
r=list(csv.DictReader(open("/tmp/e4-"+tag+".csv")))
a=sum(int(x["acked"]) for x in r)
print(json.dumps({"arm":arm,"rep":rep,"cpu":cpu,"batches":a,"samples":a*65536,
                  "epochs":len(r),"pending":int(r[-1]["pending"]),"inflight":int(r[-1]["inflight"])}))
PY
  rm -f /tmp/e4-$tag.db*   # db files are deleted: the ledger grows to ~1 GB per run when egress lags
  echo "E4 done $tag cpu=$CPU"
 done
done
echo E4_DONE > /tmp/e4.done
