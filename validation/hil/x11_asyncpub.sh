#!/bin/bash
# X11: asynchronous publisher (the system redesign the phase breakdown pointed at).
# Same weight vectors, same configuration; only the publish path changes.
OUT=/tmp/x11.jsonl; touch "$OUT"
CERT=/home/long/c3-hil/certs/ca.crt
for rep in 1 2 3 4 5 6; do
  for arm in max_weight adaptive; do
    for mode in on off; do
      tag="$arm-$mode-$rep"
      grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && continue
      killall gatewayingest loadgen 2>/dev/null; sleep 2
      rm -f /tmp/x11-$tag.csv /tmp/gw-x11-$tag.db*
      AP=""; [ "$mode" = on ] && AP="-asyncpub"
      setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
        -broker-out ssl://127.0.0.1:8883 -ca $CERT -gateway gw-test -policy $arm -q-rate 40 \
        -ccpu 1 -ce 0.011 -epasses 20000 $AP -duration 65s -epoch-out /tmp/x11-$tag.csv \
        -db /tmp/gw-x11-$tag.db -fsync=false > /tmp/gw-x11-$tag.log 2>&1 < /dev/null &
      sleep 3
      setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
        -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 -duration 45s \
        > /tmp/lg-x11-$tag.log 2>&1 < /dev/null &
      sleep 55
      killall gatewayingest loadgen 2>/dev/null; sleep 4
      python3 - "$tag" "$arm" "$mode" >> "$OUT" <<'PY'
import csv,sys,json
tag,arm,mode=sys.argv[1],sys.argv[2],sys.argv[3]
try:
    r=list(csv.DictReader(open("/tmp/x11-"+tag+".csv")))
    print(json.dumps({"tag":tag,"arm":arm,"ap":mode,"samples":sum(int(x["acked"]) for x in r)*40,
                      "x":round(float(r[-1]["xtilde_gw"]),3)}))
except Exception as e:
    print(json.dumps({"tag":tag,"arm":arm,"ap":mode,"error":str(e)}))
PY
      echo "X11 done $tag"
    done
  done
done
killall gatewayingest loadgen 2>/dev/null
echo X11_DONE > /tmp/x11.done
