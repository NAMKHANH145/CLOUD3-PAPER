# Voided HIL Runs (Pre-Analysis Provisioning Log)

Recorded honestly prior to analysis per advisor audit requirement A6.

## HIL-6 Attempt 1 (2026-12-24 04:23–04:46 +07:00)
- **Voided runs (3 completed + 1 aborted):** `fair-r1`, `aimd_static-r1`, `yield-r1` (plus aborted `aimd_static-r2`).
- **Reason:** `provisioning_missing_sensor_rows` (and missing twin graph entries) — `iot_paper` on HomeServer had `esp32cam-01`, `esp32d-01`, `esp32s3-01` registered only under `gw-test`, not under `gw-test-s1`/`gw-test-s2`.
- **Observed symptom:** `e1_ack = 0`, `e2_ack = 0`, `q_ack1 = q_ack2 = 0.000`, backend logged `reason_code=unknown_sensor` (and after adding `sensors`, `reason_code=resource_graph_incomplete` until `twin_entities`, `twin_states`, and `twin_relationships` were added for all 6 pairs).
- **Fix verified before relaunch:** 30 s live smoke test passed 4/4 checks (`E1: ack=71, nack=103, q_ack1=0.4080`; `E2: ack=385, nack=0, q_ack2=1.0000`; `t_drops=0`; `cpu_khz=1479000`; `tegrastats` 24 lines).
