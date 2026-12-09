#!/bin/bash
# B1 (route 1) — sharded ingest calibration. Not confirmatory: this measures whether
# the transport can feed >=2500 msg/s at 256-sample batches so that the transform,
# not the broker, binds one core while rho > 3.
#
# Metadata written per run: commit, shard count, sensor->broker map, -ce used,
# batch size, gzip/sign flags, warm-up discard, phase breakdown.
set -u
cd "$(dirname "$0")/../.." || exit 1
for b in /tmp/gw-x86 /tmp/lg-x86; do
  [ -x "$b" ] || { echo "missing $b -- run validation/hil/build_x86.sh /tmp"; exit 1; }
done
CA=/tmp/x3ca/ca.crt
[ -f "$CA" ] || { echo "missing TLS material at /tmp/x3ca (see validation/hil/SETUP.md)"; exit 1; }
OUT=validation/hil/data/b1-sharded-calibration.jsonl
META=validation/hil/data/b1-sharded-meta.jsonl
COMMIT=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
SHARDS=${SHARDS:-4}
SENSORS_PER_SHARD=${SENSORS_PER_SHARD:-4}
BATCH=${BATCH:-256}
RATE=${RATE:-900}
DUR=${DUR:-25}
GW_CORE=${GW_CORE:-0}
LG_CORES=${LG_CORES:-1-7}
WARMUP=3

start_brokers() {
  for i in $(seq 0 $((SHARDS-1))); do
    port=$((8883+i))
    conf=/tmp/mosq-shard$i.conf
    cat > $conf <<EOF
listener $port
cafile /tmp/x3ca/ca.crt
certfile /tmp/x3ca/srv.crt
keyfile /tmp/x3ca/srv.key
allow_anonymous true
max_packet_size 20971520
max_queued_messages 20000
max_inflight_messages 200
EOF
    pkill -f "mosquitto -c $conf" 2>/dev/null
    mosquitto -c $conf -d 2>/dev/null
  done
  sleep 2
}

run_cell() { # tag batch rate
  tag=$1; N=$2; R=$3
  killall gw-x86 lg-x86 2>/dev/null; sleep 1
  rm -rf /tmp/spshard; mkdir -p /tmp/spshard
  rm -f /tmp/b1s-$tag.csv /tmp/b1s-$tag.phase.csv /tmp/b1s-$tag.db*
  local ins=""
  for i in $(seq 0 $((SHARDS-1))); do ins="$ins -broker-in ssl://127.0.0.1:$((8883+i))"; done
  (setsid taskset -c $GW_CORE /tmp/gw-x86 -broker-out ssl://127.0.0.1:8883 -ca $CA -gateway gw-test \
     -policy ${POLICY:-fair} -q-rate 20 -ccpu 1 -ce ${CE:-0.0004} -egzip 9 -esign -spool /tmp/spshard \
     $ins -duration ${DUR}s -epoch-out /tmp/b1s-$tag.csv -phase-out /tmp/b1s-$tag.phase.csv \
     -db /tmp/b1s-$tag.db -fsync=false >/tmp/b1s-$tag.log 2>&1 </dev/null &)
  sleep 3
  local iv=$(python3 -c "print(max(1,int(900000/($R*$N))))")
  local s=0
  for shard in $(seq 0 $((SHARDS-1))); do
    for k in $(seq 0 $((SENSORS_PER_SHARD-1))); do
      (setsid taskset -c $LG_CORES /tmp/lg-x86 -broker ssl://127.0.0.1:$((8883+shard)) -ca $CA \
         -gateway gw-test -sensor sensor-$shard$k -rate $R -samples $N -interval-us $iv \
         -duration $((DUR-6))s >/tmp/b1slg-$tag-$shard-$k.log 2>&1 </dev/null &)
      s=$((s+1))
    done
  done
  sleep $((DUR-3)); killall gw-x86 lg-x86 2>/dev/null; sleep 2
  python3 - "$tag" "$N" "$R" "$SHARDS" "$SENSORS_PER_SHARD" "$COMMIT" "${CE:-0.0004}" "$WARMUP" <<'PY'
import csv,sys,json,statistics as st
tag,N,R,shards,sps,commit,ce,warm=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5]),sys.argv[6],sys.argv[7],int(sys.argv[8])
rows=list(csv.DictReader(open(f"/tmp/b1s-{tag}.csv")))
w=rows[warm:]
def s(k):
    v=[float(x[k]) for x in w if x.get(k) not in (None,"")]
    return sum(v)
adm=s("admitted"); eg=s("egress_batches"); secs=len(w)*0.5
wT=float(w[-1]["work_T"]); wE=float(w[-1]["work_E"])
cT=wT/adm if adm else 0.0; cE=wE/eg if eg else 0.0
rho=(cE/cT) if (cT and cE) else 0.0
ph=list(csv.DictReader(open(f"/tmp/b1s-{tag}.phase.csv")))[warm:]
eg_ms=st.mean([float(x["egress_ms"]) for x in ph]) if ph else 0.0
core=sum(float(x["egress_ms"])+float(x["ledger_ms"])+float(x["write_ms"]) for x in ph)/(len(ph)*1e3) if ph else 0.0
rec={"tag":tag,"batch":N,"offered_per_sensor":R,"shards":shards,"sensors_per_shard":sps,
     "delivered_batch_per_s":round(eg/secs,1),"delivered_msg_per_s":round(adm/secs,1),
     "cT_ms":round(cT*1e3,3),"cE_ms":round(cE*1e3,3),"rho":round(rho,2),
     "egress_ms_per_epoch":round(eg_ms,1),"core_frac_from_phases":round(core,2),
     "ce_declared":float(ce),"warmup_discarded":warm,"commit":commit}
print(json.dumps(rec))
open("validation/hil/data/b1-sharded-calibration.jsonl","a").write(json.dumps(rec)+"\n")
meta={"tag":tag,"commit":commit,"shards":[f"ssl://127.0.0.1:{8883+i}" for i in range(shards)],
      "sensor_map":{f"sensor-{sh}{k}":8883+sh for sh in range(shards) for k in range(sps)},
      "batch":N,"rate_per_sensor":R,"ce":float(ce),"gzip":9,"esign":True,"spool":True,
      "warmup_discard_epochs":warm,"duration_s":None}
open("validation/hil/data/b1-sharded-meta.jsonl","a").write(json.dumps(meta)+"\n")
PY
  rm -f /tmp/b1s-$tag.db*; rm -rf /tmp/spshard
}

: > "$OUT"; : > "$META"
start_brokers
for cell in ${CELLS:-256}; do
  run_cell "b${cell}" $cell ${RATE}
done
echo B1S_DONE > /tmp/b1s.done
