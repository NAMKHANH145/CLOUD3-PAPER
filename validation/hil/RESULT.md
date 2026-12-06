# Real-system HIL — findings and status (2026-12-06)

## Topology that is live

```
mosquitto_pub (TLS+CA, this machine)
  -> Jetson mosquitto:8883
  -> gatewayingest (yield|fair) on the Jetson
  -> gateways/gw-test/telemetry/<sensor>
  -> homeserver cloud3-server (readyz=200) -> Postgres iot_platform.telemetry
  -> acks gateways/gw-test/acks/#  -> gateway committed/inflight counters
```

## Fixes applied to the deployment

| item | before | now |
|---|---|---|
| backend broker URL | `ssl://100.89.132.84:8883` (cert SAN mismatch) | `ssl://100.80.1.14:8883` (SAN matches) |
| backend `readyz` | 503 (`mqtt_connection_unavailable`) | **200** |
| gateway binary | absent on the Jetson | arm64 build at `/usr/local/bin/gatewayingest` |
| gateway TLS | n/a | `--ca /home/long/c3-hil/certs/ca.crt` |

`MQTT_BROKER_URL` is the only backend setting changed; `.env` was backed up first.

## Protocol findings (all verified)

1. The backend only accepts the strict **v1 batch** (`protocol_version=1`,
   `message_type=telemetry_batch`, `boot_id`, `measured_at`, `sample_interval_us`).
   A legacy node payload is accepted by the gateway but silently never reaches
   Postgres.
2. The backend rejects a batch whose sample range **overlaps** an existing range for
   the same `(gateway, sensor)` (`reason=sequence_overlap`). A publisher must make
   `sample_count * sample_interval_us` no larger than the publishing period.
3. `gatewayingest` rewrites `message_id` to `<first 24 chars>|<first_sequence in hex>`,
   so two runs that reuse the same sequence range produce **identical ids** and every
   batch of the second run is deduplicated away. Harness fix: a fresh sequence base
   per run.
4. With the three fixes above, direct publishes are **10/10 committed** and gateway
   publishes are **10/10 committed**, so the pipeline itself is correct.

## Remaining defect: ingest throughput

At 15 batches/s x 128 samples the gateway ingests only part of the trace: two runs of
the *same* 120-batch trace report different `offered_T` (6.16e8 vs 4.74e8), i.e. the
loss happens at **ingest**, before scheduling. `pending` and `inflight` both reach 0,
so the drops are silent (QoS 0 subscription, single-threaded handler, one SQLite insert
per batch).

Consequence: the A/B from this load is not usable.

| policy | offered_T (ns) | xtilde_gw | committed |
|---|---:|---:|---:|
| fair | 6.16e8 | 0.6282 | 49 |
| yield | 4.74e8 | 0.6500 | 39 |

The two runs saw different offered load, so the difference is not a policy effect.

## Ingest fix (applied, verified locally)

`cmd/gatewayingest` now
1. subscribes to node traffic at **QoS 1** (was 0), and
2. buffers ledger rows and flushes them **once per epoch in one transaction**
   (was one SQLite insert per batch, which blocked the handler under load).

Verified on a local broker with the same 120 x 128 trace, two runs:

| run | offered_T (ns) | inflight | ingested |
|---|---:|---:|---:|
| 1 | 1420906567.992601 | 120 | 120/120 |
| 2 | 1420906567.992601 | 120 | 120/120 |

`offered_T` is now **bit-identical across runs** (before the fix it differed,
6.16e8 vs 4.74e8, which is what made the A/B unusable). `run_hil.py` now refuses a
result when the offered load differs by more than 0.5% between policies.

## Ingest drop point on the Jetson (measured)

With the fixed gateway, two runs of the same trace were compared at several rates
(128 samples per batch):

| rate (batch/s) | offered_T across two runs | verdict |
|---:|---|---|
| 4 | identical at 40 batches | safe |
| 5 | identical at 60 batches (710453283.996299) | safe |
| 8 | 6.51e8 vs 6.16e8 | lossy |
| 12 | 6.51e8 vs 7.10e8 | lossy |
| 15 | 1.11e9 vs 1.30e9 | lossy |

Cause of the earlier half-trace loss: the publisher spawned `mosquitto_pub` per batch,
i.e. a **full TLS handshake per message**, which saturated the old mosquitto 1.4.15
broker on the Jetson more than the payload did. The harness now publishes the whole
trace over **one persistent TLS connection** (paho-mqtt 2.1.0, QoS 1, wait for PUBACK).

