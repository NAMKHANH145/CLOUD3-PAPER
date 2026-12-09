#!/bin/bash
# E-dominant hardware cell (docs/PATH-B/EDOMINANT-PREREG.md): 5 arms x 15 blocks.
set -u; cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT=validation/hil/data/edominant.jsonl; : > "$OUT"
HS="ssh -o BatchMode=yes -o StrictHostKeyChecking=no -o ConnectTimeout=15 namkhanh@192.168.1.50"
JT="ssh -o BatchMode=yes -o ConnectTimeout=15 root@100.80.1.14"
dbcount() {
  $HS 'cd /home/namkhanh/CLOUD3/CLOUD3-SERVER && P=$(grep -m1 "^DATABASE_URL=" .env | cut -d= -f2-) && PAPER=$(python3 -c "import sys; u=sys.argv[1]; b=u.split(chr(63))[0]; print(b.rsplit(chr(47),1)[0]+chr(47)+\"iot_paper\")" "$P") && psql "$PAPER" -tAc "select count(*) from public.processed_messages where gateway_id='\''gwtest'\'';"' 2>/dev/null | tr -d ' \r\n'
}
run_one () {  # arm rep
  local arm=$1 rep=$2
  local before=$(dbcount)
  $JT "rm -f /tmp/ed.csv /tmp/ed.db*; nohup /usr/local/bin/gatewayingest.fix -broker-out ssl://100.72.161.110:18883 -ca /home/long/c3-hil/certs/ca.crt -user gateway -pass gateway -gateway gwtest -policy $arm -q-rate 400 -ccpu 1 -ce 0.0004 -egzip 9 -esign -broker-in ssl://127.0.0.1:8883 -duration 30s -inflight-max 512 -epoch-out /tmp/ed.csv -db /tmp/ed.db -fsync=false >/tmp/ed-$arm-$rep.log 2>&1 & echo up" >/dev/null
  sleep 3
  for i in 0 1 2 3; do /tmp/lg-x86 -broker ssl://100.80.1.14:8883 -ca /tmp/jetson-ca/ca.crt -gateway gwtest -sensor sensor-0$i -rate 60 -samples 1024 -interval-us 15 -duration 22s >/dev/null 2>&1 & done
  sleep 28
  local after=$(dbcount)
  scp -q root@100.80.1.14:/tmp/ed.csv /tmp/ed-$arm-$rep.csv 2>/dev/null || true
  python3 - "$arm" "$rep" "$before" "$after" <<'PY' >> "$OUT"
import csv,sys,json,statistics as st
arm,rep,before,after=sys.argv[1:5]
rec={"cell":"edominant","arm":arm,"rep":int(rep),
     "db_before":int(before) if before.isdigit() else None,
     "db_after":int(after) if after.isdigit() else None}
rec["db_delta"]=(rec["db_after"]-rec["db_before"]) if rec["db_before"] is not None and rec["db_after"] is not None else None
try:
    r=list(csv.DictReader(open(f'/tmp/ed-{arm}-{rep}.csv')))[3:]
    n=len(r)
    rec["acked"]=sum(float(x['acked'] or 0) for x in r)
    rec["egress_batches"]=sum(float(x['egress_batches'] or 0) for x in r)
    rec["cpu_util"]=round((sum(float(x['ingest_cpu'] or 0) for x in r)+sum(float(x['egress_cpuMeasured'] or 0) for x in r))/(n*0.5),3) if n else None
    rec["window_blocked_epochs"]=sum(1 for x in r if float(x.get('window_blocked') or 0)>0)
    rec["f_E_mean"]=round(st.mean([float(x['f_E']) for x in r]),4) if r else None
    rec["q_late_final"]=float(r[-1]['q_late'] or 0) if r else None
except Exception as e:
    rec["error"]=str(e)
print(json.dumps(rec))
PY
  echo "$arm rep$rep done"
}
for rep in $(seq 1 15); do
  case $(( (rep-1) % 5 )) in
    0) order="yield eevdf wf2q fair greedy";;
    1) order="eevdf wf2q fair greedy yield";;
    2) order="wf2q fair greedy yield eevdf";;
    3) order="fair greedy yield eevdf wf2q";;
    4) order="greedy yield eevdf wf2q fair";;
  esac
  for arm in $order; do run_one $arm $rep; done
done
echo ALLDONE
