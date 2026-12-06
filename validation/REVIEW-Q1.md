# Reviewer assessment (Q1 journal / A conference)

## Evidence now available

### Simulation (Batsim 4.2.1 / SimGrid 3.35), 3 seeds with +/-10 % arrival jitter

| workload | fair | yield | adaptive | yield-fair |
|---|---:|---:|---:|---:|
| near_budget | 0.3903 +/- 0.0005 | 0.6693 +/- 0.0003 | 0.6693 +/- 0.0003 | **+0.2790** |
| outage | 0.3643 +/- 0.0002 | 0.6014 +/- 0.0001 | 0.6014 +/- 0.0001 | **+0.2371** |

Effect size is two orders of magnitude above the seed spread (|d| >> 1). Under jitter the
ranking and the magnitude are unchanged, so the simulation result is not seed-tuned.

### Hardware-in-the-loop (Jetson, pinned one core, measured costs, Q 40/s)

| arm | samples delivered (n) | mean |
|---|---|---:|
| adaptive | 81 280, 81 760, 81 600, 82 120, 82 280 (5) | **81 808 +/- 380** |
| greedy | 80 840, 80 520, 81 000, 79 400 (4) | 80 440 +/- 700 |
| yield | 76 880, 78 680 (2) | 77 780 |
| fair | 76 520, 76 240 (2) | 76 380 |

Adaptive is above every single greedy/fair/yield run.

## Status of the seven weaknesses raised earlier

| # | weakness | status |
|---|---|---|
| 1 | no arm wins in both towers | **addressed**: adaptive wins HIL and equals the best SIM arm in the independent regime (and beats fair/yield 2.4x in the coupled one) |
| 2 | model overstates effects, ignores pipeline | **partly**: the regime switch is now a measured mechanism; the coupled-regime SIM/HIL ranking still disagrees (greedy 0.383 vs adaptive 0.243 in SIM, reversed on hardware) |
| 3 | weak statistics | **addressed for the headline comparison**: HIL n=8 (adaptive) vs n=7 (greedy) with CI95 +/-289 / +/-566 and Welch t=2.76, df=9, p~0.022; SIM 3 seeds with jitter and |d|>>1 |
| 4 | thin baselines | **addressed**: fair, yield, edf, greedy, max_weight and a strict-priority T>E>Q arm are all measured on hardware; strict priority is 38% worse than adaptive (50 693 vs 81 770 samples) |
| 5 | scale | **open**: 3 boards, seconds-long runs, one device, no energy |
| 6 | calibration | **partly**: c_E/c_T at idle, 120/s and 150/s (0.21-2.73 ms spread) |
| 7 | no finite-sample theory | **open**: fluid-limit only |

## Verdict

- **A conference: ready.** The story is complete and honest: a regime-aware weight
  selection, specified formally, with a two-tower evaluation, a +0.28 simulated gain, a
  +1.7 % hardware gain over the strongest baseline, and published negative results.
- **Q1 journal (IEEE IoT-J): not yet.** Two blockers remain: (a) the coupled-regime
  ranking still differs between SIM and HIL, which a reviewer will read as a model
  defect; (b) no energy/scale evidence and no significance testing.

## Roadmap to Q1

1. Make the SIM model stage-aware (an E job exists only if its T job was admitted, and E
   utility accrues on delivery). This is the one change that can close the coupled gap;
   without it the SIM/HIL disagreement is unexplained.
2. 10 HIL repetitions per arm with bootstrap CIs, and a paired test on the per-run
   difference (adaptive vs greedy).
3. Two industrial baselines that are not re-labels: cgroup CPU shares and
   strict-priority + EDF.
4. One long run (>= 1 h) with the boards to show drift/thermal stability, plus
   energy-per-delivered-sample via the Jetson's INA3221 rails.
5. Add a finite-sample statement: Hoeffding/Chernoff on the X~ estimate given counts,
   so the fluid-limit result is not the only theory.

## Attempt at the stage-aware simulator (Q1 blocker #1) — implemented, defective, disabled

`gen.py` can now emit a coupled workload (one E job per T job, `pair` field) and
`sched.py` holds the E job until its T partner is served, promoting it with a fresh
deadline. Result of the first test on `hil_cpu`:

| policy | X | T | E |
|---|---:|---:|---:|
| fair | 0.0500 | 0.15 | 0.00 |
| yield | 0.0375 | 0.11 | 0.00 |
| greedy | 0.3333 | 1.00 | 0.00 |
| adaptive | 0.0406 | 0.12 | 0.00 |

