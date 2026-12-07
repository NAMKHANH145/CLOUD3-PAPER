#!/bin/bash
# E3: two gateway instances on separate cores, one broker, one backend.
# Each gateway is CPU-saturated (-epasses 20000); per-gateway output must match the
# single-gateway A4 numbers if the accounting is local.
OUT=/tmp/e3.jsonl; touch "$OUT"
CERT=/home/long/c3-hil/certs/ca.crt
run_pair() { # $1 rep  $2 policyA  $3 policyB
  rep=$1; pa=$2; pb=$3; tag="$rep-$pa-$pb"
  grep -q "\"tag\": \"$tag\"" "$OUT" 2>/dev/null && { echo "skip $tag"; return; }
  killall gatewayingest loadgen 2>/dev/null; sleep 2
  rm -f /tmp/e3A-$tag.csv /tmp/e3B-$tag.csv /tmp/gw-e3A-$tag.db* /tmp/gw-e3B-$tag.db*
  setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
    -broker-out ssl://127.0.0.1:8883 -ca $CERT -gateway gw-test -policy "$pa" -q-rate 40 \
    -ccpu 1 -ce 0.011 -epasses 20000 -duration 65s -epoch-out /tmp/e3A-$tag.csv \
    -db /tmp/gw-e3A-$tag.db -fsync=false > /tmp/gw-e3A-$tag.log 2>&1 < /dev/null &
  setsid taskset -c 2 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
    -broker-out ssl://127.0.0.1:8883 -ca $CERT -gateway gw-test -policy "$pb" -q-rate 40 \
    -ccpu 1 -ce 0.011 -epasses 20000 -duration 65s -epoch-out /tmp/e3B-$tag.csv \
    -db /tmp/gw-e3B-$tag.db -fsync=false > /tmp/gw-e3B-$tag.log 2>&1 < /dev/null &
  sleep 4
  setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
    -gateway gw-test  -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 -duration 45s > /tmp/lgA-$tag.log 2>&1 < /dev/null &
  setsid taskset -c 3 /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca $CERT \
    -gateway gw-test -sensor sensor-01 -rate 150 -samples 40 -interval-us 1000 -duration 45s > /tmp/lgB-$tag.log 2>&1 < /dev/null &
  sleep 50
  killall gatewayingest loadgen 2>/dev/null; sleep 5
  python3 - "$tag" "$pa" "$pb" >> "$OUT" <<'PY'
import csv,sys,json,re
tag,pa,pb=sys.argv[1],sys.argv[2],sys.argv[3]
out={"tag":tag,"policyA":pa,"policyB":pb}
for k,f in (("A","/tmp/e3A-"+tag+".csv"),("B","/tmp/e3B-"+tag+".csv")):
    rows=list(csv.DictReader(open(f)))
    ack=sum(int(r["acked"]) for r in rows)
    out[k]={"batches":ack,"samples":ack*40,"x":round(float(rows[-1]["xtilde_gw"]),3),
            "sec":round(float(rows[-1]["t"].rstrip("s")),1)}
print(json.dumps(out))
PY
  echo "done $tag"
}
run_pair v2-1 adaptive adaptive
run_pair v2-2 adaptive adaptive
run_pair v2-3 adaptive adaptive
run_pair v2-4 adaptive fair
killall gatewayingest loadgen 2>/dev/null
echo E3_DONE > /tmp/e3.done
