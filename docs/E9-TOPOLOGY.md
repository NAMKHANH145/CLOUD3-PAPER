# E9 — the deployment topology end to end

The shape the paper is about: **laptop simulated nodes → one Jetson Nano gateway → HomeServer
backend (PostgreSQL)**, over TLS, with the backend subscribing to `gateways/+/telemetry/#`.

| leg | what runs | where |
|---|---|---|
| nodes | `cmd/loadgen`, four sensors, 256-sample batches (65 kB) | laptop |
| broker | mosquitto TLS 8883, CA `cloud3-hil-ca` | Jetson |
| gateway | `cmd/gatewayingest` (arm64 build), pinned to one core | Jetson |
| backend | `cloud3-server` (`MQTT_INGRESS_ENABLED=true`), durable Postgres commit | HomeServer |

Data: `validation/hil/data/e9-topology.jsonl`.

| offered per sensor | offered batches | samples offered | samples persisted | ratio |
|---:|---:|---:|---:|---:|
| 8 /s | 796 | 203 776 | 203 776 | **1.000** |
| 16 /s | 1 596 | 408 576 | 408 576 | **1.000** |
| 32 /s | 3 196 | 818 176 | 331 520 | 0.405 |

Reading: the whole chain — laptop, TLS broker, the board's gateway, the tailnet link and the
backend's durable commit — carries up to **64 batch/s (16 per sensor)** without losing a sample,
and saturates between 64 and 128 batch/s. The ceiling is consistent with the board's measured
acknowledgement-limited capacity (20-60 batch/s in `CALIBRATION.md`): the loss is capacity, not a
bug.

Two facts worth keeping:
1. The backend rejects any batch above `TELEMETRY_MAX_SAMPLES_PER_MESSAGE` (default 1000) without
   logging a warning at the default level. Earlier attempts with 1 024 and 65 536-sample batches
   produced zero rows for that reason. The paper's CPU-bound rounds therefore cannot use this
   backend as-is; they use the spool and a stand-in acknowledgement service.
2. Through the real backend the gateway reports `acked=0` even when the samples are persisted: the
   backend's acknowledgement path is `gateways/<gw>/acks/#`, which the device does not subscribe
   to in this configuration. The telemetry path is durable; the acknowledgement metric is not
   available end to end.

This closes the "real backend durable commit on the second class" item for the laptop→Jetson path
at ≤ 64 batch/s, and it is the only end-to-end run in the evidence set that uses the real
backend rather than `acksvc`.
