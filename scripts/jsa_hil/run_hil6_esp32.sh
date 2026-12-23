#!/usr/bin/env bash
# HIL-6 Runner: End-to-end 3 real ESP32 boards -> 2 sinks (n=6, ~1.5 h).
# Verifies all 3 ESP32 MQTT topics are actively publishing on Jetson :1886 before running.
set -euo pipefail

JETSON="${JETSON:-root@100.80.1.14}"
GW_BIN="${GW_BIN:-/usr/local/bin/gatewayingest-jsa}"
CA_CRT="${CA_CRT:-/home/long/c3-hil/certs/ca.crt}"
BROKER_IN="${BROKER_IN:-ssl://127.0.0.1:8883}"
BROKER_OUT="${BROKER_OUT:-ssl://100.72.161.110:18883}"
OUT_DIR="${OUT_DIR:-results_jsa_2026_12/hil/hil6_esp32}"
WARMUP_S="${WARMUP_S:-60}"
DUR_S="${DUR_S:-240}"
PHASE_ALIGN_S="${PHASE_ALIGN_S:-120}"
MIN_EPOCHS="${MIN_EPOCHS:-500}"
N_HIL6="${N_HIL6:-6}"
DRY_RUN="${DRY_RUN:-0}"

TEGRA_REMOTE_PID=""
cleanup() {
  if [[ -n "$TEGRA_REMOTE_PID" ]]; then
    ssh -o BatchMode=yes "$JETSON" "kill $TEGRA_REMOTE_PID 2>/dev/null || true" || true
  fi
  ssh -o BatchMode=yes "$JETSON" "pkill -f 'gatewayingest-jsa' 2>/dev/null || true" || true
}
trap cleanup EXIT INT TERM

echo "=== HIL-6 PRE-CHECK: verifying 3 live ESP32 topics on $JETSON:1886 ==="
if [[ "$DRY_RUN" != "1" ]]; then
  FOUND=$(ssh -o BatchMode=yes "$JETSON" '
    timeout 6 mosquitto_sub -h 127.0.0.1 -p 1886 -t "gateways/gw-test/telemetry/#" -v 2>/dev/null | \
    awk "{print \$1}" | sort -u | tr "\n" " "
  ')
  echo "Detected topics: $FOUND"
  for dev in esp32cam-01 esp32d-01 esp32s3-01; do
    if [[ "$FOUND" != *"$dev"* ]]; then
      echo "[ERROR] Missing live telemetry from $dev — plug in all 3 ESP32 boards first!"
      exit 1
    fi
  done
  echo "[OK] All 3 ESP32 boards live."
fi

mkdir -p "$OUT_DIR"
is_complete_csv() {
  local f="$1"
  [[ -s "$f" ]] || return 1
  local n
  n=$(wc -l < "$f" | tr -d ' ')
  (( n >= MIN_EPOCHS )) || return 1
  head -n 1 "$f" | grep -q "e1_crt" || return 1
  return 0
}

for rep in $(seq 1 "$N_HIL6"); do
  ARMS=$(python3 - "$((600 + rep))" yield fair aimd_static <<'PY'
import random, sys
a = sys.argv[2:]
random.Random(int(sys.argv[1])).shuffle(a)
print(" ".join(a))
PY
)
  for arm in $ARMS; do
    csv="$OUT_DIR/${arm}-r${rep}.csv"
    jlog="$OUT_DIR/${arm}-r${rep}.json"
    tlog_remote="/tmp/tegrastats-hil6-${arm}-r${rep}.log"
    tlog_local="$OUT_DIR/tegrastats-${arm}-r${rep}.log"
    rcsv="/tmp/hil6-${arm}-r${rep}.csv"

    if is_complete_csv "$csv"; then
      echo "[SKIP] hil6 $arm r$rep (already complete)"
      continue
    fi
    total_s=$(( WARMUP_S + DUR_S + 15 ))
    extra=""
    [[ "$arm" == "aimd_static" ]] && extra="-aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 1"
    cmd="taskset -c 0 ${GW_BIN} -d2-mode -backend-topic -gateway gw-test -sinks 2 -policy ${arm} -sign-alg rsa3072 -phase-align-s ${PHASE_ALIGN_S} -ewma-bias-correct -epoch 500ms -duration ${total_s}s -ca ${CA_CRT} -broker-in ${BROKER_IN} -broker-out ${BROKER_OUT} -d2-out ${rcsv} -db /tmp/hil6-${arm}-r${rep}.db ${extra}"
    echo "[RUN ] hil6 $arm r$rep"
    if [[ "$DRY_RUN" == "1" ]]; then
      echo "       DRY: ssh $JETSON \"$cmd\""
      continue
    fi
    ssh -o BatchMode=yes "$JETSON" "rm -f $rcsv $tlog_remote; nohup tegrastats --interval 1000 --logfile $tlog_remote >/dev/null 2>&1 & echo \$! > /tmp/tegra.pid"
    TEGRA_REMOTE_PID=$(ssh -o BatchMode=yes "$JETSON" "cat /tmp/tegra.pid 2>/dev/null || true")
    ssh -o BatchMode=yes "$JETSON" "$cmd" > "$jlog" 2>&1 || echo "[WARN] hil6 $arm r$rep nonzero exit"
    ssh -o BatchMode=yes "$JETSON" "kill $TEGRA_REMOTE_PID 2>/dev/null || true; rm -f /tmp/tegra.pid" || true
    TEGRA_REMOTE_PID=""
    scp -q "$JETSON:$rcsv" "$csv" 2>/dev/null || true
    scp -q "$JETSON:$tlog_remote" "$tlog_local" 2>/dev/null || true
    ssh -o BatchMode=yes "$JETSON" "rm -f $rcsv $tlog_remote" || true
  done
done
echo "=== HIL-6 DONE: $(date -Is) ==="
