#!/bin/bash
# B2 confirmatory campaign — exactly the design in docs/PATH-B/B2-PREREG.md.
# Resumable: completed (cell,arm,rep) triples are skipped on restart.
set -u
cd "$(dirname "$0")/../.." || exit 1
CA=/tmp/x3ca/ca.crt
OUT=validation/hil/data/b2-crossing.jsonl
META=validation/hil/data/b2-crossing-meta.jsonl
COMMIT=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
SHARDS=8; SPS=4; WARM=3
ARMS="adaptive yield backlog fair greedy max_weight strict_priority semantic"
declare -A BATCH=( [C-VLOW]=4096 [C-HIGH]=256 )
declare -A RATE=( [C-VLOW]=30  [C-HIGH]=100 )
declare -A CE=(   [C-VLOW]=0.0004 [C-HIGH]=0.0004 )

[ -f "$OUT" ] || : > "$OUT"
[ -f "$META" ] || : > "$META"

pkill -f "mosquitto -c /tmp/mosq-shard" 2>/dev/null; sleep 2
for i in $(seq 0 $((SHARDS-1))); do mosquitto -c /tmp/mosq-shard$i.conf -d 2>/dev/null; done; sleep 3

done_already() { grep -q "\"cell\": \"$1\", \"arm\": \"$2\", \"rep\": $3" "$OUT" 2>/dev/null; }

for cell in ${CELLS:-C-HIGH C-VLOW}; do
  N=${BATCH[$cell]}; R=${RATE[$cell]}; CEV=${CE[$cell]}
  for rep in $(seq 1 10); do
    order=$(python3 -c "import random;random.seed($rep);a='$ARMS'.split();random.shuffle(a);print(' '.join(a))")
    for arm in $order; do
      done_already "$cell" "$arm" "$rep" && continue
      echo "$(date +%H:%M) $cell $arm r$rep" >> /tmp/b2.progress
      tag="$cell-$arm-r$rep"
      killall gw-x86 lg-x86 2>/dev/null; sleep 1
      rm -rf /tmp/spb2; mkdir -p /tmp/spb2; rm -f /tmp/b2-$tag.csv /tmp/b2-$tag.db*
      ins=""; for i in $(seq 0 $((SHARDS-1))); do ins="$ins -broker-in ssl://127.0.0.1:$((8883+i))"; done
      taskset -c 0 /tmp/gw-x86 -broker-out ssl://127.0.0.1:8883 -ca $CA -gateway gw-test -policy $arm \
        -q-rate 20 -ccpu 1 -ce $CEV -egzip 9 -esign -spool /tmp/spb2 $ins -duration 30s \
        -epoch-out /tmp/b2-$tag.csv -db /tmp/b2-$tag.db -fsync=false >/tmp/b2-$tag.log 2>&1 &
      GP=$!
      sleep 3
      iv=$(python3 -c "print(max(1,int(900000/($R*$N))))")
      for shard in $(seq 0 $((SHARDS-1))); do for k in $(seq 0 $((SPS-1))); do
        taskset -c 2-9 /tmp/lg-x86 -broker ssl://127.0.0.1:$((8883+shard)) -ca $CA -gateway gw-test \
           -sensor sensor-$shard$k -rate $R -samples $N -interval-us $iv -duration 20s >/dev/null 2>&1 &
      done; done
      sleep 6
      A=$(awk '{print $14+$15}' /proc/$GP/stat 2>/dev/null || echo 0); T0=$(date +%s%N)
      sleep 12
      B=$(awk '{print $14+$15}' /proc/$GP/stat 2>/dev/null || echo 0); T1=$(date +%s%N)
      sleep 10; killall lg-x86 2>/dev/null; kill $GP 2>/dev/null; sleep 1
      python3 - "$tag" "$cell" "$arm" "$rep" "$N" "$R" "$CEV" "$COMMIT" "$WARM" "$A" "$B" "$T0" "$T1" <<'PY'
import csv,sys,json
tag,cell,arm,rep,N,R,ce,commit,warm,A,B,T0,T1=sys.argv[1:14]
N,R,warm=int(N),int(R),int(warm); A,B,T0,T1=float(A),float(B),int(T0),int(T1)
try:
    rows=list(csv.DictReader(open(f"/tmp/b2-{tag}.csv")))[warm:]
except Exception:
    print(json.dumps({"cell":cell,"arm":arm,"rep":int(rep),"error":"no csv"})); sys.exit(0)
if not rows: print(json.dumps({"cell":cell,"arm":arm,"rep":int(rep),"error":"empty"})); sys.exit(0)
adm=sum(int(x["admitted"] or 0) for x in rows); eg=sum(int(x["egress_batches"]) for x in rows)
wT=float(rows[-1]["work_T"]); wE=float(rows[-1]["work_E"]); secs=len(rows)*0.5
cT=wT/adm if adm else 0.0; cE=wE/eg if eg else 0.0
ql=sum(int(x["q_late"] or 0) for x in rows); qa=sum(int(x["q_answered"] or 0) for x in rows)
rec={"cell":cell,"arm":arm,"rep":int(rep),"batch":N,"rate_per_sensor":R,"ce":float(ce),
     "commit":commit,"warmup_discard":warm,"shards":8,"sensors_per_shard":4,
     "commits":eg,"admitted":adm,"egress_per_s":round(eg/secs,1),"admit_per_s":round(adm/secs,1),
     "cT_ms":round(cT*1e3,3),"cE_ms":round(cE*1e3,3),"rho":round(cE/cT,2) if cT else None,
     "drops":sum(int(x["t_drops"] or 0) for x in rows),
     "q_answered":qa,"q_late":ql,
     "q_late_frac":round(ql/(qa+ql),4) if (qa+ql) else None,
     "cpu_core":round((B-A)/100.0/((T1-T0)/1e9),2) if B>A else None}
print(json.dumps(rec))
open("validation/hil/data/b2-crossing.jsonl","a").write(json.dumps(rec)+"\n")
PY
      rm -f /tmp/b2-$tag.db*; rm -rf /tmp/spb2
      echo "$tag done" >> /tmp/b2.progress
    done
  done
done
pkill -f "mosquitto -c /tmp/mosq-shard" 2>/dev/null
echo B2_DONE > /tmp/b2.done
