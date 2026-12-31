#!/usr/bin/env bash
# Stage 2 Batch 4 Official Clean Hardware Campaign: HIL-6 (3 real ESP32 boards, v3)
# Runs inside tmux session `jsa-hil6-v3` on HomeServer.
#   8 randomized blocks x 6 arms = 48 runs:
#     esla, bsla, gated_aimd, b8_orig, yield, b1_fair
#   All runs: real microSD + decoupled -q-db-path, 1479000 kHz, -sla-q-theta 0.05,
#             -phase-align-s 0, exact cohort [60, 300) s, FINAL_LOCKED_AUDIT gap=0.
#   Auto-TRUNCATES TimescaleDB ONLY on (telemetry, processed_messages, twin_temporal_values).
set -euo pipefail

source /root/cloud3-hil/.env
GW_BIN="${GW_BIN:-/usr/local/bin/gatewayingest-jsa-v2}"
OUT_DIR="/root/cloud3-hil/results_jsa_v3/hil6_esp32_n8"
TOT_S=300
MIN_EPOCHS=540

mkdir -p "$OUT_DIR"

fault_reset() {
  local qs="$1"
  curl -sf --max-time 10 -X POST "${BACKEND_HTTP}/internal/fault-reset?${qs}" >/dev/null 2>&1 || \
    ssh -o BatchMode=yes "$JETSON" "python3 -c \"import urllib.request; req=urllib.request.Request('${BACKEND_HTTP}/internal/fault-reset?${qs}', method='POST'); urllib.request.urlopen(req, timeout=10).read()\"" >/dev/null
}

restore_clock() {
  ssh -o BatchMode=yes "$JETSON" "
    for c in /sys/devices/system/cpu/cpu*/cpufreq; do
      echo 1479000 > \$c/scaling_max_freq 2>/dev/null || true
      echo 1479000 > \$c/scaling_min_freq 2>/dev/null || true
      echo 1479000 > \$c/scaling_setspeed 2>/dev/null || true
    done
    jetson_clocks 2>/dev/null || true
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
  " || true
}

pin_mosquitto_cpu1() {
  ssh -o BatchMode=yes "$JETSON" '
    for p in $(pgrep mosquitto); do taskset -cp 1 "$p" >/dev/null 2>&1 || true; done
  '
}

check_esp32_live() {
  local found
  found=$(ssh -o BatchMode=yes "$JETSON" '
    timeout 6 mosquitto_sub -h 127.0.0.1 -p 1886 -t "gateways/gw-test/telemetry/#" -v 2>/dev/null | \
    awk "{print \$1}" | sort -u | tr "\n" " "
  ')
  for dev in esp32cam-01 esp32d-01 esp32s3-01; do
    if [[ "$found" != *"$dev"* ]]; then
      echo "[WARN] Missing live telemetry from $dev (found: $found); waiting 10s and retrying..."
      sleep 10
      found=$(ssh -o BatchMode=yes "$JETSON" '
        timeout 6 mosquitto_sub -h 127.0.0.1 -p 1886 -t "gateways/gw-test/telemetry/#" -v 2>/dev/null | \
        awk "{print \$1}" | sort -u | tr "\n" " "
      ')
      if [[ "$found" != *"$dev"* ]]; then
        echo "[ERROR] Still missing $dev (found: $found)"
        return 1
      fi
    fi
  done
  echo "[OK] All 3 ESP32 boards live."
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

G3_GATE="-rel-min 0.01 -gate-low 0.65 -gate-high 0.75 -aimd-nack-thresh 0.15 -aimd-min-cap 2 -aimd-inc-step 2"
G3_SLA="-sla-q-guard -sla-q-theta 0.05 -sla-q-minup 1.25 -sla-q-kup 6.0 -sla-q-bdown 0.97 -sla-q-max 12.0"
RSA_FLAGS="-esign -ersa -ersa-bits 3072 -sign-alg rsa3072"

arm_spec() {
  local name="$1"
  case "$name" in
    esla)       echo "eff_aimd|$RSA_FLAGS $G3_GATE $G3_SLA" ;;
    bsla)       echo "b10_aimd|$RSA_FLAGS $G3_GATE $G3_SLA" ;;
    gated_aimd) echo "gated_aimd|$RSA_FLAGS $G3_GATE" ;;
    b8_orig)    echo "aimd_static|$RSA_FLAGS -rel-min 0.01 -aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 1" ;;
    yield)      echo "yield|$RSA_FLAGS -rel-min 0.01" ;;
    b1_fair)    echo "fair|$RSA_FLAGS" ;;
    *) echo "ERROR: unknown arm $name" >&2; exit 1 ;;
  esac
}

