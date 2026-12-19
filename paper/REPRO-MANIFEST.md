# REPRO-MANIFEST — every number in the paper, its raw record and the command that made it

Commit `4fcf644` is the frozen evidence commit; the tag `q1-submission` marks the submitted
manuscript. Paths are relative to the repository root. `HIL` = `validation/hil`, `BAT` =
`validation/batsim`.

## Hardware-in-the-loop (Jetson Nano, one pinned core)

| Result in the paper | Raw record | Producer | Notes |
|---|---|---|---|
| `tab:hwcpu` 27.3 % spread, seven arms, n=6 | `HIL/data/a4-cpu-bound.jsonl` | `HIL/a4_cpu_bound.sh` | `-epasses 20000`, 79 % of a core |
| Ack-limited control, 7.7 % | `HIL/data/a3-reps.jsonl` | `HIL/a3_reps.sh` | 3.5 % of a core |
| Energy per sample, 3.97/4.23/4.91 mJ | `HIL/data/energy_summary.json`, `HIL/data/power.csv.gz` | `HIL/energy_sweep.sh` | `tegrastats POM_5V_IN` |
| Cost model `c_E = 121 µs + 0.2 µs·s + 3.55 ms/rate` | `HIL/data/calibration.jsonl` | `HIL/calibrate.py` | 50 runs, 10 cells |
| Backpressure vector, 33 567 | `HIL/data/x4-backpressure.jsonl` | `HIL/x_remaining.sh` | |
| Work-weighted 33 580, cost-differential 12 167, demand 32 633 | `HIL/data/x6-work-weighting.jsonl`, `x7-demand.jsonl` | `HIL/x6_wip.sh`, `HIL/x7_demand.sh` | |
| cgroup 90/10 +10.4 %, 75/25 +6.6 %, 50/50 ns | `HIL/data/b3.raw.jsonl` | `HIL/b3_cgroup.sh` | counter columns are cumulative CPU seconds |
| Core scaling (1/2/4 cores) | `HIL/data/e1b-cores-cpu.jsonl` | `HIL/e1_cores.sh` | loadgen pinned to core 3 |
| Two gateways, one credential scope | `HIL/data/e3.raw.jsonl` | `HIL/e3_two_gw.sh` | accounting is local, not multi-tenant |
| Declared-cost sweep | `HIL/data/x1-threshold.jsonl` | `HIL/x1_threshold.sh` | selector uses the measured ratio |
| Three independent classes (inconclusive) | `HIL/data/x2-three-class.jsonl` | `HIL/x_remaining.sh` | 3.5 % of a core |
| Work-conserving dispatch rejected | `HIL/data/x9-work-conserving.jsonl` | `HIL/x9_workconserving.sh` | +3.1 %, pre-registered 15 % |
| Async publisher rejected | `HIL/data/x11-async-publish.jsonl` | `HIL/x11_asyncpub.sh` | −7 % |
| Selector crossing attempt (negative) | `HIL/data/s1-crossing.jsonl` | `HIL/s1_crossing.sh` | ρ and CPU saturation are coupled |

## Second device class (x86, real gzip egress)

