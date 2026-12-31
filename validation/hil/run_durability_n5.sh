#!/bin/bash
set -u
cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT="validation/hil/data/revised-durability-n5.jsonl"
: > "$OUT"
mkdir -p validation/hil/data/durability-epoch

ARMS="yield yield_legacy fair"
for rep in $(seq 1 5); do
  order=$(python3 -c "import random; random.seed(200+$rep); a='$ARMS'.split(); random.shuffle(a); print(' '.join(a))")
  for arm in $order; do
    extra="-wc"
    if [ "$arm" = "yield" ]; then
      extra="-yield-window -q-floor -wc"
    elif [ "$arm" = "yield_legacy" ]; then
      extra="-q-floor -wc"
    fi
    ssh -o BatchMode=yes root@<GATEWAY_IP> "
      pkill -x acksvc-arm64 2>/dev/null || true
      /tmp/acksvc-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -workers 4 >/dev/null 2>&1 &
      rm -f /tmp/dur_r.csv /tmp/dur_r.db*
      taskset -c 0 /tmp/gw-arm64 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
        -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -policy $arm $extra \
        -q-rate 180 -ccpu 1 -ce 0.0004 -egzip 9 -esign -inflight-max 64 \
        -duration 150s -epoch-out /tmp/dur_r.csv -db /tmp/dur_r.db -fsync=false >/tmp/dur_r.log 2>&1 &
      GP=\$!
      sleep 2
      for i in 0 1 2 3; do
        /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
          -gateway gw-test -sensor sensor-0\$i -rate 12 -samples 4096 -interval-us 20000 -duration 146s >/dev/null 2>&1 &
      done
      sleep 98
      pkill -x acksvc-arm64 2>/dev/null || true
      sleep 15
      /tmp/acksvc-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -workers 4 >/dev/null 2>&1 &
      wait \$GP
      pkill -x acksvc-arm64 2>/dev/null || true
    "
    if [ "$rep" -eq 1 ]; then
      scp -q root@<GATEWAY_IP>:/tmp/dur_r.csv "validation/hil/data/durability-epoch/${arm}-r1.csv"
    fi
    ssh -o BatchMode=yes root@<GATEWAY_IP> "python3 -c '
import csv, json
r = list(csv.DictReader(open(\"/tmp/dur_r.csv\")))[3:]
qa = int(r[-1][\"q_answered\"])
ql = int(r[-1][\"q_late\"])
print(json.dumps({
    \"cell\": \"durability_150s_n5\",
    \"arm\": \"$arm\",
    \"rep\": $rep,
    \"acked\": sum(int(x[\"acked\"]) for x in r),
    \"q_answered\": qa,
    \"q_late\": ql,
    \"late_frac\": round(ql / max(1, qa + ql), 5),
    \"xtilde_gw\": float(r[-1][\"xtilde_gw\"]),
    \"w_final\": [float(r[-1][\"w_T\"]), float(r[-1][\"w_E\"]), float(r[-1][\"w_Q\"])]
}))
'" >> "$OUT"
  done
done
echo "DURABILITY_N5_DONE"
