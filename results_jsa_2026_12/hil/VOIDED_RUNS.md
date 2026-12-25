# Voided HIL Runs (Pre-Analysis Provisioning & Infrastructure Log)

Recorded transparently prior to analysis per advisor audit requirement A6. Zero valid runs were excluded post-analysis.

## 1. HIL-6 Attempt 1 — Missing Backend Sensor/Twin Registrations (2026-12-24 04:23–04:46 +07:00)
- **Voided runs (3 completed + 1 aborted):** `fair-r1`, `aimd_static-r1`, `yield-r1`, and aborted `aimd_static-r2`.
- **Reason:** `provisioning_missing_sensor_rows` (and missing twin graph entries) — `iot_paper` on HomeServer had `esp32cam-01`, `esp32d-01`, `esp32s3-01` registered only under `gw-test`, not under `gw-test-s1`/`gw-test-s2`.
- **Observed symptom:** `e1_ack = 0`, `e2_ack = 0`, `q_ack1 = q_ack2 = 0.000`, backend logged `reason_code=unknown_sensor` (and then `reason_code=resource_graph_incomplete` until `twin_entities`, `twin_states`, and `twin_relationships` were added for all 6 pairs).
- **Fix verified before relaunch:** 30 s live smoke test passed 4/4 checks (`E1: ack=71, nack=103, q_ack1=0.4080`; `E2: ack=385, nack=0, q_ack2=1.0000`; `t_drops=0`; `cpu_khz=1479000`).

## 2. HIL-1 Disk-Full Stalled Replicates — HomeServer Root Partition 100% Full (2026-12-25 10:02 +07:00)
- **Voided runs (2 replicates):** `hil1_core/b2_qhat-r7` (`X̃ = 0.5239`, `e1_ack = 188`, `e2_ack = 399`) and `hil1_core/aimd_rate-r8` (`X̃ = 0.5810`, `e1_ack = 942`, `e2_ack = 1315`), plus interrupted `hil2_envelope/080P_q70` `r5`.
- **Reason:** Overnight synthetic TimescaleDB uncompressed chunks (`_hyper_1_20_chunk` 33 GB, `_hyper_1_21_chunk` 25 GB, `_hyper_1_22_chunk` 11 GB) filled HomeServer `/` (`110G/110G`, 28 KB free), causing PostgreSQL commit stalls (`No space left on device`) and stopping `tmux hil_hs`.
- **Fix & archival:** Archived both stalled CSVs to `/root/cloud3-hil/voided_disk_full/hil1_core/`, dropped only the 3 overnight synthetic chunks (preserving all 11 historical compressed chunks and 51 `public.sensors` rows, freeing 79 GB → 28% disk usage), verified `healthz: OK` and clean `tc qdisc`, and cleanly re-ran both replicates with 0 warnings/retries.

## 3. Legacy Pre-Confirmation Voided Runs (Reference: `CLOUD3_Evidence_20261224/`)
- **23 preliminary single-sink runs:** 3 provisioning failures, 5 expired TLS certificates, and 15 unbound-deadline runs.
- **1 multi-sink pilot block:** Affected by host CPU 0 IRQ interference prior to pinning confirmation runs to isolated cores.