## Real-system A/B (valid runs only)

A run counts only when `offered_T` is identical across policies (spread 0.0000%).

| run | policy | batches | committed | offered_T | xtilde_gw |
|---|---|---:|---:|---:|---:|
| ab1 | fair | 60 | 58 | 710453283.996299 | 0.6444 |
| ab1 | yield | 60 | 60 | 710453283.996299 | 0.6667 |
| ab4 | fair | 40 | 40 | 473635522.664200 | 0.6667 |
| ab4 | yield | 40 | 39 | 473635522.664200 | 0.6500 |

Two of the four paired runs were rejected (`offered_T` differed by 3.3% and 5.0%).

### Under CPU pressure — WITHDRAWN, the rule was degenerate

The first pinned runs showed yield 1-2 batches behind fair and were read as "the
yield rule costs on hardware". **That reading was wrong** and is withdrawn: the epoch
CSV shows `w_T = w_E = w_Q = 1/3` for the *yield* policy too, i.e. the rule was not
acting at all.

Cause: the ingest fix buffered ledger writes and dropped the `measure(0, ...)` that
had been wrapped around the old per-batch SQLite insert. `work_T` therefore stayed at
0, `WeightsFromYield` fell back to its priors, and the priors are chosen so that the
three classes get equal weights. Both policies ran the same allocation, so the
±1-2 batch differences were pure timing noise.

Fixed by attributing the ingest handler's own CPU to the T class. The rule now acts:

| policy | last-epoch weights (T, E, Q) | work (T, E, Q) s |
|---|---|---|
| fair | (0.3333, 0.3333, 0.3333) | (0.056, 0.180, 0.556) |
| yield | (0.7875, 0.2125, 0.0000) | (0.068, 0.252, 0.628) |

### Why there is no effect, and why that matches the theory

Measured CPU share over the run (work / elapsed time):

| class | cores used |
|---|---:|
| T | 0.0018 |
| E | 0.0065 |
| Q | 0.0163 |
| total | **~0.025 of one core (2.5 %)** |

The rule can only help when classes compete for a scarce CPU. At 2.5 % utilisation
every class already completes, so any policy difference must be noise; and it is:
after the fix the valid pairs are +0.0334 (ab8) and -0.0167 (ab9), i.e. ±1-2 batches
with random sign. The theory predicts exactly this: `w_c = y_c / V_c^off` reallocates
*work*, and with no backlog there is no work to reallocate.

## What this means for the paper## What this means for the paper

The hardware path is real and reproducible: 4 valid fair/yield pairs, identical offered
load, a working ack/commit loop, and the strict v1 protocol. It shows **no gain** from
the yield rule and a small loss under CPU pressure. That is an honest negative result
and it belongs in the limitations section, not in the positive claims.

## Synthetic E-class CPU pressure (a real cost, added on purpose)

`gatewayingest -epasses N` now runs a real numeric transform over each batch's samples
before publishing, and the measured time is charged to the E-class budget. Tested at
4 batches/s, 30 batches, 128 samples, q-rate 10:

| e-passes | E cores | total cores | offered_T spread | verdict |
|---:|---:|---:|---:|---|
| 32 000 | 0.099-0.115 | ~0.13 | 10.3-13.3 % | rejected (ingest loss) |
| 4 000 | ~0.10 | ~0.13 | 6.7-13.3 % | rejected (ingest loss) |
| 800 | ~0.03 | ~0.05 | **0.0000 %** | valid |

The single valid pair is **exactly identical**: fair `X̃ = 0.711111` and yield
`X̃ = 0.711111` (same committed 17, same `earned_T/E` to the last digit). The egress
budget is a per-epoch, whole-batch decision, so at this scale both rules end up
serving the same one batch per epoch.

## What would be needed to see an effect

1. **Make the CPU scarce.** At 2 000 samples per batch and 8 batches/s the gateway
   still uses 0.6 % of a core (and the backend rejects batches that large, so the ack
   loop breaks). This workload cannot saturate a Jetson; an honest hardware test needs
   either a real CPU-hungry egress step or an explicit CPU quota well below 100 %.
2. **Use real backend queries** instead of the synthetic `q-rate`, so Q is measured.
3. **Require three consistent pairs** (same sign, `offered_T` identical) before quoting
   any number.

## Status

The hardware path is real and reproducible (v1 protocol, TLS, acks, Postgres, epoch
CSV). It shows the rule is **neutral** at this utilisation, which is the regime the
theory itself requires for a gain to exist. No hardware benefit is claimed.
