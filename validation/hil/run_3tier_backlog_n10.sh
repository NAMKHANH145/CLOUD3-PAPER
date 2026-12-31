#!/bin/bash
set -u
cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT="validation/hil/data/revised-3tier-backlog-n10.jsonl"
: > "$OUT"
mkdir -p validation/hil/data/backlog-3tier-epoch

ARMS="yield fair wf2q eevdf max_weight"
for rep in $(seq 1 10); do
  order=$(python3 -c "import random; random.seed($rep); a='$ARMS'.split(); random.shuffle(a); print(' '.join(a))")
  for arm in $order; do
    extra=""
    if [ "$arm" = "yield" ]; then
      extra="-yield-window -q-floor -wc"
    elif [ "$arm" = "fair" ]; then
      extra="-wc"
    fi
    ssh -o BatchMode=yes root@<GATEWAY_IP> "
      cp /tmp/bk2_seed.db /tmp/bk2_run.db
      rm -f /tmp/bk2_run.db-shm /tmp/bk2_run.db-wal /tmp/bk2_run.csv
      taskset -c 0 /tmp/gw-arm64 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://<BACKEND_IP>:18883 \
        -ca /home/long/c3-hil/certs/ca.crt -user gateway -pass \"${MQTT_PASS:-<SET_MQTT_PASS>}\" -gateway gw-test \
        -policy $arm $extra -q-rate 260 -ccpu 1 -ce 0.0004 -egzip 9 -esign -inflight-max 64 \
        -duration 20s -epoch-out /tmp/bk2_run.csv -db /tmp/bk2_run.db -fsync=false >/tmp/bk2_run.log 2>&1 &
      GP=\$!
      sleep 2
      /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
        -gateway gw-test -sensor sensor-01 -rate 15 -samples 4096 -interval-us 20000 -duration 16s >/dev/null 2>&1
      wait \$GP
    "
    if [ "$rep" -eq 1 ]; then
      scp -q root@<GATEWAY_IP>:/tmp/bk2_run.csv "validation/hil/data/backlog-3tier-epoch/${arm}-r1.csv"
    fi
    ssh -o BatchMode=yes root@<GATEWAY_IP> "python3 -c '
import csv, json
r = list(csv.DictReader(open(\"/tmp/bk2_run.csv\")))[3:]
qa = int(r[-1][\"q_answered\"])
ql = int(r[-1][\"q_late\"])
print(json.dumps({
    \"cell\": \"backlog_drainage_3tier\",
    \"arm\": \"$arm\",
    \"rep\": $rep,
    \"acked\": sum(int(x[\"acked\"]) for x in r),
    \"admitted\": sum(int(x[\"admitted\"]) for x in r),
    \"q_answered\": qa,
    \"q_late\": ql,
    \"late_frac\": round(ql / max(1, qa), 5),
    \"xtilde_gw\": float(r[-1][\"xtilde_gw\"])
}))
'" >> "$OUT"
  done
done
echo "3TIER_BACKLOG_N10_DONE"
