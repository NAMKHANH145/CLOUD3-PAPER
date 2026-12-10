#!/bin/bash
# Same-cell throughput comparison across historical gateway binaries.
set -u; cd "/home/namkhanh/VirtualBox VMs/CLOUD-3"
CA=/tmp/x3ca/ca.crt
pkill -f "mosq-shard" 2>/dev/null; sleep 1
for i in 0 1 2 3; do mosquitto -c /tmp/mosq-shard$i.conf -d 2>/dev/null; done; sleep 2
for v in v1-preFloors v2-floors v3-sysreview v4-spoolfix v5-current; do
  BIN=/tmp/gw-$v
  ARGS=""
  $BIN -h 2>&1 | grep -q -- "-floors" && ARGS="-floors=false"
  /tmp/acksvc -broker ssl://127.0.0.1:8883 -ca $CA -gateway gwtest -workers 4 -ack-qos 1 >/tmp/ack-bench.log 2>&1 &
  sleep 2
  rm -f /tmp/bench.csv /tmp/bench.db*
  INS=""
  for i in 0 1 2 3; do INS="$INS -broker-in ssl://127.0.0.1:$((8883+i))"; done
  nohup $BIN $ARGS -broker-out ssl://127.0.0.1:8883 -ca $CA -gateway gwtest -policy yield -q-rate 20 -ccpu 1 -ce 0.0004 -egzip 9 -esign $INS -duration 20s -inflight-max 64 -epoch-out /tmp/bench.csv -db /tmp/bench.db -fsync=false >/tmp/bench-$v.log 2>&1 &
  GP=$!
  sleep 3
  for shard in 0 1 2 3; do for k in 0 1; do
    /tmp/lg-x86 -broker ssl://127.0.0.1:$((8883+shard)) -ca $CA -gateway gwtest -sensor sensor-$shard$k -rate 40 -samples 256 -interval-us 87 -duration 14s >/dev/null 2>&1 &
  done; done
  sleep 18
  kill $GP 2>/dev/null
  python3 - "$v" <<'PY'
import csv,sys
v=sys.argv[1]
try:
    r=list(csv.DictReader(open('/tmp/bench.csv')))[3:]
    eg=sum(float(x['egress_batches'] or 0) for x in r); ack=sum(float(x['acked'] or 0) for x in r); adm=sum(float(x['admitted'] or 0) for x in r)
    secs=len(r)*0.5
    print(f"{v}: egress/s={eg/secs:.1f} acked={ack:.0f} admitted={adm:.0f} epochs={len(r)}")
except Exception as e:
    print(v,'ERR',e)
PY
  pkill -f "[a]cksvc" 2>/dev/null
  sleep 1
done
echo BENCHDONE
