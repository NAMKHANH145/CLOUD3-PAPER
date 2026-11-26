#!/usr/bin/env bash
# M5 policy comparison on 3 physical ESP32 boards.
# Pre-registration: M5-PREREG.md (incl. Đính chính 1/2). Do not change flags between runs.
set -u

DIR="/home/namkhanh/VirtualBox VMs/CLOUD-3/CLOUD-3-GATEWAY"
OUT="$DIR/measurements/m5-policy-hardware-20261126"
BIN=/tmp/gatewayingest
CA=/tmp/opencode/c3broker/certs/ca.crt
REMOTE=root@100.72.161.110
CSV="$OUT/results.csv"
SETTLE=10

mkdir -p "$OUT"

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
  echo "cfg,round,policy,ccpu,committed_samples_backend,distinct_ids,bad_batches,committed_batches,ingested,coalesced,pending_end,egress_batches,egress_cpu_measured,cpu_per_committed_batch,sensors,exit_code,invalid" > "$CSV"
fi

BASE=(fair backlog semantic both)

for cfg in L H; do
  if [ "$cfg" = L ]; then CC=0.016; else CC=0.008; fi
  for r in 1 2 3; do
    for i in 0 1 2 3; do
      idx=$(( (i + r - 1) % 4 ))
      pol=${BASE[$idx]}
      db="/tmp/m5-${cfg}-${pol}-${r}.db"
      ep="$OUT/epoch-${cfg}-${pol}-${r}.csv"

      # Resume support: a completed valid row is not measured twice. Rows marked
      # invalid (invalid=1) are deliberately rerun under the same index. The
      # artifact cleanup below must come AFTER this check, otherwise resuming
      # would delete the epoch CSV of a run it is about to skip.
      if [ -f "$CSV" ] && awk -F, -v c="$cfg" -v r="$r" -v p="$pol" \
          'NR>1 && $1==c && $2==r && $3==p && $17=="0" {found=1} END{exit !found}' "$CSV"; then
        echo "=== SKIP $cfg round $r policy $pol (already valid)"
        continue
      fi
      rm -f "$db" "$db-wal" "$db-shm" "$ep"

      before=$(db_maxid) || { echo "ABORT: cannot read backend before $cfg/$pol/$r"; exit 1; }
      echo "=== $cfg round $r policy $pol (before_id=$before)"
      "$BIN" \
        -broker-in ssl://localhost:8883 -broker-out ssl://localhost:8884 \
        -ca "$CA" -gateway gw-test -backend-topic \
        -policy "$pol" -ccpu "$CC" -rcmd 0.005 -cct 0.001 -ce 0.0005 -epoch 500ms \
        -db "$db" -epoch-out "$ep" -duration 60s \
        >"$OUT/stdout-${cfg}-${pol}-${r}.log" 2>"$OUT/stderr-${cfg}-${pol}-${r}.log"
      rc=$?
      sleep "$SETTLE"
      after=$(db_maxid) || { echo "ABORT: cannot read backend after $cfg/$pol/$r"; exit 1; }

      # exact window delta, per-message row counts, per-sensor presence
      q="select coalesce(sum(n),0)||','||count(*)||','||count(*) filter (where n<>40)||','||coalesce(string_agg(distinct sensor_id,'|'),'-') from (select message_id, sensor_id, count(*) n from telemetry where gateway_id='gw-test' and sample_id > $before and sample_id <= $after group by 1,2) s"
      res=$(psql_tA "$q" | tr '|' ' ')
      IFS=',' read -r nrows nids nbad sensors <<<"$res"

      read -r committed ingested coalesced <<<"$(sed -n 's/.*policy=[a-z]* committed=\([0-9]*\) coalesced=\([0-9]*\) ingested=\([0-9]*\).*/\1 \3 \2/p' "$OUT/stderr-${cfg}-${pol}-${r}.log" | tail -1)"
      committed=${committed:-0}; ingested=${ingested:-0}; coalesced=${coalesced:-0}

      pending_end=$(awk -F, 'NR>1{p=$12} END{print p+0}' "$ep")
      egress_batches=$(awk -F, 'NR>1{s+=$9} END{print s+0}' "$ep")
      egress_cpu=$(awk -F, 'NR>1{s+=$11} END{printf "%.6f", s+0}' "$ep")
      cpum=$(awk -v c="$egress_cpu" -v b="$committed" 'BEGIN{printf "%.6f", (b>0? c/b : 0)}')

      invalid=0
      if [ "$rc" -ne 0 ] || [ "${nrows:-0}" -le 0 ] || [ "${nbad:-0}" -ne 0 ]; then invalid=1; fi

      echo "$cfg,$r,$pol,$CC,$nrows,$nids,$nbad,$committed,$ingested,$coalesced,$pending_end,$egress_batches,$egress_cpu,$cpum,$sensors,$rc,$invalid" >> "$CSV"
      echo "--- $cfg/$pol/$r rows=$nrows ids=$nids bad=$nbad committed=$committed ingested=$ingested coalesced=$coalesced pending=$pending_end rc=$rc invalid=$invalid sensors=$sensors"
      sleep 3
    done
  done
done
echo "DONE -> $CSV"