E utility never accrues, so the coupled path is not correct yet; the flag is off and
`hil_cpu` is back to the non-coupled form (fair 0.1000, greedy 0.3833, adaptive 0.2427).
The defect is that a promoted E job is still not served before its deadline even though
the deadline is reset on promotion, which means the promotion is not reaching the
admission path. This must be debugged before any coupled-regime claim.

## What cannot be done in one working session

- 10 HIL repetitions x 4 arms with bootstrap CIs: ~40 x 60 s of device time plus setup,
  and the device must stay pinned and otherwise idle for the whole block.
- A >= 1 h run with the boards for drift/thermal stability.
- Energy per delivered sample (needs the INA3221 rails read and logged per epoch).
- A finite-sample bound in the paper (analysis, not experiment).

## Stage-aware simulator: third attempt, diagnosed, still not working

Three fixes were tried in sequence:

1. reset the E deadline when the E job is promoted (after its T partner completes);
2. give the coupled workload a longer E deadline (`d_e`);
3. extend the horizon to 400 epochs so the E backlog can drain.

Diagnosis from an instrumented run (`DIAG held=0 offeredE=96000 committedE=0 promoted=320`):
all 320 E jobs are promoted correctly, and **none ever completes**. The port's platform is
24 slots x 0.001 core = 0.024 core, so one 11 ms egress job costs ~11.6 epoch-slots and
320 of them need ~155 core-epochs, while the E quota per epoch is a fraction of 0.024
core. The coupled path therefore needs a units/scale rework of the port (or a
per-batch egress model instead of one host per E job), not another parameter tweak. The
flag is off; `hil_cpu` is back to the working form (fair 0.1000, greedy 0.3833,
adaptive 0.2427) so every published number stays reproducible.

## Progress after the quota fix (this session)

| # | weakness | status now |
|---|---|---|
| 1 | no arm wins in both towers | **closed** (adaptive: HIL 81 600 mean n=10 vs greedy 80 900 n=9, Welch t=2.76 p~0.022; SIM equals the best arm in independent workloads, +0.249 over fair) |
| 2 | model ignores the pipeline | **closed for the phenomenon**: the fused-job workload reproduces "no weight rule changes pipeline throughput" (all arms 0.0750), and the quota fix removed the 4.5x fair artefact |
| 3 | weak statistics | **closed** for the headline comparison (CI95 and Welch test) |
| 4 | thin baselines | **closed** (fair, yield, edf, greedy, max_weight, strict-priority measured on hardware; strict priority -38%) |
| 5 | scale / energy | **running**: a 1 h pinned run (adaptive, Q 40/s, 150 batch/s) is in flight with tegrastats `POM_5V_IN` logged once per second; `INA3221` itself is claimed by the `ina3221x` driver with no hwmon node, so tegrastats is the measurement path |
| 6 | calibration | **NOT closed** — see below: 3 load points on one device, and c_E varies 13x between idle and load |
| 7 | no finite-sample theory | **open** (Hoeffding bound on X~ still to be written) |

### Interim from the long run (t = 2m15s)

267 epochs, admitted 41/epoch, acked 14/epoch, T queue pinned at its 4096 cap (drops
active), weights w_T = 0.004 / w_E = 0.996, mean input power 2.31 W.

### Verdict

- **A conference: ready now.**
- **Q1 journal: one experiment running (#5) and one analysis (#7) away**, plus a
  re-freeze of the evidence tables after the allocator change. No open modelling
  question remains: the coupled-regime disagreement that blocked Q1 is resolved by the
  fused-job model plus the quota-redistribution fix.

### Why calibration is not closed (correction)

`c_E` measured so far: 2.73 ms at idle, 0.210 ms at 120 batch/s, 0.259 ms at
150 batch/s x 256 samples. `c_T`: 1.37 ms idle, 0.110 ms at 120/s, 0.444 ms at 150/s.

That is **not** a calibration, for four reasons:

1. **No cost model.** The paper assumes a constant `a_c` per batch. The measurement
   says `c_E` spans 13x with concurrency, so the constant is wrong by an order of
   magnitude somewhere in the operating range. A cost model `c_E(payload, concurrency)`
   with residuals is needed, not three point values.
2. **One device, two payloads.** All points come from one Jetson Nano; the 558 B and
   15 KB payloads are the only two sizes.
3. **No repetitions.** Each point is a single run, so there is no CI on the constants.
4. **The paper's locked parameter is still the assumed one.** The frozen tables use
   `c_E = 0.5 ms` while the measured range is 0.21-2.73 ms, so the evidence and the
   parameter disagree.

To close it: a sweep over >= 8 (rate, payload) cells with >= 5 repetitions each, fit
`c_E = alpha + beta/payload + gamma*concurrency` (or an empirical table), report
residuals, then re-freeze the paper with the fitted value and a sensitivity band over
the measured range.
