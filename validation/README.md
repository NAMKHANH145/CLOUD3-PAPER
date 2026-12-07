# validation/ — two towers only

```
validation/
  batsim/     SIM  : Batsim 4.2.1 on SimGrid 3.35 (owns time and completion)
  hil/        HIL  : gateway on the Jetson + real board traffic + backend
```

The Go simulator (`CLOUD-3-GATEWAY/src/internal/schedsim`) is **not** a validation
tower: it is the component that generates the paper's frozen evidence tables and is
unit-tested. Deleting it would make Tables X-XIII unreproducible, so it stays, but
nothing new is validated with it.

Removed on 2026-12-06: the second SimGrid harness (`validation/simgrid/`), duplicate result
files and stale scratch logs. Removed on 2026-12-08: the superseded HIL notes
(`hil/RESULT.md`, `hil/ADAPTIVE.md`), `validation/PLAN.md` and `hil/results-ab.jsonl`; their
content lives in `hil/CALIBRATION.md`, which is the single record of the hardware rounds.

## What each hardware script produced

| script | experiment | record |
|---|---|---|
| `hil/calibrate.py` | A2 cost model, 50 runs | `hil/CALIBRATION.md` §A2 |
| `hil/energy_sweep.sh` | A1 energy, 6 arms, ack-limited | §A1 |
| `hil/a3_reps.sh` | A3 repetitions, n=6, one definition | §A3 |
| `hil/a4_cpu_bound.sh` | A4 CPU-saturated comparison (the main hardware result) | §A4 |
| `hil/a5_e1.sh` | A5 energy at saturation + E1b core scaling | §A5, §E1b |
| `hil/rho_sweep.sh` | declared/real egress cost sweep, the crossover | §Rho sweep |
| `hil/e3_two_gw.sh` | two gateway instances | §E3 |
| `hil/b3_cgroup.sh` | cgroup proportional-share baseline | §B3 |
| `hil/env_check.sh` | seven environment gates before any run | — |

Cross-device (E2) ran on the x86 workstation with the amd64 build; the commands are in
`hil/CALIBRATION.md` §E2. Data for every table is under `hil/data/*.jsonl`.
