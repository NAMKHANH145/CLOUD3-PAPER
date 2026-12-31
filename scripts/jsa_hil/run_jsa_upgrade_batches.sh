#!/usr/bin/env bash
# Stage 3B: Automated Clean Hardware Batches on Patched HEAD (gap=0, dynamic epochDeadline, dt_ms, gc_pause_us)
# Uses exact calibrated flags from run_batch2.sh. Reads credentials from scripts/jsa_hil/.env (chmod 600).
# Usage:
#   EFF_AIMD_CMIN=1 ./scripts/jsa_hil/run_jsa_upgrade_batches.sh batchA   # HIL-1 n=10 x 11 arms (~9.2h, p_Holm_min=0.0195)
#   EFF_AIMD_CMIN=1 ./scripts/jsa_hil/run_jsa_upgrade_batches.sh batchB   # HIL-7 (n=10) + HIL-8b (n=8) + HIL-5 w/ B1 (n=8) + Outage-Recovery (15m)
#   EFF_AIMD_CMIN=1 ./scripts/jsa_hil/run_jsa_upgrade_batches.sh batchC   # HIL-6 3xESP32 (n=8, 4 arms, p_Holm_min=0.0234)
set -euo pipefail

MODE="${1:-}"
if [[ "$MODE" != "batchA" && "$MODE" != "batchB" && "$MODE" != "batchC" && "$MODE" != "batchD" && "$MODE" != "batchE" ]]; then
  echo "Usage: $0 {batchA|batchB|batchC|batchD|batchE}" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${ENV_FILE:-$SCRIPT_DIR/.env}"
if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: Missing $ENV_FILE. Copy $SCRIPT_DIR/.env.example to $ENV_FILE (chmod 600) and fill values." >&2
  exit 1
fi
# shellcheck disable=SC1090
source "$ENV_FILE"

EFF_AIMD_CMIN="${EFF_AIMD_CMIN:-1}"
OUT_BASE="${OUT_BASE:-results_jsa_2026_12/hil_v2_head}"
WARMUP_S="${WARMUP_S:-60}"
DUR_S="${DUR_S:-240}"
TOT_S=$((WARMUP_S + DUR_S))
MIN_EPOCHS="${MIN_EPOCHS:-540}"

fault_reset() {
  local qs="$1"
  curl -sf --max-time 10 -X POST "${BACKEND_HTTP}/internal/fault-reset?${qs}" >/dev/null 2>&1 || \
    ssh -o BatchMode=yes "$JETSON" "python3 -c \"import urllib.request; req=urllib.request.Request('${BACKEND_HTTP}/internal/fault-reset?${qs}', method='POST'); urllib.request.urlopen(req, timeout=10).read()\"" >/dev/null
}

clear_hs_netem() {
  if [[ "$HOMESERVER" == "local" ]]; then
    tc qdisc del dev "${HS_IFACE}" root 2>/dev/null || true
  else
    ssh -o BatchMode=yes -o ConnectTimeout=6 "$HOMESERVER" "tc qdisc del dev ${HS_IFACE} root 2>/dev/null || true" >/dev/null 2>&1 || true
  fi
}

setup_hs_netem() {
  local netem_cmd="
    set -e
    tc qdisc del dev ${HS_IFACE} root 2>/dev/null || true
    tc qdisc add dev ${HS_IFACE} root handle 1: prio bands 3 priomap 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
    tc qdisc add dev ${HS_IFACE} parent 1:3 handle 30: netem delay 120ms 30ms distribution normal loss 20% reorder 5% 50%
    tc filter add dev ${HS_IFACE} parent 1: protocol ip prio 1 u32 \
      match ip protocol 6 0xff match ip dst ${JETSON_IP}/32 match ip sport 18883 0xffff flowid 1:3
  "
  if [[ "$HOMESERVER" == "local" ]]; then
    bash -c "$netem_cmd"
  else
    ssh -o BatchMode=yes "$HOMESERVER" "$netem_cmd"
  fi
}

ensure_isolated_mqtt() {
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
'
}

