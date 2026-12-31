#!/bin/bash
set -u
cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT="validation/hil/data/revised-fsm-spool-sat-n10.jsonl"
: > "$OUT"

ARMS="fsm fair yield backlog"
for rep in $(seq 1 10); do
  order=$(python3 -c "import random; random.seed(700+$rep); a='$ARMS'.split(); random.shuffle(a); print(' '.join(a))")
  for arm in $order; do
    extra="-wc"
    [ "$arm" = "yield" ] && extra="-yield-window -q-floor -wc"
    ssh -o BatchMode=yes root@<GATEWAY_IP> "
      rm -rf /tmp/fsm_sp /tmp/fsm_sb.csv /tmp/fsm_sb.db*
      mkdir -p /tmp/fsm_sp
      taskset -c 0 /tmp/gw-arm64 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
        -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -policy $arm $extra \
        -q-rate 260 -ccpu 1 -ce 0.0004 -egzip 9 -esign -spool /tmp/fsm_sp -inflight-max 64 \
        -duration 16s -epoch-out /tmp/fsm_sb.csv -db /tmp/fsm_sb.db -fsync=false >/tmp/fsm_sb.log 2>&1 &
      GP=\$!
      sleep 1
      /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
        -gateway gw-test -sensor sensor-01 -rate 8 -samples 4096 -interval-us 50000 -duration 3s >/dev/null 2>&1
      for i in 0 1; do
        /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
          -gateway gw-test -sensor sensor-0\$i -rate 70 -samples 4096 -interval-us 7000 -duration 8s >/dev/null 2>&1 &
      done
      sleep 8
      /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
        -gateway gw-test -sensor sensor-01 -rate 8 -samples 4096 -interval-us 50000 -duration 3s >/dev/null 2>&1
      wait \$GP
    "
    ssh -o BatchMode=yes root@<GATEWAY_IP> "python3 -c '
import csv, json, collections
r = list(csv.DictReader(open(\"/tmp/fsm_sb.csv\")))[3:]
qa = int(r[-1][\"q_answered\"]); ql = int(r[-1][\"q_late\"])
st = collections.Counter(x.get(\"fsm_state\",\"\") for x in r)
print(json.dumps({
    \"cell\": \"fsm_spool_sat_n10\", \"arm\": \"$arm\", \"rep\": $rep,
    \"committed\": int(r[-1][\"committed\"]),
    \"admitted\": sum(int(x[\"admitted\"]) for x in r),
    \"late_frac\": round(ql / max(1, qa + ql), 5),
    \"t_drops\": int(r[-1][\"t_drops\"]),
    \"xtilde_gw\": float(r[-1][\"xtilde_gw\"]),
    \"states\": dict(st)
}))
'" >> "$OUT"
  done
done
echo "FSM_SPOOL_SAT_N10_DONE"
