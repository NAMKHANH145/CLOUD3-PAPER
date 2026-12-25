#!/bin/bash
# Direction-2 Day-2 Pilot Script: S2_q40 (n=5 randomized paired blocks x 4 arms x 11 min)
# Laptop loadgen (lg-x86) -> Jetson Nano (gw-arm64) -> HomeServer (cloud3-paper + PostgreSQL/TimescaleDB)
set -euo pipefail

ROOT="/home/namkhanh/VirtualBox VMs/CLOUD-3"
JETSON="root@100.80.1.14"
BACKEND_HTTP="http://100.72.161.110:18081"
DATA_DIR="$ROOT/validation/hil/data"
EPOCH_DIR="${D2_EPOCH_DIR:-$DATA_DIR/d2-pilot-s2-q40-epochs}"
OUT_JSONL="${D2_OUT_JSONL:-$DATA_DIR/d2-pilot-s2-q40.jsonl}"
mkdir -p "$EPOCH_DIR"
RESUME="${D2_RESUME:-0}"
if [ "$RESUME" -eq 0 ]; then
  : > "$OUT_JSONL"
else
  touch "$OUT_JSONL"
fi

fault_reset() {
  local qs="$1"
  local attempt
  for attempt in 1 2 3; do
    if ssh -o ConnectTimeout=10 "$JETSON" "python3 -c \"import urllib.request; req=urllib.request.Request('${BACKEND_HTTP}/internal/fault-reset?${qs}', method='POST'); print(urllib.request.urlopen(req, timeout=10).read().decode())\"" >/dev/null 2>&1; then
      return 0
    fi
    if curl -sf --max-time 10 -X POST "${BACKEND_HTTP}/internal/fault-reset?${qs}" >/dev/null 2>&1; then
      return 0
    fi
    echo "[WARN] fault_reset attempt $attempt failed, retrying in 3s..." >&2
    sleep 3
  done
  echo "[ERR] fault_reset failed after 3 attempts" >&2
  return 1
}

# Calibrated parameters (locked from Day-1 CAL4G on Jetson Nano + TimescaleDB)
CCPU="${D2_CCPU:-1}"
RATE_T="${D2_RATE_T:-12}"
SAMPLES="${D2_SAMPLES:-512}"
Q_RATE="${D2_Q_RATE:-40}"
Q_WINDOW="${D2_Q_WINDOW:-2500}"
Q_DEADLINE="${D2_Q_DEADLINE:-200ms}"
EGZIP="${D2_EGZIP:-6}"
ERSA_BITS="${D2_ERSA_BITS:-3072}"
ACK_TIMEOUT="${D2_ACK_TIMEOUT:-5s}"
E_TTL="${D2_E_TTL:-15s}"
Q_DEG="${D2_Q_DEG:-0.40}"
RUN_SEC="${D2_RUN_SEC:-660}"       # 11 min = 60s warmup + 600s (1200 epochs = 5 cycles)
WARMUP_EPOCHS="${D2_WARMUP_EPOCHS:-120}"
REPS="${D2_REPS:-5}"
CB_THRESH="${D2_CB_THRESH:-3}"
CB_OPEN_MS="${D2_CB_OPEN_MS:-2000}"
SKIP_BATSIM="${D2_SKIP_BATSIM:-0}"

if [ "$CCPU" -eq 2 ]; then
  PIN="taskset -c 0,1 env GOMAXPROCS=2"
else
  PIN="taskset -c 0 env GOMAXPROCS=1"
fi

ARMS="${D2_ARMS:-yield fair offered_rate equal_cb}"
echo "=== Direction-2 Day-2 Pilot S2 (CCPU=$CCPU, q=$Q_DEG, reps=$REPS, run=${RUN_SEC}s) ==="