run_arm() {
  local tag="$1" arm="$2" fault_qs="$3"
  local csv="$OUT_DIR/${tag}.csv"
  local log="$OUT_DIR/${tag}.log"

  if [[ -f "$csv" ]] && [[ -f "$log" ]] && [[ $(wc -l < "$csv") -ge $MIN_EPOCHS ]] && head -n1 "$csv" | grep -q "sla_q_mult" && grep -qE "FINAL_LOCKED_AUDIT.*gap=[0-5] " "$log"; then
    echo "[SKIP] $tag (already clean, gap<=5)"
    return 0
  fi

  local spec pol extra
  spec=$(arm_spec "$arm")
  pol="${spec%%|*}"
  extra="${spec#*|}"

  local rcsv="/tmp/v3-hil6-${tag}.csv"
  local dbp="/home/long/c3-hil/hil6-v3.db"
  local qdb="/tmp/hil6-v3-q.db"

  echo "[$(date +%H:%M:%S)] [RUN ] $tag (arm=$arm, pol=$pol, 3xESP32, db=sd+-q-db-path, dur=${TOT_S}s)"
  fault_reset "$fault_qs"

  local cmd="taskset -c 0 env GOMAXPROCS=1 ${GW_BIN} -d2-mode -backend-topic -sinks 2 -credit-t-wal -wc \
-broker-in ssl://127.0.0.1:8883 -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy ${pol} -q-mode analytics -q-window 2500 -q-rate 40 -q-deadline 200ms \
-ccpu 1 -rcmd 0.05 -cct 0.05 -egzip 6 \
-ack-timeout 5s -e-ttl 15s -inflight-max 0 -cb-fail-thresh 3 -cb-open-ms 2000 \
-ewma-bias-correct -phase-align-s 0 -epoch 500ms -duration ${TOT_S}s \
-cohort-lo 60 -cohort-hi 300 -d2-out ${rcsv} -db ${dbp} -q-db-path ${qdb} -fsync=true ${extra}"

  ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; sleep 0.3; rm -f ${rcsv} ${dbp}* ${qdb}*"
  ssh -o BatchMode=yes "$JETSON" "$cmd" > "$log" 2>&1 || true
  scp -q "${JETSON}:${rcsv}" "$csv" || echo "  [ERR ] missing CSV for $tag"
  ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${dbp}* ${qdb}*"
  local aud
  aud=$(grep "FINAL_LOCKED_AUDIT" "$log" || echo "MISSING")
  echo "  [DONE] $tag | $aud"
  sleep 2
}

echo "============================================================"
echo "=== STAGE 2 BATCH 4: HIL-6 (3xESP32, v3) START: $(date) ==="
echo "============================================================"
pin_mosquitto_cpu1
echo -n "  Jetson clock: "; restore_clock
cleanup_timescaledb "pre-hil6"

H6_ARMS=(esla bsla gated_aimd b8_orig yield b1_fair)
for b in $(seq 1 8); do
  echo "--- [HIL-6] Block $b/8 ---"
  check_esp32_live
  mapfile -t shuffled < <(printf '%s\n' "${H6_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-hil6-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "${arm}-r${b}" "$arm" \
      "enabled=true&seed=$((6100+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"
  done
  cleanup_timescaledb "hil6-b${b}"
done

echo ""
echo "============================================================"
echo "=== BATCH 4 HIL-6 COMPLETE: $(date) ==="
echo "============================================================"
