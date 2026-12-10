#!/bin/bash
# ACK significance cell (docs/PATH-B/ACK-CELL-PREREG.md): yield vs fair, 25 blocks.
set -u; cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT=validation/hil/data/ack-cell.jsonl; : > "$OUT"
HS="ssh -o BatchMode=yes -o StrictHostKeyChecking=no -o ConnectTimeout=15 namkhanh@192.168.1.50"
JT="ssh -o BatchMode=yes -o ConnectTimeout=15 root@100.80.1.14"
dbcount() {
  local v=""
  for try in 1 2 3; do
    v=$($HS 'cd /home/namkhanh/CLOUD3/CLOUD3-SERVER && P=$(grep -m1 "^DATABASE_URL=" .env | cut -d= -f2-) && PAPER=$(python3 -c "import sys; u=sys.argv[1]; b=u.split(chr(63))[0]; print(b.rsplit(chr(47),1)[0]+chr(47)+\"iot_paper\")" "$P") && psql "$PAPER" -tAc "select count(*) from public.processed_messages where gateway_id='\''gwtest'\'';"' 2>/dev/null | tr -d ' \r\n')
    case "$v" in (*[!0-9]*|"") sleep 2;; (*) break;; esac
  done
  echo "$v"
}
run_one () {  # arm rep
  local arm=$1 rep=$2
  local before=$(dbcount)
  $JT "rm -f /tmp/ack.csv /tmp/ack.db*; nohup /usr/local/bin/gatewayingest.fix -broker-out ssl://100.72.161.110:18883 -ca /home/long/c3-hil/certs/ca.crt -user gateway -pass gateway -gateway gwtest -policy $arm -q-rate 40 -ccpu 1 -ce 0.0004 -egzip 9 -esign -broker-in ssl://127.0.0.1:8883 -duration 24s -inflight-max 64 -epoch-out /tmp/ack.csv -db /tmp/ack.db -fsync=false >/tmp/ack-$arm-$rep.log 2>&1 & echo up" >/dev/null
  sleep 3
  local iv=100
  for i in 0 1 2 3; do /tmp/lg-x86 -broker ssl://100.80.1.14:8883 -ca /tmp/jetson-ca/ca.crt -gateway gwtest -sensor sensor-0$i -rate 35 -samples 256 -interval-us $iv -duration 20s >/dev/null 2>&1 & done
  sleep 23
  $JT 'pkill -f "[g]atewayingest[.]fix" || true' >/dev/null 2>&1
  sleep 2
  local after=$(dbcount)
  scp -q root@100.80.1.14:/tmp/ack.csv /tmp/ack-$arm-$rep.csv 2>/dev/null || true
  python3 - "$arm" "$rep" "$before" "$after" <<'PY' >> "$OUT"
import csv,sys,json
arm,rep,before,after=sys.argv[1:5]
rec={"cell":"ack","arm":arm,"rep":int(rep),
     "db_before":int(before) if before.isdigit() else None,
     "db_after":int(after) if after.isdigit() else None}
rec["db_delta"]=(rec["db_after"]-rec["db_before"]) if rec["db_before"] is not None and rec["db_after"] is not None else None
try:
    r=list(csv.DictReader(open(f'/tmp/ack-{arm}-{rep}.csv')))[3:]
    rec["acked"]=sum(float(x['acked'] or 0) for x in r)
    rec["egress_batches"]=sum(float(x['egress_batches'] or 0) for x in r)
    rec["q_late_final"]=float(r[-1]['q_late'] or 0) if r else None
except Exception as e:
    rec["error"]=str(e)
print(json.dumps(rec))
PY
  echo "$arm rep$rep done"
}
for rep in $(seq 1 25); do
  if [ $((rep % 2)) -eq 1 ]; then
    run_one yield $rep; run_one fair $rep
  else
    run_one fair $rep; run_one yield $rep
  fi
done
echo ALLDONE
