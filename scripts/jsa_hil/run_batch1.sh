#!/usr/bin/env bash
# Batch 1 HIL Runner (no ESP32 needed, ~6.5 h):
#   HIL-4 (dead-sink-from-start, n=6) -> HIL-3 (crypto sign-alg, n=6) -> HIL-7 (C_cpu=2, n=12 TOST)
# Features: paired randomized block order, automatic RESUME (skips completed valid CSVs),
#           concurrent tegrastats logging, clean trap shutdown on Ctrl+C/EXIT.
set -euo pipefail

JETSON="${JETSON:-root@100.80.1.14}"
GW_BIN="${GW_BIN:-/usr/local/bin/gatewayingest-jsa}"
CA_CRT="${CA_CRT:-/home/long/c3-hil/certs/ca.crt}"
MQTT_USER="${MQTT_USER:-gateway}"
MQTT_PASS="${MQTT_PASS:-gateway}"
BROKER_IN="${BROKER_IN:-ssl://127.0.0.1:8883}"
BROKER_OUT="${BROKER_OUT:-ssl://100.72.161.110:18883}"
OUT_BASE="${OUT_BASE:-results_jsa_2026_12/hil}"
WARMUP_S="${WARMUP_S:-60}"
DUR_S="${DUR_S:-240}"
PHASE_ALIGN_S="${PHASE_ALIGN_S:-120}"
MIN_EPOCHS="${MIN_EPOCHS:-500}"   # >= (60+240)/0.5 = 600 expected; threshold avoids re-running minor drift
DRY_RUN="${DRY_RUN:-0}"

TEGRA_REMOTE_PID=""
cleanup() {
  if [[ -n "$TEGRA_REMOTE_PID" ]]; then
    ssh -o BatchMode=yes "$JETSON" "kill $TEGRA_REMOTE_PID 2>/dev/null || true" || true
  fi
  ssh -o BatchMode=yes "$JETSON" "pkill -f 'gatewayingest-jsa' 2>/dev/null || true" || true
}
trap cleanup EXIT INT TERM

is_complete_csv() {
  local f="$1"
  [[ -s "$f" ]] || return 1
  local n
  n=$(wc -l < "$f" | tr -d ' ')
  (( n >= MIN_EPOCHS )) || return 1
  head -n 1 "$f" | grep -q "e1_crt" || return 1
  return 0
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
  local exp_id="$1" out_dir="$2" arm="$3" rep="$4" cpuset="$5" sign_alg="$6" extra_flags="$7"
  mkdir -p "$out_dir"
  local csv="$out_dir/${arm}-r${rep}.csv"
  local jlog="$out_dir/${arm}-r${rep}.json"
  local tlog_remote="/tmp/tegrastats-${exp_id}-${arm}-r${rep}.log"
  local tlog_local="$out_dir/tegrastats-${arm}-r${rep}.log"
  local rcsv="/tmp/${exp_id}-${arm}-r${rep}.csv"

  if is_complete_csv "$csv"; then
    echo "[SKIP] $exp_id $arm r$rep (already complete: $csv)"
    return 0
  fi

  local total_s=$(( WARMUP_S + DUR_S + 15 ))
  local cmd="taskset -c ${cpuset} ${GW_BIN} -d2-mode -sinks 2 -policy ${arm} -sign-alg ${sign_alg} -phase-align-s ${PHASE_ALIGN_S} -ewma-bias-correct -epoch 500ms -duration ${total_s}s -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} -broker-in ${BROKER_IN} -broker-out ${BROKER_OUT} -d2-out ${rcsv} -db /tmp/${exp_id}-${arm}-r${rep}.db ${extra_flags}"

  echo "[RUN ] $exp_id $arm r$rep (cpuset=$cpuset sign=$sign_alg dur=${WARMUP_S}+${DUR_S}s)"
  if [[ "$DRY_RUN" == "1" ]]; then
    echo "       DRY: ssh $JETSON \"$cmd\""
    return 0
  fi

  ssh -o BatchMode=yes "$JETSON" "rm -f $rcsv $tlog_remote; nohup tegrastats --interval 1000 --logfile $tlog_remote >/dev/null 2>&1 & echo \$! > /tmp/tegra.pid"
  TEGRA_REMOTE_PID=$(ssh -o BatchMode=yes "$JETSON" "cat /tmp/tegra.pid 2>/dev/null || true")
  local rc=0
  ssh -o BatchMode=yes "$JETSON" "$cmd" > "$jlog" 2>&1 || rc=$?
  ssh -o BatchMode=yes "$JETSON" "kill $TEGRA_REMOTE_PID 2>/dev/null || true; rm -f /tmp/tegra.pid" || true
  TEGRA_REMOTE_PID=""

  scp -q "$JETSON:$rcsv" "$csv" 2>/dev/null || true
  scp -q "$JETSON:$tlog_remote" "$tlog_local" 2>/dev/null || true
  ssh -o BatchMode=yes "$JETSON" "rm -f $rcsv $tlog_remote" || true

  if (( rc != 0 )); then
    echo "[WARN] $exp_id $arm r$rep exited rc=$rc (check $jlog)"
  fi
}

echo "=== BATCH 1 START: $(date -Is) ==="

# HIL-4: Dead-sink-from-start (n=6, C_cpu=1)
for rep in $(seq 1 "${N_HIL4:-6}"); do
  for arm in $(randomize_arms $((400 + rep)) yield yield_old aimd_static); do
    run_one "hil4" "$OUT_BASE/hil4_dead_sink" "$arm" "$rep" "0" "rsa3072" "-aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 1"
  done
done

# HIL-3: Crypto attestation cost sweep (n=6, ed25519 & ecdsa-p256; rsa3072 in HIL-1)
for alg in ed25519 ecdsa-p256; do
  for rep in $(seq 1 "${N_HIL3:-6}"); do
    for arm in $(randomize_arms $((300 + rep)) yield fair aimd_static); do
      run_one "hil3_${alg}" "$OUT_BASE/hil3_crypto/${alg}" "$arm" "$rep" "0" "$alg" "-aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 1"
    done
  done
done

# HIL-7: Multi-sink 2-core TOST equivalence (n=12, taskset -c 2,3 avoiding CPU 0)
for rep in $(seq 1 "${N_HIL7:-12}"); do
  for arm in $(randomize_arms $((700 + rep)) yield fair); do
    run_one "hil7" "$OUT_BASE/hil7_c2_tost" "$arm" "$rep" "2,3" "rsa3072" ""
  done
done

echo "=== BATCH 1 DONE: $(date -Is) ==="
