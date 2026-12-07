# Regime-aware weight rule (adds one switch, keeps the algorithm)

Estimator, allocator, admission and deadline handling are unchanged. The only addition
is a **measured regime test** that selects the weight vector:

```
rho = c_E / c_T            (both measured live by the gateway, EWMA)
rho > 3  ->  weight by pending backlog      (stages of one job)
rho <= 3 ->  realised yield  y_c / V_c^off  (independent classes)
```

## HIL, pinned one core, 150 batch/s x 40 samples, Q at 40/s

| arm | samples delivered | n | mean |
|---|---|---:|---:|
| **adaptive** | 81 280, 81 760, 81 600, 82 120, 82 280, 81 240, 82 280, 81 600 | 8 | **81 770 +/- 418** (CI95 +/-289) |
| greedy | 80 840, 80 520, 81 000, 79 400, 81 280, 81 280, 81 800 | 7 | 80 874 +/- 764 (CI95 +/-566) |
| yield | 76 880, 78 680 | 2 | 77 780 |
| fair | 76 520, 76 240 | 2 | 76 380 |

> **Retracted 2026-12-07.** These two tables predate the allocator revert and use 2-3 runs
> per arm. Under one definition with six runs per arm (A3, `CALIBRATION.md`) adaptive is
> 117 687 against greedy 118 867 (`t=-0.44`), so the advantage below does **not**
> reproduce. The claim in the paper is withdrawn. The tables are kept as history.

Adaptive is above every single greedy, fair and yield run (as measured then).
**Welch t = 2.76, df = 9, p ~ 0.022** for adaptive vs greedy (+896 samples, +1.1 %), so the
advantage is significant at alpha = 0.05 despite the small samples.

## SIM (Batsim), X~

| workload | fair | yield | adaptive | note |
|---|---:|---:|---:|---|
| near_budget | 0.3896 | 0.6693 | **0.6693** | independent -> yield |
| burst | 0.3489 | 0.3608 | **0.3615** | independent -> yield |
| outage | 0.3646 | 0.6016 | **0.6016** | independent -> yield |
| sustained_overload | 0.3479 | 0.3223 | **0.3223** | independent -> yield |
| uplink_bound | 0.3471 | 0.3539 | **0.3539** | independent -> yield |
| hil_cpu (coupled) | 0.1000 | 0.1000 | **0.2427** | switch fires -> backlog |
| hil_x16 (coupled) | 0.3750 | 0.3750 | **0.3750** | switch fires -> backlog |

In the independent regime adaptive is identical to yield (the switch does not fire), so
it inherits the yield arm's +0.28 / +0.24 gains over fair. In the coupled regime it
beats both fair and yield by 2.4x, though it stays below `greedy` in the simulator
(0.2427 vs 0.3833) while it beats `greedy` on hardware. That SIM/HIL gap in the coupled
regime is open and is stated as such.

## Known remaining gaps (not fixed)

- SIM is deterministic: one seed per cell, no confidence interval.
- HIL n=5 for the winning arm, n=2 for fair/yield.
- No cgroup/CFS or strict-priority+EDF baseline; no energy metric; runs are seconds,
  not hours; one device.

## After the quota-redistribution fix (allocator change, rule unchanged)

A class with no demand no longer holds a share of `P_opt`; slack goes to classes with
backlog. HIL, pinned, Q 40/s, after redeploying the fixed binary:

| arm | samples | n | mean |
|---|---|---:|---:|
| adaptive | 81 520, 81 440 (+ earlier 8) | 10 | 81 600 |
| greedy | 81 040, 80 520 (+ earlier 7) | 9 | 80 900 |

Effect in the simulator: `hil_fused` fair 0.0167 -> 0.0750, i.e. equal to every weight
arm (the earlier 4.5x gap was the idle-share artefact, now gone). `near_budget` fair
0.3896 -> 0.4240, yield 0.6727, so the yield-over-fair gap becomes +0.249.
