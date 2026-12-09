#!/bin/bash
set -u; cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"; CA=/tmp/x3ca/ca.crt; GW=gwtest
OUT=validation/hil/data/b6-blind.jsonl; : > "$OUT"
COMMIT=$(git rev-parse --short HEAD); SH=4; SPS=2
pkill -f "mosquitto -c /tmp/mosq-shard" 2>/dev/null; sleep 2
for i in $(seq 0 $((SH-1))); do mosquitto -c /tmp/mosq-shard$i.conf -d 2>/dev/null; done; sleep 3
run_one () {  # cell arm rep batch rate mode window qos workers
  local cell=$1 arm=$2 rep=$3 B=$4 R=$5 mode=$6 WIN=$7 QOS=$8 WK=$9
  if grep -q "\"cell\": \"$cell\", \"arm\": \"$arm\", \"rep\": $rep," "$OUT" 2>/dev/null; then return; fi
  pkill -f "[a]cksvc" 2>/dev/null; sleep 1
  if [ "$mode" = "ack" ]; then
    /tmp/acksvc -broker ssl://127.0.0.1:8883 -ca $CA -gateway $GW -workers $WK -ack-qos $QOS >/tmp/b6svc.log 2>&1 &
    sleep 2
  fi
  rm -rf /tmp/spb6; mkdir -p /tmp/spb6; rm -f /tmp/b6.csv /tmp/b6.db*
  local ins=""; for i in $(seq 0 $((SH-1))); do ins="$ins -broker-in ssl://127.0.0.1:$((8883+i))"; done
  local spoolarg=""; [ "$mode" = "spool" ] && spoolarg="-spool /tmp/spb6"
  local winarg=""; [ "$mode" = "ack" ] && winarg="-inflight-max $WIN"
  /tmp/gw-x86 -broker-out ssl://127.0.0.1:8883 -ca $CA -gateway $GW -policy $arm \
    -q-rate 20 -ccpu 1 -ce 0.0004 -egzip 9 -esign $ins -duration 26s $spoolarg $winarg \
    -epoch-out /tmp/b6.csv -db /tmp/b6.db -fsync=false >/tmp/b6-$cell-$arm-$rep.log 2>&1 &
  local GP=$!; sleep 3
  local iv=$(python3 -c "print(max(1,int(900000/($R*$B))))")
  for shard in $(seq 0 $((SH-1))); do for k in $(seq 0 $((SPS-1))); do
    /tmp/lg-x86 -broker ssl://127.0.0.1:$((8883+shard)) -ca $CA -gateway $GW \
      -sensor sensor-$shard$k -rate $R -samples $B -interval-us $iv -duration 18s >/dev/null 2>&1 &
  done; done
  sleep 5; local A=$(awk '{print $14+$15}' /proc/$GP/stat 2>/dev/null||echo 0); local T0=$(date +%s%N)
  sleep 10; local Bb=$(awk '{print $14+$15}' /proc/$GP/stat 2>/dev/null||echo 0); local T1=$(date +%s%N)
  sleep 6; pkill -f "[l]g-x86"; kill $GP 2>/dev/null; pkill -f "[a]cksvc" 2>/dev/null; sleep 1
  python3 - "$cell" "$arm" "$rep" "$COMMIT" "$B" "$R" "$mode" "$A" "$Bb" "$T0" "$T1" <<'PY'
import csv,sys,json
cell,arm,rep,commit,B,R,mode,A,Bb,T0,T1=sys.argv[1:12]
A,Bb,T0,T1=float(A),float(Bb),int(T0),int(T1)
try: r=list(csv.DictReader(open('/tmp/b6.csv')))[3:]
except Exception: r=[]
if not r:
    print(json.dumps({"cell":cell,"arm":arm,"rep":int(rep),"error":"no csv"})); raise SystemExit
eg=sum(int(x["egress_batches"]) for x in r); adm=sum(int(x["admitted"] or 0) for x in r)
secs=len(r)*0.5
wT=float(r[-1]["work_T"]); wE=float(r[-1]["work_E"])
cT=wT/adm if adm else 0; cE=wE/eg if eg else 0
cpu=(Bb-A)/100.0/((T1-T0)/1e9) if Bb>A else None
rec={"cell":cell,"arm":arm,"rep":int(rep),"commit":commit,"batch":int(B),"rate":int(R),
     "egress_mode":mode,"commits":eg,"admitted":adm,"egress_per_s":round(eg/secs,1),
     "rho":round(cE/cT,2) if cT else None,"drops":sum(int(x["t_drops"] or 0) for x in r),
     "acked":sum(int(x["acked"] or 0) for x in r),
     "window_blocked":sum(int(x["window_blocked"] or 0) for x in r),
     "cpu_core":round(cpu,2) if cpu else None}
print(json.dumps(rec))
open('validation/hil/data/b6-blind.jsonl','a').write(json.dumps(rec)+"\n")
PY
  rm -f /tmp/b6.db*; rm -rf /tmp/spb6
  echo "$cell $arm r$rep done" >> /tmp/b6.progress
}
for rep in $(seq 1 10); do
  order=$(python3 -c "import random;random.seed(20241210+$rep);a='yield fair greedy backlog'.split();random.shuffle(a);print(' '.join(a))")
  for arm in $order; do
    run_one C1 "$arm" "$rep" 256 100 spool 0 0 0
    run_one C2 "$arm" "$rep" 4096 30 spool 0 0 0
    run_one C3 "$arm" "$rep" 256 120 ack 512 0 8
    run_one C4 "$arm" "$rep" 256 40 ack 64 1 4
  done
done
pkill -f "[a]cksvc" 2>/dev/null; pkill -f "mosquitto -c /tmp/mosq-shard" 2>/dev/null
echo B6_DONE > /tmp/b6.done