for rep in $(seq 1 "$REPS"); do
  order=$(python3 -c "import random; random.seed(100 + $rep); a='$ARMS'.split(); random.shuffle(a); print(' '.join(a))")
  echo "--- Block rep=$rep order=($order) ---"
  for arm in $order; do
    if [ "$RESUME" -eq 1 ] && python3 -c "import json,sys; sys.exit(0 if any(json.loads(l).get('rep')==$rep and json.loads(l).get('arm')=='$arm' for l in open('$OUT_JSONL') if l.strip()) else 1)" 2>/dev/null; then
      echo "[$(date +%H:%M:%S)] rep=$rep arm=$arm already done, skipping."
      continue
    fi
    echo "[$(date +%H:%M:%S)] rep=$rep arm=$arm starting..."
    fault_reset "enabled=true&seed=${rep}&period_s=120&degraded_s=60&q=${Q_DEG}&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"

    ssh "$JETSON" "
      pkill -9 -x gw-arm64 2>/dev/null || true
      rm -f /tmp/d2_run.db* /tmp/d2_run.csv
      $PIN /tmp/gw-arm64 -d2-mode -sinks 2 -credit-t-wal -wc \
        -broker-in ssl://127.0.0.1:8883 -broker-out ssl://100.72.161.110:18883 \
        -ca /home/long/c3-hil/certs/ca.crt -user gateway -pass \"${MQTT_PASS:-<SET_MQTT_PASS>}\" -gateway gw-test \
        -policy $arm -q-mode analytics -q-window $Q_WINDOW -q-rate $Q_RATE -q-deadline $Q_DEADLINE \
        -ccpu $CCPU -rcmd 0.05 -cct 0.05 -egzip $EGZIP -esign -ersa -ersa-bits $ERSA_BITS \
        -ack-timeout $ACK_TIMEOUT -e-ttl $E_TTL -inflight-max 0 \
        -cb-fail-thresh $CB_THRESH -cb-open-ms $CB_OPEN_MS \
        -duration ${RUN_SEC}s -d2-out /tmp/d2_run.csv -db /tmp/d2_run.db -fsync=true >/tmp/d2_run.log 2>&1 &
      echo \$! > /tmp/d2_gw.pid
    "
    sleep 2
    LG_SEC=$((RUN_SEC - 6))
    /tmp/lg-x86 -broker ssl://100.80.1.14:8883 -ca /tmp/jetson-ca.crt -noisy \
      -gateway gw-test -sensor sensor-01 -rate "$RATE_T" -samples "$SAMPLES" -interval-us 20000 \
      -duration "${LG_SEC}s" >/tmp/d2_lg_run.log 2>&1 || true
    ssh "$JETSON" "wait \$(cat /tmp/d2_gw.pid) 2>/dev/null || true"

    csv_local="$EPOCH_DIR/${arm}-r${rep}.csv"
    scp -q "$JETSON:/tmp/d2_run.csv" "$csv_local"

    python3 -c "
import csv, json, statistics
all_rows = list(csv.DictReader(open('$csv_local')))
rows = all_rows[$WARMUP_EPOCHS:]
if not rows:
    rows = all_rows
last = rows[-1]
def fmean(k): return statistics.fmean(float(r[k]) for r in rows)
wq_err = 0.0
for c in ('E1','E2','Q'):
    qsum = sum(float(r['quota_'+c]) for r in rows)
    wsum = sum(float(r['work_'+c]) for r in rows)
    if qsum > 0.05:
        wq_err = max(wq_err, abs(wsum / qsum - 1.0))
rec = {
    'cell': 's2_q${Q_DEG}',
    'arm': '$arm',
    'rep': $rep,
    'epochs': len(rows),
    'xtilde': float(last['xtilde']),
    's_T': float(last['s_T']),
    's_E1': float(last['s_E1']),
    's_E2': float(last['s_E2']),
    's_Q': float(last['s_Q']),
    'omega_e1': float(last['omega_e1']),
    'omega_e2': float(last['omega_e2']),
    'e1_ack': int(last['e1_ack']),
    'e2_ack': int(last['e2_ack']),
    'q_ans': int(last['q_ans']),
    'q_rej': int(last['q_rej']),
    'q_late_exec': int(last['q_late_exec']),
    'q_p50_ms': fmean('q_p50_ms'),
    'q_p99_ms': fmean('q_p99_ms'),
    't_drops': int(last['t_drops']),
    'wal_bytes': max(int(r['wal_bytes']) for r in rows),
    'temp_c': max(float(r['temp_c']) for r in rows),
    'max_wq_err': round(wq_err, 4),
}
print(json.dumps(rec))
" >> "$OUT_JSONL"
    tail -1 "$OUT_JSONL"
  done
done

fault_reset "enabled=false&seed=1&q=1.0" || true
BAT_OUT="$ROOT/validation/batsim/results/d2-pilot-s2-q40.jsonl"
if [ "$SKIP_BATSIM" -eq 0 ]; then
  echo "=== Running 10-seed Batsim cross-check (s2_multisink_q40) ==="
  mkdir -p "$(dirname "$BAT_OUT")"
  : > "$BAT_OUT"
  cd "$ROOT/validation/batsim"
  port=35400
  for seed in $(seq 1 10); do
    C3_SEED=$seed python3 gen.py >/dev/null
    for pol in fair offered_rate equal_cb yield_windowed; do
      port=$((port + 1))
      python3 run_pair.py --workload s2_multisink_q40 --policy "$pol" --dynamic --port "$port" --seed "$seed" >> "$BAT_OUT"
    done
  done
fi

echo "=== Running Go/No-Go Statistical Gate ==="
python3 "$ROOT/validation/hil/pilot_d2_analyze.py" \
  --hil "$OUT_JSONL" \
  --batsim "$BAT_OUT" \
  --pred "$DATA_DIR/d2-pilot-prediction.json"
echo "DAY2_PILOT_DONE"
