#!/bin/bash
# Lag-amplified yield decisive scarce cell (follow-up to H1-HARDWARE-PREREG):
# arms yieldlag/yield/eevdf/wf2q x 4 reps, window 64, real boards.
set -u; cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT=validation/hil/data/h1-lag.jsonl; : > "$OUT"
HS="ssh -o BatchMode=yes -o StrictHostKeyChecking=no -o ConnectTimeout=15 namkhanh@192.168.1.50"
JT="ssh -o BatchMode=yes -o ConnectTimeout=15 root@100.80.1.14"
dbcount() {
  $HS 'cd /home/namkhanh/CLOUD3/CLOUD3-SERVER && P=$(grep -m1 "^DATABASE_URL=" .env | cut -d= -f2-) && PAPER=$(python3 -c "import sys; u=sys.argv[1]; b=u.split(chr(63))[0]; print(b.rsplit(chr(47),1)[0]+chr(47)+\"iot_paper\")" "$P") && psql "$PAPER" -tAc "select count(*) from public.processed_messages where gateway_id='\''gw-test'\'';"' 2>/dev/null | tr -d ' \r\n'
}
run_one () {  # arm rep
  local arm=$1 rep=$2
  local before=$(dbcount)
  $JT "rm -f /tmp/h1.csv /tmp/h1.db*; nohup /usr/local/bin/gatewayingest.fix -backend-topic -broker-out ssl://100.72.161.110:18883 -ca /home/long/c3-hil/certs/ca.crt -user gateway -pass gateway -gateway gw-test -policy $arm -q-rate 20 -ccpu 1 -ce 0.0004 -egzip 9 -esign -broker-in ssl://127.0.0.1:8883 -duration 30s -inflight-max 64 -epoch-out /tmp/h1.csv -db /tmp/h1.db -fsync=false >/tmp/h1lag-$arm-$rep.log 2>&1 & echo up" >/dev/null
  sleep 34
  $JT 'pkill -f "[g]atewayingest[.]fix" || true' >/dev/null 2>&1
  sleep 2
  local after=$(dbcount)
  scp -q root@100.80.1.14:/tmp/h1.csv /tmp/h1lag-$arm-$rep.csv 2>/dev/null || true
  python3 - "$arm" "$rep" "$before" "$after" <<'PY' >> "$OUT"
import csv,sys,json
arm,rep,before,after=sys.argv[1:5]
rec={"cell":"scarce-lag","arm":arm,"rep":int(rep),
     "db_before":int(before) if before.isdigit() else None,
     "db_after":int(after) if after.isdigit() else None}
rec["db_delta"]=(rec["db_after"]-rec["db_before"]) if rec["db_before"] is not None and rec["db_after"] is not None else None
try:
    r=list(csv.DictReader(open(f'/tmp/h1lag-{arm}-{rep}.csv')))[3:]
    rec["acked"]=sum(float(x['acked'] or 0) for x in r)
    rec["egress_batches"]=sum(float(x['egress_batches'] or 0) for x in r)
except Exception as e:
    rec["error"]=str(e)
print(json.dumps(rec))
PY
  echo "$arm rep$rep done"
}
for rep in 1 2 3 4; do
  case $rep in
    1) order="yieldlag yield eevdf wf2q";;
    2) order="yield eevdf wf2q yieldlag";;
    3) order="eevdf wf2q yieldlag yield";;
    4) order="wf2q yieldlag yield eevdf";;
  esac
  for arm in $order; do run_one $arm $rep; done
done
echo ALLDONE
