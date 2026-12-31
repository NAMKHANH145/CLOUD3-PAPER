#!/bin/bash
set -u
cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUTA="validation/hil/data/revised-fsm-ack-n10.jsonl"
OUTB="validation/hil/data/revised-fsm-spool-n5.jsonl"
: > "$OUTA"
: > "$OUTB"
mkdir -p validation/hil/data/fsm-clean-epoch

ARMS_A="fsm yield fair eevdf wf2q"
for rep in $(seq 1 10); do
  order=$(python3 -c "import random; random.seed(400+$rep); a='$ARMS_A'.split(); random.shuffle(a); print(' '.join(a))")
  for arm in $order; do
    extra="-wc"
    [ "$arm" = "yield" ] && extra="-yield-window -q-floor -wc"
    ssh -o BatchMode=yes root@<GATEWAY_IP> "
      pkill -x acksvc-arm64 2>/dev/null || true
      /tmp/acksvc-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -workers 4 >/dev/null 2>&1 &
      rm -f /tmp/fsm_a.csv /tmp/fsm_a.db*
      taskset -c 0 /tmp/gw-arm64 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
        -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -policy $arm $extra \
        -q-rate 160 -ccpu 1 -ce 0.0004 -egzip 9 -esign -inflight-max 64 \
        -duration 18s -epoch-out /tmp/fsm_a.csv -db /tmp/fsm_a.db -fsync=false >/tmp/fsm_a.log 2>&1 &
      GP=\$!
      sleep 1
      /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
        -gateway gw-test -sensor sensor-01 -rate 35 -samples 4096 -interval-us 10000 -duration 15s >/dev/null 2>&1 &
      sleep 4
      taskset -c 0 python3 -c 'import time; t=time.time()+7; exec(\"while time.time()<t: pass\")' &
      wait \$GP
      pkill -x acksvc-arm64 2>/dev/null || true
    "
    if [ "$rep" -eq 1 ]; then
      scp -q root@<GATEWAY_IP>:/tmp/fsm_a.csv "validation/hil/data/fsm-clean-epoch/ack-${arm}-r1.csv"
    fi
    ssh -o BatchMode=yes root@<GATEWAY_IP> "python3 -c '
import csv, json, collections
r = list(csv.DictReader(open(\"/tmp/fsm_a.csv\")))[3:]
qa = int(r[-1][\"q_answered\"])
ql = int(r[-1][\"q_late\"])
st = collections.Counter(x.get(\"fsm_state\",\"\") for x in r)
print(json.dumps({
    \"cell\": \"fsm_ack_n10\",
    \"arm\": \"$arm\",
    \"rep\": $rep,
    \"acked\": sum(int(x[\"acked\"]) for x in r),
    \"q_answered\": qa,
    \"q_late\": ql,
    \"late_frac\": round(ql / max(1, qa + ql), 5),
    \"t_drops\": int(r[-1][\"t_drops\"]),
    \"xtilde_gw\": float(r[-1][\"xtilde_gw\"]),
    \"states\": dict(st)
}))
'" >> "$OUTA"
  done
done

ARMS_B="fsm fair backlog"
for rep in $(seq 1 5); do
  order=$(python3 -c "import random; random.seed(500+$rep); a='$ARMS_B'.split(); random.shuffle(a); print(' '.join(a))")
  for arm in $order; do
    ssh -o BatchMode=yes root@<GATEWAY_IP> "
      rm -rf /tmp/fsm_sp /tmp/fsm_b.csv /tmp/fsm_b.db*
      mkdir -p /tmp/fsm_sp
      taskset -c 0 /tmp/gw-arm64 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
        -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -policy $arm -wc \
        -q-rate 160 -ccpu 1 -ce 0.0004 -egzip 9 -esign -spool /tmp/fsm_sp -inflight-max 64 \
        -duration 16s -epoch-out /tmp/fsm_b.csv -db /tmp/fsm_b.db -fsync=false >/tmp/fsm_b.log 2>&1 &
      GP=\$!
      sleep 1
      /tmp/lg-arm64 -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
        -gateway gw-test -sensor sensor-01 -rate 35 -samples 4096 -interval-us 10000 -duration 13s >/dev/null 2>&1 &
      sleep 4
      taskset -c 0 python3 -c 'import time; t=time.time()+6; exec(\"while time.time()<t: pass\")' &
      wait \$GP
    "
    if [ "$rep" -eq 1 ]; then
      scp -q root@<GATEWAY_IP>:/tmp/fsm_b.csv "validation/hil/data/fsm-clean-epoch/spool-${arm}-r1.csv"
    fi
    ssh -o BatchMode=yes root@<GATEWAY_IP> "python3 -c '
import csv, json, collections
r = list(csv.DictReader(open(\"/tmp/fsm_b.csv\")))[3:]
qa = int(r[-1][\"q_answered\"])
ql = int(r[-1][\"q_late\"])
st = collections.Counter(x.get(\"fsm_state\",\"\") for x in r)
print(json.dumps({
    \"cell\": \"fsm_spool_n5\",
    \"arm\": \"$arm\",
    \"rep\": $rep,
    \"committed\": int(r[-1][\"committed\"]),
    \"q_answered\": qa,
    \"q_late\": ql,
    \"late_frac\": round(ql / max(1, qa + ql), 5),
    \"t_drops\": int(r[-1][\"t_drops\"]),
    \"xtilde_gw\": float(r[-1][\"xtilde_gw\"]),
    \"states\": dict(st)
}))
'" >> "$OUTB"
  done
done
echo "FSM_CLEAN_ALL_DONE"