| Result in the paper | Raw record | Producer |
|---|---|---|
| Seven arms with a real transform: equal weights −17 to −23 %, fixed priority −66.6 % | `HIL/data/e4-real-egress.jsonl` | `HIL/e4_x86_real_egress.sh` + `cmd/acksvc` |
| E6 spool CPU-bound, seven arms | greedy +55.8 % (t=3.4), max-weight +32.6 % (t=2.0), adaptive −5.4 % (n.s.), fixed priority −59.2 % (t=−4.7); CPU 81–86 % | `HIL/data/e6-spool-cpubound.jsonl` | `HIL/e6_spool_cpu_bound.sh` + `cmd/acksvc` + `cmd/gatewayingest` (spool, per-batch gzip/HMAC/AES). **Caveat:** spool-mode `earned` was not incremented before the fix, so the spool yield arm in this record ran prior-density weights (see `docs/PATH-B/EVIDENCE.md`) |
| Measured ρ 0.62–1.20, yield +18 % at 131 072 samples | `HIL/data/e5-rho-real.jsonl` | `HIL/e5_rho_real.sh` |
| Mechanism grid on the same configuration | backlog +42.9 %, demand-proportional, priority-drop −59.2 %, semantic coalescing −81.5 % | `HIL/data/e6b-mechanisms.jsonl` | `HIL/e6b_mechanisms.sh` |
| On-device Jetson check (negative control) | all seven vectors 132/132, board does not enter the CPU-bound corner | `HIL/data/e7-jetson-cpu-bound.jsonl` | `HIL/e7_jetson_cpu_bound.sh` |
| Pre-registered blind feasibility session | no vector inside the 7 % band; test not predictive | `HIL/data/e8-blind.jsonl` | `HIL/e8_blind_feasibility.sh`, `HIL/e8_analyze.py` |
| Node scaling | 79–81 batch/s from 100 to 10 000 logical nodes | `HIL/data/scale-nodes.jsonl` | `HIL` load generator + `cmd/nodesim` |
| End-to-end topology (laptop → board → real backend) | 100 % of samples persisted to 64 batch/s, saturation 64–128 | `HIL/data/e9-topology.jsonl` | `cmd/loadgen`, `cmd/gatewayingest`, `cloud3-server` on HomeServer |
| 4.9 % spread on the same broker/backend | `HIL/data/e2-laptop.jsonl` | `HIL/run_hil.py` |

The artifact also contains `internal/schedsim/whittle.go`, a finite-state Whittle-index queue
used by unit tests only: no measurement in this paper uses it, and it is not a baseline here.

The x86 harness needs a local broker over TLS: any mosquitto instance with a CA the gateway
trusts (`-ca`), plus `cmd/acksvc` which acknowledges every batch so no uplink is required.

## Simulation

| Result in the paper | Raw record | Producer |
|---|---|---|
| `tab:batsim` five workloads × six seeds | `validation/batsim/results/*.jsonl` | `BAT/gen.py`, `BAT/run_matrix.py`, `BAT/run_pair.py`, `BAT/sched.py` |
| ρ-crossing family (degenerate, negative) | `validation/batsim/results/rho-crossing.jsonl` | `BAT/run_rho.py` |
| Gate tables, trace replays, 36-instance grid | frozen CSV in `validation/hil/data/` and the JSONL records | `validation/hil/run_hil.py` (the old `validation/simgrid` tree was removed; the tables it produced are frozen in the records) |

## Figures

`paper/make_figures.py` writes `paper/figures/*.pdf`, and `paper/reproduce.sh` runs it before
LaTeX. Two sources feed it: the JSONL records above (F14 and the hardware panel) and frozen CSVs
from the earlier simulation rounds (the remaining figures, which are unchanged since those rounds).
No figure is hand-edited.

## Rebuild

```
cd paper && ./reproduce.sh          # figures -> pdflatex -> bibtex -> pdflatex x2 -> page check
```

Expects 12 pages, no overfull boxes, no undefined references, and prints the frozen evidence
commit. The LaTeX tree needs no network access.

## Post-freeze Path B records (not part of commit `4fcf644`)

