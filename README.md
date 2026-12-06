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
docs/                  proposal, architecture, phase-b evidence, bench, claim maps
```

## What runs where

| task | command |
|---|---|
| rebuild the paper | `cd paper && ./reproduce.sh` |
| gateway binary | `cd CLOUD-3-GATEWAY/src && go build ./... && go test ./internal/schedsim` |
| simulation | `python3 validation/batsim/gen.py && python3 validation/batsim/run_matrix.py` |
| hardware-in-the-loop | `validation/hil/env_check.sh` then `validation/hil/run_hil.py` |

## Status of the evidence

- Simulation: 5 workloads x 6 policies, 3 seeds with arrival jitter.
- Hardware: 6 policy arms on a pinned Jetson core with Q load; adaptive vs greedy
  n=10/9, Welch t=2.76, p~0.022.
- The `schedsim` Go package generates the paper's frozen tables; it is not a
  validation tower and is unit-tested.
- Frozen evidence commit: `4fcf644`. The allocator's quota-redistribution fix landed
  after it, so the tables must be re-frozen before submission.

## Layout changes (2026-12-06)

`esp32*-firmware/` -> `firmware/`; `backend-src/` -> `backend/`; root documents,
`phase-b/` and `bench/` -> `docs/`. Scripts referencing the old paths were updated
(`CLOUD-3-GATEWAY/testbed/run-real-node.sh`, `docs/ARCHITECTURE-PAPER.md`).
