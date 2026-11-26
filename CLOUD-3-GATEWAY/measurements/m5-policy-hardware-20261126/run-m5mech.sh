#!/usr/bin/env bash
# Gate HIL cơ chế: prereg GATE-M5MECH-PREREG.md — không đổi flags giữa các lượt.
set -u
DIR="/home/namkhanh/VirtualBox VMs/CLOUD-3/CLOUD-3-GATEWAY"
OUT="$DIR/measurements/m5-policy-hardware-20261126"
BIN=/tmp/gatewayingest-mech
CA=/tmp/opencode/c3broker/certs/ca.crt
REMOTE=root@100.72.161.110
CSV="$OUT/results-m5mech.csv"
SETTLE=10
mkdir -p "$OUT"

cd "$DIR/src" || exit 1
export PATH="$HOME/sdk/go1.27.4/bin:$PATH"
go build -o "$BIN" ./cmd/gatewayingest || exit 1

psql_tA() {
  ssh -o ConnectTimeout=8 -o BatchMode=yes "$REMOTE" \
    "podman exec c3pg psql -U iot_backend_app -d iot_platform -tAc \"$1\"" 2>/dev/null
}
db_maxid() {
  local i v
  for i in 1 2 3 4 5; do
    v=$(psql_tA "select coalesce(max(sample_id),0) from telemetry where gateway_id='gw-test'" | tr -d '[:space:]')
    if [[ "$v" =~ ^[0-9]+$ ]]; then echo "$v"; return 0; fi
    sleep 1
  done
  return 1
}

if [ ! -f "$CSV" ]; then
  echo "cfg,round,policy,ccpu,rows,ids,bad,committed,ingested,q_answered,q_late,xtilde_gw,s_T,s_E,s_Q,w_T,w_E,w_Q,sensors,exit_code,invalid" > "$CSV"
fi

for cfg in L H; do
  if [ "$cfg" = L ]; then CC=0.016; else CC=0.008; fi
  for r in 1 2 3; do
    # 0=fair,1=backlog,2=yield rotated by round
    for i in 0 1 2; do
      idx=$(( (i + r - 1) % 3 ))
      case $idx in 0) pol=fair;; 1) pol=backlog;; 2) pol=yield;; esac
      db="/tmp/m5mech-${cfg}-${pol}-${r}.db"
      ep="$OUT/epoch-mech-${cfg}-${pol}-${r}.csv"
      if [ -f "$CSV" ] && awk -F, -v c="$cfg" -v r="$r" -v p="$pol" \
          'NR>1 && $1==c && $2==r && $3==p && $21=="0" {found=1} END{exit !found}' "$CSV"; then
        echo "=== SKIP $cfg/$pol/$r"; continue
      fi
      rm -f "$db" "$db-wal" "$db-shm" "$ep"
      before=$(db_maxid) || { echo "ABORT before $cfg/$pol/$r"; exit 1; }
      echo "=== $cfg round $r policy $pol (before=$before)"
      "$BIN" -broker-in ssl://localhost:8883 -broker-out ssl://localhost:8884 \
        -ca "$CA" -gateway gw-test -backend-topic -policy "$pol" \
        -ccpu "$CC" -rcmd 0.005 -cct 0.001 -ce 0.0005 -epoch 500ms -fsync=true \
        -q-rate 2 -q-deadline 200ms \
        -db "$db" -epoch-out "$ep" -duration 60s \
        >"$OUT/stdout-mech-${cfg}-${pol}-${r}.log" 2>"$OUT/stderr-mech-${cfg}-${pol}-${r}.log"
      rc=$?
      sleep "$SETTLE"
      after=$(db_maxid) || { echo "ABORT after $cfg/$pol/$r"; exit 1; }
      q="select coalesce(sum(n),0)||','||count(*)||','||count(*) filter (where n<>40)||','||coalesce(string_agg(distinct sensor_id,'|'),'-') from (select message_id, sensor_id, count(*) n from telemetry where gateway_id='gw-test' and sample_id > $before and sample_id <= $after group by 1,2) s"
      res=$(psql_tA "$q" | tr '|' ' ')
      IFS=',' read -r nrows nids nbad sensors <<<"$res"
      # Last epoch row: columns 17..30 are the HIL counters added after b_C.
      # epoch CSV columns: 17-19 offered, 20-22 earned, 23-25 work,
      # 26-28 weights, 29 xtilde_gw, 30 q_answered, 31 q_late.
      xt=$(awk -F, 'NR>1{x=$29} END{printf "%.6f", x+0}' "$ep")
      sT=$(awk -F, 'NR>1{o=$17;e=$20;x=(o>0?e/o:0)} END{printf "%.6f",x+0}' "$ep")
      sE=$(awk -F, 'NR>1{o=$18;e=$21;x=(o>0?e/o:0)} END{printf "%.6f",x+0}' "$ep")
      sQ=$(awk -F, 'NR>1{o=$19;e=$22;x=(o>0?e/o:0)} END{printf "%.6f",x+0}' "$ep")
      wT=$(awk -F, 'NR>1{x=$26} END{printf "%.6f",x+0}' "$ep")
      wE=$(awk -F, 'NR>1{x=$27} END{printf "%.6f",x+0}' "$ep")
      wQ=$(awk -F, 'NR>1{x=$28} END{printf "%.6f",x+0}' "$ep")
      qa=$(awk -F, 'NR>1{x=$30} END{printf "%.0f",x+0}' "$ep")
      ql=$(awk -F, 'NR>1{x=$31} END{printf "%.0f",x+0}' "$ep")
      read -r _ committed coalesced ingested <<<"$(sed -n 's/.*policy=\([a-z]*\) committed=\([0-9]*\) coalesced=\([0-9]*\) ingested=\([0-9]*\).*/\1 \2 \3 \4/p' "$OUT/stderr-mech-${cfg}-${pol}-${r}.log" | tail -1)"
      committed=${committed:-0}; ingested=${ingested:-0}; coalesced=${coalesced:-0}
      invalid=0
      if [ "$rc" -ne 0 ] || [ "${nrows:-0}" -le 0 ] || [ "${nbad:-0}" -ne 0 ]; then invalid=1; fi
      echo "$cfg,$r,$pol,$CC,$nrows,$nids,$nbad,$committed,$ingested,$qa,$ql,$xt,$sT,$sE,$sQ,$wT,$wE,$wQ,$sensors,$rc,$invalid" >> "$CSV"
      echo "--- $cfg/$pol/$r rows=$nrows xt=$xt sT=$sT sE=$sE sQ=$sQ qa=$qa ql=$ql rc=$rc invalid=$invalid"
      sleep 3
    done
  done
done
echo "DONE -> $CSV"
