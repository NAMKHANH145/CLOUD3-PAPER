#!/usr/bin/env bash
# One-command pipeline for the REAL ESP32-S3 node:
#   ESP32-S3 (WiFi STA) -> MQTT 1883 broker on laptop -> capture -> replay.
# Does NOT change laptop networking. All traffic stays on the current WiFi.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FW="$(cd "$ROOT/../firmware/esp32-node-firmware" && pwd)"
OUT="${1:-$ROOT/measurements/real-node-$(date +%Y%m%d-%H%M%S)}"
mkdir -p "$OUT/certs"
BROKER=c3-real-node-broker
LAPIP="$(ip -4 -br addr show wlp0s20f3 2>/dev/null | awk '{split($3,a,"/"); print a[1]}')"
LAPIP="${LAPIP:-192.168.1.4}"

cleanup() { docker rm -f "$BROKER" >/dev/null 2>&1 || true; }
trap cleanup EXIT

openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
  -keyout "$OUT/certs/ca.key" -out "$OUT/certs/ca.crt" \
  -subj "/CN=CLOUD-3 test CA" >/dev/null 2>&1
openssl req -newkey rsa:2048 -nodes \
  -keyout "$OUT/certs/server.key" -out "$OUT/certs/server.csr" \
  -subj "/CN=localhost" >/dev/null 2>&1
printf 'subjectAltName=DNS:localhost,IP:127.0.0.1,IP:%s\nextendedKeyUsage=serverAuth\n' "$LAPIP" \
  > "$OUT/certs/server.ext"
openssl x509 -req -in "$OUT/certs/server.csr" -days 1 \
  -CA "$OUT/certs/ca.crt" -CAkey "$OUT/certs/ca.key" -CAcreateserial \
  -extfile "$OUT/certs/server.ext" -out "$OUT/certs/server.crt" >/dev/null 2>&1
chmod 644 "$OUT/certs/server.key"

docker run -d --name "$BROKER" -p 1883:1883 -p 8883:8883 -p 8884:8884 \
  -v "$OUT/certs:/mosquitto/certs:ro" \
  -v "$ROOT/testbed/mosquitto-real-node.conf:/mosquitto/config/mosquitto.conf:ro" \
  eclipse-mosquitto:2 >/dev/null
for _ in $(seq 1 50); do
  if (exec 3<>/dev/tcp/127.0.0.1/1883) 2>/dev/null; then exec 3<&-; break; fi
  sleep 0.1
done
echo "broker up on $LAPIP:1883"

# Capture real node telemetry to CSV + JSONL.
python3 "$FW/tools/capture_real_node.py" \
  --port /dev/ttyACM1 --seconds "${CAPTURE_SEC:-90}" --out "$OUT/captured"

# Replay the captured real trace into the broker; --nodes replicates it.
python3 "$FW/tools/replay_to_broker.py" \
  --payloads "$OUT/captured/payloads.jsonl" \
  --broker 127.0.0.1 --port 1883 \
  --nodes "${NODES:-8}" --speed "${SPEED:-1}" \
  --duration "${DURATION:-0}" > "$OUT/replay-summary.json"

cat "$OUT/replay-summary.json"
echo "WORK=$OUT"
