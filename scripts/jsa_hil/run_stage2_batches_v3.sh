#!/usr/bin/env bash
# Stage 2 Official Clean Hardware Batches (v3) on Jetson Nano
# Runs sequentially inside tmux session `jsa-hil-v3` directly on HomeServer.
#   Batch 1: Randomized-block HIL-1 (n=10 blocks x 17 arms = 170 runs, 1479 MHz, microSD + -q-db-path)
#   Batch 2: HIL-QShift (n=8 x 4), HIL-8b (n=8 x 5), HIL-5 netem (n=8 x 4), HIL-NonCache 307MHz (n=8 x 4)
#   Batch 3: HIL-2b (n=8 x 5), HIL-4 (n=8 x 4), HIL-3a/3b (n=8 x 3 each), HIL-7 C_cpu=2 (n=12 x 3),
#            Outage-Drainage (20 min), Storage-Isolation (n=3 microSD vs n=3 tmpfs)
#
# Strict rules:
#   - ALL main batches run on real microSD + decoupled -q-db-path (NO tmpfs except Storage-Isolation control).
#   - Unified G3 SLA guard (-sla-q-theta 0.05) across all ESLA/BSLA runs.
#   - Always restores 1479 MHz after HIL-NonCache and clears tc netem after HIL-5.
#   - Auto-resumes (skips existing CSV with >=540 lines, sla_q_mult header, and gap=0 in log).
#   - Auto-TRUNCATES TimescaleDB ONLY on (telemetry, processed_messages, twin_temporal_values).
set -euo pipefail

source /root/cloud3-hil/.env
GW_BIN="${GW_BIN:-/usr/local/bin/gatewayingest-jsa-v2}"
OUT_BASE="/root/cloud3-hil/results_jsa_v3"
TOT_S=300
MIN_EPOCHS=540
NONCACHE_KHZ=307200

mkdir -p "$OUT_BASE"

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

set_jetson_freq() {
  local khz="$1"
  ssh -o BatchMode=yes "$JETSON" "
    for c in /sys/devices/system/cpu/cpu*/cpufreq; do
      echo userspace > \$c/scaling_governor 2>/dev/null || true
      echo ${khz} > \$c/scaling_min_freq 2>/dev/null || true
      echo ${khz} > \$c/scaling_max_freq 2>/dev/null || true
      echo ${khz} > \$c/scaling_setspeed 2>/dev/null || true
    done
    sleep 0.5
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
  "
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
  local PGU
  PGU=$(podman exec c3pg printenv POSTGRES_USER 2>/dev/null || echo iot_backend_app)
  podman exec c3pg psql -U "$PGU" -d iot_paper -q -c "TRUNCATE TABLE telemetry, processed_messages, twin_temporal_values;" >/dev/null 2>&1 || true
  echo "[DISK] After $label: $(df -h / | tail -n1 | awk '{print $4 " free (" $5 " used)"}')"
}

