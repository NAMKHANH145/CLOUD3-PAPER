#!/bin/bash
# Spool rerun on Jetson gateway (docs/PATH-B/SPOOL-RERUN-PREREG.md).
# 32 laptop loadgen sensors -> Jetson broker -> Jetson gateway (spool mode).
set -u; cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT=validation/hil/data/spool-rerun.jsonl; : > "$OUT"
JT="ssh -o BatchMode=yes -o ConnectTimeout=15 root@100.80.1.14"
run_one () {  # arm rep
  local arm=$1 rep=$2
  $JT "rm -rf /tmp/spoolrun; mkdir -p /tmp/spoolrun; rm -f /tmp/srun.csv /tmp/srun.db*; nohup /usr/local/bin/gatewayingest.fix -broker-out ssl://100.72.161.110:18883 -ca /home/long/c3-hil/certs/ca.crt -user gateway -pass gateway -gateway gwtest -policy $arm -q-rate 20 -ccpu 1 -ce 0.0004 -egzip 9 -esign -broker-in ssl://127.0.0.1:8883 -duration 26s -spool /tmp/spoolrun -epoch-out /tmp/srun.csv -db /tmp/srun.db -fsync=false >/tmp/srun-$arm-$rep.log 2>&1 & echo up" >/dev/null
  sleep 3
  local iv=$(python3 -c "print(max(1,int(900000/(30*4096))))")
  for k in $(seq 0 31); do
    /tmp/lg-x86 -broker ssl://100.80.1.14:8883 -ca /tmp/jetson-ca/ca.crt -gateway gwtest \
      -sensor sensor-$k -rate 30 -samples 4096 -interval-us $iv -duration 18s >/dev/null 2>&1 &
  done
  sleep 24
  $JT 'pkill -f "[g]atewayingest[.]fix" || true' >/dev/null 2>&1
  sleep 1
  scp -q root@100.80.1.14:/tmp/srun.csv /tmp/srun-$arm-$rep.csv 2>/dev/null || true
  python3 - "$arm" "$rep" <<'PY' >> "$OUT"
import csv,sys,json
arm,rep=sys.argv[1:3]
try: r=list(csv.DictReader(open(f'/tmp/srun-{arm}-{rep}.csv')))[3:]
except Exception: r=[]
if not r:
    print(json.dumps({"cell":"spool-rerun","arm":arm,"rep":int(rep),"error":"no csv"})); raise SystemExit
def fnum(x,k):
    try: return float(x.get(k) or 0)
    except Exception: return 0.0
eg=sum(fnum(x,'egress_batches') for x in r); adm=sum(fnum(x,'admitted') for x in r)
print(json.dumps({"cell":"spool-rerun","arm":arm,"rep":int(rep),"batch":4096,"rate":30,"sensors":32,
  "commits":eg,"admitted":adm,"delivery_ratio":round(eg/adm,4) if adm else None,
  "earned_T_final":fnum(r[-1],'earned_T'),"earned_E_final":fnum(r[-1],'earned_E')}))
PY
  echo "$arm rep$rep done"
}
ARMS="yield fair greedy backlog"
for rep in 1 2 3 4 5 6 7 8 9 10; do
  case $(( (rep-1) % 4 )) in
    0) order="yield fair greedy backlog";;
    1) order="fair greedy backlog yield";;
    2) order="greedy backlog yield fair";;
    3) order="backlog yield fair greedy";;
  esac
  for arm in $order; do run_one $arm $rep; done
done
echo ALLDONE
