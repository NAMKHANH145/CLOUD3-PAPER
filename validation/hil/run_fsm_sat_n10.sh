#!/bin/bash
set -u
cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT="validation/hil/data/revised-fsm-sat-n10.jsonl"
OUTWC="validation/hil/data/revised-wc-ablation-n5.jsonl"
: > "$OUT"
: > "$OUTWC"
mkdir -p validation/hil/data/fsm-sat-epoch

ARMS="fsm yield fair wf2q eevdf max_weight"
for rep in $(seq 1 10); do
  order=$(python3 -c "import random; random.seed(600+$rep); a='$ARMS'.split(); random.shuffle(a); print(' '.join(a))")
  for arm in $order; do
    extra="-wc"
    [ "$arm" = "yield" ] && extra="-yield-window -q-floor -wc"
    ssh -o BatchMode=yes root@<GATEWAY_IP> "
      pkill -x acksvc-arm64 2>/dev/null || true
      /tmp/acksvc-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -workers 4 >/dev/null 2>&1 &
      rm -f /tmp/fsm_nc.csv /tmp/fsm_nc.db*
      taskset -c 0 /tmp/gw-arm64 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
        -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -policy $arm $extra \
        -q-rate 260 -ccpu 1 -ce 0.0004 -egzip 9 -esign -inflight-max 64 \
        -duration 20s -epoch-out /tmp/fsm_nc.csv -db /tmp/fsm_nc.db -fsync=false >/tmp/fsm_nc.log 2>&1 &
      GP=\$!
      sleep 1
      /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
        -gateway gw-test -sensor sensor-01 -rate 8 -samples 4096 -interval-us 50000 -duration 4s >/dev/null 2>&1
      for i in 0 1; do
        /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
          -gateway gw-test -sensor sensor-0\$i -rate 65 -samples 4096 -interval-us 8000 -duration 10s >/dev/null 2>&1 &
      done
      sleep 10
      /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
        -gateway gw-test -sensor sensor-01 -rate 8 -samples 4096 -interval-us 50000 -duration 4s >/dev/null 2>&1
      wait \$GP
      pkill -x acksvc-arm64 2>/dev/null || true
    "
    if [ "$rep" -eq 1 ]; then
      scp -q root@<GATEWAY_IP>:/tmp/fsm_nc.csv "validation/hil/data/fsm-sat-epoch/${arm}-r1.csv"
    fi
    ssh -o BatchMode=yes root@<GATEWAY_IP> "python3 -c '
import csv, json, collections
r = list(csv.DictReader(open(\"/tmp/fsm_nc.csv\")))[3:]
qa = int(r[-1][\"q_answered\"])
ql = int(r[-1][\"q_late\"])
st = collections.Counter(x.get(\"fsm_state\",\"\") for x in r)
print(json.dumps({
    \"cell\": \"fsm_sat_n10\",
    \"arm\": \"$arm\",
    \"rep\": $rep,
    \"acked\": sum(int(x[\"acked\"]) for x in r),
    \"admitted\": sum(int(x[\"admitted\"]) for x in r),
    \"q_answered\": qa,
    \"q_late\": ql,
    \"late_frac\": round(ql / max(1, qa + ql), 5),
    \"t_drops\": int(r[-1][\"t_drops\"]),
    \"xtilde_gw\": float(r[-1][\"xtilde_gw\"]),
    \"max_sum_f\": round(max(float(x[\"f_T\"])+float(x[\"f_E\"])+float(x[\"f_Q\"]) for x in r), 3),
    \"states\": dict(st)
}))
'" >> "$OUT"
  done
done

# Quick strict-gate vs work-conserving ablation (n=5) on Jetson
for rep in $(seq 1 5); do
  for mode in strict wc; do
    for arm in yield fair; do
      extra=""
      [ "$arm" = "yield" ] && extra="-yield-window -q-floor"
      [ "$mode" = "wc" ] && extra="$extra -wc"
      ssh -o BatchMode=yes root@<GATEWAY_IP> "
        pkill -x acksvc-arm64 2>/dev/null || true
        /tmp/acksvc-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -workers 4 >/dev/null 2>&1 &
        rm -f /tmp/wc_ab.csv /tmp/wc_ab.db*
        taskset -c 0 /tmp/gw-arm64 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
          -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -policy $arm $extra \
          -q-rate 260 -ccpu 1 -ce 0.0004 -egzip 9 -esign -inflight-max 64 \
          -duration 12s -epoch-out /tmp/wc_ab.csv -db /tmp/wc_ab.db -fsync=false >/tmp/wc_ab.log 2>&1 &
        GP=\$!
        sleep 1
        for i in 0 1; do
          /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
            -gateway gw-test -sensor sensor-0\$i -rate 50 -samples 4096 -interval-us 10000 -duration 9s >/dev/null 2>&1 &
        done
        wait \$GP
        pkill -x acksvc-arm64 2>/dev/null || true
      "
      ssh -o BatchMode=yes root@<GATEWAY_IP> "python3 -c '
import csv, json
r = list(csv.DictReader(open(\"/tmp/wc_ab.csv\")))[3:]
qa = int(r[-1][\"q_answered\"]); ql = int(r[-1][\"q_late\"])
print(json.dumps({\"mode\": \"$mode\", \"arm\": \"$arm\", \"rep\": $rep, \"acked\": sum(int(x[\"acked\"]) for x in r), \"late_frac\": round(ql/max(1,qa+ql),5), \"xtilde_gw\": float(r[-1][\"xtilde_gw\"])}))
'" >> "$OUTWC"
    done
  done
done
echo "FSM_SAT_AND_WC_DONE"
