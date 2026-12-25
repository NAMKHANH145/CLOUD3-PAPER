#!/usr/bin/env bash
# Batch 2 HIL Runner (NO ESP32 needed; ~13–14 h):
#   HIL-1 (core 9-arm, N_BLOCKS=8..10) -> HIL-2 (envelope sweep, n=6) -> HIL-5 (HomeServer tc netem, n=6)
# Safety gates:
#   - Aborts if any live ESP32 topic is detected on Jetson Mosquitto :1886
#   - Uses exact calibrated flags from pilot_d2_day2_run.sh / run_hil6_esp32.sh
#   - HIL-2 changes BOTH lg-x86/query load (080P vs 050P) AND backend q (0.70, 0.50, 0.20)
#   - HIL-5 disables backend NACK (enabled=false&q=1.0) and filters tc netem strictly to
#     TCP sport 18883 -> Jetson IP only, with mandatory cleanup trap restoring mq/fq_codel
#   - Deletes SQLite WAL/DB files before & after every run
#   - Automatic RESUME (skips completed valid CSVs containing >= MIN_EPOCHS rows & e1_crt)
set -euo pipefail

JETSON="${JETSON:-root@100.80.1.14}"
JETSON_IP="${JETSON_IP:-100.80.1.14}"
HOMESERVER="${HOMESERVER:-root@100.72.161.110}"
BACKEND_HTTP="${BACKEND_HTTP:-http://100.72.161.110:18081}"
HS_IFACE="${HS_IFACE:-tailscale0}"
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
RATE_T_DEFAULT="${RATE_T:-12}"
SAMPLES="${SAMPLES:-512}"
INTERVAL_US="${INTERVAL_US:-20000}"
Q_RATE_DEFAULT="${Q_RATE:-40}"
Q_WINDOW="${Q_WINDOW:-2500}"
Q_DEADLINE="${Q_DEADLINE:-200ms}"
EGZIP="${EGZIP:-6}"
ERSA_BITS="${ERSA_BITS:-3072}"
ACK_TIMEOUT="${ACK_TIMEOUT:-5s}"
E_TTL="${E_TTL:-15s}"
CB_THRESH="${CB_THRESH:-3}"
CB_OPEN_MS="${CB_OPEN_MS:-2000}"
MIN_EPOCHS="${MIN_EPOCHS:-500}"
N_BLOCKS="${N_BLOCKS:-8}"
N_HIL2="${N_HIL2:-6}"
N_HIL5="${N_HIL5:-6}"
NETEM_PROFILE="${NETEM_PROFILE:-severe}"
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

clear_hs_netem() {
  [[ "$DRY_RUN" == "1" ]] && return 0
  ssh -o BatchMode=yes -o ConnectTimeout=6 "$HOMESERVER" "tc qdisc del dev $HS_IFACE root 2>/dev/null || true" >/dev/null 2>&1 || true
}