cleanup() {
  clear_hs_netem
  restore_clock >/dev/null 2>&1 || true
  fault_reset "enabled=false&seed=1&q=1.0" >/dev/null 2>&1 || true
  ssh -o BatchMode=yes -o ConnectTimeout=6 "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

# Common flags
G3_GATE="-rel-min 0.01 -gate-low 0.65 -gate-high 0.75 -aimd-nack-thresh 0.15 -aimd-min-cap 2 -aimd-inc-step 2"
G3_SLA="-sla-q-guard -sla-q-theta 0.05 -sla-q-minup 1.25 -sla-q-kup 6.0 -sla-q-bdown 0.97 -sla-q-max 12.0"
RSA_FLAGS="-esign -ersa -ersa-bits 3072 -sign-alg rsa3072"
RC_FLAGS="-ersa=false -esign=false -retry-mode adaptive_rechunk"
ED_FLAGS="-esign -ersa -sign-alg ed25519"
EC_FLAGS="-esign -ersa -sign-alg ecdsa-p256"

# Map logical arm name -> "policy|extra_flags"
arm_spec() {
  local name="$1" crypto="${2:-$RSA_FLAGS}"
  case "$name" in
    esla)       echo "eff_aimd|$crypto $G3_GATE $G3_SLA" ;;
    bsla)       echo "b10_aimd|$crypto $G3_GATE $G3_SLA" ;;
    gated_aimd) echo "gated_aimd|$crypto $G3_GATE" ;;
    b8_rate)    echo "aimd_static|$crypto -rel-min 0.01 -aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 2" ;;
    cdpp)       echo "channel_aware_dpp|$crypto -rel-min 0.01 -lyap-v 1.0" ;;
    lyap_dpp)   echo "lyapunov_dpp|$crypto -rel-min 0.01 -lyap-v 1.0" ;;
    yield)      echo "yield|$crypto -rel-min 0.01" ;;
    b2_qhat)    echo "b2_qhat|$crypto -rel-min 0.01" ;;
    b8_th15)    echo "aimd_static|$crypto -rel-min 0.01 -aimd-nack-thresh 0.15 -aimd-min-cap 1 -aimd-inc-step 1" ;;
    b8_orig)    echo "aimd_static|$crypto -rel-min 0.01 -aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 1" ;;
    b7_wc)      echo "equal_cb|$crypto -rel-min 0.01" ;;
    b6_static)  echo "static_tuned|$crypto -rel-min 0.01" ;;
    b5_prio)    echo "fixed_prio|$crypto -rel-min 0.01" ;;
    b3_eevdf)   echo "eevdf_clamp|$crypto -rel-min 0.01" ;;
    b4_wf2q)    echo "wf2q_clamp|$crypto -rel-min 0.01" ;;
    b1_fair)    echo "fair|$crypto" ;;
    b2_offered) echo "offered_rate|$crypto -rel-min 0.01" ;;
    *) echo "ERROR: unknown arm $name" >&2; exit 1 ;;
  esac
}

run_arm() {
  local dir="$1" tag="$2" arm="$3" ccpu="$4" fault_qs="$5" rate_t="$6" q_rate="$7" crypto="${8:-$RSA_FLAGS}" db_mode="${9:-sd}" dur_s="${10:-$TOT_S}"
  mkdir -p "$dir"
  local csv="$dir/${tag}.csv"
  local log="$dir/${tag}.log"

  if [[ -f "$csv" ]] && [[ -f "$log" ]] && [[ $(wc -l < "$csv") -ge $MIN_EPOCHS ]] && head -n1 "$csv" | grep -q "sla_q_mult" && grep -q "FINAL_LOCKED_AUDIT.*gap=0 " "$log"; then
    echo "[SKIP] $tag (already clean, gap=0)"
    return 0
  fi

  local spec pol extra
  spec=$(arm_spec "$arm" "$crypto")
  pol="${spec%%|*}"
  extra="${spec#*|}"

  local cpus="0" gomax="1"
  if [[ "$ccpu" == "2" ]]; then cpus="2,3"; gomax="2"; fi

  local rcsv="/tmp/v3-${tag}.csv"
  local dbp="/home/long/c3-hil/hil-v3.db"
  local qflags="-q-db-path /tmp/hil-v3-q.db"
  if [[ "$db_mode" == "tmpfs" ]]; then
    dbp="/dev/shm/hil-v3-tmpfs.db"
    qflags=""
  fi

  echo "[$(date +%H:%M:%S)] [RUN ] $tag (arm=$arm, pol=$pol, ccpu=$ccpu, rate=$rate_t, q=$q_rate, db=$db_mode, dur=${dur_s}s)"
  fault_reset "$fault_qs"

  local cmd="taskset -c ${cpus} env GOMAXPROCS=${gomax} ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc \
-broker-in ssl://127.0.0.1:8884 -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy ${pol} -q-mode analytics -q-window 2500 -q-rate ${q_rate} -q-deadline 200ms \
-ccpu ${ccpu} -rcmd 0.05 -cct 0.05 -egzip 6 \
-ack-timeout 5s -e-ttl 15s -inflight-max 0 -cb-fail-thresh 3 -cb-open-ms 2000 \
-ewma-bias-correct -phase-align-s 0 -epoch 500ms -duration ${dur_s}s \
-cohort-lo 60 -cohort-hi 300 -d2-out ${rcsv} -db ${dbp} ${qflags} -fsync=true ${extra}"

  ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; sleep 0.3; rm -f ${rcsv} /home/long/c3-hil/hil-v3.db* /tmp/hil-v3-q.db* /dev/shm/hil-v3-tmpfs.db*"
  ssh -o BatchMode=yes "$JETSON" "$cmd" > "$log" 2>&1 &
  local gw_pid=$!
  sleep 2
  "$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy \
    -gateway gw-test -sensor sensor-01 -rate "$rate_t" -samples 512 -interval-us 20000 \
    -duration "$((dur_s - 2))s" > "$dir/lg-${tag}.log" 2>&1 || true
  wait "$gw_pid" || true
  scp -q "${JETSON}:${rcsv}" "$csv" || echo "  [ERR ] missing CSV for $tag"
  ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} /home/long/c3-hil/hil-v3.db* /tmp/hil-v3-q.db* /dev/shm/hil-v3-tmpfs.db*"
  local aud
  aud=$(grep "FINAL_LOCKED_AUDIT" "$log" || echo "MISSING")
  echo "  [DONE] $tag | $aud"
  sleep 2
}

