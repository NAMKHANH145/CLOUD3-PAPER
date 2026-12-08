#!/bin/bash
# X2 three independent classes (n=6), X5 asymmetric cgroup, X4 backpressure baseline.
CERT=/home/long/c3-hil/certs/ca.crt
GW=/usr/local/bin/gatewayingest
OUT2=/tmp/x2.jsonl; OUT5=/tmp/x5.jsonl; OUT4=/tmp/x4.jsonl
touch $OUT2 $OUT5 $OUT4

# ---------- X2: three independent classes ----------
for rep in 1 2 3 4 5 6; do
  for arm in adaptive yield fair max_weight; do
    tag="$arm-$rep"
    grep -q "\"tag\": \"$tag\"" $OUT2 2>/dev/null && continue
    killall gatewayingest loadgen 2>/dev/null; sleep 2
    rm -f /tmp/x2-$tag.csv /tmp/gw-x2-$tag.db*
    setsid taskset -c 0 $GW -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
      -ca $CERT -gateway gw-test -policy $arm -q-rate 40 -ccpu 1 -ce 0.0005 -epasses 4000 \
      -duration 65s -epoch-out /tmp/x2-$tag.csv -db /tmp/gw-x2-$tag.db -fsync=false \
      > /tmp/gw-x2-$tag.log 2>&1 < /dev/null &
    sleep 3
    setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
      -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 -duration 45s \
      > /tmp/lg-x2-$tag.log 2>&1 < /dev/null &
    sleep 55
    killall gatewayingest loadgen 2>/dev/null; sleep 4
    python3 - "$tag" "$arm" >> $OUT2 <<'PY'
import csv,sys,json
tag,arm=sys.argv[1],sys.argv[2]
r=list(csv.DictReader(open("/tmp/x2-"+tag+".csv")))
print(json.dumps({"tag":tag,"arm":arm,"samples":sum(int(x["acked"]) for x in r)*40,
                  "x":round(float(r[-1]["xtilde_gw"]),3),"q_late":int(r[-1]["q_late"]),
                  "q_ans":int(r[-1]["q_answered"])}))
PY
    echo "X2 done $tag"
  done
done

# ---------- X5: asymmetric cgroup shares ----------
for ratio in 75 90; do
  for arm in adaptive fair; do
    for rep in 1 2 3 4 5 6; do
      tag="$arm-$ratio-$rep"
      grep -q "\"tag\": \"$tag\"" $OUT5 2>/dev/null && continue
      killall gatewayingest loadgen 2>/dev/null; sleep 2
      rm -f /tmp/x5-$tag.csv /tmp/gw-x5-$tag.db*
      setsid taskset -c 0 $GW -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
        -ca $CERT -gateway gw-test -policy $arm -q-rate 40 -ccpu 1 -ce 0.011 -epasses 20000 \
        -duration 65s -epoch-out /tmp/x5-$tag.csv -db /tmp/gw-x5-$tag.db -fsync=false \
        > /tmp/gw-x5-$tag.log 2>&1 < /dev/null &
      sleep 2
      gp=$(pgrep -f "gatewayingest.*x5-$tag" | head -1)
      echo 1024 > /sys/fs/cgroup/cpu/c3gw/cpu.shares 2>/dev/null || { mkdir -p /sys/fs/cgroup/cpu/c3gw; echo 1024 > /sys/fs/cgroup/cpu/c3gw/cpu.shares; }
      [ -n "$gp" ] && echo "$gp" > /sys/fs/cgroup/cpu/c3gw/tasks
      setsid taskset -c 0 bash -c 'while :; do :; done' >/dev/null 2>&1 </dev/null &
      hp=$!
      mkdir -p /sys/fs/cgroup/cpu/c3hog
      echo $((1024*(100-ratio)/ratio)) > /sys/fs/cgroup/cpu/c3hog/cpu.shares 2>/dev/null
      echo "$hp" > /sys/fs/cgroup/cpu/c3hog/tasks 2>/dev/null
      sleep 2
      setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
        -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 -duration 45s \
        > /tmp/lg-x5-$tag.log 2>&1 < /dev/null &
      sleep 50
      killall gatewayingest loadgen 2>/dev/null; kill $hp 2>/dev/null; sleep 4
      python3 - "$tag" "$arm" "$ratio" >> $OUT5 <<'PY'
import csv,sys,json
tag,arm,ratio=sys.argv[1],sys.argv[2],int(sys.argv[3])
r=list(csv.DictReader(open("/tmp/x5-"+tag+".csv")))
print(json.dumps({"tag":tag,"arm":arm,"ratio":ratio,"samples":sum(int(x["acked"]) for x in r)*40,
                  "x":round(float(r[-1]["xtilde_gw"]),3)}))
PY
      echo "X5 done $tag"
    done
  done
done

# ---------- X4: differential backpressure under the A4 configuration ----------
for rep in 1 2 3 4 5 6; do
  for arm in backpressure adaptive max_weight; do
    tag="$arm-$rep"
    grep -q "\"tag\": \"$tag\"" $OUT4 2>/dev/null && continue
    killall gatewayingest loadgen 2>/dev/null; sleep 2
    rm -f /tmp/x4-$tag.csv /tmp/gw-x4-$tag.db*
    setsid taskset -c 0 $GW -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
      -ca $CERT -gateway gw-test -policy $arm -q-rate 40 -ccpu 1 -ce 0.011 -epasses 20000 \
      -duration 65s -epoch-out /tmp/x4-$tag.csv -db /tmp/gw-x4-$tag.db -fsync=false \
      > /tmp/gw-x4-$tag.log 2>&1 < /dev/null &
    sleep 3
    setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
      -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 -duration 45s \
      > /tmp/lg-x4-$tag.log 2>&1 < /dev/null &
    sleep 55
    killall gatewayingest loadgen 2>/dev/null; sleep 4
    python3 - "$tag" "$arm" >> $OUT4 <<'PY'
import csv,sys,json
tag,arm=sys.argv[1],sys.argv[2]
try:
    r=list(csv.DictReader(open("/tmp/x4-"+tag+".csv")))
    print(json.dumps({"tag":tag,"arm":arm,"samples":sum(int(x["acked"]) for x in r)*40,
                      "x":round(float(r[-1]["xtilde_gw"]),3)}))
except Exception as e:
    print(json.dumps({"tag":tag,"arm":arm,"error":str(e)}))
PY
    echo "X4 done $tag"
  done
done
killall gatewayingest loadgen 2>/dev/null
echo X_DONE > /tmp/x.done
