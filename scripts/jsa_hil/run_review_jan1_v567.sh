#!/usr/bin/env bash
# Review-Jan1 Follow-up Hardware Batches (Việc 5, 6, 7) on Jetson Nano
# Runs inside tmux session `jsa-jan1-v567` on HomeServer.
#
#   Batch 5a (v5_hil1_gas_n8):    HIL-1 (rate=12, q=40, q_ack=0.40), n=8 x 3 arms (esla, gated_aimd_sla, gated_aimd) = 24 runs
#   Batch 5b (v5_qshift_gas_n8):  HIL-QShift (rate=7, q=72, q_ack=0.90), n=8 x 3 arms (esla, gated_aimd_sla, gated_aimd) = 24 runs
#   Batch 6  (v6_easym_n8):       Asymmetric 2-sink cost (E1: ed25519, E2: rsa3072), rate=16, q=40, q_ack=0.90, n=8 x 3 (esla, gated_aimd_sla, b1_fair) = 24 runs
#   Batch 7  (v7_storage_2x2_n5): 2x2 storage x reader-DB matrix on HIL-1 (ESLA), n=5 x 4 (sd_single, sd_qdb_sd, tmpfs_single, tmpfs_qdb_tmpfs) = 20 runs
#
# Total = 92 runs (~8 hours).
# Usage:
#   bash run_review_jan1_v567.sh smoke   # 3 quick 60s verification runs (~3.5 min)
#   bash run_review_jan1_v567.sh all     # full 92-run campaign
set -euo pipefail

MODE="${1:-all}"
source /root/cloud3-hil/.env
GW_BIN="${GW_BIN_V3B:-/home/long/c3-hil/gatewayingest-jsa-v3b-arm64}"
OUT_BASE="/root/cloud3-hil/results_jsa_jan1_v567"
TOT_S=300
MIN_EPOCHS=540

mkdir -p "$OUT_BASE"

fault_reset() {
  local qs="$1"
  curl -sf --max-time 10 -X POST "${BACKEND_HTTP}/internal/fault-reset?${qs}" >/dev/null 2>&1 || \
    ssh -o BatchMode=yes "$JETSON" "python3 -c \"import urllib.request; req=urllib.request.Request('${BACKEND_HTTP}/internal/fault-reset?${qs}', method='POST'); urllib.request.urlopen(req, timeout=10).read()\"" >/dev/null
}

ensure_clock_and_mqtt() {
  ssh -o BatchMode=yes "$JETSON" '
    for c in /sys/devices/system/cpu/cpu*/cpufreq; do
      echo 1479000 > $c/scaling_max_freq 2>/dev/null || true
      echo 1479000 > $c/scaling_min_freq 2>/dev/null || true
      echo 1479000 > $c/scaling_setspeed 2>/dev/null || true
    done
    jetson_clocks 2>/dev/null || true
    cat > /tmp/mosquitto-synth-8884.conf <<EOF
pid_file /tmp/mosquitto-synth-8884.pid
listener 8884
allow_anonymous true
cafile /home/long/c3-hil/certs/ca.crt
certfile /home/long/c3-hil/certs/server.crt
keyfile /home/long/c3-hil/certs/server.key
EOF
    if ! ss -tln | grep -q ":8884 "; then
      taskset -c 1 mosquitto -c /tmp/mosquitto-synth-8884.conf -d
      sleep 1
    fi
    for p in $(pgrep mosquitto); do taskset -cp 1 "$p" >/dev/null 2>&1 || true; done
    echo -n "Jetson clock: "; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
  '
}

cleanup_timescaledb() {
  local label="${1:-checkpoint}"
  local PGU
  PGU=$(podman exec c3pg printenv POSTGRES_USER 2>/dev/null || echo iot_backend_app)
  podman exec c3pg psql -U "$PGU" -d iot_paper -q -c "TRUNCATE TABLE telemetry, processed_messages, twin_temporal_values;" >/dev/null 2>&1 || true
  echo "[DISK] After $label: $(df -h / | tail -n1 | awk '{print $4 " free (" $5 " used)"}')"
}

