# Plan to reach IEEE IoT-J (Q1) — remaining work

State at the time of writing: paper builds at 16 pages from frozen evidence `4fcf644`;
SIM and HIL towers exist; adaptive arm beats greedy on hardware (n=10/9, p~0.022);
a 1 h pinned run with power logging is in flight; calibration is NOT closed.

Everything below is ordered by dependency. `[blocked]` means it cannot start until the
previous item finishes; `[device]` means it occupies the Jetson and must not overlap
another device measurement.

## A. Finish the 1 h run (in flight) — `[device]`

- Collect `/tmp/epoch-long.csv` + `/tmp/power.csv`.
- Report: X~ drift over the hour, drop rate, thermal/clock stability, **J per delivered
  sample** (interim 1.46 mJ at 2.34 W).
- Acceptance: no monotonic degradation of X~ (drift < 5 % between first and last
  quarter) and a stable J/sample.

## B. Energy for every arm — `[device]`, ~1 h total

The 1 h run gives adaptive only. For the comparison table: 10 min per arm
(fair, yield, greedy, edf, max_weight, strict_priority) with the same power sampler.
- Acceptance: J/sample per arm with the same input power trace length, so the paper's
  energy column is measured, not estimated.

## C. Close the calibration — `[device]`, ~35 min

`validation/hil/calibrate.py`: 10 (rate x payload) cells x 5 reps, then:
- fit `c_E(payload, concurrency)` and `c_T(payload)`, report residuals;
- state the operating range where a constant `a_c` is within +-10 % (that is the
  assumption the paper actually needs);
- Acceptance: residuals table + an explicit validity window for the constant-cost model.

## D. Re-freeze the evidence — no device, ~30 min `[blocked by C]`

The allocator's quota-redistribution landed after `4fcf644` (fair 0.3896 -> 0.4240).
- Re-run `cmd/eval` grids, re-freeze into a new evidence commit, update STATS-LOCK.
- Acceptance: `reproduce.sh` reproduces every table number from the new commit; the
  paper's text matches (no stale +0.2020 / +0.3896).

## E. Finish the hardware repetitions — `[device]`, ~50 min

adaptive n=10 and greedy n=9 are done. To reach n>=10 for all six arms:
fair, yield, edf, max_weight, strict_priority x 10 runs.
- Acceptance: per-arm mean +- CI95, paired bootstrap for adaptive vs each arm.

## F. Simulation statistics — no device, ~30 min

- 5 seeds (arrival jitter) x 6 policies x 5 workloads, mean +- SD, effect sizes.
- Acceptance: a table where every cell carries a dispersion number.

## G. Paper rewrite — ~1 day, `[blocked by A-E]`

1. Contribution statement: **regime-aware weight selection**, not realised yield alone.
2. New subsection: the pipeline boundary (fused-job model, `1/(c_T+c_E)` ceiling) —
   this is now an analytic result plus hardware evidence.
3. Replace assumed `c_E` with the fitted value and a sensitivity band (C).
4. Energy subsection (A, B).
5. Theory: Hoeffding/Chernoff bound on X~ from counts, so the fluid limit is not the
   only statement.
6. Threats to validity: model boundary, one device, synthetic Q, 1 h horizon.
- Acceptance: 16 pages, 0 overfull, 0 undefined, every number traceable to a script.

## H. Reproducibility package — ~2 h

- Tag the evidence commit; archive `validation/`, the gateway binary recipe, the Batsim
  recipe, and the HIL environment check.
- Acceptance: a fresh machine can rebuild the paper and rerun the Batsim matrix from the
  README without asking questions.

## I. Submission pack — ~2 h `[blocked by G]`

- Cover letter stating the boundary result and the negative findings.
- Novelty paragraph vs (a) cgroup/CFS, (b) strict-priority EDF, (c) MaxWeight.
- Data availability statement (repo URL + tag).
- Target: IEEE IoT-J (fallback IEEE Access).

## Order of execution (device never idle twice)

```
A (finishing) -> B (1 h) -> C (35 min) -> E (50 min)
                                  \-> D (30 min, no device, can run in parallel)
F can run any time (no device).  G/H/I after A-E.
```

Total device time left: about 2 h 25 min. Total desk time: about 2 days.
