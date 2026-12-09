#!/bin/bash
# B1 calibration: measure per-sample stage costs with real work and read rho back from the run.
# rho = c_E/c_T per sample, both from the run's own work counters:
#   c_T = work_T/admitted  (core-s per ingested sample)
#   c_E = work_E/(egress_batches*N)  (core-s per egressed sample, N = samples per batch)
set -u
cd "$(dirname "$0")/../.." || exit 1
for b in /tmp/gw-x86 /tmp/lg-x86; do [ -x "$b" ] || { echo "missing $b"; exit 1; }; done
CA=/tmp/x3ca/ca.crt
OUT=validation/hil/data/b1-rho-calibration.jsonl; : > "$OUT"
run() {  # tag batch dur rate gzip esign
  tag=$1; N=$2; D=$3; R=$4; G=$5; E=$6
  rm -rf /tmp/spb; mkdir -p /tmp/spb; rm -f /tmp/b1-$tag.csv /tmp/b1-$tag.db*
  if [ -n "$E" ]; then
    (setsid taskset -c 0 /tmp/gw-x86 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
       -ca $CA -gateway gw-test -policy greedy -q-rate 20 -ccpu 1 -ce 0.011 -egzip $G -esign \
       -spool /tmp/spb -duration ${D}s -epoch-out /tmp/b1-$tag.csv -db /tmp/b1-$tag.db -fsync=false \
       >/tmp/b1-$tag.log 2>&1 </dev/null &)
  else
    (setsid taskset -c 0 /tmp/gw-x86 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
       -ca $CA -gateway gw-test -policy greedy -q-rate 20 -ccpu 1 -ce 0.011 -egzip $G \
       -spool /tmp/spb -duration ${D}s -epoch-out /tmp/b1-$tag.csv -db /tmp/b1-$tag.db -fsync=false \
       >/tmp/b1-$tag.log 2>&1 </dev/null &)
  fi
  sleep 3
  IV=$(python3 -c "print(max(1,int(900000/($R*$N))))")
  for i in 0 1 2 3; do (setsid taskset -c 1 /tmp/lg-x86 -broker ssl://127.0.0.1:8883 -ca $CA \
     -gateway gw-test -sensor sensor-0$i -rate $R -samples $N -interval-us $IV -duration $((D-8))s \
     >/tmp/b1lg$i.log 2>&1 </dev/null &); done
  sleep $((D-4)); killall gw-x86 lg-x86 2>/dev/null; sleep 2
  python3 - "$tag" "$N" "$G" "$E" >> "$OUT" <<'PY'
import csv,sys,json
tag,N,G,E=sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4]
r=list(csv.DictReader(open(f"/tmp/b1-{tag}.csv")))[3:]
adm=sum(int(x["admitted"] or 0) for x in r)          # batches admitted (per-epoch counts)
eg=sum(int(x["egress_batches"]) for x in r)          # batches egressed
wT=float(r[-1]["work_T"]); wE=float(r[-1]["work_E"])  # cumulative core-seconds
cT=wT/adm if adm else None                            # core-s per batch
cE=wE/eg if eg else None
rho=(cE/cT) if (cT and cE) else None
cpu=[float(x["X_cpu"]) for x in r if x.get("X_cpu") not in (None,"")]
print(json.dumps({"tag":tag,"batch":N,"gzip":G,"esign":E=="-esign",
  "admitted_batches":adm,"egress_batches":eg,
  "cT_ms_per_batch":round(cT*1e3,2) if cT else None,
  "cE_ms_per_batch":round(cE*1e3,2) if cE else None,
  "cE_us_per_sample":round(cE/N*1e6,1) if cE else None,
  "rho":round(rho,2) if rho else None,
  "x_cpu_mean":round(sum(cpu)/len(cpu),3) if cpu else None,
  "batch_per_s":round(eg/(len(r)*0.5),2)}))
PY
  rm -f /tmp/b1-$tag.db*; rm -rf /tmp/spb
}
for N in 256 1024 4096 16384; do
  run "plain-$N" $N 40 4 9 ""
  run "sig-$N"   $N 40 4 9 "-esign"
done
echo B1_DONE > /tmp/b1.done
