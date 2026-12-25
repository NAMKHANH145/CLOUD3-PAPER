#!/usr/bin/env bash
# HIL-8: Hardware AIMD (B8) Parameter Sweep on Jetson Nano using HEAD binary
# (includes SQLite DSN _pragma= + checked Exec/Commit + lbuf re-prepend fix).
#   HIL-8a (0.80P, q=0.40, n=6 blocks = 24 runs): yield, th15_c1_i1, th30_c1_i1, any1_c4_i1
#   HIL-8b (0.80P, q=0.90, n=6 blocks = 18 runs): yield, any1_c1_i1, th15_c1_i1
# Total: 42 runs x ~5.1 min ~= 3.6 h unattended in tmux on HomeServer.
set -euo pipefail

JETSON="${JETSON:-root@100.80.1.14}"
JETSON_IP="${JETSON_IP:-100.80.1.14}"
BACKEND_HTTP="${BACKEND_HTTP:-http://127.0.0.1:18081}"
GW_BIN="${GW_BIN:-/usr/local/bin/gatewayingest-jsa-head}"
LG_BIN="${LG_BIN:-/root/cloud3-hil/lg-x86}"
LG_CA="${LG_CA:-/root/cloud3-hil/jetson-ca.crt}"
CA_CRT="${CA_CRT:-/home/long/c3-hil/certs/ca.crt}"
MQTT_USER="${MQTT_USER:-gateway}"
MQTT_PASS="${MQTT_PASS:-gateway}"
BROKER_IN="${BROKER_IN:-ssl://127.0.0.1:8883}"
BROKER_OUT="${BROKER_OUT:-ssl://100.72.161.110:18883}"
OUT_BASE="${OUT_BASE:-/root/cloud3-hil/results_jsa_2026_12/hil}"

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
N_HIL8A="${N_HIL8A:-6}"
N_HIL8B="${N_HIL8B:-6}"
SMOKE_ONLY="${SMOKE_ONLY:-0}"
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
      ssh -o BatchMode=yes -o ConnectTimeout=6 "$JETSON" "kill $TEGRA_REMOTE_PID 2>/dev/null || true; rm -f /tmp/tegra-hil8.pid" >/dev/null 2>&1 || true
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
    echo "[ERROR] Missing executable $LG_BIN"
    exit 1
  fi
  if [[ ! -s "$LG_CA" ]]; then
    scp -q "$JETSON:$CA_CRT" "$LG_CA"
  fi
  echo "=== PRE-CHECK: verifying NO live ESP32 traffic on $JETSON:1886 ==="
  local found
  found=$(ssh -o BatchMode=yes -o ConnectTimeout=8 "$JETSON" \
    'timeout 5 mosquitto_sub -h 127.0.0.1 -p 1886 -t "gateways/gw-test/telemetry/#" -v 2>/dev/null | awk "{print \$1}" | sort -u | tr "\n" " "' || true)
  if [[ -n "${found// }" ]]; then
    echo "[ERROR] Detected live ESP32 traffic on :1886: $found"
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
  local exp_id="$1" out_dir="$2" arm="$3" rep="$4" fault_qs="$5"
  local policy="$arm"
  local extra_flags=""
  case "$arm" in
    yield)      policy="yield" ;;
    any1_c1_i1) policy="aimd_static"; extra_flags="-aimd-nack-thresh any-1 -aimd-min-cap 1 -aimd-inc-step 1" ;;
    th15_c1_i1) policy="aimd_static"; extra_flags="-aimd-nack-thresh 0.15 -aimd-min-cap 1 -aimd-inc-step 1" ;;
    th30_c1_i1) policy="aimd_static"; extra_flags="-aimd-nack-thresh 0.30 -aimd-min-cap 1 -aimd-inc-step 1" ;;
    any1_c4_i1) policy="aimd_static"; extra_flags="-aimd-nack-thresh any-1 -aimd-min-cap 4 -aimd-inc-step 1" ;;
    *) echo "[ERROR] Unknown arm: $arm"; exit 1 ;;
  esac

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
    echo "[SKIP] $exp_id $arm r$rep (already complete)"
    return 0
  fi

  local lg_s=$(( total_s - 2 ))
  (( lg_s < 10 )) && lg_s=$total_s

  local cmd="taskset -c 0 env GOMAXPROCS=1 ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc \
-broker-in ${BROKER_IN} -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy ${policy} -q-mode analytics -q-window ${Q_WINDOW} -q-rate ${Q_RATE} -q-deadline ${Q_DEADLINE} \
-ccpu 1 -rcmd 0.05 -cct 0.05 -egzip ${EGZIP} -esign -ersa -ersa-bits ${ERSA_BITS} -sign-alg rsa3072 \
-ack-timeout ${ACK_TIMEOUT} -e-ttl ${E_TTL} -inflight-max 0 -cb-fail-thresh ${CB_THRESH} -cb-open-ms ${CB_OPEN_MS} \
-ewma-bias-correct -phase-align-s ${PHASE_ALIGN_S} -epoch 500ms -duration ${total_s}s \
-d2-out ${rcsv} -db ${rdb} -fsync=true ${extra_flags}"

  echo "[$(date +%H:%M:%S)] [RUN ] $exp_id $arm r$rep (dur=${WARMUP_S}+${DUR_S}s)"
  if [[ "$DRY_RUN" == "1" ]]; then
    echo "       DRY fault_reset: $fault_qs"
    echo "       DRY gw: $cmd"
    return 0
  fi

  local attempt
  for attempt in 1 2; do
    fault_reset "$fault_qs"
    ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; rm -f ${rcsv} ${rdb}* ${tlog_remote}; nohup tegrastats --interval 1000 --logfile ${tlog_remote} >/dev/null 2>&1 & echo \$! > /tmp/tegra-hil8.pid"
    TEGRA_REMOTE_PID=$(ssh -o BatchMode=yes "$JETSON" "cat /tmp/tegra-hil8.pid 2>/dev/null || true")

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

    ssh -o BatchMode=yes "$JETSON" "kill $TEGRA_REMOTE_PID 2>/dev/null || true; rm -f /tmp/tegra-hil8.pid" || true
    TEGRA_REMOTE_PID=""

    scp -q "$JETSON:$rcsv" "$csv" 2>/dev/null || true
    scp -q "$JETSON:$tlog_remote" "$tlog_local" 2>/dev/null || true
    ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${rdb}* ${tlog_remote}" || true

    if (( rc != 0 )); then
      echo "[WARN] $exp_id $arm r$rep attempt=$attempt exited rc=$rc (check $jlog / $lglog)"
    fi
    if is_complete_csv "$csv" "$min_crt" "$min_ts"; then
      echo "[$(date +%H:%M:%S)] [DONE] $exp_id $arm r$rep -> $csv ($(wc -l < "$csv") lines)"
      return 0
    fi
    echo "[WARN] $exp_id $arm r$rep attempt=$attempt failed completeness check; removing $csv"
    rm -f "$csv"
  done
  echo "[ERR ] $exp_id $arm r$rep FAILED after 2 attempts"
}

