#!/usr/bin/env bash
# Stage 2 Hardware Pilot (v3): verifies all 6 GATE 2 requirements on Jetson Nano.
# Runs directly on HomeServer using /root/cloud3-hil/.env.
# Does NOT launch long overnight HIL batches.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${ENV_FILE:-$SCRIPT_DIR/.env}"
if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: Missing $ENV_FILE" >&2
  exit 1
fi
# shellcheck disable=SC1090
source "$ENV_FILE"

# Always deploy the newly built v3 binary (override any legacy ARM64_BIN in .env)
ARM64_BIN="/root/cloud3-hil/gatewayingest-jsa-v3-arm64"
OUT_DIR="${OUT_DIR:-/root/cloud3-hil/results_jsa_v3/pilot}"
mkdir -p "$OUT_DIR"

fault_reset() {
  local qs="$1"
  curl -sf --max-time 10 -X POST "${BACKEND_HTTP}/internal/fault-reset?${qs}" >/dev/null 2>&1 || \
    ssh -o BatchMode=yes "$JETSON" "python3 -c \"import urllib.request; req=urllib.request.Request('${BACKEND_HTTP}/internal/fault-reset?${qs}', method='POST'); urllib.request.urlopen(req, timeout=10).read()\"" >/dev/null
}

cleanup_timescaledb() {
  local label="${1:-checkpoint}"
  local PGU
  PGU=$(podman exec c3pg printenv POSTGRES_USER 2>/dev/null || echo iot_backend_app)
  podman exec c3pg psql -U "$PGU" -d iot_paper -q -c "TRUNCATE TABLE telemetry, processed_messages, twin_temporal_values;" >/dev/null 2>&1 || true
  echo "[DISK] After $label (TimescaleDB truncated): $(df -h / | tail -n1 | awk '{print $4 " free (" $5 " used)"}')"
}

