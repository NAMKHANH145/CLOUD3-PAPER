#!/bin/bash
# S1: the selector must cross rho0=3. Cells move the declared+real egress cost so that
# rho goes from ~0.4 to ~16 while the device stays busy; four arms; four reps.
OUT=/tmp/s1.jsonl; touch "$OUT"
CERT=/home/long/c3-hil/certs/ca.crt
CELLS="0.0004:150 0.0015:600 0.004:1500 0.016:6000"
for rep in 1 2 3 4; do
 for cell in $CELLS; do
  ce=${cell%%:*}; ep=${cell##*:}
  for arm in adaptive yield max_weight fair; do
    tag="$arm-$ce-$rep"
    grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && continue
    killall gatewayingest loadgen 2>/dev/null; sleep 2
    rm -f /tmp/s1-$tag.csv /tmp/gw-s1-$tag.db*
    setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
      -broker-out ssl://127.0.0.1:8883 -ca $CERT -gateway gw-test -policy $arm -q-rate 40 \
      -ccpu 1 -ce $ce -epasses $ep -duration 62s -epoch-out /tmp/s1-$tag.csv \
      -db /tmp/gw-s1-$tag.db -fsync=false > /tmp/gw-s1-$tag.log 2>&1 < /dev/null &
    sleep 3
    setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
      -gateway gw-test -sensor sensor-00 -rate 120 -samples 256 -interval-us 1000 -duration 45s \
      > /tmp/lg-s1-$tag.log 2>&1 < /dev/null &
    sleep 52
    killall gatewayingest loadgen 2>/dev/null; sleep 4
    python3 - "$tag" "$arm" "$ce" "$ep" >> "$OUT" <<'PY'
import csv,sys,json
tag,arm,ce,ep=sys.argv[1],sys.argv[2],float(sys.argv[3]),int(sys.argv[4])
r=list(csv.DictReader(open("/tmp/s1-"+tag+".csv")))
print(json.dumps({"tag":tag,"arm":arm,"ce":ce,"epasses":ep,
                  "samples":sum(int(x["acked"]) for x in r)*256,
                  "batches":sum(int(x["acked"]) for x in r),
                  "wT":round(float(r[-1]["w_T"]),3),"wE":round(float(r[-1]["w_E"]),3),
                  "x":round(float(r[-1]["xtilde_gw"]),3)}))
PY
    echo "S1 done $tag"
  done
 done
done
killall gatewayingest loadgen 2>/dev/null
echo S1_DONE > /tmp/s1.done
