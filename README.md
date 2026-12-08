# CLOUD-3 — backlog-aware CPU scheduling for IoT gateways

Paper, gateway implementation, hardware testbed and both validation towers.

```
paper/                 IEEE manuscript (CLOUD-3-CPU.tex), figures, evidence notes
                       build:  cd paper && ./reproduce.sh   -> 16 pages
CLOUD-3-GATEWAY/       the algorithm, in Go (src/), plus the frozen measurements/
validation/
  batsim/              SIM : Batsim 4.2.1 on SimGrid 3.35, 5 workloads x 6 policies
  hil/                 HIL : gateway on the Jetson, real ESP32 boards, backend, Postgres
backend/               cloud3-server (MQTT ingress -> Postgres) used by the HIL loop
firmware/              ESP32 node / esp32d / esp32cam firmware
docs/                  PLAN.md (work), PLAN-E.md (external validity), REVIEW-BACKLOG.md
                       (what is still open), THEORY-BOUND.md, PIPELINE-BOUNDARY.md,
                       PROPOSAL.md, ARCHITECTURE-PAPER.md (historical design prose)
```

## What runs where

| task | command |
|---|---|
| rebuild the paper | `cd paper && ./reproduce.sh` |
| gateway binary | `cd CLOUD-3-GATEWAY/src && go build ./... && go test ./internal/schedsim` |
| simulation | `python3 validation/batsim/gen.py && python3 validation/batsim/run_matrix.py` |
| hardware-in-the-loop | `validation/hil/env_check.sh` then `validation/hil/run_hil.py` |
| hardware rounds | `validation/hil/{a3_reps,a4_cpu_bound,a5_e1,rho_sweep,e3_two_gw,b3_cgroup}.sh` |
| what is still open | `docs/REVIEW-BACKLOG.md` |
| external Q1 review | `docs/REVIEWER-PROMPT.md` (paste into another agent) |
| reviewer round 1 | `docs/PEER-REVIEW-Q1-1.md` (verdict: reject; items in the backlog §R) |

## Status of the evidence

- Simulation: 5 workloads x 6 policies, 5 seeds with arrival jitter (SD < 0.001 except
  sustained 0.011 and uplink 0.038).
- Hardware, CPU-saturated (`-epasses 20000`, 79 % of a pinned core, n=6 per arm): equal
  weights 25 387 samples, realised yield 27 433, edf 28 427, fixed priority 30 240, greedy
  31 187, adaptive 31 220, max-weight 32 327 (spread 27.3 %; adaptive within 3.5 % of the
  best, Welch t = 1.09).
- Hardware, acknowledgement-limited (`-epasses 4000`, 3.5 % of a core, n=6 per arm): the
  same arms span 7.7 %. Energy under saturation: 3.97 / 4.23 / 4.91 mJ per delivered sample
  (adaptive / max-weight / equal weights). One hour pinned: 1.392 mJ per sample, throughput
  stable to 3.3 %.
- Withdrawn after the n=6 rerun: "five arms within 3 %", "fixed priority loses 38 %",
  "adaptive beats greedy (t = 2.76, p ~ 0.02)". See `validation/hil/CALIBRATION.md`.
- The `schedsim` Go package generates the paper's frozen tables; it is not a
  validation tower and is unit-tested.
- Frozen evidence commit: `4fcf644`. The allocator's quota-redistribution fix landed
  after it; the tables in the paper are the frozen ones and `paper/REPRO-MANIFEST.md` maps each to its record.

## Layout changes (2026-12-06)

`esp32*-firmware/` -> `firmware/`; `backend-src/` -> `backend/`; root documents,
`phase-b/` and `bench/` -> `docs/`. Scripts referencing the old paths were updated
(`CLOUD-3-GATEWAY/testbed/run-real-node.sh`, `docs/ARCHITECTURE-PAPER.md`).
