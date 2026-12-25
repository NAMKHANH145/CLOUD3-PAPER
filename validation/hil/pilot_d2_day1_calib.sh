#!/bin/bash
# Direction-2 Day-1 Calibration & Deployment Script (Laptop loadgen -> Jetson Nano -> HomeServer TimescaleDB)
set -euo pipefail

ROOT="/home/namkhanh/VirtualBox VMs/CLOUD-3"
GO_BIN="/home/namkhanh/sdk/go1.27.4/bin/go"
JETSON="root@100.80.1.14"
BACKEND="root@100.72.161.110"
DATA_DIR="$ROOT/validation/hil/data"
mkdir -p "$DATA_DIR"

echo "=== [1/5] Cross-compiling binaries with Go 1.27.4 ==="
cd "$ROOT/CLOUD-3-GATEWAY/src"
"$GO_BIN" build -o /tmp/lg-x86 ./cmd/loadgen
"$GO_BIN" build -o /tmp/gw-x86 ./cmd/gatewayingest
"$GO_BIN" build -o /tmp/acksvc ./cmd/acksvc
GOOS=linux GOARCH=arm64 "$GO_BIN" build -o /tmp/gw-arm64 ./cmd/gatewayingest
GOOS=linux GOARCH=arm64 "$GO_BIN" build -o /tmp/acksvc-arm64 ./cmd/acksvc

cd "$ROOT/backend/src"
GOOS=linux GOARCH=amd64 "$GO_BIN" build -o /tmp/cloud3-paper-amd64 ./cmd/cloud3

echo "=== [2/5] Deploying binaries & certs (with backup) ==="
scp -q /tmp/gw-arm64 /tmp/acksvc-arm64 "$JETSON:/tmp/"
scp -q "$JETSON:/home/long/c3-hil/certs/ca.crt" /tmp/jetson-ca.crt

# Deploy updated cloud3-paper to HomeServer (preserving .bak)
ssh "$BACKEND" "
  cd /home/namkhanh/CLOUD3/paper-stack
  if [ ! -f bin/cloud3-paper.bak ]; then
    cp bin/cloud3-paper bin/cloud3-paper.bak
  fi
"
scp -q /tmp/cloud3-paper-amd64 "$BACKEND:/home/namkhanh/CLOUD3/paper-stack/bin/cloud3-paper.new"
ssh "$BACKEND" "
  cd /home/namkhanh/CLOUD3/paper-stack
  if [ -f backend.pid ]; then kill \$(cat backend.pid) 2>/dev/null || true; fi
  pkill -x cloud3-paper 2>/dev/null || true
  sleep 1
  mv bin/cloud3-paper.new bin/cloud3-paper
  chmod +x bin/cloud3-paper
  set -a; source backend.env; set +a
  export FAULT_INJECT_ENABLED=false
  nohup ./bin/cloud3-paper > logs/cloud3-d2.log 2>&1 </dev/null &
  echo \$! > backend.pid
  sleep 2
  curl -sf http://127.0.0.1:18081/healthz && echo ' BACKEND_HEALTH_OK'
"

echo "=== [3/5] Pre-flight Jetson Nano clocks, thermal, and Mosquitto TLS ==="
ssh "$JETSON" "
  uname -a
  nvpmodel -m 0 2>/dev/null || true
  jetson_clocks 2>/dev/null || true
  nvpmodel -q
  cat /sys/devices/virtual/thermal/thermal_zone0/temp
  cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
  if ! ss -tln | grep -q ':8883 '; then
    nohup mosquitto -c /home/long/c3-hil/mosquitto.conf >/tmp/mosq-8883.log 2>&1 &
    sleep 1
  fi
  ss -tlnp | grep 8883
"

echo "=== [4/5] Running Day-1 Calibration Probe (C_cpu=2 vs C_cpu=1, S2 q=0.40, 90s) ==="
# Reset backend fault injector to S2 alternating 60s/60s at q=0.40
curl -sf -X POST "http://100.72.161.110:18081/internal/fault-reset?enabled=true&seed=99&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"

for ccpu in 2 1; do
  if [ "$ccpu" -eq 2 ]; then
    pin="taskset -c 0,1 env GOMAXPROCS=2"
  else
    pin="taskset -c 0 env GOMAXPROCS=1"
  fi
  echo "--- Calibrating C_cpu=$ccpu (policy=fair, 90s) ---"
  curl -sf -X POST "http://100.72.161.110:18081/internal/fault-reset?enabled=true&seed=99&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60" >/dev/null
  ssh "$JETSON" "
    rm -f /tmp/d2_calib.db* /tmp/d2_calib.csv
    $pin /tmp/gw-arm64 -d2-mode -sinks 2 -credit-t-wal -wc \
      -broker-in ssl://127.0.0.1:8883 -broker-out ssl://100.72.161.110:18883 \
      -ca /home/long/c3-hil/certs/ca.crt -user gateway -pass \"${MQTT_PASS:-<SET_MQTT_PASS>}\" -gateway gw-test \
      -policy fair -q-mode analytics -q-window 500 -q-rate $((35 * ccpu)) -q-deadline 200ms \
      -ccpu $ccpu -rcmd 0.05 -cct 0.05 -egzip 4 -esign -ack-timeout 2s -inflight-max 0 \
      -duration 60s -d2-out /tmp/d2_calib.csv -db /tmp/d2_calib.db -fsync=false >/tmp/d2_calib.log 2>&1 &
    echo \$! > /tmp/d2_gw.pid
  "
  sleep 2
  # Laptop loadgen drives Jetson over TLS MQTT
  /tmp/lg-x86 -broker ssl://100.80.1.14:8883 -ca /tmp/jetson-ca.crt \
    -gateway gw-test -sensor sensor-01 -rate $((25 * ccpu)) -samples 512 -interval-us 20000 -duration 54s >/tmp/d2_lg_calib.log 2>&1 || true
  ssh "$JETSON" "wait \$(cat /tmp/d2_gw.pid) 2>/dev/null || true"
  scp -q "$JETSON:/tmp/d2_calib.csv" "$DATA_DIR/d2-calib-c${ccpu}.csv"
  python3 -c "
import csv, statistics
rows = list(csv.DictReader(open('$DATA_DIR/d2-calib-c${ccpu}.csv')))[20:]
if not rows:
    print('NO ROWS'); raise SystemExit(1)
last = rows[-1]
def mean(k): return statistics.fmean(float(r[k]) for r in rows)
wq = {}
for c in ('T','E1','E2','Q'):
    qsum = sum(float(r['quota_'+c]) for r in rows)
    wsum = sum(float(r['work_'+c]) for r in rows)
    wq[c] = wsum / qsum if qsum > 0 else 0.0
print(f'C_cpu=${ccpu}: epochs={len(rows)} X={float(last[\"xtilde\"]):.4f} s=({float(last[\"s_T\"]):.2f},{float(last[\"s_E1\"]):.2f},{float(last[\"s_E2\"]):.2f},{float(last[\"s_Q\"]):.2f}) '
      f'omega=({float(last[\"omega_e1\"]):.3f},{float(last[\"omega_e2\"]):.3f}) '
      f'work/quota={ {k: round(v,3) for k,v in wq.items()} } '
      f'q_p99={mean(\"q_p99_ms\"):.1f}ms temp={mean(\"temp_c\"):.1f}C wal={int(last[\"wal_bytes\"])}')
"
done

echo "=== [5/5] Disabling backend fault injector when idle ==="
curl -sf -X POST "http://100.72.161.110:18081/internal/fault-reset?enabled=false&seed=1&q=1.0" >/dev/null
echo "DAY1_CALIB_DONE"
