#!/usr/bin/env bash
# Batch 1 HIL Runner (NO ESP32 needed; ~6.5 h):
#   HIL-4 (dead-sink E1 from t=0, n=6) -> HIL-3 (crypto sign-alg, n=6) -> HIL-7 (C_cpu=2 TOST, n=12)
# Safety gates:
#   - Aborts if any live ESP32 topic is detected on Jetson Mosquitto :1886
#   - Uses exact calibrated flags from pilot_d2_day2_run.sh / run_hil6_esp32.sh
#   - HIL-7 passes BOTH taskset -c 2,3 env GOMAXPROCS=2 AND -ccpu 2 (P = 1.90)
#   - Deletes SQLite WAL/DB files before & after every run
#   - Automatic RESUME (skips completed valid CSVs containing >= MIN_EPOCHS rows & e1_crt)
#   - Clean trap stops lg-x86, gatewayingest-jsa, tegrastats, and resets HomeServer fault injector
set -euo pipefail

JETSON="${JETSON:-root@100.80.1.14}"
JETSON_IP="${JETSON_IP:-100.80.1.14}"
BACKEND_HTTP="${BACKEND_HTTP:-http://100.72.161.110:18081}"
GW_BIN="${GW_BIN:-/usr/local/bin/gatewayingest-jsa}"
LG_BIN="${LG_BIN:-/tmp/lg-x86}"
LG_CA="${LG_CA:-/tmp/jetson-ca.crt}"
CA_CRT="${CA_CRT:-/home/long/c3-hil/certs/ca.crt}"
MQTT_USER="${MQTT_USER:-gateway}"
MQTT_PASS="${MQTT_PASS:-gateway}"
BROKER_IN="${BROKER_IN:-ssl://127.0.0.1:8883}"
BROKER_OUT="${BROKER_OUT:-ssl://100.72.161.110:18883}"
OUT_BASE="${OUT_BASE:-results_jsa_2026_12/hil}"

WARMUP_S="${WARMUP_S:-60}"
DUR_S="${DUR_S:-240}"
PHASE_ALIGN_S="${PHASE_ALIGN_S:-0}"
RATE_T="${RATE_T:-12}"
SAMPLES="${SAMPLES:-512}"
INTERVAL_US="${INTERVAL_US:-20000}"
Q_RATE="${Q_RATE:-40}"
Q_WINDOW="${Q_WINDOW:-2500}"
Q_DEADLINE="${Q_DEADLINE:-200ms}"
EGZIP="${EGZIP:-6}"
ERSA_BITS="${ERSA_BITS:-3072}"
ACK_TIMEOUT="${ACK_TIMEOUT:-5s}"
E_TTL="${E_TTL:-15s}"
CB_THRESH="${CB_THRESH:-3}"
CB_OPEN_MS="${CB_OPEN_MS:-2000}"
MIN_EPOCHS="${MIN_EPOCHS:-500}"
DRY_RUN="${DRY_RUN:-0}"

TEGRA_REMOTE_PID=""
LG_PID=""

fault_reset() {
  local qs="$1"
  [[ "$DRY_RUN" == "1" ]] && { echo "       DRY: fault_reset $qs"; return 0; }
  for attempt in 1 2 3; do
    if curl -sf --max-time 10 -X POST "${BACKEND_HTTP}/internal/fault-reset?${qs}" >/dev/null 2>&1; then
      return 0
    fi
    if ssh -o BatchMode=yes -o ConnectTimeout=8 "$JETSON" \
      "python3 -c \"import urllib.request; req=urllib.request.Request('${BACKEND_HTTP}/internal/fault-reset?${qs}', method='POST'); urllib.request.urlopen(req, timeout=10).read()\"" >/dev/null 2>&1; then
      return 0
    fi
    echo "[WARN] fault_reset attempt $attempt failed, retrying..." >&2
    sleep 2
  done
  echo "[ERR] fault_reset failed after 3 attempts" >&2
  return 1
}

