#!/usr/bin/env bash
# Stage 3A: Pre-flight Safety Checks + Deploy Patched ARM64 Binary + 60s Smoke (C_cpu=1 & 2) + 10-min Pilot
# Uses exact calibrated flags from run_batch2.sh. Reads credentials from scripts/jsa_hil/.env (chmod 600).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${ENV_FILE:-$SCRIPT_DIR/.env}"
if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: Missing $ENV_FILE. Copy $SCRIPT_DIR/.env.example to $ENV_FILE (chmod 600) and fill values." >&2
  exit 1
fi
# shellcheck disable=SC1090
source "$ENV_FILE"

ARM64_BIN="${ARM64_BIN:-/tmp/gatewayingest-jsa-arm64}"
OUT_DIR="${OUT_DIR:-results_jsa_2026_12/hil_v2_head/pilot}"
mkdir -p "$OUT_DIR"

echo "=== [0/3] Pre-flight Safety Checks ==="
if [[ ! -x "$LG_BIN" ]]; then echo "[ERR] Missing $LG_BIN"; exit 1; fi
[[ -s "$LG_CA" ]] || scp -q "$JETSON:$CA_CRT" "$LG_CA"
echo -n "  Jetson CPU clock: "
ssh -o BatchMode=yes "$JETSON" "jetson_clocks 2>/dev/null || true; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq"
echo -n "  HomeServer disk free: "
if [[ "$HOMESERVER" == "local" ]]; then
  df -h / | tail -n1 | awk '{print $4 " free (" $5 " used)"}'
else
  ssh -o BatchMode=yes "$HOMESERVER" "df -h / | tail -n1 | awk '{print \$4 \" free (\" \$5 \" used)\"}'" 2>/dev/null || echo "(check manually)"
fi
echo "  Tailscale status (direct vs relay):"
tailscale status 2>/dev/null | grep -E "homeserver|sanslabthayvinh" || true

echo "=== [1/3] Deploying $ARM64_BIN -> $JETSON:$GW_BIN & Starting Isolated Synth Broker (:8884) ==="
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
if [ -f /tmp/mosquitto-synth-8884.pid ]; then kill $(cat /tmp/mosquitto-synth-8884.pid) 2>/dev/null || true; sleep 0.5; fi
taskset -c 1 mosquitto -c /tmp/mosquitto-synth-8884.conf -d
sleep 1
for p in $(pgrep mosquitto); do taskset -cp 1 "$p" >/dev/null 2>&1 || true; done
ss -tlnp | grep ":8884"
'

fault_reset() {
  local qs="$1"
  curl -sf --max-time 10 -X POST "${BACKEND_HTTP}/internal/fault-reset?${qs}" >/dev/null 2>&1 || \
    ssh -o BatchMode=yes "$JETSON" "python3 -c \"import urllib.request; req=urllib.request.Request('${BACKEND_HTTP}/internal/fault-reset?${qs}', method='POST'); urllib.request.urlopen(req, timeout=10).read()\"" >/dev/null
}

