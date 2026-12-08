#!/bin/bash
# X7: fluid-optimal demand weighting (w_k ~ lambda_k c_k) vs the family, A4 configuration.
OUT=/tmp/x7.jsonl; touch "$OUT"
CERT=/home/long/c3-hil/certs/ca.crt
for rep in 1 2 3 4 5 6; do
  for arm in demand adaptive max_weight backpressure; do
    tag="$arm-$rep"
    grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && continue
    killall gatewayingest loadgen 2>/dev/null; sleep 2
    rm -f /tmp/x7-$tag.csv /tmp/gw-x7-$tag.db*
    setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
      -broker-out ssl://127.0.0.1:8883 -ca $CERT -gateway gw-test -policy $arm -q-rate 40 \
      -ccpu 1 -ce 0.011 -epasses 20000 -duration 65s -epoch-out /tmp/x7-$tag.csv \
      -db /tmp/gw-x7-$tag.db -fsync=false > /tmp/gw-x7-$tag.log 2>&1 < /dev/null &
    sleep 3
    setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
      -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 -duration 45s \
      > /tmp/lg-x7-$tag.log 2>&1 < /dev/null &
    sleep 55
    killall gatewayingest loadgen 2>/dev/null; sleep 4
    python3 - "$tag" "$arm" >> "$OUT" <<'PY'
import csv,sys,json
tag,arm=sys.argv[1],sys.argv[2]
try:
    r=list(csv.DictReader(open("/tmp/x7-"+tag+".csv")))
    print(json.dumps({"tag":tag,"arm":arm,"samples":sum(int(x["acked"]) for x in r)*40,
                      "x":round(float(r[-1]["xtilde_gw"]),3),"w":[round(float(r[-1]["w_T"]),3),round(float(r[-1]["w_E"]),3)]}))
except Exception as e:
    print(json.dumps({"tag":tag,"arm":arm,"error":str(e)}))
PY
    echo "X7 done $tag"
  done
done
killall gatewayingest loadgen 2>/dev/null
echo X7_DONE > /tmp/x7.done
