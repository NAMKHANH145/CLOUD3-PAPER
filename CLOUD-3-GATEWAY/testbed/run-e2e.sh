#!/usr/bin/env bash
# Small end-to-end plumbing test: logical nodes -> TLS broker -> gateway ingest
# + epoch scheduler -> SQLite ledger -> egress -> backend stub (commit-then-ACK).
# This is an M2 integration check, NOT a baseline comparison or field evidence.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${1:-$(mktemp -d)}"
mkdir -p "$WORK/certs"
BROKER=c3-e2e-broker

cleanup() {
  docker rm -f "$BROKER" >/dev/null 2>&1 || true
}
trap cleanup EXIT

export PATH="${HOME}/sdk/go1.27.4/bin:${PATH}"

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
for c in backendstub gatewayingest nodesim; do
  go build -o "$WORK/$c" "./cmd/$c"
done

COMMON=(-broker ssl://localhost:8883 -ca "$WORK/certs/ca.crt" -user test -pass test -gateway gw-e2e)
"$WORK/backendstub" "${COMMON[@]}" -db "$WORK/backend.db" -timeout 60s -out "$WORK/acks.csv" \
  >"$WORK/backend.log" 2>&1 &
BACK_PID=$!
sleep 1
"$WORK/gatewayingest" "${COMMON[@]}" -db "$WORK/ledger.db" -epoch 500ms \
  -ccpu 4 -rcmd 0.10 -ce 0.0005 -command-at 9s -duration 40s \
  -epoch-out "$WORK/epochs.csv" >"$WORK/gateway.log" 2>&1 &
GW_PID=$!
sleep 1
"$WORK/nodesim" "${COMMON[@]}" -nodes 8 -rate 10 -batch 10 \
  -burst-rate 40 -burst-start 5s -burst-length 10s -duration 30s \
  -out "$WORK/nodes.csv" >"$WORK/nodes.log" 2>&1 &
NODE_PID=$!

wait "$NODE_PID" || true
sleep 5
kill -TERM "$GW_PID" 2>/dev/null || true
kill -TERM "$BACK_PID" 2>/dev/null || true
wait "$GW_PID" 2>/dev/null || true
wait "$BACK_PID" 2>/dev/null || true

echo "=== artifacts in $WORK ==="
echo "--- nodesim ---"; tail -2 "$WORK/nodes.log"
echo "--- gateway ---"; tail -4 "$WORK/gateway.log"
echo "--- backend ---"; tail -3 "$WORK/backend.log"
echo "--- epochs (head/tail) ---"; head -3 "$WORK/epochs.csv"; tail -3 "$WORK/epochs.csv"
echo "--- ACKs ---"; wc -l "$WORK/acks.csv"
python3 - "$WORK" <<'PY'
import sqlite3, sys, os
w=sys.argv[1]
for name in ('ledger.db','backend.db'):
    p=os.path.join(w,name)
    if not os.path.exists(p):
        print(name,'MISSING'); continue
    c=sqlite3.connect(p)
    for t in ('ledger','commit_log'):
        try:
            print(name, t, c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0])
        except Exception as e:
            print(name,t,'n/a')
    c.close()
PY
echo "WORK=$WORK"
