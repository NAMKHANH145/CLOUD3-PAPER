#!/bin/bash
# rho sweep: vary the declared and the real egress cost together so that the ratio
# rho = c_E/c_T moves across two orders of magnitude. 3 arms x 5 cells x 2 reps.
OUT=/tmp/rho.jsonl; touch "$OUT"
CERT=/home/long/c3-hil/certs/ca.crt
CELLS="0.003:1200 0.012:5000"
for rep in 3 4; do
 for cell in $CELLS; do
  ce=${cell%%:*}; ep=${cell##*:}
  for arm in adaptive max_weight fair; do
    tag="$arm-$ce-$rep"
    grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && continue
    killall gatewayingest loadgen 2>/dev/null; sleep 2
    rm -f /tmp/rho-$tag.csv /tmp/gw-rho-$tag.db*
    setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
      -broker-out ssl://127.0.0.1:8883 -ca $CERT -gateway gw-test -policy $arm -q-rate 40 \
      -ccpu 1 -ce $ce -epasses $ep -duration 65s -epoch-out /tmp/rho-$tag.csv \
      -db /tmp/gw-rho-$tag.db -fsync=false > /tmp/gw-rho-$tag.log 2>&1 < /dev/null &
    sleep 3
    setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
      -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 \
      -duration 45s > /tmp/lg-rho-$tag.log 2>&1 < /dev/null &
    sleep 8; c1=$(ps -o pcpu= -C gatewayingest | head -1 | tr -d ' ')
    sleep 32; c2=$(ps -o pcpu= -C gatewayingest | head -1 | tr -d ' ')
    sleep 22
    killall gatewayingest loadgen 2>/dev/null; sleep 4
    python3 - "$tag" "$arm" "$ce" "$ep" "${c1:-0}" "${c2:-0}" >> "$OUT" <<'PY'
import csv,sys,json,re
tag,arm,ce,ep,c1,c2=sys.argv[1],sys.argv[2],float(sys.argv[3]),int(sys.argv[4]),float(sys.argv[5]),float(sys.argv[6])
rows=list(csv.DictReader(open("/tmp/rho-"+tag+".csv")))
ack=sum(int(r["acked"]) for r in rows)
def sec(x):
    x=x.rstrip("s"); m=re.match(r"(?:(\d+)m)?([\d.]+)?$",x); return int(m.group(1) or 0)*60+float(m.group(2) or 0)
T=sec(rows[-1]["t"])
print(json.dumps({"tag":tag,"arm":arm,"ce":ce,"epasses":ep,"batches":ack,"samples":ack*40,
                  "samples_per_s":round(ack*40/T,1),"x":round(float(rows[-1]["xtilde_gw"]),3),
                  "sec":round(T,1),"pcpu":c2}))
PY
    echo "done $tag"
  done
 done
done
killall gatewayingest loadgen 2>/dev/null
echo RHO_DONE > /tmp/rho.done
