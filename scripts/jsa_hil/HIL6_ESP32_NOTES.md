# HIL-6 Wiring Notes — 3 Real ESP32 Boards into 2-Sink Pipeline (No Firmware Changes)

**Status:** Verified against `CLOUD-3-GATEWAY/src/cmd/gatewayingest/{main.go,d2.go}` on branch `jsa-major-revision` and live Mosquitto traffic on Jetson Nano (`root@100.80.1.14`, 2026-12-24).

## 1. Zero-Firmware-Change Ingress Path

1. All 3 physical ESP32 boards already stream v1 JSON `telemetry_batch` payloads (`sample_count=40`, `sample_interval_us=2500`, ~4.6–4.8 msg/s each, ~14.1 msg/s total) over Wi-Fi to the Mosquitto broker on Jetson Nano (`pid=26404`, `/home/long/c3-hil/mosquitto.conf`, TCP listener **`192.168.1.5:1886`**):
   - `gateways/gw-test/telemetry/esp32cam-01` (`192.168.1.2`, MAC `80:f3:da:aa:dc:78`, `history`, ~4.60 msg/s, 618.6 B)
   - `gateways/gw-test/telemetry/esp32d-01` (`192.168.1.10`, MAC `30:c9:22:e2:62:c4`, `history`, ~4.73 msg/s, 617.7 B)
   - `gateways/gw-test/telemetry/esp32s3-01` (`192.168.1.6`, MAC `9c:13:9e:f2:9b:bc`, `latest`, ~4.80 msg/s, 615.8 B)
2. The **same** Mosquitto process (`pid=26404`) serves TLS listener **`:8883`** with CA `/home/long/c3-hil/certs/ca.crt`.
3. `gatewayingest` always connects with TLS v1.2+ (`d2.go:316`), so pass `-broker-in ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt`.
4. Pass **`-backend-topic`** (`main.go:288` → `cfg.fromBackend` at `main.go:334`) and **`-gateway gw-test`**:
   - `d2.go:668-671` switches `nodeTopic` from `gateways/<gw>/node/+` to **`gateways/gw-test/telemetry/+`**, matching all 3 live ESP32 topics verbatim.
5. Pass **`-sinks 2`** (`main.go:312`, `d2.go:274-293`):
   - `d2.go:341-345` maps outgoing egress topics to `gateways/gw-test-s1/telemetry/<sensor>` (sink `E1`) and `gateways/gw-test-s2/telemetry/<sensor>` (sink `E2`).
   - `d2.go:641-647` preserves uniqueness across batches using `b.MessageID` + `b.FirstSequence` (`sample_count=40 > 0`).
   - `d2.go:634-639` suppresses self-echo via `ownPublished[s][uid]`, and `d2.go:204-226` (`rewritePayloadForSink`) updates `gateway_id` and appends `attempt_nonce` per sink before publishing.
   - `d2.go:683` subscribes to `gateways/gw-test-s1/acks/#` and `gateways/gw-test-s2/acks/#` for terminal ACKs/NACKs.

## 2. Exact Launch Pattern (Jetson Nano, `gatewayingest` built on `jsa-major-revision`)

```bash
./gatewayingest-d2 \
  -d2-mode \
  -sinks 2 \
  -backend-topic \
  -gateway gw-test \
  -broker-in ssl://127.0.0.1:8883 \
  -broker-out ssl://<ACK_HOST_OR_LOCAL>:8883 \
  -broker-out2 ssl://<ACK_HOST_OR_LOCAL>:8883 \
  -ca /home/long/c3-hil/certs/ca.crt \
  -ewma-bias-correct \
  -phase-align-s 120 \
  -sign-alg rsa3072 \
  -policy <yield|equal_cb_fixed|aimd_static|...> \
  -duration 240s \
  -epoch-out <run>.csv
```

## 3. Pre-Run Checks for HIL-6
- Verify all 3 topics still emit at ~4–5 msg/s before starting each block (`timeout 5 mosquitto_sub -h 127.0.0.1 -p 1886 -t 'gateways/gw-test/telemetry/+' -C 15`).
- Check `sqlite_rem`, `e1_crt`, `e2_crt`, `t_drops == 0`, and `cpu_khz == 1479000` in the output epoch CSV.
- Because the 3 physical boards generate ~14.1 msg/s (`40` samples/batch), explicitly log the actual offered rate (vs. the synthetic `lg-x86` `12 batch/s × 2` load in HIL-1..HIL-5) in the HIL-6 report.
