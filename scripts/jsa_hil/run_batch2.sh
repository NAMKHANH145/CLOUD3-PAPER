#!/usr/bin/env bash
# Batch 2 HIL Runner (no ESP32 needed, ~13–14 h):
#   HIL-1 (core 9-arm, N_BLOCKS=8..10) -> HIL-2 (envelope sweep, n=6) -> HIL-5 (HomeServer tc netem, n=6)
# Features: paired randomized block order, automatic RESUME, HomeServer tc safety trap (matches TCP sport 18883 -> Jetson ONLY).
set -euo pipefail

JETSON="${JETSON:-root@100.80.1.14}"
JETSON_IP="${JETSON_IP:-100.80.1.14}"
HOMESERVER="${HOMESERVER:-root@100.72.161.110}"
HS_IFACE="${HS_IFACE:-tailscale0}"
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
MIN_EPOCHS="${MIN_EPOCHS:-500}"
N_BLOCKS="${N_BLOCKS:-8}"      # override: N_BLOCKS=10 bash scripts/jsa_hil/run_batch2.sh
DRY_RUN="${DRY_RUN:-0}"

TEGRA_REMOTE_PID=""
cleanup() {
  if [[ -n "$TEGRA_REMOTE_PID" ]]; then
    ssh -o BatchMode=yes "$JETSON" "kill $TEGRA_REMOTE_PID 2>/dev/null || true" || true
  fi
  ssh -o BatchMode=yes "$JETSON" "pkill -f 'gatewayingest-jsa' 2>/dev/null || true" || true
  ssh -o BatchMode=yes "$HOMESERVER" "tc qdisc del dev $HS_IFACE root 2>/dev/null || true" || true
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

setup_hs_netem() {
  local profile="$1"   # moderate | severe
  local netem_args="delay 40ms 15ms distribution normal loss 5%"
  if [[ "$profile" == "severe" ]]; then
    netem_args="delay 120ms 30ms distribution normal loss 20% reorder 5% 50%"
  fi
  if [[ "$DRY_RUN" == "1" ]]; then
    echo "       DRY: setup_hs_netem $profile on $HOMESERVER ($HS_IFACE -> $JETSON_IP:18883 TCP)"
    return 0
  fi
  ssh -o BatchMode=yes "$HOMESERVER" "
    set -e
    tc qdisc del dev $HS_IFACE root 2>/dev/null || true
    tc qdisc add dev $HS_IFACE root handle 1: prio bands 3 priomap 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
    tc qdisc add dev $HS_IFACE parent 1:3 handle 30: netem $netem_args
    tc filter add dev $HS_IFACE parent 1: protocol ip prio 1 u32 \
      match ip protocol 6 0xff \
      match ip dst ${JETSON_IP}/32 \
      match ip sport 18883 0xffff \
      flowid 1:3
  "
}

clear_hs_netem() {
  [[ "$DRY_RUN" == "1" ]] && return 0
  ssh -o BatchMode=yes "$HOMESERVER" "tc qdisc del dev $HS_IFACE root 2>/dev/null || true" || true
}

run_one() {
  local exp_id="$1" out_dir="$2" arm="$3" rep="$4" extra_flags="$5"
  local policy="$arm"
  if [[ "$arm" == "aimd_rate" ]]; then
    policy="aimd_static"
    extra_flags="$extra_flags -aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 2"
  elif [[ "$arm" == "aimd_static" ]]; then
    extra_flags="$extra_flags -aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 1"
  elif [[ "$arm" == "exp_backoff" ]]; then
    extra_flags="$extra_flags -exp-backoff-base 500ms -exp-backoff-max 8s"
  fi

  mkdir -p "$out_dir"
  local csv="$out_dir/${arm}-r${rep}.csv"
  local jlog="$out_dir/${arm}-r${rep}.json"
  local tlog_remote="/tmp/tegrastats-${exp_id}-${arm}-r${rep}.log"
  local tlog_local="$out_dir/tegrastats-${arm}-r${rep}.log"
  local rcsv="/tmp/${exp_id}-${arm}-r${rep}.csv"

  if is_complete_csv "$csv"; then
    echo "[SKIP] $exp_id $arm r$rep (already complete)"
    return 0
  fi

  local total_s=$(( WARMUP_S + DUR_S + 15 ))
  local cmd="taskset -c 0 ${GW_BIN} -d2-mode -sinks 2 -policy ${policy} -sign-alg rsa3072 -phase-align-s ${PHASE_ALIGN_S} -ewma-bias-correct -epoch 500ms -duration ${total_s}s -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} -broker-in ${BROKER_IN} -broker-out ${BROKER_OUT} -d2-out ${rcsv} -db /tmp/${exp_id}-${arm}-r${rep}.db ${extra_flags}"

  echo "[RUN ] $exp_id $arm r$rep"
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
  (( rc != 0 )) && echo "[WARN] $exp_id $arm r$rep exited rc=$rc"
}

echo "=== BATCH 2 START: $(date -Is) (N_BLOCKS=$N_BLOCKS) ==="

# HIL-1: Core 9-arm multi-sink comparison (q=0.40, 120s aligned)
for rep in $(seq 1 "$N_BLOCKS"); do
  for arm in $(randomize_arms $((100 + rep)) yield fair offered_rate b2_qhat static_tuned equal_cb_fixed aimd_static aimd_rate exp_backoff); do
    run_one "hil1" "$OUT_BASE/hil1_core" "$arm" "$rep" ""
  done
done

# HIL-2: Operating-envelope sweep (both q!=0.40 and 2nd load level)
for cell in "080P_q70" "050P_q50" "080P_q20"; do
  for rep in $(seq 1 "${N_HIL2:-6}"); do
    for arm in $(randomize_arms $((200 + rep)) yield equal_cb_fixed aimd_static fair); do
      run_one "hil2_${cell}" "$OUT_BASE/hil2_envelope/${cell}" "$arm" "$rep" ""
    done
  done
done

# HIL-5: HomeServer tc netem (requires iproute-tc installed on HomeServer)
setup_hs_netem "${NETEM_PROFILE:-moderate}"
for rep in $(seq 1 "${N_HIL5:-6}"); do
  for arm in $(randomize_arms $((500 + rep)) yield equal_cb_fixed aimd_static exp_backoff); do
    run_one "hil5" "$OUT_BASE/hil5_netem" "$arm" "$rep" ""
  done
done
clear_hs_netem

echo "=== BATCH 2 DONE: $(date -Is) ==="