echo "============================================================"
echo "=== STAGE 2 OFFICIAL HIL BATCHES (v3) START: $(date) ==="
echo "============================================================"
ensure_isolated_mqtt
echo -n "  Jetson clock: "; restore_clock
cleanup_timescaledb "pre-batch1"

# -------------------- BATCH 1: HIL-1 (10 blocks x 17 arms = 170 runs) --------------------
echo ""
echo "=== BATCH 1: Randomized-block HIL-1 (n=10 x 17 arms, 1479 MHz, microSD+-q-db-path) ==="
B1_ARMS=(esla bsla gated_aimd b8_rate cdpp lyap_dpp yield b2_qhat b8_th15 b8_orig b7_wc b6_static b5_prio b3_eevdf b4_wf2q b1_fair b2_offered)
for b in $(seq 1 10); do
  echo "--- [HIL-1] Block $b/10 ---"
  mapfile -t shuffled < <(printf '%s\n' "${B1_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-hil1-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/hil1_n10" "${arm}-r${b}" "$arm" 1 \
      "enabled=true&seed=$((1000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      12 40 "$RSA_FLAGS" "sd"
  done
  cleanup_timescaledb "hil1-b${b}"
done

# -------------------- BATCH 2: Key Architectural Proofs --------------------
echo ""
echo "=== BATCH 2A: HIL-QShift (Q=0.60P, E1=E2=0.20P, q=0.90, n=8 x 4 arms) ==="
QS_ARMS=(esla bsla gated_aimd b1_fair)
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${QS_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-qshift-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/hil_qshift_n8" "${arm}-r${b}" "$arm" 1 \
      "enabled=true&seed=$((2000+b))&period_s=120&degraded_s=60&q=0.90&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      7 72 "$RSA_FLAGS" "sd"
  done
  cleanup_timescaledb "qshift-b${b}"
done

echo ""
echo "=== BATCH 2B: HIL-8b (0.80P, q=0.90, n=8 x 5 arms) ==="
H8B_ARMS=(esla bsla gated_aimd b8_th15 yield)
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${H8B_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-hil8b-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/hil8b_n8" "${arm}-r${b}" "$arm" 1 \
      "enabled=true&seed=$((3000+b))&period_s=120&degraded_s=60&q=0.90&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      12 40 "$RSA_FLAGS" "sd"
  done
  cleanup_timescaledb "hil8b-b${b}"
done

echo ""
echo "=== BATCH 2C: HIL-5 (tc netem 20% loss, 120+-30ms delay, n=8 x 4 arms) ==="
H5_ARMS=(esla gated_aimd b8_orig b1_fair)
setup_hs_netem
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${H5_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-hil5-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/hil5_netem_n8" "${arm}-r${b}" "$arm" 1 \
      "enabled=false&seed=$((4000+b))&q=1.0" \
      12 40 "$RSA_FLAGS" "sd"
  done
  cleanup_timescaledb "hil5-b${b}"
done
clear_hs_netem

echo ""
echo "=== BATCH 2D: HIL-NonCache (1x adaptive_rechunk, NO RSA-3072, DVFS=${NONCACHE_KHZ} kHz, n=8 x 4 arms) ==="
echo -n "  Setting DVFS freq: "; set_jetson_freq "$NONCACHE_KHZ"
NC_ARMS=(esla gated_aimd yield b1_fair)
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${NC_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-noncache-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/hil_noncache_n8" "${arm}-r${b}" "$arm" 1 \
      "enabled=true&seed=$((5000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      12 40 "$RC_FLAGS" "sd"
  done
  cleanup_timescaledb "noncache-b${b}"
done
echo -n "  Restoring 1479 MHz: "; restore_clock

# -------------------- BATCH 3: Complete Clean Boundary Sweep --------------------
echo ""
echo "=== BATCH 3A: HIL-2b (0.50P, q=0.50, n=8 x 5 arms) ==="
H2B_ARMS=(esla bsla gated_aimd b8_orig yield)
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${H2B_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-hil2b-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/hil2b_n8" "${arm}-r${b}" "$arm" 1 \
      "enabled=true&seed=$((6000+b))&period_s=120&degraded_s=60&q=0.50&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      7 25 "$RSA_FLAGS" "sd"
  done
  cleanup_timescaledb "hil2b-b${b}"
done

echo ""
echo "=== BATCH 3B: HIL-4 (Dead E1, n=8 x 4 arms) ==="
H4_ARMS=(esla bsla gated_aimd yield)
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${H4_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-hil4-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/hil4_dead_n8" "${arm}-r${b}" "$arm" 1 \
      "enabled=true&seed=$((7000+b))&period_s=3600&degraded_s=1800&q=0.0&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:1800" \
      12 40 "$RSA_FLAGS" "sd"
  done
  cleanup_timescaledb "hil4-b${b}"
done

echo ""
echo "=== BATCH 3C: HIL-3a (Ed25519, n=8 x 3 arms) & HIL-3b (ECDSA-P256, n=8 x 3 arms) ==="
H3_ARMS=(esla b8_orig b1_fair)
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${H3_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-hil3a-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/hil3a_ed25519_n8" "${arm}-r${b}" "$arm" 1 \
      "enabled=true&seed=$((8000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      12 40 "$ED_FLAGS" "sd"
  done
  cleanup_timescaledb "hil3a-b${b}"
done
for b in $(seq 1 8); do
  mapfile -t shuffled < <(printf '%s\n' "${H3_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-hil3b-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/hil3b_ecdsa_n8" "${arm}-r${b}" "$arm" 1 \
      "enabled=true&seed=$((8500+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      12 40 "$EC_FLAGS" "sd"
  done
  cleanup_timescaledb "hil3b-b${b}"
done

echo ""
echo "=== BATCH 3D: HIL-7 (C_cpu=2, n=12 pre-registered x 3 arms) ==="
H7_ARMS=(esla yield b1_fair)
for b in $(seq 1 12); do
  mapfile -t shuffled < <(printf '%s\n' "${H7_ARMS[@]}" | shuf --random-source=<(echo "jsa-v3-hil7-b${b}"))
  for arm in "${shuffled[@]}"; do
    run_arm "$OUT_BASE/hil7_c2_n12" "${arm}-r${b}" "$arm" 2 \
      "enabled=true&seed=$((9000+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" \
      12 40 "$RSA_FLAGS" "sd"
  done
  cleanup_timescaledb "hil7-b${b}"
done

echo ""
echo "=== BATCH 3E: Outage-Drainage (20 min: 5m q=0 -> 5m hot 0.80P -> 10m off-peak rate=4) ==="
od_dir="$OUT_BASE/outage_drain_20m"
mkdir -p "$od_dir"
od_csv="$od_dir/outage_drain_20m.csv"
od_log="$od_dir/outage_drain_20m.log"
if [[ ! -f "$od_csv" ]] || [[ $(wc -l < "$od_csv") -lt 2200 ]]; then
  fault_reset "enabled=true&seed=9901&period_s=9999&degraded_s=9999&q=0.0&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:0"
  rcsv="/tmp/v3-outage-drain-20m.csv"
  od_cmd="taskset -c 0 env GOMAXPROCS=1 ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc \
-broker-in ssl://127.0.0.1:8884 -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy eff_aimd -q-mode analytics -q-window 2500 -q-rate 40 -q-deadline 200ms \
-ccpu 1 -rcmd 0.05 -cct 0.05 -egzip 6 $RSA_FLAGS \
-ack-timeout 5s -e-ttl 15s -inflight-max 0 -cb-fail-thresh 3 -cb-open-ms 2000 \
-ewma-bias-correct -phase-align-s 0 -epoch 500ms -duration 1200s \
-cold-drain -cold-drain-thresh 0.75 -wal-max-rows 50000 -q-db-path /tmp/hil-v3-od-q.db \
$G3_GATE $G3_SLA -d2-out ${rcsv} -db /home/long/c3-hil/hil-v3-od.db -fsync=true"
  ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; rm -f ${rcsv} /home/long/c3-hil/hil-v3-od.db* /tmp/hil-v3-od-q.db*"
  ssh -o BatchMode=yes "$JETSON" "$od_cmd" > "$od_log" 2>&1 &
  gw_pid=$!
  sleep 2
  "$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy -gateway gw-test -sensor sensor-01 -rate 12 -samples 512 -interval-us 20000 -duration 298s > "$od_dir/lg-p1.log" 2>&1 || true
  fault_reset "enabled=false&seed=1&q=1.0" || true
  "$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy -gateway gw-test -sensor sensor-01 -rate 12 -samples 512 -interval-us 20000 -duration 300s > "$od_dir/lg-p2.log" 2>&1 || true
  "$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy -gateway gw-test -sensor sensor-01 -rate 4 -samples 512 -interval-us 20000 -duration 598s > "$od_dir/lg-p3.log" 2>&1 || true
  wait "$gw_pid" || true
  scp -q "${JETSON}:${rcsv}" "$od_csv"
  ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} /home/long/c3-hil/hil-v3-od.db* /tmp/hil-v3-od-q.db*"
  echo "  [DONE] outage_drain_20m | $(grep FINAL_LOCKED_AUDIT "$od_log" || echo MISSING)"
  cleanup_timescaledb "outage-drain-20m"
fi

echo ""
echo "=== BATCH 3F: Storage-Isolation Ablation (n=3 microSD+-q-db-path vs n=3 tmpfs) ==="
for b in 1 2 3; do
  run_arm "$OUT_BASE/storage_iso_n3" "esla-sd-r${b}"    "esla" 1 "enabled=true&seed=$((9500+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" 12 40 "$RSA_FLAGS" "sd"
  run_arm "$OUT_BASE/storage_iso_n3" "esla-tmpfs-r${b}" "esla" 1 "enabled=true&seed=$((9500+b))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" 12 40 "$RSA_FLAGS" "tmpfs"
done
cleanup_timescaledb "all-batches-done"

echo ""
echo "============================================================"
echo "=== ALL v3 BATCHES (1, 2, 3) COMPLETE: $(date) ==="
echo "============================================================"
