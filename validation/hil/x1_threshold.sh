#!/bin/bash
# X1 (reviewer): does the selector behave sensibly across its own threshold rho0=3?
# Real egress work is held constant (CPU-bound, -epasses 20000); the DECLARED c_E is swept,
# so rho moves from ~1.4 to ~85. This is a model-accuracy test: a selector fed a wrong rho
# should lose to the fixed rules; a selector fed the right rho should match the best.
OUT=/tmp/x1.jsonl; touch "$OUT"
CERT=/home/long/c3-hil/certs/ca.crt
for rep in 1 2 3; do
  for ce in 0.0005 0.0015 0.003 0.012; do
    for arm in adaptive max_weight yield fair; do
      tag="$arm-$ce-$rep"
      grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && continue
      killall gatewayingest loadgen 2>/dev/null; sleep 2
      rm -f /tmp/x1-$tag.csv /tmp/gw-x1-$tag.db*
      setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
        -broker-out ssl://127.0.0.1:8883 -ca $CERT -gateway gw-test -policy $arm -q-rate 40 \
        -ccpu 1 -ce $ce -epasses 20000 -duration 65s -epoch-out /tmp/x1-$tag.csv \
        -db /tmp/gw-x1-$tag.db -fsync=false > /tmp/gw-x1-$tag.log 2>&1 < /dev/null &
      sleep 3
      setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
        -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 \
        -duration 45s > /tmp/lg-x1-$tag.log 2>&1 < /dev/null &
      sleep 55
      killall gatewayingest loadgen 2>/dev/null; sleep 4
      python3 - "$tag" "$arm" "$ce" >> "$OUT" <<'PY'
import csv,sys,json,re
tag,arm,ce=sys.argv[1],sys.argv[2],float(sys.argv[3])
rows=list(csv.DictReader(open("/tmp/x1-"+tag+".csv")))
ack=sum(int(r["acked"]) for r in rows)
def sec(x):
    x=x.rstrip("s"); m=re.match(r"(?:(\d+)m)?([\d.]+)?$",x); return int(m.group(1) or 0)*60+float(m.group(2) or 0)
print(json.dumps({"tag":tag,"arm":arm,"ce":ce,"samples":ack*40,"x":round(float(rows[-1]["xtilde_gw"]),3),
                  "w":[round(float(rows[-1]["w_T"]),2),round(float(rows[-1]["w_E"]),2)]}))
PY
      echo "done $tag"
    done
  done
done
killall gatewayingest loadgen 2>/dev/null
echo X1_DONE > /tmp/x1.done