cleanup() {
  if [[ -n "$LG_PID" ]]; then
    kill "$LG_PID" 2>/dev/null || true
    wait "$LG_PID" 2>/dev/null || true
    LG_PID=""
  fi
  if [[ "$DRY_RUN" != "1" ]]; then
    pkill -f "[l]g-x86" 2>/dev/null || true
    if [[ -n "$TEGRA_REMOTE_PID" ]]; then
      ssh -o BatchMode=yes -o ConnectTimeout=6 "$JETSON" "kill $TEGRA_REMOTE_PID 2>/dev/null || true; rm -f /tmp/tegra.pid" >/dev/null 2>&1 || true
      TEGRA_REMOTE_PID=""
    fi
    ssh -o BatchMode=yes -o ConnectTimeout=6 "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true" >/dev/null 2>&1 || true
    fault_reset "enabled=false&seed=1&q=1.0" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT INT TERM

is_complete_csv() {
  local f="$1"
  local min_crt="${2:-1500}"
  local min_ts="${3:-0}"
  [[ -s "$f" ]] || return 1
  local n
  n=$(wc -l < "$f" | tr -d ' ')
  (( n >= 100 )) || return 1
  head -n 1 "$f" | grep -q "e1_crt" || return 1
  python3 - "$f" "$min_crt" "$min_ts" <<'PY'
import csv, sys
path, min_crt, min_ts = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
with open(path) as fh:
    rows = list(csv.DictReader(fh))
if not rows:
    sys.exit(1)
last = rows[-1]
e1c = int(float(last["e1_crt"])) if last.get("e1_crt") else 0
tmax = float(last["t_s"]) if last.get("t_s") else 0.0
if min_crt > 0 and e1c < min_crt:
    sys.exit(1)
if min_ts > 0 and tmax < min_ts:
    sys.exit(1)
PY
}

precheck_no_esp32() {
  [[ "$DRY_RUN" == "1" ]] && return 0
  if [[ ! -x "$LG_BIN" ]]; then
    echo "[ERROR] Missing executable $LG_BIN (build from CLOUD-3-GATEWAY/src/cmd/loadgen)"
    exit 1
  fi
  if [[ ! -s "$LG_CA" ]]; then
    echo "[INFO] Fetching CA cert to $LG_CA"
    scp -q "$JETSON:$CA_CRT" "$LG_CA"
  fi
  echo "=== PRE-CHECK: verifying NO live ESP32 traffic on $JETSON:1886 ==="
  local found
  found=$(ssh -o BatchMode=yes -o ConnectTimeout=8 "$JETSON" \
    'timeout 5 mosquitto_sub -h 127.0.0.1 -p 1886 -t "gateways/gw-test/telemetry/#" -v 2>/dev/null | awk "{print \$1}" | sort -u | tr "\n" " "' || true)
  if [[ -n "${found// }" ]]; then
    echo "[ERROR] Detected live ESP32 traffic on :1886: $found"
    echo "[ERROR] Unplug/isolate all 3 ESP32 boards before running Batch 1!"
    exit 1
  fi
  echo "[OK] No live ESP32 traffic detected on :1886."
}

randomize_arms() {
  local seed="$1"; shift
  python3 - "$seed" "$@" <<'PY'
import random, sys
seed = int(sys.argv[1])
arms = sys.argv[2:]
random.Random(seed).shuffle(arms)
print(" ".join(arms))
PY
}

run_one() {
  local exp_id="$1" out_dir="$2" arm="$3" rep="$4" cpuset="$5" ccpu="$6" sign_alg="$7" fault_qs="$8" extra_flags="$9"
  mkdir -p "$out_dir"
  local csv="$out_dir/${arm}-r${rep}.csv"
  local jlog="$out_dir/${arm}-r${rep}.json"
  local lglog="$out_dir/lg-${arm}-r${rep}.log"
  local tlog_remote="/tmp/tegrastats-${exp_id}-${arm}-r${rep}.log"
  local tlog_local="$out_dir/tegrastats-${arm}-r${rep}.log"
  local rcsv="/tmp/${exp_id}-${arm}-r${rep}.csv"
  local rdb="/tmp/${exp_id}-${arm}-r${rep}.db"

  local total_s=$(( WARMUP_S + DUR_S ))
  local min_crt=1500
  local min_ts=$(( total_s - 15 ))
  (( total_s < 180 )) && min_crt=0
  (( min_ts < 0 )) && min_ts=0
  if is_complete_csv "$csv" "$min_crt" "$min_ts"; then
    echo "[SKIP] $exp_id $arm r$rep (already complete: $csv)"
    return 0
  fi

  local aligned_s=$total_s
  if (( PHASE_ALIGN_S > 0 && total_s % PHASE_ALIGN_S != 0 )); then
    aligned_s=$(( ((total_s + PHASE_ALIGN_S - 1) / PHASE_ALIGN_S) * PHASE_ALIGN_S ))
  fi
  local lg_s=$(( aligned_s - 2 ))
  (( lg_s < 10 )) && lg_s=$aligned_s
  local gomax=1
  [[ "$ccpu" == "2" ]] && gomax=2

  local cmd="taskset -c ${cpuset} env GOMAXPROCS=${gomax} ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc \
-broker-in ${BROKER_IN} -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy ${arm} -q-mode analytics -q-window ${Q_WINDOW} -q-rate ${Q_RATE} -q-deadline ${Q_DEADLINE} \
-ccpu ${ccpu} -rcmd 0.05 -cct 0.05 -egzip ${EGZIP} -esign -ersa -ersa-bits ${ERSA_BITS} -sign-alg ${sign_alg} \
-ack-timeout ${ACK_TIMEOUT} -e-ttl ${E_TTL} -inflight-max 0 -cb-fail-thresh ${CB_THRESH} -cb-open-ms ${CB_OPEN_MS} \
-ewma-bias-correct -phase-align-s ${PHASE_ALIGN_S} -epoch 500ms -duration ${total_s}s \
-d2-out ${rcsv} -db ${rdb} -fsync=true ${extra_flags}"

  echo "[$(date +%H:%M:%S)] [RUN ] $exp_id $arm r$rep (cpuset=$cpuset ccpu=$ccpu sign=$sign_alg dur=${WARMUP_S}+${DUR_S}s)"
  if [[ "$DRY_RUN" == "1" ]]; then
    echo "       DRY fault_reset: $fault_qs"
    echo "       DRY gw: ssh $JETSON \"$cmd\""
    echo "       DRY lg: $LG_BIN -broker ssl://${JETSON_IP}:8883 -ca $LG_CA -noisy -gateway gw-test -sensor sensor-01 -rate $RATE_T -samples $SAMPLES -interval-us $INTERVAL_US -duration ${lg_s}s"
    return 0
  fi

  local attempt
  for attempt in 1 2; do
    fault_reset "$fault_qs"
    ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; rm -f ${rcsv} ${rdb}* ${tlog_remote}; nohup tegrastats --interval 1000 --logfile ${tlog_remote} >/dev/null 2>&1 & echo \$! > /tmp/tegra.pid"
    TEGRA_REMOTE_PID=$(ssh -o BatchMode=yes "$JETSON" "cat /tmp/tegra.pid 2>/dev/null || true")

    local rc=0
    ssh -o BatchMode=yes "$JETSON" "$cmd" > "$jlog" 2>&1 &
    local gw_ssh_pid=$!
    sleep 2
    "$LG_BIN" -broker "ssl://${JETSON_IP}:8883" -ca "$LG_CA" -noisy \
      -gateway gw-test -sensor sensor-01 -rate "$RATE_T" -samples "$SAMPLES" -interval-us "$INTERVAL_US" \
      -duration "${lg_s}s" > "$lglog" 2>&1 &
    LG_PID=$!

    wait "$gw_ssh_pid" || rc=$?
    wait "$LG_PID" 2>/dev/null || true
    LG_PID=""

    ssh -o BatchMode=yes "$JETSON" "kill $TEGRA_REMOTE_PID 2>/dev/null || true; rm -f /tmp/tegra.pid" || true
    TEGRA_REMOTE_PID=""

    scp -q "$JETSON:$rcsv" "$csv" 2>/dev/null || true
    scp -q "$JETSON:$tlog_remote" "$tlog_local" 2>/dev/null || true
    ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${rdb}* ${tlog_remote}" || true

    if (( rc != 0 )); then
      echo "[WARN] $exp_id $arm r$rep attempt=$attempt exited rc=$rc (check $jlog / $lglog)"
    fi
    if is_complete_csv "$csv" "$min_crt" "$min_ts"; then
      echo "[$(date +%H:%M:%S)] [DONE] $exp_id $arm r$rep -> $csv ($(wc -l < "$csv" 2>/dev/null || echo 0) lines)"
      return 0
    fi
    echo "[WARN] $exp_id $arm r$rep attempt=$attempt failed completeness check (min_crt=$min_crt min_ts=$min_ts); removing $csv"
    rm -f "$csv"
  done
  echo "[ERR ] $exp_id $arm r$rep FAILED after 2 attempts"
}

precheck_no_esp32
echo "=== BATCH 1 START: $(date -Is) (dur=${WARMUP_S}+${DUR_S}s, rate_T=$RATE_T, samples=$SAMPLES, q_rate=$Q_RATE) ==="

# HIL-4: Dead-sink-from-start (E1: q=0.00 static for entire run, E2: q=1.00 always healthy)
# Uses period_s=3600, degraded_s=1800, phase_map=gw-test-s1:0,gw-test-s2:1800 so:
#   - gw-test-s1 stays in degraded window [0, 1800s) with q=0.00 (100% NACK)
#   - gw-test-s2 stays in healthy  window [1800s, 3600s) (100% ACK)
for rep in $(seq 1 "${N_HIL4:-6}"); do
  echo "--- HIL-4 block rep=$rep ---"
  fqs="enabled=true&seed=${rep}&period_s=3600&degraded_s=1800&q=0.0&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:1800"
  for arm in $(randomize_arms $((400 + rep)) yield yield_old aimd_static); do
    extra=""
    [[ "$arm" == "aimd_static" ]] && extra="-aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 1"
    run_one "hil4" "$OUT_BASE/hil4_dead_sink" "$arm" "$rep" "0" "1" "rsa3072" "$fqs" "$extra"
  done
done

# HIL-3: Crypto attestation cost sweep (ed25519 & ecdsa-p256; rsa3072 covered in HIL-1)
for alg in ed25519 ecdsa-p256; do
  for rep in $(seq 1 "${N_HIL3:-6}"); do
    echo "--- HIL-3 ($alg) block rep=$rep ---"
    fqs="enabled=true&seed=${rep}&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"
    for arm in $(randomize_arms $((300 + rep)) yield fair aimd_static); do
      extra=""
      [[ "$arm" == "aimd_static" ]] && extra="-aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 1"
      run_one "hil3_${alg}" "$OUT_BASE/hil3_crypto/${alg}" "$arm" "$rep" "0" "1" "$alg" "$fqs" "$extra"
    done
  done
done

# HIL-7: Multi-sink 2-core TOST equivalence (n=12, taskset -c 2,3 GOMAXPROCS=2 AND -ccpu 2)
for rep in $(seq 1 "${N_HIL7:-12}"); do
  echo "--- HIL-7 (C_cpu=2) block rep=$rep ---"
  fqs="enabled=true&seed=${rep}&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"
  for arm in $(randomize_arms $((700 + rep)) yield fair); do
    run_one "hil7" "$OUT_BASE/hil7_c2_tost" "$arm" "$rep" "2,3" "2" "rsa3072" "$fqs" ""
  done
done

fault_reset "enabled=false&seed=1&q=1.0" || true
echo "=== BATCH 1 DONE: $(date -Is) ==="
