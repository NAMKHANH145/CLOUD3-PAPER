#!/bin/bash
# B3: deployment baseline. cgroup v1 cpu.shares splits the core 50/50 between the
# gateway process and a competing CPU hog. Question: does the class-level weight rule
# still matter once the operating system provides proportional process-level shares?
OUT=/tmp/b3.jsonl; touch "$OUT"
CERT=/home/long/c3-hil/certs/ca.crt
CG=/sys/fs/cgroup/cpu
for g in c3gw c3hog; do mkdir -p $CG/$g 2>/dev/null; echo 1024 > $CG/$g/cpu.shares; done
for arm in adaptive fair; do
  for rep in 1 2 3 4 5 6; do
    tag="$arm-$rep"
    grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && continue
    killall gatewayingest loadgen 2>/dev/null; sleep 2
    rm -f /tmp/b3-$tag.csv /tmp/gw-b3-$tag.db*
    setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
      -broker-out ssl://127.0.0.1:8883 -ca $CERT -gateway gw-test -policy $arm -q-rate 40 \
      -ccpu 1 -ce 0.011 -epasses 20000 -duration 70s -epoch-out /tmp/b3-$tag.csv \
      -db /tmp/gw-b3-$tag.db -fsync=false > /tmp/gw-b3-$tag.log 2>&1 < /dev/null &
    sleep 2
    gp=$(pgrep -f "gatewayingest.*b3-$tag" | head -1)
    [ -n "$gp" ] && echo "$gp" > $CG/c3gw/tasks
    # competing hog on the same core, same shares
    setsid taskset -c 0 bash -c 'while :; do :; done' > /dev/null 2>&1 < /dev/null &
    hp=$!; echo "$hp" > $CG/c3hog/tasks 2>/dev/null
    sleep 2
    setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
      -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 -duration 50s > /tmp/lg-b3-$tag.log 2>&1 < /dev/null &
    sleep 55
    killall gatewayingest loadgen 2>/dev/null; kill $hp 2>/dev/null; sleep 4
    python3 - "$tag" "$arm" >> "$OUT" <<'PY'
import csv,sys,json,re
tag,arm=sys.argv[1],sys.argv[2]
rows=list(csv.DictReader(open("/tmp/b3-"+tag+".csv")))
ack=sum(int(r["acked"]) for r in rows)
def sec(x):
    x=x.rstrip("s"); m=re.match(r"(?:(\d+)m)?([\d.]+)?$",x); return int(m.group(1) or 0)*60+float(m.group(2) or 0)
print(json.dumps({"tag":tag,"arm":arm,"batches":ack,"samples":ack*40,
                  "x":round(float(rows[-1]["xtilde_gw"]),3),"sec":round(sec(rows[-1]["t"]),1)}))
PY
    echo "done $tag"
  done
done
killall gatewayingest loadgen 2>/dev/null
rmdir $CG/c3gw $CG/c3hog 2>/dev/null
echo B3_DONE > /tmp/b3.done
