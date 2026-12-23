#!/usr/bin/env bash
# HIL-6 Runner: End-to-end 3 real ESP32 boards -> 2 sinks (n=6 blocks, ~1.5 h).
# Uses the exact calibrated flags from pilot_d2_day2_run.sh + backend fault_reset + -backend-topic.
set -euo pipefail

JETSON="${JETSON:-root@100.80.1.14}"
GW_BIN="${GW_BIN:-/usr/local/bin/gatewayingest-jsa}"
BACKEND_HTTP="${BACKEND_HTTP:-http://100.72.161.110:18081}"
CA_CRT="${CA_CRT:-/home/long/c3-hil/certs/ca.crt}"
MQTT_USER="${MQTT_USER:-gateway}"
MQTT_PASS="${MQTT_PASS:-gateway}"
BROKER_IN="${BROKER_IN:-ssl://127.0.0.1:8883}"
BROKER_OUT="${BROKER_OUT:-ssl://100.72.161.110:18883}"
OUT_DIR="${OUT_DIR:-results_jsa_2026_12/hil/hil6_esp32}"
WARMUP_S="${WARMUP_S:-60}"
DUR_S="${DUR_S:-240}"
Q_DEG="${Q_DEG:-0.40}"
Q_RATE="${Q_RATE:-40}"
Q_WINDOW="${Q_WINDOW:-2500}"
EGZIP="${EGZIP:-6}"
ERSA_BITS="${ERSA_BITS:-3072}"
ACK_TIMEOUT="${ACK_TIMEOUT:-5s}"
E_TTL="${E_TTL:-15s}"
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

fault_reset() {
  local qs="$1"
  for attempt in 1 2 3; do
    if curl -sf --max-time 10 -X POST "${BACKEND_HTTP}/internal/fault-reset?${qs}" >/dev/null 2>&1; then
      return 0
    fi
    if ssh -o BatchMode=yes -o ConnectTimeout=8 "$JETSON" "python3 -c \"import urllib.request; req=urllib.request.Request('${BACKEND_HTTP}/internal/fault-reset?${qs}', method='POST'); urllib.request.urlopen(req, timeout=10).read()\"" >/dev/null 2>&1; then
      return 0
    fi
    echo "[WARN] fault_reset attempt $attempt failed, retrying..." >&2
    sleep 2
  done
  echo "[ERR] fault_reset failed after 3 attempts" >&2
  return 1
}

echo "=== HIL-6 PRE-CHECK: verifying 3 live ESP32 topics on $JETSON:1886 ==="
if [[ "$DRY_RUN" != "1" ]]; then
  FOUND=$(ssh -o BatchMode=yes "$JETSON" '
    timeout 6 mosquitto_sub -h 127.0.0.1 -p 1886 -t "gateways/gw-test/telemetry/#" -v 2>/dev/null | \
    awk "{print \$1}" | sort -u | tr "\n" " "
  ')
  echo "Detected topics: $FOUND"
  for dev in esp32cam-01 esp32d-01 esp32s3-01; do
    if [[ "$FOUND" != *"$dev"* ]]; then
      echo "[ERROR] Missing live telemetry from $dev — aborting HIL-6!"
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

echo "=== HIL-6 START: $(date -Is) (N_HIL6=$N_HIL6, q=$Q_DEG, dur=${WARMUP_S}+${DUR_S}s) ==="
for rep in $(seq 1 "$N_HIL6"); do
  ARMS=$(python3 - "$((600 + rep))" yield fair aimd_static <<'PY'
import random, sys
a = sys.argv[2:]
random.Random(int(sys.argv[1])).shuffle(a)
print(" ".join(a))
PY
)
  echo "--- Block rep=$rep order=($ARMS) ---"
  for arm in $ARMS; do
    csv="$OUT_DIR/${arm}-r${rep}.csv"
    jlog="$OUT_DIR/${arm}-r${rep}.json"
    tlog_remote="/tmp/tegrastats-hil6-${arm}-r${rep}.log"
    tlog_local="$OUT_DIR/tegrastats-${arm}-r${rep}.log"
    rcsv="/tmp/hil6-${arm}-r${rep}.csv"
    rdb="/tmp/hil6-${arm}-r${rep}.db"

    if is_complete_csv "$csv"; then
      echo "[SKIP] hil6 $arm r$rep (already complete)"
      continue
    fi
    total_s=$(( WARMUP_S + DUR_S ))
    extra=""
    [[ "$arm" == "aimd_static" ]] && extra="-aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 1"
    cmd="taskset -c 0 env GOMAXPROCS=1 ${GW_BIN} -d2-mode -backend-topic -sinks 2 -credit-t-wal -wc -broker-in ${BROKER_IN} -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} -gateway gw-test -policy ${arm} -q-mode analytics -q-window ${Q_WINDOW} -q-rate ${Q_RATE} -q-deadline 200ms -ccpu 1 -rcmd 0.05 -cct 0.05 -egzip ${EGZIP} -esign -ersa -ersa-bits ${ERSA_BITS} -sign-alg rsa3072 -ack-timeout ${ACK_TIMEOUT} -e-ttl ${E_TTL} -inflight-max 0 -ewma-bias-correct -phase-align-s ${PHASE_ALIGN_S} -epoch 500ms -duration ${total_s}s -d2-out ${rcsv} -db ${rdb} -fsync=true ${extra}"
    echo "[$(date +%H:%M:%S)] [RUN ] hil6 $arm r$rep"
    if [[ "$DRY_RUN" == "1" ]]; then
      echo "       DRY: ssh $JETSON \"$cmd\""
      continue
    fi
    fault_reset "enabled=true&seed=${rep}&period_s=120&degraded_s=60&q=${Q_DEG}&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"
    ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${rdb}* ${tlog_remote}; nohup tegrastats --interval 1000 --logfile ${tlog_remote} >/dev/null 2>&1 & echo \$! > /tmp/tegra.pid"
    TEGRA_REMOTE_PID=$(ssh -o BatchMode=yes "$JETSON" "cat /tmp/tegra.pid 2>/dev/null || true")
    rc=0
    ssh -o BatchMode=yes "$JETSON" "$cmd" > "$jlog" 2>&1 || rc=$?
    ssh -o BatchMode=yes "$JETSON" "kill $TEGRA_REMOTE_PID 2>/dev/null || true; rm -f /tmp/tegra.pid" || true
    TEGRA_REMOTE_PID=""
    scp -q "$JETSON:$rcsv" "$csv" 2>/dev/null || true
    scp -q "$JETSON:$tlog_remote" "$tlog_local" 2>/dev/null || true
    ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${rdb}* ${tlog_remote}" || true
    if (( rc != 0 )); then
      echo "[WARN] hil6 $arm r$rep exited rc=$rc (check $jlog)"
    else
      echo "[$(date +%H:%M:%S)] [DONE] hil6 $arm r$rep -> $csv ($(wc -l < "$csv" 2>/dev/null || echo 0) lines)"
    fi
  done
done
echo "=== HIL-6 DONE: $(date -Is) ==="
