#!/bin/bash
# Floors starvation cell (see docs/PATH-B/FLOORS-SPOOL-CELLS-PREREG.md):
# Jetson gateway -> HomeServer paper backend (ACK in loop), policy yield,
# batch 4096, 2 sensors x 120/s, window 64, gateway 56s / loadgen 48s.
# floors_off = /usr/local/bin/gatewayingest.off (pre-floors build, all flags)
# floors_on  = /usr/local/bin/gatewayingest (current source, on Jetson)
set -u; cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"; GW=gwtest
OUT=validation/hil/data/starvation-ab.jsonl; : > "$OUT"
COMMIT=$(git rev-parse --short HEAD); B=4096; R=120
run_arm () {  # arm label, binary path ON JETSON, rep
  local arm=$1 bin=$2 rep=$3
  ssh -o BatchMode=yes -o ConnectTimeout=15 root@100.80.1.14 "rm -f /tmp/starve.csv /tmp/starve.db*; nohup $bin -broker-out ssl://100.72.161.110:18883 -ca /home/long/c3-hil/certs/ca.crt -user gateway -pass gateway -gateway gwtest -policy yield -q-rate 20 -ccpu 1 -ce 0.0004 -egzip 9 -esign -broker-in ssl://127.0.0.1:8883 -duration 56s -inflight-max 64 -epoch-out /tmp/starve.csv -db /tmp/starve.db -fsync=false >/tmp/starve-$arm-$rep.log 2>&1 & echo started"
  sleep 3
  local iv=$(python3 -c "print(max(1,int(900000/($R*$B))))")
  for i in 0 1; do /tmp/lg-x86 -broker ssl://100.80.1.14:8883 -ca /tmp/jetson-ca/ca.crt -gateway $GW \
    -sensor sensor-0$i -rate $R -samples $B -interval-us $iv -duration 48s >/dev/null 2>&1 & done
  sleep 52
  ssh -o BatchMode=yes root@100.80.1.14 'pkill -f "[g]atewayingest"; sleep 2; tail -1 /tmp/starve-'$arm'-'$rep'.log' || true
  scp -q root@100.80.1.14:/tmp/starve.csv /tmp/starve-$arm-$rep.csv 2>/dev/null || true
  python3 - "$arm" "$rep" "$COMMIT" <<'PY' >> "$OUT"
import csv,sys,json
arm,rep,commit=sys.argv[1:4]
try: r=list(csv.DictReader(open(f'/tmp/starve-{arm}-{rep}.csv')))[3:]
except Exception: r=[]
if not r:
    print(json.dumps({"arm":arm,"rep":int(rep),"error":"no csv"})); raise SystemExit
def fnum(x,k):
    try: return float(x.get(k) or 0)
    except Exception: return 0.0
run=mx=0
for x in r:
    if fnum(x,'f_E')==0: run+=1; mx=max(mx,run)
    else: run=0
print(json.dumps({"cell":"starvation","arm":arm,"rep":int(rep),"commit":commit,
  "batch":4096,"rate":120,"sensors":2,"max_zero_fE_run":mx,
  "egress_batches":sum(fnum(x,'egress_batches') for x in r),
  "acked":sum(fnum(x,'acked') for x in r),
  "q_late":sum(fnum(x,'q_late') for x in r),
  "earned_E_final":fnum(r[-1],'earned_E'),"earned_T_final":fnum(r[-1],'earned_T')}))
PY
  echo "$arm rep$rep done"
}
for rep in 1 2 3; do
  if [ $((rep % 2)) -eq 1 ]; then
    run_arm floors_off /usr/local/bin/gatewayingest.off $rep
    run_arm floors_on  /usr/local/bin/gatewayingest $rep
  else
    run_arm floors_on  /usr/local/bin/gatewayingest $rep
    run_arm floors_off /usr/local/bin/gatewayingest.off $rep
  fi
done
echo ALLDONE
