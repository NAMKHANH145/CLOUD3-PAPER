# Connectivity check + roles (read-only SSH)

User says no ESP32 now, but homeserver backend + Jetson Nano gateway active; this session **checked** read-only.

## Checked (read-only; no remote writes, no messages sent)

- `ssh homeserver` -> `SSH_OK`, host `HomeServer`.
- `cloud3-server.service` -> **active(running)**; binary `/home/namkhanh/CLOUD3/CLOUD3-SERVER/bin/cloud3-server`; listen `*:8080`.
- `GET http://127.0.0.1:8080/readyz` -> **503** `telemetry ingress transport is not connected`. `cloud3-server` logs `mqtt ingress transport connect failed event=connect_failed reason_code=mqtt_connection_unavailable`. **Not ready=200**. `18085` 200 is Adminer, not cloud3-server; `18090` other service; ignore.
- No `mosquitto` / `c3-realbackend-broker` active; no MQTT `1883/1884/1885/1886/8883/8884` listener; no `mosquitto_pub`. No message published.
- `MQTT_BROKER_URL=ssl://100.89.132.84:8883` (password not printed); TCP `100.89.132.84:8883` -> **connection refused** from laptop + homeserver. CA exists `/home/namkhanh/CLOUD3/CLOUD3-SERVER/certs/mqtt-ca.crt`; no broker server cert/key found. `MQTT_TLS_CA_FILE` key present.
- `ssh root@100.80.1.14` -> `SSH_OK`, host `sanslabthayvinh` (Jetson Nano `aarch64`, Tegra 4.9).
- Jetson: `cloud3-server`, `gatewayingest`, `mosquitto` inactive; no matching processes; no `mosquitto_pub`; no MQTT listener; no `gatewayingest` binary; `/home/long/c3-e2e/tcp_forward.py` exists but not running.
- **No remote service started, no config changed, no DB row written, no secret printed.**

## Roles unchanged

- **Node/laptop** = publish synthetic sensor `telemetry_batch` later as `laptop-01`, not gateway.
- **Gateway** = Jetson `gatewayingest` + durable outbox + CPU scheduler; retains `quota_yield_coalesce`/`fair_queue` decisions; no policy change.
- **Server** = homeserver `cloud3-server` + backend DB; receives committed streams; not the CPU scheduler.
- **MQTT/forwarder** = transport; readiness of transport must be checked separately; `readyz=200` alone not commit proof.
- User says later replace laptop with ESP32 Node; that is separate **B2 hardware verify**, not done now. No `semantic-on-HIL`, no field eval.

## What cannot run now

No synthetic Node message can be sent through the existing gateway because no MQTT broker + `gatewayingest` listener + backend `/readyz=200`. Cannot verify `committed` rows without writes. No claim B2/B3 hardware verify. Broker URL is known but TCP refused; no broker server cert/key found; no `gatewayingest` binary; no `mosquitto` package running. Need start broker + Jetson `gatewayingest` + backend ingress (read-only checks first), then send **separate synthetic** message to non-production topic/sensor and verify backend in a safe sandbox; not Phase A artifact.