precheck_no_esp32

if [[ "$SMOKE_ONLY" == "1" ]]; then
  echo "=== HIL-8 SMOKE TEST START: $(date -Is) ==="
  fqs="enabled=true&seed=99&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"
  run_one "hil8_smoke" "$OUT_BASE" "th15_c1_i1" 1 "$fqs"
  python3 - "$OUT_BASE/th15_c1_i1-r1.csv" <<'PY'
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1])))
r = rows[-1]
c1, c2 = int(r["e1_crt"]), int(r["e2_crt"])
a1, a2 = int(r["e1_ack"]), int(r["e2_ack"])
sq = int(r["sqlite_rem"])
gap = (c1 + c2) - (a1 + a2) - sq
print(f"SMOKE: t_s={r['t_s']} crt={c1}/{c2} ack={a1}/{a2} nack={r['e1_nack']}/{r['e2_nack']} sq_rem={sq} LEDGER_GAP={gap} t_drops={r['t_drops']} cpu_khz={r['cpu_khz']} temp_c={r['temp_c']}")
PY
  exit 0
fi

echo "=== HIL-8 START: $(date -Is) (N_HIL8A=$N_HIL8A, N_HIL8B=$N_HIL8B) ==="

# HIL-8a: 0.80P, q=0.40 (4 arms x N_HIL8A)
for rep in $(seq 1 "$N_HIL8A"); do
  echo "--- HIL-8a (0.80P, q=0.40) block rep=$rep ---"
  fqs="enabled=true&seed=$((800 + rep))&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"
  for arm in $(randomize_arms $((800 + rep)) yield th15_c1_i1 th30_c1_i1 any1_c4_i1); do
    run_one "hil8a" "$OUT_BASE/hil8_b8_sweep/080P_q40" "$arm" "$rep" "$fqs"
  done
done

# HIL-8b: 0.80P, q=0.90 (3 arms x N_HIL8B)
for rep in $(seq 1 "$N_HIL8B"); do
  echo "--- HIL-8b (0.80P, q=0.90) block rep=$rep ---"
  fqs="enabled=true&seed=$((900 + rep))&period_s=120&degraded_s=60&q=0.90&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"
  for arm in $(randomize_arms $((900 + rep)) yield any1_c1_i1 th15_c1_i1); do
    run_one "hil8b" "$OUT_BASE/hil8_b8_sweep/080P_q90" "$arm" "$rep" "$fqs"
  done
done

echo "=== HIL-8 DONE: $(date -Is) ==="
