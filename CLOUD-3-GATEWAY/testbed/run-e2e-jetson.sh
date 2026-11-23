#!/usr/bin/env bash
# Distributed E2E plumbing test.
#   laptop : TLS broker (two listeners), logical nodes, backend stub
#   Jetson : the FULL gateway binary (ingest + two-layer scheduler + egress)
# Paths are disjoint: node->gateway on :8883, gateway->backend on :8884.
# M2 integration only: not a baseline comparison, not field evidence.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${1:-$(mktemp -d)}"
mkdir -p "$WORK/certs" "$WORK/jetson"
BROKER=c3-e2e-dist-broker
JETSON="${JETSON:-long@100.80.1.14}"
LAPIPO="$(tailscale ip -4 | head -1)"

cleanup() {
  docker rm -f "$BROKER" >/dev/null 2>&1 || true
  ssh "$JETSON" 'pkill -f gwingest-e2e 2>/dev/null || true' >/dev/null 2>&1 || true
}
trap cleanup EXIT

export PATH="${HOME}/sdk/go1.27.4/bin:${PATH}"

openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
  -keyout "$WORK/certs/ca.key" -out "$WORK/certs/ca.crt" \
  -subj "/CN=CLOUD-3 test CA" >/dev/null 2>&1
openssl req -newkey rsa:2048 -nodes \
  -keyout "$WORK/certs/server.key" -out "$WORK/certs/server.csr" \
  -subj "/CN=localhost" >/dev/null 2>&1
printf 'subjectAltName=DNS:localhost,IP:127.0.0.1,IP:%s\nextendedKeyUsage=serverAuth\n' "$LAPIPO" \
  > "$WORK/certs/server.ext"
openssl x509 -req -in "$WORK/certs/server.csr" -days 1 \
  -CA "$WORK/certs/ca.crt" -CAkey "$WORK/certs/ca.key" -CAcreateserial \
  -extfile "$WORK/certs/server.ext" -out "$WORK/certs/server.crt" >/dev/null 2>&1
chmod 644 "$WORK/certs/server.key"

docker run -d --name "$BROKER" -p 8883:8883 -p 8884:8884 \
  -v "$WORK/certs:/mosquitto/certs:ro" \
  -v "$ROOT/testbed/mosquitto-e2e.conf:/mosquitto/config/mosquitto.conf:ro" \
  eclipse-mosquitto:2 >/dev/null
for _ in $(seq 1 50); do
  if (exec 3<>/dev/tcp/127.0.0.1/8883) 2>/dev/null; then exec 3<&-; break; fi
  sleep 0.1
done

cd "$ROOT/src"
for c in backendstub nodesim; do go build -o "$WORK/$c" "./cmd/$c"; done
GOOS=linux GOARCH=arm64 go build -o "$WORK/gwingest-e2e" ./cmd/gatewayingest
ssh "$JETSON" 'mkdir -p ~/c3-e2e' >/dev/null
scp "$WORK/certs/ca.crt" "$WORK/gwingest-e2e" "$JETSON":~/c3-e2e/ >/dev/null

COMMON=(-user test -pass test -gateway gw-e2e -ca "$WORK/certs/ca.crt")

# --- backend stub on laptop, path 8884 --------------------------------------
"$WORK/backendstub" -broker ssl://localhost:8884 "${COMMON[@]}" \
  -db "$WORK/backend.db" -timeout 70s -out "$WORK/acks.csv" \
  >"$WORK/backend.log" 2>&1 &
BACK_PID=$!
sleep 1

# --- full gateway on Jetson, both paths ------------------------------------
ssh "$JETSON" "cd ~/c3-e2e && ./gwingest-e2e \
  -broker-in ssl://${LAPIPO}:8883 -broker-out ssl://${LAPIPO}:8884 \
  -ca ~/c3-e2e/ca.crt -user test -pass test -gateway gw-e2e \
  -db ~/c3-e2e/ledger.db -epoch ${EPOCH:-500ms} \
  -ccpu ${CCPU:-4} -rcmd ${RCMD:-0.10} -cct ${CCT:-0.005} -ce ${CE:-0.0005} \
  -command-at ${COMMAND_AT:-9s} -duration ${DURATION:-40s} \
  -epoch-out ~/c3-e2e/epochs.csv \
  >~/c3-e2e/gateway.log 2>&1" &
GW_SSH_PID=$!
sleep 3

# --- logical nodes on laptop, path 8883 ------------------------------------
"$WORK/nodesim" -broker ssl://localhost:8883 "${COMMON[@]}" \
  -nodes ${NODES:-8} -rate ${RATE:-10} -batch ${BATCH:-10} \
  -burst-rate ${BURST_RATE:-40} -burst-start ${BURST_START:-5s} \
  -burst-length ${BURST_LENGTH:-10s} \
  -outage-start ${OUTAGE_START:-0} -outage-length ${OUTAGE_LEN:-0} \
  -duration ${NODE_DURATION:-30s} -out "$WORK/nodes.csv" \
  >"$WORK/nodes.log" 2>&1 &
NODE_PID=$!

wait "$NODE_PID" || true
sleep 6
ssh "$JETSON" 'pkill -TERM -f gwingest-e2e 2>/dev/null || true' >/dev/null 2>&1 || true
wait "$GW_SSH_PID" 2>/dev/null || true
kill -TERM "$BACK_PID" 2>/dev/null || true
wait "$BACK_PID" 2>/dev/null || true

# Collect Jetson artifacts.
scp "$JETSON":~/c3-e2e/epochs.csv "$WORK/epochs.csv" >/dev/null 2>&1 || true
scp "$JETSON":~/c3-e2e/gateway.log "$WORK/gateway-jetson.log" >/dev/null 2>&1 || true

echo "=== artifacts in $WORK ==="
echo "--- nodesim ---"; tail -2 "$WORK/nodes.log"
echo "--- gateway on Jetson ---"; tail -4 "$WORK/gateway-jetson.log"
echo "--- backend ---"; tail -2 "$WORK/backend.log"
echo "--- epochs (head/tail) ---"; head -3 "$WORK/epochs.csv"; tail -3 "$WORK/epochs.csv"
echo "--- ACK count ---"; wc -l "$WORK/acks.csv"
python3 - "$WORK" <<'PY'
import sqlite3, sys, os
w=sys.argv[1]
p=os.path.join(w,'backend.db')
if os.path.exists(p):
    c=sqlite3.connect(p)
    print('backend commit_log rows:', c.execute('SELECT COUNT(*) FROM commit_log').fetchone()[0])
    c.close()
PY
echo "WORK=$WORK"