| Result in the paper | Raw record | Producer |
|---|---|---|
| B6 blind envelope test (sign 3/4, rank 4/4) | `validation/hil/data/b6-blind.jsonl`, `b6-blind-result.json` | `validation/hil/b6_blind.sh` + `b6_analyze.py` (predictions hashed before runs, `docs/PATH-B/EVIDENCE.md`) |
| Q1-baseline confrontation (gate workloads) | `validation/q1-gate/seed*.csv`, `validation/q1-het/seed*.csv` | `cmd/eval -mode q1` / `-mode q1het` (`docs/PATH-B/EVIDENCE.md`) |
| Floors A/B + starvation cell (inconclusive) | `validation/hil/data/floors-ab.jsonl`, `starvation-ab.jsonl` (removed from worktree in cleanup; recoverable in Git history before `ea0ebba`) | `validation/hil/floors_ab.sh`, `starvation_ab.sh` (likewise in Git history) |
| H1 hardware confrontation, scarce + ACK-bound cells (56 runs) | `validation/hil/data/h1-boards.jsonl` | `validation/hil/h1_boards.sh` (`docs/PATH-B/EVIDENCE.md`) |
| R1 separation cell, ACK-bound long cell (24 runs, preregistered in `docs/PATH-B/EVIDENCE.md` §12) | `validation/hil/data/r1-separation.jsonl` | laptop loadgen → Jetson gateway (1 core) → HomeServer paper backend; result FAIL (yield −1.0% vs EEVDF, CI includes 0) |
| R2 efficiency-heterogeneity cell (32 runs, preregistered §13 incl. R2b amendment) | `validation/hil/data/r2-efficiency.jsonl` | all-local: loadgen → gateway (1 core, 1 ms query deadlines) → Postgres backend; result FAIL (yield −4.5% vs fair, CI includes 0) |
| R3 spool-corner cell (24 runs, preregistered §14) | `validation/hil/data/r3-spool.jsonl` | all-local spool egress, same heterogeneity; result FAIL as predicted (yield −1.5% vs EEVDF, CI includes 0) |
| R4 regime-shift cell (32 runs, preregistered §16) | `validation/hil/data/r4-shift.jsonl` | all-local, backend paused 20 s mid-run; result FAIL as predicted (yield −2.4% vs fair, CI includes 0; recovery egress lowest) |
| E-dominant hardware cell (75 runs) | `validation/hil/data/edominant.jsonl` — **truncated & removed**: aborted rerun overwrote the complete record (14 partial rows in Git history before `ea0ebba`, removed from worktree in cleanup) | Numbers analysed at run time, recorded in `docs/PATH-B/EVIDENCE.md`; table cannot be recomputed from the released JSONL |
| Paper-stack deployment + E9 sweep on trimmed backend | `validation/hil/data/paper-stack-sweep.jsonl`, `paper-sweep-rate*.csv` | `docs/PATH-B/EVIDENCE.md` (HomeServer `iot_paper` DB) |


## Revised Q1 hardware & simulation campaigns (windowed estimator, n=10)

| Result in the paper | Raw record | Producer |
|---|---|---|
| `tab:e4` x86 real gzip-9 ($n=10$ per policy, 7 arms) | `HIL/data/revised-e4.jsonl` | `cmd/gatewayingest` + `cmd/acksvc` + `cmd/loadgen` |
| `tab:hil` Revised Jetson ($n=10$ per arm across nominal, scarce, 5\,s stall, spool) | `HIL/data/revised-jetson.jsonl` | `cmd/gatewayingest` + `cmd/acksvc` + `cmd/loadgen` on Jetson |
| `fig:weights`, `fig:share` Scarce-CPU epoch traces | `HIL/data/revised-epoch/scarce-{arm}-r*.csv` | `cmd/gatewayingest -epoch-out` |
| `sec:envelope` Hysteresis FSM offline replay | `validation/hil/fsm_switch.py` | Replayed over `revised-epoch` and nominal/spool traces |
| `sec:sim` Windowed Q1 & 36-grid (`quota_yieldwq`, `quota_yieldwq_coalesce`) | `cmd/eval -mode q1` / `-mode q1het` | `schedsim` (`YieldWindow`, $\gamma=0.125$) |
| `sec:hil` Sustained 45\,s Jetson stall + load ($n=10$, 5 arms) | `HIL/data/revised-jetson-stall45s.jsonl` | `cmd/gatewayingest` + `cmd/acksvc` + `cmd/loadgen` on Jetson |
| `sec:hil` 150\,s Jetson durability & 90\,s online FSM | `HIL/data/revised-epoch/jdur-*.csv`, `jfsm-online.csv` | `cmd/gatewayingest -policy {yield,yield_legacy,fsm}` |
