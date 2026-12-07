#!/bin/bash
# A5: energy per delivered sample in the CPU-saturated configuration (3 arms x 10 min).
# E1b: core scaling with the CPU actually saturated (1/2/4 cores), loadgen pinned off-core.
set -u
J=/tmp
# ---------- A5 ----------
for POL in max_weight adaptive fair; do
  have=$(wc -l < $J/pw5-$POL.csv 2>/dev/null || echo 0)
  [ "$have" -ge 500 ] && { echo "skip A5 $POL"; continue; }
  killall gatewayingest loadgen 2>/dev/null; sleep 2
  rm -f $J/ep5-$POL.csv $J/pw5-$POL.csv $J/gw5-$POL.db*
  setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
    -broker-out ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test \
    -policy $POL -q-rate 40 -ccpu 1 -ce 0.011 -epasses 20000 -duration 700s \
    -epoch-out $J/ep5-$POL.csv -db $J/gw5-$POL.db -fsync=false > $J/gw5-$POL.log 2>&1 < /dev/null &
  sleep 3
  setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
    -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 \
    -duration 600s > $J/lg5-$POL.log 2>&1 < /dev/null &
  timeout 640 tegrastats --interval 1000 | while read -r l; do
    p=$(echo "$l" | grep -o "POM_5V_IN [0-9]*" | awk "{print \$2}")
    [ -n "$p" ] && echo "$p" >> $J/pw5-$POL.csv
  done
  sleep 60
  echo "A5 done $POL"
done
killall gatewayingest loadgen 2>/dev/null
echo A5_DONE > $J/a5.done

# ---------- E1b ----------
OUT=$J/e1b.jsonl; touch "$OUT"
for idx in 1 2 3; do
  for arm in adaptive greedy fair; do
    for cores in 1 2 4; do
      case $cores in 1) rate=150;; 2) rate=300;; 4) rate=600;; esac
      tag="$arm-${cores}c-$idx"
      grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && continue
      killall gatewayingest loadgen 2>/dev/null; sleep 2
      rm -f $J/e1b-$tag.csv $J/gw-e1b-$tag.db*
      pin=$(seq -s, 0 $((cores-1)))
      setsid taskset -c "$pin" /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
        -broker-out ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test \
        -policy "$arm" -q-rate $((cores*40)) -ccpu "$cores" -ce 0.011 -epasses 20000 -duration 70s \
        -epoch-out $J/e1b-$tag.csv -db $J/gw-e1b-$tag.db -fsync=false > $J/gw-e1b-$tag.log 2>&1 < /dev/null &
      sleep 3
      # loadgen pinned to the highest core; for 1c and 2c that core is free of the gateway
      setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
        -gateway gw-test -sensor sensor-00 -rate $rate -samples 40 -interval-us 1000 \
        -duration 50s > $J/lg-e1b-$tag.log 2>&1 < /dev/null &
      sleep 5; c1=$(ps -o pcpu= -C gatewayingest | head -1 | tr -d ' ')
      sleep 45; c2=$(ps -o pcpu= -C gatewayingest | head -1 | tr -d ' ')
      killall gatewayingest loadgen 2>/dev/null; sleep 5
      python3 - "$tag" "$arm" "$cores" "$rate" "${c1:-0}" "${c2:-0}" >> "$OUT" <<'PY'
import csv,sys,json,re
tag,arm,cores,rate,c1,c2=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),float(sys.argv[5]),float(sys.argv[6])
rows=list(csv.DictReader(open("/tmp/e1b-"+tag+".csv")))
ack=sum(int(r["acked"]) for r in rows)
def sec(x):
    x=x.rstrip("s"); m=re.match(r"(?:(\d+)m)?([\d.]+)?$",x); return int(m.group(1) or 0)*60+float(m.group(2) or 0)
print(json.dumps({"tag":tag,"arm":arm,"cores":cores,"rate":rate,"batches":ack,"samples":ack*40,
                  "x":float(rows[-1]["xtilde_gw"]),"sec":round(sec(rows[-1]["t"]),1),"pcpu":c2}))
PY
      echo "E1b done $tag"
    done
  done
done
killall gatewayingest loadgen 2>/dev/null
echo E1B_DONE > $J/e1b.done