cleanup() {
  fault_reset "enabled=false&seed=1&q=1.0" >/dev/null 2>&1 || true
  ssh -o BatchMode=yes -o ConnectTimeout=6 "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

echo "=== [0/3] Pre-flight Checks & Deploy v3 Binary ==="
[[ -s "$LG_CA" ]] || scp -q "$JETSON:$CA_CRT" "$LG_CA"
ssh -o BatchMode=yes "$JETSON" "jetson_clocks 2>/dev/null || true; echo -n '  Jetson clock: '; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq"
echo "  HomeServer disk: $(df -h / | tail -n1 | awk '{print $4 " free (" $5 " used)"}')"
cleanup_timescaledb "pre-pilot"

echo "  Deploying $ARM64_BIN -> $JETSON:$GW_BIN"
scp -q "$ARM64_BIN" "${JETSON}:${GW_BIN}.new"
ssh -o BatchMode=yes "$JETSON" "chmod +x ${GW_BIN}.new && mv ${GW_BIN}.new ${GW_BIN} && ls -lh ${GW_BIN}"

ssh -o BatchMode=yes "$JETSON" '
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
ss -tlnp | grep ":8884"
'

G3_COMMON="-rel-min 0.01 -gate-low 0.65 -gate-high 0.75 -aimd-nack-thresh 0.15 -aimd-min-cap 2 -aimd-inc-step 2"
G3_SLA="-sla-q-guard -sla-q-minup 1.25 -sla-q-kup 6.0 -sla-q-bdown 0.97 -sla-q-max 12.0"

run_pilot() {
  local tag="$1" pol="$2" qdeg="$3" dur="$4" dbpath="$5" extra="$6" rate="${7:-12}"
  local csv="$OUT_DIR/${tag}.csv"
  local log="$OUT_DIR/${tag}.log"
  echo "--- [PILOT] $tag (pol=$pol, q=$qdeg, dur=${dur}s, rate=$rate, db=$dbpath) ---"
  fault_reset "enabled=true&seed=101&period_s=120&degraded_s=60&q=${qdeg}&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"

  local rcsv="/tmp/pilot3-${tag}.csv"
  local cmd="taskset -c 0 env GOMAXPROCS=1 ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc \
-broker-in ssl://127.0.0.1:8884 -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy ${pol} -q-mode analytics -q-window 2500 -q-rate 40 -q-deadline 200ms \
-ccpu 1 -rcmd 0.05 -cct 0.05 -egzip 6 \
-ack-timeout 5s -e-ttl 15s -inflight-max 0 -cb-fail-thresh 3 -cb-open-ms 2000 \
-ewma-bias-correct -phase-align-s 0 -epoch 500ms -duration ${dur}s \
-d2-out ${rcsv} -db ${dbpath} -fsync=true ${extra}"

  ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; rm -f ${rcsv} ${dbpath}* /tmp/pilot-p*-q.db*"
  ssh -o BatchMode=yes "$JETSON" "$cmd" > "$log" 2>&1 &
  local gw_pid=$!
  sleep 2
  "$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy \
    -gateway gw-test -sensor sensor-01 -rate "$rate" -samples 512 -interval-us 20000 \
    -duration "$((dur - 2))s" > "$OUT_DIR/lg-${tag}.log" 2>&1 || true
  wait "$gw_pid" || true
  scp -q "${JETSON}:${rcsv}" "$csv"
  ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${dbpath}* /tmp/pilot-p*-q.db*"
  grep "FINAL_LOCKED_AUDIT" "$log" || echo "  [WARN] No FINAL_LOCKED_AUDIT found in $log"
  sleep 2
}

echo "=== [1/3] Runs 1-7: SLA Query Guard, Audit/Cohort, microSD vs tmpfs ==="
RSA_FLAGS="-esign -ersa -ersa-bits 3072 -sign-alg rsa3072"
run_pilot "p1_esla_q40_th02_sd"    "eff_aimd"   0.40 300 "/home/long/c3-hil/pilot-p1.db" "$RSA_FLAGS $G3_COMMON $G3_SLA -sla-q-theta 0.02 -q-db-path /tmp/pilot-p1-q.db -cohort-lo 60 -cohort-hi 300"
run_pilot "p2_esla_q40_th02_tmpfs" "eff_aimd"   0.40 120 "/dev/shm/pilot-p2.db"          "$RSA_FLAGS $G3_COMMON $G3_SLA -sla-q-theta 0.02"
run_pilot "p3_ga_q40"              "gated_aimd" 0.40 120 "/dev/shm/pilot-p3.db"          "$RSA_FLAGS $G3_COMMON"
run_pilot "p4_esla_q40_th05"       "eff_aimd"   0.40 120 "/dev/shm/pilot-p4.db"          "$RSA_FLAGS $G3_COMMON $G3_SLA -sla-q-theta 0.05"
run_pilot "p5_esla_q90_th02"       "eff_aimd"   0.90 120 "/dev/shm/pilot-p5.db"          "$RSA_FLAGS $G3_COMMON $G3_SLA -sla-q-theta 0.02"
run_pilot "p6_esla_q90_th05"       "eff_aimd"   0.90 120 "/dev/shm/pilot-p6.db"          "$RSA_FLAGS $G3_COMMON $G3_SLA -sla-q-theta 0.05"
run_pilot "p7_ga_q90"              "gated_aimd" 0.90 120 "/dev/shm/pilot-p7.db"          "$RSA_FLAGS $G3_COMMON"
cleanup_timescaledb "after-p1-p7"

echo "=== [2/3] Runs 8-9: Non-cacheable adaptive_rechunk (NO RSA-3072) ==="
RC_FLAGS="-ersa=false -esign=false -retry-mode adaptive_rechunk"
run_pilot "p8_rechunk_esla" "eff_aimd" 0.40 90 "/dev/shm/pilot-p8.db" "$RC_FLAGS $G3_COMMON $G3_SLA -sla-q-theta 0.02"
run_pilot "p9_rechunk_b1"   "fair"     0.40 90 "/dev/shm/pilot-p9.db" "$RC_FLAGS"

echo "=== [3/3] Run 10: Outage-Drainage (15 min: 5m q=0 -> 5m hot 0.80P -> 5m off-peak 0.35P) ==="
tag="p10_outage_drain"
csv="$OUT_DIR/${tag}.csv"
log="$OUT_DIR/${tag}.log"
rcsv="/tmp/pilot3-${tag}.csv"
dbpath="/home/long/c3-hil/pilot-p10.db"
fault_reset "enabled=true&seed=101&period_s=9999&degraded_s=9999&q=0.0&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:0"
cmd="taskset -c 0 env GOMAXPROCS=1 ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc \
-broker-in ssl://127.0.0.1:8884 -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy eff_aimd -q-mode analytics -q-window 2500 -q-rate 40 -q-deadline 200ms \
-ccpu 1 -rcmd 0.05 -cct 0.05 -egzip 6 $RSA_FLAGS \
-ack-timeout 5s -e-ttl 15s -inflight-max 0 -cb-fail-thresh 3 -cb-open-ms 2000 \
-ewma-bias-correct -phase-align-s 0 -epoch 500ms -duration 900s \
-cold-drain -cold-drain-thresh 0.75 -wal-max-rows 50000 -q-db-path /tmp/pilot-p10-q.db \
$G3_COMMON $G3_SLA -sla-q-theta 0.02 -d2-out ${rcsv} -db ${dbpath} -fsync=true"

ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; rm -f ${rcsv} ${dbpath}* /tmp/pilot-p10-q.db*"
ssh -o BatchMode=yes "$JETSON" "$cmd" > "$log" 2>&1 &
gw_pid=$!
sleep 2
echo "  [Phase 1: 0-300s] Outage q=0.0, rate=12"
"$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy -gateway gw-test -sensor sensor-01 -rate 12 -samples 512 -interval-us 20000 -duration 298s > "$OUT_DIR/lg-${tag}-p1.log" 2>&1 || true
echo "  [Phase 2: 300-600s] Hot recovery q=1.0, rate=12"
fault_reset "enabled=false&seed=1&q=1.0" || true
"$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy -gateway gw-test -sensor sensor-01 -rate 12 -samples 512 -interval-us 20000 -duration 300s > "$OUT_DIR/lg-${tag}-p2.log" 2>&1 || true
echo "  [Phase 3: 600-900s] Off-peak drainage q=1.0, rate=5"
"$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy -gateway gw-test -sensor sensor-01 -rate 5 -samples 512 -interval-us 20000 -duration 298s > "$OUT_DIR/lg-${tag}-p3.log" 2>&1 || true
wait "$gw_pid" || true
scp -q "${JETSON}:${rcsv}" "$csv"
ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${dbpath}* /tmp/pilot-p10-q.db*"
grep "FINAL_LOCKED_AUDIT" "$log" || echo "  [WARN] No FINAL_LOCKED_AUDIT found in $log"

cleanup_timescaledb "post-pilot"
echo "=== STAGE 2 PILOT COMPLETE ==="
