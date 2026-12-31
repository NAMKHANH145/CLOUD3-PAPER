#!/bin/bash
set -u
cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT="validation/hil/data/revised-fsm-3state-n10.jsonl"
: > "$OUT"
mkdir -p validation/hil/data/fsm-3state-epoch

ARMS="fsm fair yield backlog eevdf wf2q"
for rep in $(seq 1 10); do
  order=$(python3 -c "import random; random.seed(100+$rep); a='$ARMS'.split(); random.shuffle(a); print(' '.join(a))")
  for arm in $order; do
    extra="-wc"
    if [ "$arm" = "yield" ]; then
      extra="-yield-window -q-floor -wc"
    fi
    ssh -o BatchMode=yes root@<GATEWAY_IP> "
      pkill -x acksvc-arm64 2>/dev/null || true
      /tmp/acksvc-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -workers 4 >/dev/null 2>&1 &
      rm -rf /tmp/fsm_spool /tmp/fsm_r.csv /tmp/fsm_r.db*
      mkdir -p /tmp/fsm_spool
      taskset -c 0 /tmp/gw-arm64 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
        -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -policy $arm $extra \
        -q-rate 220 -ccpu 1 -ce 0.0004 -egzip 9 -esign -spool /tmp/fsm_spool -inflight-max 64 \
        -duration 24s -epoch-out /tmp/fsm_r.csv -db /tmp/fsm_r.db -fsync=false >/tmp/fsm_r.log 2>&1 &
      GP=\$!
      sleep 3
      for i in 0 1 2 3; do
        /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
          -gateway gw-test -sensor sensor-0\$i -rate 40 -samples 8192 -interval-us 10000 -duration 14s >/dev/null 2>&1 &
      done
      sleep 7
      pkill -x acksvc-arm64 2>/dev/null || true
      sleep 7
      /tmp/acksvc-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -workers 4 >/dev/null 2>&1 &
      wait \$GP
      pkill -x acksvc-arm64 2>/dev/null || true
    "
    if [ "$rep" -eq 1 ]; then
      scp -q root@<GATEWAY_IP>:/tmp/fsm_r.csv "validation/hil/data/fsm-3state-epoch/${arm}-r1.csv"
    fi
    ssh -o BatchMode=yes root@<GATEWAY_IP> "python3 -c '
import csv, json, collections
r = list(csv.DictReader(open(\"/tmp/fsm_r.csv\")))[3:]
qa = int(r[-1][\"q_answered\"])
ql = int(r[-1][\"q_late\"])
st = collections.Counter(x.get(\"fsm_state\",\"\") for x in r)
print(json.dumps({
    \"cell\": \"fsm_3state_n10\",
    \"arm\": \"$arm\",
    \"rep\": $rep,
    \"acked\": sum(int(x[\"acked\"]) for x in r),
    \"committed\": int(r[-1][\"committed\"]),
    \"q_answered\": qa,
    \"q_late\": ql,
    \"late_frac\": round(ql / max(1, qa + ql), 5),
    \"t_drops\": int(r[-1][\"t_drops\"]),
    \"xtilde_gw\": float(r[-1][\"xtilde_gw\"]),
    \"states\": dict(st)
}))
'" >> "$OUT"
  done
done
echo "FSM_3STATE_N10_DONE"
