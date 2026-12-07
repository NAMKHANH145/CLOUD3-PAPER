#!/bin/bash
# A3: repetitions for every arm under ONE measurement definition.
# samples = sum(acked) * 40 from the gateway epoch CSV; X~ = last xtilde_gw.
# Run ON THE JETSON. 8 runs per arm, rotating order. Restart-safe per run.
OUT=/tmp/a3.jsonl; DONE=/tmp/a3.done
touch "$OUT"
ARMS=(adaptive greedy fair yield edf max_weight strict_priority)
for i in $(seq 1 6); do
  for a in $(seq 0 6); do
    arm=${ARMS[$(( (a + i) % 7 ))]}
    tag="${arm}-${i}"
    grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && { echo "skip $tag"; continue; }
    killall gatewayingest loadgen 2>/dev/null; sleep 2
    rm -f /tmp/a3-$tag.csv /tmp/gw-$tag.db*
    setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
      -broker-out ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test \
      -policy "$arm" -q-rate 40 -ccpu 1 -ce 0.011 -epasses 4000 -duration 75s \
      -epoch-out /tmp/a3-$tag.csv -db /tmp/gw-$tag.db -fsync=false > /tmp/gw-$tag.log 2>&1 < /dev/null &
    sleep 3
    setsid /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
      -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 \
      -duration 60s > /tmp/lg-$tag.log 2>&1 < /dev/null &
    sleep 80
    python3 - "$tag" "$arm" >> "$OUT" <<'PY'
import csv,sys,json
tag,arm=sys.argv[1],sys.argv[2]
rows=list(csv.DictReader(open("/tmp/a3-"+tag+".csv")))
ack=sum(int(r["acked"]) for r in rows)
ut=sum(float(r["work_T"])+float(r["work_E"])+float(r["work_Q"]) for r in rows)
def sec(x):
    x=x.rstrip("s"); import re; m=re.match(r"(?:(\d+)m)?([\d.]+)?$",x)
    return int(m.group(1) or 0)*60+float(m.group(2) or 0)
T=sec(rows[-1]["t"])
print(json.dumps({"tag":tag,"arm":arm,"ep":len(rows),"samples":ack*40,"batches":ack,"work_ms":round(ut,1),
                  "x":float(rows[-1]["xtilde_gw"]),"sec":round(T,1),
                  "util_frac":round(ut/1000.0/max(T,1e-9),4)}))
PY
    killall gatewayingest loadgen 2>/dev/null; sleep 3
    echo "done $tag"
  done
done
killall gatewayingest loadgen 2>/dev/null
echo A3_DONE > "$DONE"
