#!/bin/bash
# Full-load spool envelope cell (see docs/PATH-B/FLOORS-SPOOL-CELLS-PREREG.md):
# 32 loadgen sensors (4 shards x 8), batch 4096, rate 30/s, spool egress,
# arms yield/fair/greedy/backlog, n=3, rotating order. Laptop-local brokers.
set -u; cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"; CA=/tmp/x3ca/ca.crt; GW=gwtest
OUT=validation/hil/data/spool-full-fixed.jsonl; : > "$OUT"
COMMIT=$(git rev-parse --short HEAD); SH=4; SPS=8; B=4096; R=30; GWX=/tmp/gw-floors2
pkill -f "mosquitto -c /tmp/mosq-shard" 2>/dev/null; sleep 2
for i in $(seq 0 $((SH-1))); do mosquitto -c /tmp/mosq-shard$i.conf -d 2>/dev/null; done; sleep 3
run_one () {  # arm rep
  local arm=$1 rep=$2
  rm -rf /tmp/spfull; mkdir -p /tmp/spfull; rm -f /tmp/spfull.csv /tmp/spfull.db*
  local ins=""; for i in $(seq 0 $((SH-1))); do ins="$ins -broker-in ssl://127.0.0.1:$((8883+i))"; done
  $GWX -broker-out ssl://127.0.0.1:8883 -ca $CA -gateway $GW -policy $arm \
    -q-rate 20 -ccpu 1 -ce 0.0004 -egzip 9 -esign $ins -duration 26s -spool /tmp/spfull \
    -epoch-out /tmp/spfull.csv -db /tmp/spfull.db -fsync=false >/tmp/spfull-$arm-$rep.log 2>&1 &
  local GP=$!; sleep 3
  local iv=$(python3 -c "print(max(1,int(900000/($R*$B))))")
  for shard in $(seq 0 $((SH-1))); do for k in $(seq 0 $((SPS-1))); do
    /tmp/lg-x86 -broker ssl://127.0.0.1:$((8883+shard)) -ca $CA -gateway $GW \
      -sensor sensor-$shard$k -rate $R -samples $B -interval-us $iv -duration 18s >/dev/null 2>&1 &
  done; done
  sleep 21; pkill -f "[l]g-x86"; kill $GP 2>/dev/null; sleep 1
  python3 - "$arm" "$rep" "$COMMIT" <<'PY' >> "$OUT"
import csv,sys,json
arm,rep,commit=sys.argv[1:4]
try: r=list(csv.DictReader(open('/tmp/spfull.csv')))[3:]
except Exception: r=[]
if not r:
    print(json.dumps({"arm":arm,"rep":int(rep),"error":"no csv"})); raise SystemExit
eg=sum(int(x["egress_batches"]) for x in r); adm=sum(int(x["admitted"] or 0) for x in r)
print(json.dumps({"cell":"spool-full","arm":arm,"rep":int(rep),"commit":commit,
  "batch":4096,"rate":30,"sensors":32,"commits":eg,"admitted":adm,
  "egress_per_s":round(eg/(len(r)*0.5),1),"delivery_ratio":round(eg/adm,4) if adm else None}))
PY
  echo "$arm rep$rep done"
}
for rep in 1 2 3; do
  case $rep in
    1) order="yield fair greedy backlog";;
    2) order="backlog greedy fair yield";;
    3) order="fair yield backlog greedy";;
  esac
  for arm in $order; do run_one $arm $rep; done
done
echo ALLDONE