cleanup() {
  fault_reset "enabled=false&seed=1&q=1.0" >/dev/null 2>&1 || true
  ssh -o BatchMode=yes -o ConnectTimeout=6 "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

# Common flags (exact parity with v3)
G3_GATE="-rel-min 0.01 -gate-low 0.65 -gate-high 0.75 -aimd-nack-thresh 0.15 -aimd-min-cap 2 -aimd-inc-step 2"
G3_SLA="-sla-q-guard -sla-q-theta 0.05 -sla-q-minup 1.25 -sla-q-kup 6.0 -sla-q-bdown 0.97 -sla-q-max 12.0"
RSA_FLAGS="-esign -ersa -ersa-bits 3072 -sign-alg rsa3072"
ASYM_FLAGS="-esign -ersa -sign-alg ed25519 -sign-alg-e2 rsa3072"

arm_spec() {
  local name="$1" crypto="${2:-$RSA_FLAGS}"
  case "$name" in
    esla)           echo "eff_aimd|$crypto $G3_GATE $G3_SLA" ;;
    gated_aimd_sla) echo "gated_aimd_sla|$crypto $G3_GATE $G3_SLA" ;;
    gated_aimd)     echo "gated_aimd|$crypto $G3_GATE" ;;
    b1_fair)        echo "fair|$crypto" ;;
    *) echo "ERROR: unknown arm $name" >&2; exit 1 ;;
  esac
}

run_arm() {
  local dir="$1" tag="$2" arm="$3" fault_qs="$4" rate_t="$5" q_rate="$6" crypto="${7:-$RSA_FLAGS}" db_mode="${8:-sd_qdb_sd}" dur_s="${9:-$TOT_S}"
  mkdir -p "$dir"
  local csv="$dir/${tag}.csv"
  local log="$dir/${tag}.log"

  local min_ep="$MIN_EPOCHS"
  if [[ "$dur_s" -lt 120 ]]; then min_ep=80; fi

  if [[ -f "$csv" ]] && [[ -f "$log" ]] && [[ $(wc -l < "$csv") -ge $min_ep ]] && head -n1 "$csv" | grep -q "sla_q_mult" && grep -q "FINAL_LOCKED_AUDIT.*gap=0 " "$log"; then
    echo "[SKIP] $tag (already clean, gap=0)"
    return 0
  fi

  local spec pol extra
  spec=$(arm_spec "$arm" "$crypto")
  pol="${spec%%|*}"
  extra="${spec#*|}"

  local rcsv="/tmp/v3b-${tag}.csv"
  local dbp="" qflags=""
  case "$db_mode" in
    sd_single)       dbp="/home/long/c3-hil/v7.db"; qflags="" ;;
    sd_qdb_sd)       dbp="/home/long/c3-hil/v7.db"; qflags="-q-db-path /tmp/v7-q.db" ;;
    tmpfs_single)    dbp="/dev/shm/v7.db";          qflags="" ;;
    tmpfs_qdb_tmpfs) dbp="/dev/shm/v7.db";          qflags="-q-db-path /dev/shm/v7-q.db" ;;
    *) echo "ERROR: unknown db_mode $db_mode" >&2; exit 1 ;;
  esac

  local coh_lo=60 coh_hi=300
  if [[ "$dur_s" -lt 120 ]]; then coh_lo=10; coh_hi=$((dur_s - 5)); fi

  echo "[$(date +%H:%M:%S)] [RUN ] $tag (arm=$arm, pol=$pol, rate=$rate_t, q=$q_rate, db=$db_mode, dur=${dur_s}s)"
  fault_reset "$fault_qs"

  local cmd="taskset -c 0 env GOMAXPROCS=1 ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc \
-broker-in ssl://127.0.0.1:8884 -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy ${pol} -q-mode analytics -q-window 2500 -q-rate ${q_rate} -q-deadline 200ms \
-ccpu 1 -rcmd 0.05 -cct 0.05 -egzip 6 \
-ack-timeout 5s -e-ttl 15s -inflight-max 0 -cb-fail-thresh 3 -cb-open-ms 2000 \
-ewma-bias-correct -phase-align-s 0 -epoch 500ms -duration ${dur_s}s \
-cohort-lo ${coh_lo} -cohort-hi ${coh_hi} -d2-out ${rcsv} -db ${dbp} ${qflags} -fsync=true ${extra}"

  ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; sleep 0.3; rm -f ${rcsv} /home/long/c3-hil/v7.db* /tmp/v7-q.db* /dev/shm/v7.db* /dev/shm/v7-q.db*"
  ssh -o BatchMode=yes "$JETSON" "$cmd" > "$log" 2>&1 &
  local gw_pid=$!
  sleep 2
  "$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy \
    -gateway gw-test -sensor sensor-01 -rate "$rate_t" -samples 512 -interval-us 20000 \
    -duration "$((dur_s - 2))s" > "$dir/lg-${tag}.log" 2>&1 || true
  wait "$gw_pid" || true
  scp -q "${JETSON}:${rcsv}" "$csv" || echo "  [ERR ] missing CSV for $tag"
  ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} /home/long/c3-hil/v7.db* /tmp/v7-q.db* /dev/shm/v7.db* /dev/shm/v7-q.db*"
  grep "FINAL_LOCKED_AUDIT" "$log" || echo "  [WARN] No FINAL_LOCKED_AUDIT in $log"
  sleep 2
}

