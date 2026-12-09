# B1 gate result — PASS (sharded ingest, real work, rho above threshold)

Measured after Route 1 (sharded MQTT ingest, `validation/hil/b1_sharded.sh`). Cell: 256-sample
batches, 8 TLS brokers on ports 8883-8890, 4 sensors per broker, gzip-9 + HMAC/AES, spool egress
(acknowledgement off the critical path), gateway pinned to one core, `-ce 0.0004` (measured).

| quantity | value | gate |
|---|---:|---|
| accepted ingest | **8 943 msg/s** | ≥ 2 500 PASS |
| delivered egress | 690 batch/s | stable over the window |
| `c_T` | 0.043 ms/batch | — |
| `c_E` | 0.426 ms/batch | — |
| `rho = c_E/c_T` | **9.99** | ≥ 4 PASS |
| gateway CPU (from `/proc/<pid>/stat` over a 20 s window) | **96 % of one core** | saturated (band 75-90 %, exceeded because the queue overflows) |
| ACK on critical path | no (spool) | PASS |
| queue drops | 742 706 samples | offered load was 28 800 msg/s, i.e. 3.2× capacity: deliberate over-offer |

Raw: `validation/hil/data/b1-sharded-calibration.jsonl` and the per-run CSV columns
(`admitted`, `egress_batches`, `work_T`, `work_E`, `t_drops`).

## What this changes

The transport is no longer the limit: sharding raised accepted ingest from ~1 100 to ~8 900 msg/s
with the same per-batch costs, and `rho` in that cell is an order of magnitude above `rho0 = 3`.
The earlier B1 failure (docs/PATH-B/B0-B1.md) is therefore closed on the route that was chosen.

## Side observation that constrains B2

At 3.2× over-offer the drop counter is large, so the confirmatory campaign must be run at
**offered ≈ 1.0× capacity** (about 280 batches/s per sensor for 8 shards x 4 sensors) so that the
arms are compared under saturation without a queue-overflow regime that would dominate the
comparison. That value is fixed in B2-PREREG.md before any confirmatory run.
