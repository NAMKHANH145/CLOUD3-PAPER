#!/usr/bin/env bash
# Three-host E2E plumbing test:
#   laptop     : TLS MQTT broker (2 listeners) + logical node generator
#   Jetson Nano: full gateway (ingest + two-layer scheduler + egress)
#   homeserver : backend stub, ACK only after durable SQLite commit
# M2 integration only — not a baseline comparison, not field evidence.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${1:-$(mktemp -d)}"
mkdir -p "$WORK/certs"
RUNNAME="$(basename "$WORK")"
BROKER=c3-3host-broker
JETSON="${JETSON:-long@100.80.1.14}"
HOMESERVER="${HOMESERVER:-root@100.72.161.110}"
HS_DIR="${HS_DIR:-/home/namkhanh/CLOUD3/CLOUD3-SERVER/measurements/c3-e2e}"
LAPIPO="$(tailscale ip -4 | head -1)"

cleanup() {
  docker rm -f "$BROKER" >/dev/null 2>&1 || true
  ssh "$JETSON" 'pkill -TERM -f gwingest-e2e 2>/dev/null || true' >/dev/null 2>&1 || true
  ssh "$HOMESERVER" "pkill -TERM -f $HS_DIR/backendstub 2>/dev/null || true" >/dev/null 2>&1 || true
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
go build -o "$WORK/nodesim" ./cmd/nodesim
GOOS=linux GOARCH=arm64 go build -o "$WORK/gwingest-e2e" ./cmd/gatewayingest
GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go build -o "$WORK/backendstub" ./cmd/backendstub

ssh "$JETSON" 'mkdir -p ~/c3-e2e' >/dev/null
scp "$WORK/certs/ca.crt" "$WORK/gwingest-e2e" "$JETSON":~/c3-e2e/ >/dev/null
ssh "$HOMESERVER" "mkdir -p $HS_DIR" >/dev/null
scp "$WORK/certs/ca.crt" "$WORK/backendstub" "$HOMESERVER":$HS_DIR/ >/dev/null

COMMON=(-user test -pass test -gateway gw-e2e)

# --- backend stub on HOMESERVER, path 8884 ----------------------------------
ssh "$HOMESERVER" "cd $HS_DIR && ./backendstub \
  -broker ssl://${LAPIPO}:8884 -ca $HS_DIR/ca.crt \
  -user test -pass test -gateway gw-e2e \
  -db $HS_DIR/${RUNNAME}-backend.db -timeout 80s -out $HS_DIR/${RUNNAME}-acks.csv \
  >$HS_DIR/${RUNNAME}-backend.log 2>&1" &
BACK_SSH_PID=$!
sleep 3

# --- full gateway on Jetson -------------------------------------------------
ssh "$JETSON" "cd ~/c3-e2e && ./gwingest-e2e \
  -broker-in ssl://${LAPIPO}:8883 -broker-out ssl://${LAPIPO}:8884 \
  -ca ~/c3-e2e/ca.crt -user test -pass test -gateway gw-e2e \
  -db ~/c3-e2e/${RUNNAME}-ledger.db -epoch ${EPOCH:-500ms} \
  -ccpu ${CCPU:-4} -rcmd ${RCMD:-0.10} -cct ${CCT:-0.005} -ce ${CE:-0.0005} \
  -command-at ${COMMAND_AT:-9s} -duration ${DURATION:-40s} \
  -epoch-out ~/c3-e2e/${RUNNAME}-epochs.csv \
  >~/c3-e2e/${RUNNAME}-gateway.log 2>&1" &
GW_SSH_PID=$!
sleep 3

# --- logical nodes on laptop, path 8883 ------------------------------------
"$WORK/nodesim" -broker ssl://localhost:8883 -ca "$WORK/certs/ca.crt" "${COMMON[@]}" \
  -nodes ${NODES:-8} -rate ${RATE:-10} -batch ${BATCH:-10} \
  -burst-rate ${BURST_RATE:-40} -burst-start ${BURST_START:-5s} \
  -burst-length ${BURST_LENGTH:-10s} \
  -outage-start ${OUTAGE_START:-0} -outage-length ${OUTAGE_LEN:-0} \
  -duration ${NODE_DURATION:-30s} -out "$WORK/nodes.csv" \
  >"$WORK/nodes.log" 2>&1 &
NODE_PID=$!

wait "$NODE_PID" || true
sleep 8
ssh "$JETSON" 'pkill -TERM -f gwingest-e2e 2>/dev/null || true' >/dev/null 2>&1 || true
wait "$GW_SSH_PID" 2>/dev/null || true
ssh "$HOMESERVER" "pkill -TERM -f $HS_DIR/backendstub 2>/dev/null || true" >/dev/null 2>&1 || true
wait "$BACK_SSH_PID" 2>/dev/null || true

scp "$JETSON":~/c3-e2e/${RUNNAME}-epochs.csv "$WORK/epochs.csv" >/dev/null 2>&1 || true
scp "$JETSON":~/c3-e2e/${RUNNAME}-gateway.log "$WORK/gateway-jetson.log" >/dev/null 2>&1 || true
scp "$HOMESERVER":$HS_DIR/${RUNNAME}-acks.csv "$WORK/acks.csv" >/dev/null 2>&1 || true
scp "$HOMESERVER":$HS_DIR/${RUNNAME}-backend.log "$WORK/backend-homeserver.log" >/dev/null 2>&1 || true
scp "$JETSON":~/c3-e2e/${RUNNAME}-ledger.db "$WORK/ledger.db" >/dev/null 2>&1 || true
scp "$HOMESERVER":$HS_DIR/${RUNNAME}-backend.db "$WORK/backend.db" >/dev/null 2>&1 || true

echo "=== artifacts in $WORK ==="
echo "--- nodesim ---"; tail -2 "$WORK/nodes.log"
echo "--- gateway (Jetson) ---"; tail -4 "$WORK/gateway-jetson.log"
echo "--- backend (homeserver) ---"; tail -3 "$WORK/backend-homeserver.log"
echo "--- epochs ---"; head -3 "$WORK/epochs.csv"; tail -3 "$WORK/epochs.csv"
echo "--- ACKs ---"; wc -l "$WORK/acks.csv"
python3 - "$WORK" <<'PY'
import sqlite3, sys, os, subprocess
w=sys.argv[1]
# count committed rows on homeserver via a fresh query through ssh is done below by script caller
print('acks.csv lines:', sum(1 for _ in open(os.path.join(w,'acks.csv'))) - 1 if os.path.exists(os.path.join(w,'acks.csv')) else 'MISSING')
PY
echo "WORK=$WORK"
