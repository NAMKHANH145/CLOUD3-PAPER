#!/bin/bash
# E1: does the ranking survive parallel placement? 1, 2 and 4 cores with a constant
# overload factor (demand 1.65x capacity in every cell). Run ON THE JETSON.
# Pre-registered: adaptive > greedy > fair at every core count; falsifier fair >= adaptive at 4c.
OUT=/tmp/e1.jsonl; DONE=/tmp/e1.done
touch "$OUT"
run() { # $1 arm  $2 cores  $3 rate  $4 idx
  arm=$1; cores=$2; rate=$3; idx=$4; tag="$arm-${cores}c-${idx}"
  grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && { echo "skip $tag"; return; }
  killall gatewayingest loadgen 2>/dev/null; sleep 2
  rm -f /tmp/e1-$tag.csv /tmp/gw-e1-$tag.db*
  pin=$(seq -s, 0 $((cores-1)))
  setsid taskset -c "$pin" /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
    -broker-out ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test \
    -policy "$arm" -q-rate $((cores*40)) -ccpu "$cores" -ce 0.011 -epasses 4000 -duration 75s \
    -epoch-out /tmp/e1-$tag.csv -db /tmp/gw-e1-$tag.db -fsync=false > /tmp/gw-e1-$tag.log 2>&1 < /dev/null &
  sleep 3
  setsid /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
    -gateway gw-test -sensor sensor-00 -rate "$rate" -samples 40 -interval-us 1000 \
    -duration 60s > /tmp/lg-e1-$tag.log 2>&1 < /dev/null &
  wait %1 2>/dev/null; sleep 6
  python3 - "$tag" "$arm" "$cores" "$rate" >> "$OUT" <<'PY'
import csv,sys,json,re
tag,arm,cores,rate=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4])
rows=list(csv.DictReader(open("/tmp/e1-"+tag+".csv")))
ack=sum(int(r["acked"]) for r in rows)
ut=sum(float(r["work_T"])+float(r["work_E"])+float(r["work_Q"]) for r in rows)
def sec(x):
    x=x.rstrip("s"); m=re.match(r"(?:(\d+)m)?([\d.]+)?$",x)
    return int(m.group(1) or 0)*60+float(m.group(2) or 0)
T=sec(rows[-1]["t"])
print(json.dumps({"tag":tag,"arm":arm,"cores":cores,"rate":rate,"samples":ack*40,
                  "batches":ack,"x":float(rows[-1]["xtilde_gw"]),"sec":round(T,1),
                  "util":round(ut/max(T,1e-9),4)}))
PY
  killall gatewayingest loadgen 2>/dev/null; sleep 3
  echo "done $tag"
}
for idx in 1 2 3; do
  for arm in adaptive greedy fair; do
    run $arm 1 150 $idx
    run $arm 2 300 $idx
    run $arm 4 600 $idx
  done
done
killall gatewayingest loadgen 2>/dev/null
echo E1_DONE > "$DONE"
