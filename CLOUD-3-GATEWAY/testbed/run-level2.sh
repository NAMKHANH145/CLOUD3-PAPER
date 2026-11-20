#!/usr/bin/env bash
# Level-2 software integration on the development machine.
#
# What this actually exercises: a real MQTT/TLS broker, a real SQLite outbox,
# the real publish -> application-ACK -> outbox-delete path of cmd/gateway, and
# a minimal cloud stand-in that emits the v1 commit ACK. No synthetic policy
# numbers are produced here; this is a plumbing check, not an evaluation.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d)"
BROKER=c3-level2-broker
BATCHES="${BATCHES:-20}"

cleanup() {
  docker rm -f "$BROKER" >/dev/null 2>&1 || true
  rm -rf "$WORK"
}
trap cleanup EXIT

export PATH="${HOME}/sdk/go1.27.4/bin:${PATH}"
command -v openssl >/dev/null || { echo "openssl required"; exit 2; }
command -v docker >/dev/null || { echo "docker required"; exit 2; }

mkdir -p "$WORK/certs"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
  -keyout "$WORK/certs/ca.key" -out "$WORK/certs/ca.crt" \
  -subj "/CN=CLOUD-3 test CA" >/dev/null 2>&1
openssl req -newkey rsa:2048 -nodes \
  -keyout "$WORK/certs/server.key" -out "$WORK/certs/server.csr" \
  -subj "/CN=localhost" >/dev/null 2>&1
printf 'subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n' \
  > "$WORK/certs/server.ext"
openssl x509 -req -in "$WORK/certs/server.csr" -days 1 \
  -CA "$WORK/certs/ca.crt" -CAkey "$WORK/certs/ca.key" -CAcreateserial \
  -extfile "$WORK/certs/server.ext" -out "$WORK/certs/server.crt" >/dev/null 2>&1
chmod 644 "$WORK/certs/server.key"

docker run -d --name "$BROKER" -p 127.0.0.1:8883:8883 \
  -v "$WORK/certs:/mosquitto/certs:ro" \
  -v "$ROOT/testbed/mosquitto.conf:/mosquitto/config/mosquitto.conf:ro" \
  eclipse-mosquitto:2 >/dev/null

for _ in $(seq 1 50); do
  if (exec 3<>/dev/tcp/127.0.0.1/8883) 2>/dev/null; then exec 3<&-; break; fi
  sleep 0.1
done

cd "$ROOT/src"
go build -o "$WORK/ackstub" ./cmd/ackstub
go build -o "$WORK/gateway" ./cmd/gateway

export GATEWAY_ID=gw-test
export SENSOR_ID=sensor-1
export GATEWAY_MQTT_BROKER_URL=ssl://localhost:8883
export GATEWAY_MQTT_CLIENT_ID=gw-test-client
export GATEWAY_MQTT_USERNAME=gw-test
export GATEWAY_MQTT_PASSWORD=test-pass
export GATEWAY_MQTT_CA_FILE="$WORK/certs/ca.crt"
export GATEWAY_OUTBOX_PATH="$WORK/outbox.db"
export GATEWAY_SAMPLE_RATE_HZ=1000
export GATEWAY_SAMPLES_PER_BATCH=100

"$WORK/ackstub" -broker "$GATEWAY_MQTT_BROKER_URL" -ca "$GATEWAY_MQTT_CA_FILE" \
  -user "$GATEWAY_MQTT_USERNAME" -pass "$GATEWAY_MQTT_PASSWORD" \
  -gateway "$GATEWAY_ID" -count "$BATCHES" -timeout 90s >"$WORK/ack.log" 2>&1 &
ACK_PID=$!

set +e
"$WORK/gateway" run -batches "$BATCHES" -completion-timeout 15s >"$WORK/gw.log" 2>&1
GW_RC=$?
wait "$ACK_PID"
ACK_RC=$?
set -e

echo "=== gateway exit $GW_RC, ackstub exit $ACK_RC ==="
echo "--- ackstub (tail) ---"
tail -5 "$WORK/ack.log"
echo "--- gateway (tail) ---"
tail -12 "$WORK/gw.log"
echo "--- outbox after drain ---"
"$WORK/gateway" count 2>&1 | tail -5

if [ "$GW_RC" -ne 0 ] || [ "$ACK_RC" -ne 0 ]; then
  echo "LEVEL 2 FAILED"
  exit 1
fi
echo "LEVEL 2 PASS"
