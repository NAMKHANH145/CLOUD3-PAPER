#!/bin/bash
# A4: the arm comparison with the CPU actually saturated.
# -epasses 20000 drives gatewayingest to 60-80% of one core (measured with ps %cpu),
# which the internal work_* accounting under-reports. 7 arms x 6 runs, 60 s of load.
OUT=/tmp/a4.jsonl; DONE=/tmp/a4.done
touch "$OUT"
ARMS=(adaptive greedy fair yield edf max_weight strict_priority)
for i in $(seq 1 6); do
  for a in $(seq 0 6); do
    arm=${ARMS[$(( (a + i) % 7 ))]}; tag="${arm}-${i}"
    grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && { echo "skip $tag"; continue; }
    killall gatewayingest loadgen 2>/dev/null; sleep 2
    rm -f /tmp/a4-$tag.csv /tmp/gw-a4-$tag.db*
    setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
      -broker-out ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test \
      -policy "$arm" -q-rate 40 -ccpu 1 -ce 0.011 -epasses 20000 -duration 60s \
      -epoch-out /tmp/a4-$tag.csv -db /tmp/gw-a4-$tag.db -fsync=false > /tmp/gw-a4-$tag.log 2>&1 < /dev/null &
    sleep 3
    setsid /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
      -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 \
      -duration 45s > /tmp/lg-a4-$tag.log 2>&1 < /dev/null &
    sleep 5; c1=$(ps -o pcpu= -C gatewayingest | head -1 | tr -d ' ')
    sleep 30; c2=$(ps -o pcpu= -C gatewayingest | head -1 | tr -d ' ')
    sleep 15
    killall gatewayingest loadgen 2>/dev/null; sleep 5
    python3 - "$tag" "$arm" "${c1:-0}" "${c2:-0}" >> "$OUT" <<'PY'
import csv,sys,json,re
tag,arm,c1,c2=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4])
rows=list(csv.DictReader(open("/tmp/a4-"+tag+".csv")))
ack=sum(int(r["acked"]) for r in rows)
def sec(x):
    x=x.rstrip("s"); m=re.match(r"(?:(\d+)m)?([\d.]+)?$",x); return int(m.group(1) or 0)*60+float(m.group(2) or 0)
print(json.dumps({"tag":tag,"arm":arm,"ep":len(rows),"batches":ack,"samples":ack*40,
                  "x":float(rows[-1]["xtilde_gw"]),"sec":round(sec(rows[-1]["t"]),1),
                  "pcpu_mid":c2,"pcpu_early":c1}))
PY
    echo "done $tag"
  done
done
killall gatewayingest loadgen 2>/dev/null
echo A4_DONE > "$DONE"