cleanup_timescaledb() {
  local label="${1:-checkpoint}"
  local cmd='
    PGU=$(podman exec c3pg printenv POSTGRES_USER 2>/dev/null || echo iot_backend_app)
    podman exec c3pg psql -U "$PGU" -d iot_paper -q -c "TRUNCATE TABLE telemetry, processed_messages, twin_temporal_values;" >/dev/null 2>&1 || true
    df -h / | tail -n1 | awk "{print \$4 \" free (\" \$5 \" used)\"}"
  '
  local free_str=""
  if [[ "$HOMESERVER" == "local" ]]; then
    free_str=$(bash -c "$cmd")
  else
    free_str=$(ssh -o BatchMode=yes "$HOMESERVER" "$cmd" 2>/dev/null || echo "unknown")
  fi
  echo "[DISK] After $label (TimescaleDB truncated): HomeServer $free_str"
}

cleanup() {
  clear_hs_netem
  fault_reset "enabled=false&seed=1&q=1.0" >/dev/null 2>&1 || true
  ssh -o BatchMode=yes -o ConnectTimeout=6 "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; kill \$(cat /tmp/tegra.pid 2>/dev/null) 2>/dev/null || true" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

echo "=== Pre-flight Checks ($MODE) ==="
[[ -s "$LG_CA" ]] || scp -q "$JETSON:$CA_CRT" "$LG_CA"
ssh -o BatchMode=yes "$JETSON" "jetson_clocks 2>/dev/null || true; echo -n '  Jetson clock: '; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq"
if [[ "$HOMESERVER" == "local" ]]; then
  echo -n "  HomeServer disk: "; df -h / | tail -n1 | awk '{print $4 " free (" $5 " used)"}'
else
  ssh -o BatchMode=yes "$HOMESERVER" "echo -n '  HomeServer disk: '; df -h / | tail -n1 | awk '{print \$4 \" free (\" \$5 \" used)\"}'" 2>/dev/null || true
fi
ensure_isolated_mqtt
cleanup_timescaledb "pre-flight-$MODE"

run_arm() {
  local dir="$1" tag="$2" pol="$3" ccpu="$4" fault_qs="$5" min_cap="$6" inc_step="$7" nack_th="$8" live_esp32="${9:-0}" extra_flags="${10:-}" dur_override="${11:-$TOT_S}" rate_t="${12:-12}" q_rate="${13:-40}" async_wal="${14:-0}"
  mkdir -p "$dir"
  local csv="$dir/${tag}.csv"
  local tegra="$dir/tegrastats-${tag}.log"

  if [[ -f "$csv" ]] && [[ $(wc -l < "$csv") -ge $MIN_EPOCHS ]] && head -n1 "$csv" | grep -q "gc_pause_us"; then
    echo "[SKIP] $csv already complete"
    return 0
  fi

  echo "[$(date +%H:%M:%S)] [RUN ] $tag (pol=$pol, ccpu=$ccpu, cmin=$min_cap, th=$nack_th, rate=$rate_t, q=$q_rate, dur=${dur_override}s)"
  fault_reset "$fault_qs"

  local cpus="0" gomax="1"
  if [[ "$ccpu" == "2" ]]; then cpus="2,3"; gomax="2"; fi
  local backend_flag="" broker_port="8884" phase_align="0"
  if [[ "$live_esp32" == "1" ]]; then
    backend_flag="-backend-topic"
    broker_port="8883"
    phase_align="120"
  fi

  local rcsv="/tmp/run-${tag}.csv"
  local rdb="/tmp/run-${tag}.db"
  local rtegra="/tmp/tegra-${tag}.log"
  local cmd="taskset -c ${cpus} env GOMAXPROCS=${gomax} D2_ASYNC_WAL_CKPT=${async_wal} ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc ${backend_flag} \
-broker-in ssl://127.0.0.1:${broker_port} -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy ${pol} -q-mode analytics -q-window 2500 -q-rate ${q_rate} -q-deadline 200ms \
-ccpu ${ccpu} -rcmd 0.05 -cct 0.05 -egzip 6 -esign -ersa -ersa-bits 3072 -sign-alg rsa3072 \
-ack-timeout 5s -e-ttl 15s -inflight-max 0 -cb-fail-thresh 3 -cb-open-ms 2000 \
-aimd-nack-thresh ${nack_th} -aimd-min-cap ${min_cap} -aimd-inc-step ${inc_step} \
-ewma-bias-correct -phase-align-s ${phase_align} -epoch 500ms -duration ${dur_override}s \
-d2-out ${rcsv} -db ${rdb} -fsync=true ${extra_flags}"

  ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; rm -f ${rcsv} ${rdb}* ${rtegra}; nohup tegrastats --interval 1000 --logfile ${rtegra} >/dev/null 2>&1 & echo \$! > /tmp/tegra.pid"
  ssh -o BatchMode=yes "$JETSON" "$cmd" > "$dir/${tag}.log" 2>&1 &
  local gw_pid=$!

  sleep 2
  if [[ "$live_esp32" == "0" ]]; then
    "$LG_BIN" -broker "ssl://${JETSON_IP}:${broker_port}" -ca "$LG_CA" -noisy \
      -gateway gw-test -sensor sensor-01 -rate "$rate_t" -samples 512 -interval-us 20000 \
      -duration "$((dur_override - 2))s" > "$dir/lg-${tag}.log" 2>&1 || true
  fi
  wait "$gw_pid" || true

  ssh -o BatchMode=yes "$JETSON" "kill \$(cat /tmp/tegra.pid 2>/dev/null) 2>/dev/null || true"
  scp -q "${JETSON}:${rcsv}" "$csv"
  scp -q "${JETSON}:${rtegra}" "$tegra" || true
  ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${rdb}* ${rtegra} /tmp/tegra.pid"
  sleep 3
}

if [[ "$MODE" == "batchA" ]]; then
  echo "=== BATCH A: HIL-1 Clean HEAD Re-Run (n=10 blocks x 11 arms, p_Holm_min=0.0195) ==="
  for b in $(seq 1 10); do
    arms=(
      "yield|yield|1|1|any-1|"
      "eff_aimd|eff_aimd|${EFF_AIMD_CMIN}|2|0.15|"
      "b2_qhat|b2_qhat|1|1|any-1|"
      "b8_th15|aimd_static|1|1|0.15|"
      "b8_orig|aimd_static|1|1|any-1|"
      "lyap_dpp|lyapunov_dpp|1|1|any-1|"
      "b7_wc|equal_cb_fixed|1|1|any-1|"
      "b9_b1|exp_backoff|1|1|any-1|-exp-backoff-base 500ms -exp-backoff-max 8s"
      "b1_fair|fair|1|1|any-1|"
      "b6_static|static_tuned|1|1|any-1|"
      "b2_offered|offered_rate|1|1|any-1|"
    )
    mapfile -t shuffled < <(printf '%s\n' "${arms[@]}" | shuf --random-source=<(echo "block-$b-hil1-v2"))
    for spec in "${shuffled[@]}"; do
      IFS='|' read -r name pol cmin inc th extra <<< "$spec"
      run_arm "$OUT_BASE/hil1_head_n10" "${name}-r${b}" "$pol" 1 "enabled=true&seed=$((1000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" "$cmin" "$inc" "$th" 0 "$extra"
    done
    if (( b % 2 == 0 )); then cleanup_timescaledb "HIL-1 block $b"; fi
  done

elif [[ "$MODE" == "batchB" ]]; then
  echo "=== BATCH B1: HIL-7 (C_cpu=2, n=10) ==="
  for b in $(seq 1 10); do
    run_arm "$OUT_BASE/hil7_c2_head_n10" "yield-r${b}" "yield" 2 "enabled=true&seed=$((2000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" 1 1 any-1 0
    run_arm "$OUT_BASE/hil7_c2_head_n10" "fair-r${b}"  "fair"  2 "enabled=true&seed=$((2000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" 1 1 any-1 0
    if (( b % 5 == 0 )); then cleanup_timescaledb "HIL-7 block $b"; fi
  done

  echo "=== BATCH B2: HIL-8b Clean (q=0.90, n=8, p_Holm_min=0.0234) ==="
  for b in $(seq 1 8); do
    arms=(
      "yield|yield|1|1|any-1"
      "eff_aimd|eff_aimd|${EFF_AIMD_CMIN}|2|0.15"
      "b8_th15|aimd_static|1|1|0.15"
      "b8_orig|aimd_static|1|1|any-1"
    )
    mapfile -t shuffled < <(printf '%s\n' "${arms[@]}" | shuf --random-source=<(echo "block-$b-hil8b-v2"))
    for spec in "${shuffled[@]}"; do
      IFS='|' read -r name pol cmin inc th <<< "$spec"
      run_arm "$OUT_BASE/hil8b_q90_head_n8" "${name}-r${b}" "$pol" 1 "enabled=true&seed=$((3000+b))&period_s=120&degraded_s=60&q=0.90&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" "$cmin" "$inc" "$th" 0
    done
    if (( b % 4 == 0 )); then cleanup_timescaledb "HIL-8b block $b"; fi
  done

  echo "=== BATCH B3: HIL-5 (tc netem WITH B1 equal split, n=8) ==="
  setup_hs_netem
  for b in $(seq 1 8); do
    arms=(
      "yield|yield|1|1|any-1"
      "eff_aimd|eff_aimd|${EFF_AIMD_CMIN}|2|0.15"
      "b1_fair|fair|1|1|any-1"
      "b8_orig|aimd_static|1|1|any-1"
    )
    mapfile -t shuffled < <(printf '%s\n' "${arms[@]}" | shuf --random-source=<(echo "block-$b-hil5-v2"))
    for spec in "${shuffled[@]}"; do
      IFS='|' read -r name pol cmin inc th <<< "$spec"
      run_arm "$OUT_BASE/hil5_netem_head_n8" "${name}-r${b}" "$pol" 1 "enabled=false&seed=$((4000+b))&q=1.0" "$cmin" "$inc" "$th" 0
    done
    if (( b % 4 == 0 )); then cleanup_timescaledb "HIL-5 block $b"; fi
  done
  clear_hs_netem

  echo "=== BATCH B4: 15-min Outage-Recovery Test (5m outage q=0.0 -> 10m recovery q=1.0 + iostat) ==="
  mkdir -p "$OUT_BASE/outage_recovery"
  (sleep 302; fault_reset "enabled=false&seed=5001&q=1.0" || true) &
  rec_pid=$!
  ssh -o BatchMode=yes "$JETSON" "nohup iostat -dx 5 180 > /tmp/iostat-recovery.log 2>&1 & echo \$! > /tmp/iostat.pid" || true
  run_arm "$OUT_BASE/outage_recovery" "eff_aimd_outage_15m" "eff_aimd" 1 "enabled=true&seed=5001&period_s=120&degraded_s=120&q=0.0&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:0" "$EFF_AIMD_CMIN" 2 0.15 0 "" 900
  wait "$rec_pid" || true
  ssh -o BatchMode=yes "$JETSON" "kill \$(cat /tmp/iostat.pid 2>/dev/null) 2>/dev/null || true"
  scp -q "${JETSON}:/tmp/iostat-recovery.log" "$OUT_BASE/outage_recovery/iostat-recovery.log" || true
  cleanup_timescaledb "Outage-Recovery"

elif [[ "$MODE" == "batchC" ]]; then
  echo "=== BATCH C: HIL-6 Live 3xESP32 (n=8, 4 arms, p_Holm_min=0.0234) ==="
  for b in $(seq 1 8); do
    arms=(
      "yield|yield|1|1|any-1"
      "eff_aimd|eff_aimd|${EFF_AIMD_CMIN}|2|0.15"
      "b8_orig|aimd_static|1|1|any-1"
      "b1_fair|fair|1|1|any-1"
    )
    mapfile -t shuffled < <(printf '%s\n' "${arms[@]}" | shuf --random-source=<(echo "block-$b-hil6-v2"))
    for spec in "${shuffled[@]}"; do
      IFS='|' read -r name pol cmin inc th <<< "$spec"
      run_arm "$OUT_BASE/hil6_esp32_head_n8" "${name}-r${b}" "$pol" 1 "enabled=true&seed=$((6000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" "$cmin" "$inc" "$th" 1
    done
    if (( b % 4 == 0 )); then cleanup_timescaledb "HIL-6 block $b"; fi
  done

elif [[ "$MODE" == "batchD" ]]; then
  echo "=== BATCH D1: HIL-2b (0.50P, q=0.50, rate=7, q_rate=25, n=8, 3 arms, p_Holm_min=0.0156) ==="
  for b in $(seq 1 8); do
    arms=(
      "eff_aimd|eff_aimd|${EFF_AIMD_CMIN}|2|0.15"
      "yield|yield|1|1|any-1"
      "b8_orig|aimd_static|1|1|any-1"
    )
    mapfile -t shuffled < <(printf '%s\n' "${arms[@]}" | shuf --random-source=<(echo "block-$b-hil2b-v2"))
    for spec in "${shuffled[@]}"; do
      IFS='|' read -r name pol cmin inc th <<< "$spec"
      run_arm "$OUT_BASE/hil2b_050P_head_n8" "${name}-r${b}" "$pol" 1 "enabled=true&seed=$((7000+b))&period_s=120&degraded_s=60&q=0.50&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" "$cmin" "$inc" "$th" 0 "" "$TOT_S" 7 25
    done
    if (( b % 4 == 0 )); then cleanup_timescaledb "HIL-2b block $b"; fi
  done

  echo "=== BATCH D2: HIL-4 (Dead E1 q=0.0 / E2 q=1.0, rate=12, q_rate=40, n=8, 3 arms, p_Holm_min=0.0156) ==="
  for b in $(seq 1 8); do
    arms=(
      "eff_aimd|eff_aimd|${EFF_AIMD_CMIN}|2|0.15"
      "yield|yield|1|1|any-1"
      "b8_orig|aimd_static|1|1|any-1"
    )
    mapfile -t shuffled < <(printf '%s\n' "${arms[@]}" | shuf --random-source=<(echo "block-$b-hil4-v2"))
    for spec in "${shuffled[@]}"; do
      IFS='|' read -r name pol cmin inc th <<< "$spec"
      run_arm "$OUT_BASE/hil4_dead_head_n8" "${name}-r${b}" "$pol" 1 "enabled=true&seed=$((8000+b))&period_s=3600&degraded_s=1800&q=0.0&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:1800" "$cmin" "$inc" "$th" 0 "" "$TOT_S" 12 40
    done
    if (( b % 4 == 0 )); then cleanup_timescaledb "HIL-4 block $b"; fi
  done

elif [[ "$MODE" == "batchE" ]]; then
  echo "=== BATCH E1: Fair-Hyperparameter Baselines on HIL-1 (n=10, seeds 1001..1010: b10_aimd c_min=2 + aimd_th15 c_min=2) ==="
  for b in $(seq 1 10); do
    arms=(
      "b10_aimd|b10_aimd|${EFF_AIMD_CMIN}|2|0.15"
      "aimd_th15_c2|aimd_static|${EFF_AIMD_CMIN}|2|0.15"
    )
    mapfile -t shuffled < <(printf '%s\n' "${arms[@]}" | shuf --random-source=<(echo "block-$b-hil1-fair"))
    for spec in "${shuffled[@]}"; do
      IFS='|' read -r name pol cmin inc th <<< "$spec"
      run_arm "$OUT_BASE/hil1_fair_head_n10" "${name}-r${b}" "$pol" 1 "enabled=true&seed=$((1000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" "$cmin" "$inc" "$th" 0 "" "$TOT_S" 12 40 0
    done
    if (( b % 5 == 0 )); then cleanup_timescaledb "HIL-1 fair block $b"; fi
  done

  echo "=== BATCH E2: Async Passive WAL Checkpointing Verification (D2_ASYNC_WAL_CKPT=1, n=5, seeds 1001..1005) ==="
  for b in $(seq 1 5); do
    run_arm "$OUT_BASE/hil1_async_wal_n5" "eff_aimd_async-r${b}" "eff_aimd" 1 "enabled=true&seed=$((1000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" "${EFF_AIMD_CMIN}" 2 0.15 0 "" "$TOT_S" 12 40 1
  done
  cleanup_timescaledb "Async WAL verification"
fi
echo "=== $MODE COMPLETE ==="