run_one() {
  local tag="$1" pol="$2" ccpu="$3" qdeg="$4" dur="$5" min_cap="$6" inc_step="$7" nack_th="$8"
  local csv="$OUT_DIR/${tag}.csv"
  echo "--- [RUN] $tag (pol=$pol, ccpu=$ccpu, q=$qdeg, dur=${dur}s, cmin=$min_cap) ---"
  fault_reset "enabled=true&seed=101&period_s=120&degraded_s=60&q=${qdeg}&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"

  local cpus="0" gomax="1"
  if [[ "$ccpu" == "2" ]]; then cpus="2,3"; gomax="2"; fi

  local rcsv="/tmp/pilot-${tag}.csv"
  local rdb="/tmp/pilot-${tag}.db"
  local cmd="taskset -c ${cpus} env GOMAXPROCS=${gomax} ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc \
-broker-in ssl://127.0.0.1:8884 -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy ${pol} -q-mode analytics -q-window 2500 -q-rate 40 -q-deadline 200ms \
-ccpu ${ccpu} -rcmd 0.05 -cct 0.05 -egzip 6 -esign -ersa -ersa-bits 3072 -sign-alg rsa3072 \
-ack-timeout 5s -e-ttl 15s -inflight-max 0 -cb-fail-thresh 3 -cb-open-ms 2000 \
-aimd-nack-thresh ${nack_th} -aimd-min-cap ${min_cap} -aimd-inc-step ${inc_step} \
-ewma-bias-correct -phase-align-s 0 -epoch 500ms -duration ${dur}s \
-d2-out ${rcsv} -db ${rdb} -fsync=true"

  ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true; rm -f ${rcsv} ${rdb}*"
  ssh -o BatchMode=yes "$JETSON" "$cmd" > "$OUT_DIR/${tag}.log" 2>&1 &
  local gw_pid=$!
  sleep 2
  "$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy \
    -gateway gw-test -sensor sensor-01 -rate 12 -samples 512 -interval-us 20000 \
    -duration "$((dur - 2))s" > "$OUT_DIR/lg-${tag}.log" 2>&1 || true
  wait "$gw_pid" || true
  scp -q "${JETSON}:${rcsv}" "$csv"
  ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${rdb}*"
  sleep 2
}

echo "=== [2/3] 60s Smoke Test (C_cpu=1 & C_cpu=2) ==="
run_one "smoke_c1_eff" "yield" 1 0.40 60 1 2 0.15
run_one "smoke_c2_eff" "yield" 2 0.40 60 1 2 0.15

echo "=== [3/3] 10-min Pilot (q=0.40 & q=0.90: EFF vs EFF+AIMD c1 vs c2) ==="
for q in 0.40 0.90; do
  qtag="q${q#0.}"
  run_one "pilot_${qtag}_eff"       "yield"    1 "$q" 120 1 2 0.15
  run_one "pilot_${qtag}_effaimdc1" "eff_aimd" 1 "$q" 120 1 2 0.15
  run_one "pilot_${qtag}_effaimdc2" "eff_aimd" 1 "$q" 120 2 2 0.15
done
fault_reset "enabled=false&seed=1&q=1.0" || true

python3 - "$OUT_DIR" << 'PYEOF'
import csv, glob, os, statistics, sys
d = sys.argv[1]
print(f"\n{'Tag':22s} | {'Xtilde':7s} | {'dt_ms':6s} | {'Qrej%':6s} | {'Qerr':6s} | {'Gap':4s} | {'GC_us':6s}")
print("-" * 74)
for fn in sorted(glob.glob(os.path.join(d, "*.csv"))):
    rows = list(csv.DictReader(open(fn)))
    if len(rows) < 10: continue
    sub = rows[len(rows)//4:]
    r_last = rows[-1]
    gap = int(r_last["e1_crt"]) + int(r_last["e2_crt"]) - int(r_last["e1_ack"]) - int(r_last["e2_ack"]) - int(r_last["sqlite_rem"])
    dt = statistics.mean(float(r["dt_ms"]) for r in sub)
    gc = statistics.mean(float(r["gc_pause_us"]) for r in sub)
    qa = float(sub[-1]["q_ans"]) - float(sub[0]["q_ans"])
    qr = float(sub[-1]["q_rej"]) - float(sub[0]["q_rej"])
    qrej = 100.0 * qr / max(1.0, qa + qr)
    qerr = max(abs(sum(float(r[f"work_{c}"]) for r in sub)/max(1e-9, sum(float(r[f"quota_{c}"]) for r in sub)) - 1.0) for c in ("E1","E2","Q"))
    print(f"{os.path.basename(fn)[:-4]:22s} | {float(r_last['xtilde']):7.4f} | {dt:6.1f} | {qrej:6.2f} | {qerr:6.3f} | {gap:4d} | {gc:6.1f}")
PYEOF
