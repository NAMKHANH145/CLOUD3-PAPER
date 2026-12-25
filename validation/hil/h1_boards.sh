#!/bin/bash
# H1 hardware baseline confrontation (docs/PATH-B/EVIDENCE.md).
# 3 real boards publish continuously to the Jetson broker; this script runs
# the Jetson gateway per arm/cell/rep and brackets DB processed_messages.
set -u; cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT=validation/hil/data/h1-boards.jsonl; : > "$OUT"
HS="ssh -o BatchMode=yes -o StrictHostKeyChecking=no -o ConnectTimeout=15 namkhanh@192.168.1.50"
JT="ssh -o BatchMode=yes -o ConnectTimeout=15 root@100.80.1.14"
dbcount() {
  $HS 'cd /home/namkhanh/CLOUD3/CLOUD3-SERVER && P=$(grep -m1 "^DATABASE_URL=" .env | cut -d= -f2-) && PAPER=$(python3 -c "import sys; u=sys.argv[1]; b=u.split(chr(63))[0]; print(b.rsplit(chr(47),1)[0]+chr(47)+\"iot_paper\")" "$P") && psql "$PAPER" -tAc "select count(*) from public.processed_messages where gateway_id='\''gw-test'\'';"' 2>/dev/null | tr -d ' \r\n'
}
run_one () {  # cell window arm rep
  local cell=$1 win=$2 arm=$3 rep=$4
  local before=$(dbcount)
  $JT "rm -f /tmp/h1.csv /tmp/h1.db*; nohup /usr/local/bin/gatewayingest.fix -backend-topic -broker-out ssl://100.72.161.110:18883 -ca /home/long/c3-hil/certs/ca.crt -user gateway -pass \"${MQTT_PASS:-<SET_MQTT_PASS>}\" -gateway gw-test -policy $arm -q-rate 20 -ccpu 1 -ce 0.0004 -egzip 9 -esign -broker-in ssl://127.0.0.1:8883 -duration 30s -inflight-max $win -epoch-out /tmp/h1.csv -db /tmp/h1.db -fsync=false >/tmp/h1-$cell-$arm-$rep.log 2>&1 & echo up" >/dev/null
  sleep 34
  $JT 'pkill -f "[g]atewayingest[.]fix" || true' >/dev/null 2>&1
  sleep 2
  local after=$(dbcount)
  scp -q root@100.80.1.14:/tmp/h1.csv /tmp/h1-$cell-$arm-$rep.csv 2>/dev/null || true
  python3 - "$cell" "$arm" "$rep" "$before" "$after" <<'PY' >> "$OUT"
import csv,sys,json
cell,arm,rep,before,after=sys.argv[1:6]
rec={"cell":cell,"arm":arm,"rep":int(rep),
     "db_before":int(before) if before.isdigit() else None,
     "db_after":int(after) if after.isdigit() else None}
rec["db_delta"]=(rec["db_after"]-rec["db_before"]) if rec["db_before"] is not None and rec["db_after"] is not None else None
try:
    r=list(csv.DictReader(open(f'/tmp/h1-{cell}-{arm}-{rep}.csv')))[3:]
    rec["acked"]=sum(float(x['acked'] or 0) for x in r)
    rec["egress_batches"]=sum(float(x['egress_batches'] or 0) for x in r)
    rec["q_late_final"]=float(r[-1]['q_late'] or 0) if r else None
except Exception as e:
    rec["error"]=str(e)
print(json.dumps(rec))
PY
  echo "$cell $arm rep$rep db_delta=$(( ${after:-0} - ${before:-0} )) done"
}
ARMS="yield fair backlog greedy dpp wf2q eevdf"
for spec in "scarce 64" "ackbound 512"; do
  set -- $spec; cell=$1; win=$2
  for rep in 1 2 3 4; do
    # rotate arm order by rep
    order=""
    i=0
    for a in $ARMS; do order="$order $a"; done
    for _ in $(seq 1 $((rep-1))); do first=$(echo $order | cut -d' ' -f2); rest=$(echo $order | cut -d' ' -f3-); order="$rest $first"; done
    for arm in $order; do run_one $cell $win $arm $rep; done
  done
done
echo ALLDONE
