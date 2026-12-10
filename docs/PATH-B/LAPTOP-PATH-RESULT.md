# Laptop path re-measurement — node simulator → gateway → backend (standard cell)

Re-measured after source cleanup to the submitted rule only
(`quota_yield`, gateway `-policy` default now `yield`). This is a
**standard-path smoke/re-measurement record (n=1 per arm, not
preregistered)**, not a replacement for the frozen evidence
(B6/H1/E-dominant/paper-stack). Raw data:
`validation/hil/data/laptop-path.jsonl` + `laptop-path-*.csv`.

## Setup (all on the laptop, one TLS broker 8883)

- Nodes: `cmd/loadgen`, 2 sensors, 256 samples/batch.
- Gateway: `cmd/gatewayingest`, `-ccpu 1`, `taskset -c 0`, real egress
  (`-egzip 9 -esign`), `-inflight-max 64`, `-q-rate 20`.
- Backend: `cmd/backendstub` — durable SQLite COMMIT **before** ACK
  (same commit-before-ACK contract as the paper Postgres backend in
  `backend/cmd/cloud3`; persistence ground truth = `commit_log` rows).
  The Postgres paper stack itself was not rerun locally; its HomeServer
  record remains `PAPER-STACK-RESULT.md`.
- Arms: `yield` (submitted) vs `fair`, same offered load, fresh DBs.

## Results

| cell | arm | offered | persisted (DB) | egressed | ACKs processed by gateway exit | q_answered / q_late | X̃_gw (last epoch) |
|---|---|---:|---:|---:|---:|---|---:|
| low40: 2×40/s, 30 s | yield | 2398 | **2398 (1.000)** | 2398 | 1680 | 749 / 0 | 0.800 |
| low40 | fair | 2398 | **2398 (1.000)** | 2398 | 1461 | 749 / 0 | 0.740 |
| sat120: 2×120/s, 20 s | yield | 4798 | **2509 (0.523)** | 2509 | 2166 | 620 / 10 | 0.626 |
| sat120 | fair | 4798 | **2244 (0.468)** | 2244 | 1413 | 630 / 0 | 0.526 |

## Reading

- Below saturation (low40) both arms persist everything: tie, as the
  envelope predicts when CPU is not the binding constraint.
- At saturation (sat120) yield persists **+265 batches (+11.8%)** over
  fair (2509 vs 2244; 642,304 vs 574,464 samples) and ends with higher
  gateway-side X̃ (0.626 vs 0.526), at the cost of 10 late queries
  (q_answered 620 vs 630). t_drops = 0 in all runs; both arms admitted
  everything, the leftover is pending in the gateway ledger at shutdown.
- Caveats: n=1/arm, laptop CPU ≠ Jetson, backend is the SQLite
  commit-before-ACK stand-in. ACKs *processed by gateway exit* lag
  persisted counts because the gateway stops at its duration with
  batches still in flight — the backend DB delta is the ground truth
  for persistence, same convention as the paper-stack sweep.

Reproduce: see README mục "Đường truyền chuẩn trên laptop" (rate 120 +
`taskset -c 0` for the saturated cell).