ensure_clock_and_mqtt
cleanup_timescaledb "pre-${MODE}"

if [[ "$MODE" == "smoke" ]]; then
  echo "=== SMOKE TEST (3 runs x 60s) ==="
  SDIR="$OUT_BASE/smoke"
  run_arm "$SDIR" "smoke_gas_hil1" "gated_aimd_sla" \
    "enabled=true&seed=101&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
    12 40 "$RSA_FLAGS" "sd_qdb_sd" 60
  run_arm "$SDIR" "smoke_easym_esla" "esla" \
    "enabled=true&seed=201&period_s=120&degraded_s=60&q=0.90&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
    16 40 "$ASYM_FLAGS" "sd_qdb_sd" 60
  run_arm "$SDIR" "smoke_sd_single" "esla" \
    "enabled=true&seed=301&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
    12 40 "$RSA_FLAGS" "sd_single" 60
  echo "=== SMOKE SUMMARY ==="
  python3 -c '
import csv, glob, os, statistics as st
for p in sorted(glob.glob("'"$SDIR"'/*.csv")):
    rows = list(csv.DictReader(open(p)))
    S = rows[20:] if len(rows) > 25 else rows
    def m(k): return st.fmean(float(r[k]) for r in S)
    name = os.path.basename(p)
    dtmax = max(float(r["dt_ms"]) for r in S)
    print("%-24s n=%3d X=%.4f w_E1=%.4f w_E2=%.4f work_E1=%.5f work_E2=%.5f mQ=%.2f dt_max=%.1fms" % (name, len(rows), m("xtilde"), m("w_E1"), m("w_E2"), m("work_E1"), m("work_E2"), m("sla_q_mult"), dtmax))
'
  exit 0
fi

echo "=== BATCH 5a: HIL-1 GAS comparison (n=8 x 3 arms = 24 runs) ==="
B5A_ARMS=(esla gated_aimd_sla gated_aimd)
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${B5A_ARMS[@]}" | shuf --random-source=<(echo "jan1-b5a-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/v5_hil1_gas_n8" "${arm}-r${b}" "$arm" \
      "enabled=true&seed=$((11000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      12 40 "$RSA_FLAGS" "sd_qdb_sd"
  done
  if (( b % 4 == 0 )); then cleanup_timescaledb "b5a-b${b}"; fi
done

echo ""
echo "=== BATCH 5b: HIL-QShift GAS comparison (n=8 x 3 arms = 24 runs) ==="
B5B_ARMS=(esla gated_aimd_sla gated_aimd)
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${B5B_ARMS[@]}" | shuf --random-source=<(echo "jan1-b5b-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/v5_qshift_gas_n8" "${arm}-r${b}" "$arm" \
      "enabled=true&seed=$((12000+b))&period_s=120&degraded_s=60&q=0.90&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      7 72 "$RSA_FLAGS" "sd_qdb_sd"
  done
  if (( b % 4 == 0 )); then cleanup_timescaledb "b5b-b${b}"; fi
done

echo ""
echo "=== BATCH 6: Asymmetric 2-sink cost (E1: ed25519, E2: rsa3072, n=8 x 3 arms = 24 runs) ==="
B6_ARMS=(esla gated_aimd_sla b1_fair)
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${B6_ARMS[@]}" | shuf --random-source=<(echo "jan1-b6-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/v6_easym_n8" "${arm}-r${b}" "$arm" \
      "enabled=true&seed=$((13000+b))&period_s=120&degraded_s=60&q=0.90&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      16 40 "$ASYM_FLAGS" "sd_qdb_sd"
  done
  if (( b % 4 == 0 )); then cleanup_timescaledb "b6-b${b}"; fi
done

echo ""
echo "=== BATCH 7: 2x2 Storage x Reader-DB matrix (HIL-1 ESLA, n=5 x 4 modes = 20 runs) ==="
B7_MODES=(sd_single sd_qdb_sd tmpfs_single tmpfs_qdb_tmpfs)
for b in $(seq 1 5); do
  mapfile -t shuffled < <(printf '%s\n' "${B7_MODES[@]}" | shuf --random-source=<(echo "jan1-b7-b${b}"))
  for m in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/v7_storage_2x2_n5" "esla-${m}-r${b}" "esla" \
      "enabled=true&seed=$((14000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      12 40 "$RSA_FLAGS" "$m"
  done
  cleanup_timescaledb "b7-b${b}"
done

echo ""
echo "[ALL DONE] Completed 92 runs in $OUT_BASE at $(date)"
