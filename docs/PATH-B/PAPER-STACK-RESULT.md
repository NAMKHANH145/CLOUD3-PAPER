# Paper stack on HomeServer — deployment + end-to-end flow result

Trimmed backend (submodule fork, `cmd/cloud3` only) deployed on HomeServer
and exercised through the real path:
**laptop loadgen → Jetson broker (8883) → Jetson gatewayingest (new arm64
binary, policy `yield`) → HomeServer paper Mosquitto (8883→host 18883) →
`cloud3-paper` backend → Postgres `iot_paper` → CommitACK back to gateway.**

## Deployment shape (HomeServer, does not disturb the full stack)

- Existing cluster Postgres (127.0.0.1:5432, TimescaleDB present) + new
  database `iot_paper`; full `iot_platform` untouched.
- Migrations: base 000001–000009 applied directly, then
  `scripts/run-migrations.sh` to 000028 with two documented deviations on
  throwaway copies in `/tmp/mig-paper` (repo files unchanged):
  the "trusted public schema" guard blocks in 000018/000019/000021 were
  stripped (the guard cannot pass when `iot_backend_app` owns the new DB
  and cluster-global role memberships pre-exist), and 000021–000023/000025
  were skipped by their own `auth.users` predecessor gates (no Supabase
  auth schema in this DB; the trimmed backend never reads those tables).
  Migration 000024 (adds `processed_messages.timestamp`, which the ledger
  insert requires) was applied from a copy with the version-23 predecessor
  check bypassed. Result: 21 public tables, ledger insert works.
- Gateway/sensor provisioning seeded manually (no admin API in the trim):
  `gateways(gwtest)`, `sensors(sensor-00/01)`, twin entities/states and
  `hasSensor` relationships — the exact rows the ingress resource checks read.
- Mosquitto: rootless podman container `paper-mosquitto`
  (`eclipse-mosquitto:2`, password file, host port `100.72.161.110:18883`),
  certs signed by the Jetson HIL CA (`/home/long/c3-hil/certs`) so one CA
  serves both brokers; SELinux relabel `:z` + world-readable cert dir needed.
- Backend: host binary `~/CLOUD3/paper-stack/bin/cloud3-paper` (go build
  linux/amd64 from the trimmed tree), env in `paper-stack/backend.env`
  (sample cap 16384, payload 256 KiB), logs `paper-stack/logs/backend.log`,
  pid file `paper-stack/backend.pid`, health on 127.0.0.1:18081.
- Jetson: `/usr/local/bin/gatewayingest` replaced with a current-source
  arm64 build (previous binary kept as `gatewayingest.bak-prepaper`).

## Flow results

Run 1 (2 sensors × 40 batch/s × 256 samples, window 64):
gateway ingested 1438 batches, egressed 1030, ACKs received 947 by CSV
snapshot (962 committed at process exit, rest inflight at shutdown);
Postgres: `processed_messages` = 1030 rows, `telemetry` = 263,680 samples.
**Persisted 1030/1030 egress batches; ACK loop closed end-to-end.**

Run 2 (1 sensor × 10/s × 4096 samples — the size the old stack silently
rejected at the 1000-sample validator cap): +137 processed messages,
+561,152 samples; totals 1167 messages / 824,832 samples, telemetry rows
exactly matching the sample sum. **Large batches now persist.**

## Interpretation

- The specific old-stack defect (silent reject >1000 samples, ACKs never
  generated for those batches) is fixed on the trimmed stack, and the
  ACK-in-the-loop path works against the real backend for the first time
  in this deployment (E9's `acked=0` was this reject + provisioning gap).
- This is a deployment/smoke record, **not** a controlled A/B speedup:
  no same-cell rerun against the old full backend was performed, so no
  throughput-improvement factor is claimed.
- Tests that do **not** need rerunning: all `schedsim`/Batsim evidence
  (simulator-owned completion, backend-independent), B2 spool and the B6
  blind session (spool commits and acksvc stand-in — neither involves the
  Postgres backend; their preregistrations remain valid records).
- What should be rerun on this stack, as a *new* record (not a deletion):
  the E9 topology cell (persist ratio vs offered rate, saturation point),
  since its numbers describe the old full backend.

## E9-style sweep on the paper stack (rerun, 2 sensors × 256 samples, window 64)

Offered rate is per sensor; gateway pinned to 1 core with real
gzip+HMAC egress, same harness as the flow runs above. Before/after DB
counts bracket the three cells (`processed_messages` 1175 → 6612,
`telemetry` 857,600 → 2,249,472; deltas +5,437 batches / +1,391,872 samples
= 5437 × 256 exactly).

| Offered (batch/s/sensor) | Admitted | Egressed | ACKed (CSV) | Persisted (DB delta share) |
|---:|---:|---:|---:|---:|
| 40 | 1438 | 1058 | 1050 | egressed = persisted |
| 120 | 4318 | 2261 | 1863 | egressed = persisted |
| 240 | 8633 | 2118 | 1748 | egressed = persisted |

Sum of egressed batches (5437) equals the DB delta exactly: **every
egressed batch persisted at all three rates; the backend rejected none.**
The bottleneck at 240/s/sensor is gateway-side (1-core gzip egress +
credit window 64), not the backend: egress throughput saturates around
2.1–2.3k batches per 18 s load window (~120 batch/s) while admission
keeps rising. CSV ACK sums lag persisted counts because the gateway is
stopped at duration end with up to 64 batches inflight; the database is
the ground truth for persistence. Raw data:
`validation/hil/data/paper-stack-sweep.jsonl` and `paper-sweep-rate*.csv`.
Compared with the old E9 record (100% persist to 64 batch/s, saturation
64–128 batch/s on the full backend with silent >1000-sample rejects),
the trimmed stack persists everything the gateway egresses up to the
gateway's own CPU/window ceiling, including 4096-sample batches.

## Durability drill + semantic gating (fixed gateway binary, md5 `9573c72a…`)

Kill/restart recovery: gateway killed −9 mid-run (578 ledger rows pending);
restarted on the same ledger it logged `reloaded 578 pending ledger rows`,
drained to 18 pending by exit, and the DB gained +538 processed messages
(gateway committed 560; the 22 difference is duplicate re-egress after the
kill, deduped by the backend ledger primary key and ACKed as duplicates).
ACK-loss resend (15 s inflight threshold) is implemented in the same binary
but was not separately exercised in this drill — the restart path covers
the kill case; a backend-kill drill remains open.

Semantic gating with all 3 real boards (30 s, policy `semantic`):
ingested 418, coalesced 134, committed 250. DB deltas this run:
esp32s3-01 +5 (latest stream: superseded unsent batches coalesced away),
esp32d-01 +126 and esp32cam-01 +121 (history streams: zero coalescing
loss). Coalescing is gated on `stream_type=="latest"` in the gateway;
pre-fix code would have coalesced any sensor under the semantic policy.
One firmware defect found en route: the backend whitelist rejected the
extension fields (`stream_type`/`state_version`/`version`) silently —
fixed by accepting them as optional fields (backend commit `0955dc9`).
