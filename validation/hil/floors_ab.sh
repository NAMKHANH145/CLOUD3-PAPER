#!/bin/bash
# Floors A/B on the real gateway binary pair, C4 configuration (ACK in loop,
# batch 256, rate 40/s, credit window 64, acksvc QoS1 x4 workers), policy yield.
# floors_off = /tmp/gw-x86 (pre-floors binary, WUrgent/Starv = 0)
# floors_on  = /tmp/gw-floors (current source: deadline floors + starvation on)
# Arms alternate order per rep (ABBA-style) to cancel slow drift.
set -u; cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"; CA=/tmp/x3ca/ca.crt; GW=gwtest
OUT=validation/hil/data/floors-ab.jsonl
REP0=${1:-1}; REP1=${2:-3}
if [ "$REP0" -eq 1 ]; then : > "$OUT"; fi
COMMIT=$(git rev-parse --short HEAD); SH=4; SPS=2; B=256; R=40
pkill -f "mosquitto -c /tmp/mosq-shard" 2>/dev/null; sleep 2
for i in $(seq 0 $((SH-1))); do mosquitto -c /tmp/mosq-shard$i.conf -d 2>/dev/null; done; sleep 3
run_one () {  # arm(binary label) bin rep
  local arm=$1 bin=$2 rep=$3
  pkill -f "[a]cksvc" 2>/dev/null; sleep 1
  /tmp/acksvc -broker ssl://127.0.0.1:8883 -ca $CA -gateway $GW -workers 4 -ack-qos 1 >/tmp/fab-svc.log 2>&1 &
  sleep 2
  rm -rf /tmp/spfab; mkdir -p /tmp/spfab; rm -f /tmp/fab.csv /tmp/fab.db*
  local ins=""; for i in $(seq 0 $((SH-1))); do ins="$ins -broker-in ssl://127.0.0.1:$((8883+i))"; done
  $bin -broker-out ssl://127.0.0.1:8883 -ca $CA -gateway $GW -policy yield \
    -q-rate 20 -ccpu 1 -ce 0.0004 -egzip 9 -esign $ins -duration 26s -inflight-max 64 \
    -epoch-out /tmp/fab.csv -db /tmp/fab.db -fsync=false >/tmp/fab-$arm-$rep.log 2>&1 &
  local GP=$!; sleep 3
  local iv=$(python3 -c "print(max(1,int(900000/($R*$B))))")
  for shard in $(seq 0 $((SH-1))); do for k in $(seq 0 $((SPS-1))); do
    /tmp/lg-x86 -broker ssl://127.0.0.1:$((8883+shard)) -ca $CA -gateway $GW \
      -sensor sensor-$shard$k -rate $R -samples $B -interval-us $iv -duration 18s >/dev/null 2>&1 &
  done; done
  sleep 21; pkill -f "[l]g-x86"; kill $GP 2>/dev/null; pkill -f "[a]cksvc" 2>/dev/null; sleep 1
  python3 - "$arm" "$bin" "$rep" "$COMMIT" <<'PY' >> "$OUT"
import csv,sys,json
arm,bin_,rep,commit=sys.argv[1:5]
try: r=list(csv.DictReader(open('/tmp/fab.csv')))[3:]
except Exception: r=[]
if not r:
    print(json.dumps({"arm":arm,"rep":int(rep),"error":"no csv"})); raise SystemExit
eg=sum(int(x["egress_batches"]) for x in r); adm=sum(int(x["admitted"] or 0) for x in r)
rec={"arm":arm,"binary":bin_,"rep":int(rep),"commit":commit,"cell":"C4",
     "batch":256,"rate":40,"window":64,"commits":eg,"admitted":adm,
     "egress_per_s":round(eg/(len(r)*0.5),1),
     "delivery_ratio":round(eg/adm,4) if adm else None}
print(json.dumps(rec))
PY
  echo "$arm rep$rep done"
}
for rep in $(seq $REP0 $REP1); do
  if [ $((rep % 2)) -eq 1 ]; then
    run_one floors_off /tmp/gw-x86 $rep
    run_one floors_on  /tmp/gw-floors $rep
  else
    run_one floors_on  /tmp/gw-floors $rep
    run_one floors_off /tmp/gw-x86 $rep
  fi
done
echo ALLDONE