setup_hs_netem() {
  local profile="$1"   # moderate | severe
  local netem_args="delay 40ms 15ms distribution normal loss 5%"
  if [[ "$profile" == "severe" ]]; then
    netem_args="delay 120ms 30ms distribution normal loss 20% reorder 5% 50%"
  fi
  if [[ "$DRY_RUN" == "1" ]]; then
    echo "       DRY: setup_hs_netem $profile on $HOMESERVER ($HS_IFACE sport 18883 -> $JETSON_IP)"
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
  echo "[OK] tc netem ($profile) active on $HOMESERVER:$HS_IFACE (TCP sport 18883 -> $JETSON_IP)"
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
    clear_hs_netem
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
    echo "[ERROR] Unplug/isolate all 3 ESP32 boards before running Batch 2!"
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
  local exp_id="$1" out_dir="$2" arm="$3" rep="$4" rate_t="$5" q_rate="$6" fault_qs="$7" extra_flags="$8"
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
  local lglog="$out_dir/lg-${arm}-r${rep}.log"
  local tlog_remote="/tmp/tegrastats-${exp_id}-${arm}-r${rep}.log"
  local tlog_local="$out_dir/tegrastats-${arm}-r${rep}.log"
  local rcsv="/tmp/${exp_id}-${arm}-r${rep}.csv"
  local rdb="/tmp/${exp_id}-${arm}-r${rep}.db"

  local min_crt=1500
  (( rate_t < 10 )) && min_crt=800
  local total_s=$(( WARMUP_S + DUR_S ))
  local min_ts=$(( total_s - 15 ))
  (( total_s < 180 )) && min_crt=0
  (( min_ts < 0 )) && min_ts=0
  if is_complete_csv "$csv" "$min_crt" "$min_ts"; then
    echo "[SKIP] $exp_id $arm r$rep (already complete)"
    return 0
  fi

  local aligned_s=$total_s
  if (( PHASE_ALIGN_S > 0 && total_s % PHASE_ALIGN_S != 0 )); then
    aligned_s=$(( ((total_s + PHASE_ALIGN_S - 1) / PHASE_ALIGN_S) * PHASE_ALIGN_S ))
  fi
  local lg_s=$(( aligned_s - 2 ))
  (( lg_s < 10 )) && lg_s=$aligned_s

  local cmd="taskset -c 0 env GOMAXPROCS=1 ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc \
-broker-in ${BROKER_IN} -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy ${policy} -q-mode analytics -q-window ${Q_WINDOW} -q-rate ${q_rate} -q-deadline ${Q_DEADLINE} \
-ccpu 1 -rcmd 0.05 -cct 0.05 -egzip ${EGZIP} -esign -ersa -ersa-bits ${ERSA_BITS} -sign-alg rsa3072 \
-ack-timeout ${ACK_TIMEOUT} -e-ttl ${E_TTL} -inflight-max 0 -cb-fail-thresh ${CB_THRESH} -cb-open-ms ${CB_OPEN_MS} \
-ewma-bias-correct -phase-align-s ${PHASE_ALIGN_S} -epoch 500ms -duration ${total_s}s \
-d2-out ${rcsv} -db ${rdb} -fsync=true ${extra_flags}"

  echo "[$(date +%H:%M:%S)] [RUN ] $exp_id $arm r$rep (rate_T=$rate_t q_rate=$q_rate dur=${WARMUP_S}+${DUR_S}s)"
  if [[ "$DRY_RUN" == "1" ]]; then
    echo "       DRY fault_reset: $fault_qs"
    echo "       DRY gw: ssh $JETSON \"$cmd\""
    echo "       DRY lg: $LG_BIN -broker ssl://${JETSON_IP}:8883 -ca $LG_CA -noisy -gateway gw-test -sensor sensor-01 -rate $rate_t -samples $SAMPLES -interval-us $INTERVAL_US -duration ${lg_s}s"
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
      -gateway gw-test -sensor sensor-01 -rate "$rate_t" -samples "$SAMPLES" -interval-us "$INTERVAL_US" \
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
echo "=== BATCH 2 START: $(date -Is) (N_BLOCKS=$N_BLOCKS, N_HIL2=$N_HIL2, N_HIL5=$N_HIL5, netem=$NETEM_PROFILE) ==="

# HIL-1: Core 9-arm multi-sink comparison (q=0.40, 120s phase-aligned)
for rep in $(seq 1 "$N_BLOCKS"); do
  echo "--- HIL-1 block rep=$rep ---"
  fqs="enabled=true&seed=${rep}&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"
  for arm in $(randomize_arms $((100 + rep)) yield fair offered_rate b2_qhat static_tuned equal_cb_fixed aimd_static aimd_rate exp_backoff); do
    run_one "hil1" "$OUT_BASE/hil1_core" "$arm" "$rep" "$RATE_T_DEFAULT" "$Q_RATE_DEFAULT" "$fqs" ""
  done
done

# HIL-2: Operating-envelope sweep (changes BOTH load level AND q)
for cell in "080P_q70:12:40:0.70" "050P_q50:7:25:0.50" "080P_q20:12:40:0.20"; do
  IFS=':' read -r cname c_rate c_qrate c_q <<< "$cell"
  for rep in $(seq 1 "$N_HIL2"); do
    echo "--- HIL-2 ($cname: rate_T=$c_rate q_rate=$c_qrate q=$c_q) block rep=$rep ---"
    fqs="enabled=true&seed=${rep}&period_s=120&degraded_s=60&q=${c_q}&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"
    for arm in $(randomize_arms $((200 + rep)) yield equal_cb_fixed aimd_static fair); do
      run_one "hil2_${cname}" "$OUT_BASE/hil2_envelope/${cname}" "$arm" "$rep" "$c_rate" "$c_qrate" "$fqs" ""
    done
  done
done

# HIL-5: HomeServer tc netem (disables artificial backend NACK completely!)
fault_reset "enabled=false&seed=1&q=1.0"
setup_hs_netem "$NETEM_PROFILE"
for rep in $(seq 1 "$N_HIL5"); do
  echo "--- HIL-5 ($NETEM_PROFILE netem, NACK OFF) block rep=$rep ---"
  fqs="enabled=false&seed=${rep}&q=1.0"
  for arm in $(randomize_arms $((500 + rep)) yield equal_cb_fixed aimd_static exp_backoff); do
    run_one "hil5" "$OUT_BASE/hil5_netem" "$arm" "$rep" "$RATE_T_DEFAULT" "$Q_RATE_DEFAULT" "$fqs" ""
  done
done
clear_hs_netem

echo "=== BATCH 2 DONE: $(date -Is) ==="
