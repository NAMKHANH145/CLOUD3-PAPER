# Firmware

The ESP32 node, `esp32d` and `esp32cam` images are built from ESP-IDF projects that are
large (150–180 MB each) and are kept in their own repositories rather than vendored here.
The pins and settings used for the measurements reported in the paper are:

| board | image | sample rate | batch |
|---|---|---|---|
| esp32s3-01 | `c3-node-s3` (ESP-IDF 6.1.1) | 5 batches/s | 40 samples |
| esp32d-01 | `c3-node-esp32d` | 5 batches/s | 40 samples |
| esp32cam-01 | `c3-node-esp32cam` | 5 batches/s | 40 samples |

Every board publishes strict v1 batches (`protocol_version=1`, `message_type=telemetry_batch`,
`boot_id`, `measured_at`, `sample_interval_us`) to `gateways/<gateway>/telemetry/<sensor>`
over MQTT/TLS on port 8883. The gateway rewrites `message_id` from the first sequence number,
which the harness accounts for by using a fresh sequence base per run.

A copy of the sources is available from the authors on request; the measurements in the paper
do not depend on them (all analysis runs on the released CSVs).
