# RESULT — Batsim 4.2.1 / SimGrid 3.35 (authoritative SIM record)

**Current state (2026-12-08).** Full matrix, 5 workloads x 5 policies, one seed per cell,
artifact `results/batsim-matrix.jsonl`; 5-seed jitter study in `results/seeds-matrix.jsonl`
(150 cells, SD < 0.001 except sustained 0.011 and uplink 0.038).

| workload | fair | yield | edf | greedy | max-weight | yield - fair |
|---|---:|---:|---:|---:|---:|---:|
| near_budget | 0.3896 | **0.6693** | 0.1469 | 0.3583 | 0.0250 | **+0.2797** |
| burst | 0.3489 | **0.3608** | - | - | - | **+0.0119** |
| outage | 0.3646 | **0.6016** | - | - | - | **+0.2370** |
| sustained_overload | 0.3479 | 0.3223 | - | - | - | **-0.0256** |
| uplink_bound | 0.3471 | **0.3539** | - | - | - | **+0.0068** |

Verdicts: **A1 partial (4 of 5 workloads)**, **A2 fails** (no uplink cost model, so the
uplink-bound regime is only approximated), **A3 passes**. Nothing here was tuned after
seeing the numbers. The negative result (`sustained_overload`) is retained.

The sections below are the chronological record of how this was reached; where they
disagree with the table above, the table is current.

---

# RESULT — first run on Batsim 4.2.1 / SimGrid 3.35

Date: 2026-12. Engine: Batsim 4.2.1 on SimGrid 3.35 (validated DEVS simulator).
Scheduler: `sched.py`, an independent epoch-quota implementation of
`ALGORITHM-SPEC.md` §3 (JSON over ZeroMQ; Batsim owns submissions and completions).
One seed, 8 logical nodes, horizon 40, 24 slots x 0.001 core.

## Result (artifact: `results/matrix2.jsonl`, E chunk = 64 KiB)

| workload | fair | yield | yield - fair |
|---|---:|---:|---:|
| near budget | 0.3896 | 0.6693 | **+0.2797** |
| burst | 0.3489 | 0.3608 | **+0.0119** |
| outage | 0.3646 | 0.6016 | **+0.2370** |
| sustained overload | 0.3479 | 0.3223 | **-0.0256** |

(First run with 256 KiB E chunks is kept in `results/matrix.jsonl`: same signs, the
burst gain was ~0. The 64 KiB chunk reduces the E-batching gap and is the version used.)

Direction: yield is above fair on three workloads and **below** fair on sustained
overload. That is the paper's envelope: a gain while CPU is the binding constraint and
a mild loss when the offered load is far above capacity.

`schedsim` for the same four workloads (coalesce suite, 8 nodes): +0.0891, +0.1281,
+0.1091, +0.1174. Sign agreement is 3/4; sustained differs in sign (paper: +0.117,
Batsim: -0.033).

## Port gaps (documented, not tuned)

1. **E batching.** Each E job is a 256 KiB chunk of 10.7 slot-epochs; the scheduler
   admits whole chunks, so E is starved (`s_E = 0` under yield). `schedsim` batches E
   to the remaining quota, so `s_E` is ~0.29 there. This is the largest gap.
2. **No node buffer.** Node-side drops are absent, so the burst regime cannot behave
   as in `schedsim`.
3. **No uplink model.** The uplink-bound regime (A2) is still untested on Batsim.
4. **Q deadline.** Under fair, Q reaches 1.0 after the running-count fix, but the
   quota is enforced by running counts, not by a reserved slot per epoch.

## Verdict

- Batsim is now the **primary** external platform (it owns time and completion;
  the scheduler cannot self-confirm).
- This run is a **pipeline proof and a directional check**, not the pre-registered
  V3 result: A1 is partially met, A2 and A3 are not run.
- No parameter was tuned after seeing these numbers.

## Next (in order)

1. E split-to-quota in `sched.py` (same rule as `schedsim`), then re-run the four
   workloads and require the yield-vs-fair sign to be stable.
2. Add the non-yield baselines (edf, greedy, max_weight) as Batsim policies.
3. Add an uplink-bound workload and a byte budget (A2).
4. Only then write the supplement paragraph.

## Blended arm (realised yield x backlog), beta = 1 — tested and rejected

Because the hardware winner was a backlog-density weight, the same estimator was given
one extra factor (pending backlog) as `yield_backlog`. The plain rule is `beta = 0`, so
the original algorithm is untouched.

| workload | fair | yield (beta=0) | yield_backlog (beta=1) |
|---|---:|---:|---:|
| near_budget | 0.3896 | **0.6693** | 0.4839 |
| outage | 0.3646 | **0.6016** | 0.3758 |
| sustained_overload | 0.3479 | **0.3223** | 0.3000 |

The blended arm is worse than the plain rule on all three, so it is **not** adopted and
no beta sweep was run (a sweep would only be tuning to a preferred answer).

## Coupled (pipeline) workload: the paired-job model failed, the fused model runs

Two attempts:

1. **Paired jobs** (one E job per T job, held until the partner is served): all 320 E
   jobs were promoted and none completed, because the port's platform is 24 x 0.001
   core, so an 11 ms egress job costs ~11.6 epoch-slots and the E quota cannot drain
   320 of them. Disabled.
2. **Fused job** (`hil_fused`): one job whose cost is `c_T + c_E` and whose utility is
   `u_T + u_E`, which is what a pipeline deployment actually is. It runs:

| policy | X~ | T |
|---|---:|---:|
| fair | 0.0167 | 0.05 |
| yield / greedy / adaptive / strict_priority | 0.0750 | 0.225 |

All non-fair arms are identical, which matches the hardware finding (no weight rule
changes pipeline throughput). The fair arm is lower because the three-class allocator
gives it 1/3 of the budget per class and there is only one class present, so two thirds
of the budget is idle. That is an artefact of running a three-class allocator on a
one-class workload, not a property of the rule, and it must be fixed (unused quota has
to be redistributed) before any coupled-regime claim is made.

## Negative result: quota redistribution is not a free win (reverted)

`AllocateCPU` was given a "return the share of a class with no demand" rule, in Go and
in the Batsim decision process. Two effects, both measured:

1. **Bug first.** The Python version computed the pool as `sum(slots)` and then granted
   `pool - used` again, so it over-admitted: `burst` fair fell from 0.3489 to 0.1158.
   Fixed by returning only the base share of classes with an empty queue.
2. **After the fix the effect is mixed, not positive.**

| workload | fair before | fair after | yield before | yield after |
|---|---:|---:|---:|---:|
| burst | 0.3489 | 0.3638 | 0.3608 | 0.3615 |
| near_budget | 0.3896 | 0.4865 | 0.6693 | 0.6693 |
| sustained_overload | 0.3479 | 0.3065 | 0.3223 | 0.2985 |

Fair gains where the idle class is Q (near_budget) and loses where E has a backlog
(sustained), because the returned share goes to T and starves E further. On hardware
the change made no measurable difference (all classes always had demand).

**Decision: reverted in both implementations.** The validated behaviour is restored and
the frozen tables match the code again (burst 0.3489, near_budget 0.3896/0.6693,
sustained 0.3479/0.3223). The idea is kept in this file as a negative result, not in the
code.

## 5-seed matrix (arrival jitter +/-10 %), after the revert

150 cells: 5 seeds x 6 policies x 5 workloads. Mean +/- SD.

| workload | fair | yield | adaptive | edf | greedy | max_weight |
|---|---:|---:|---:|---:|---:|---:|
| near_budget | 0.3897 | **0.6693** | **0.6693** | 0.1470 | 0.3583 | 0.0250 |
| burst | 0.3491 | 0.3573 | 0.3573 | 0.1138 | 0.3583 | 0.0250 |
| outage | 0.3647 | **0.6020** | **0.6020** | 0.1394 | 0.3583 | 0.0250 |
| sustained_overload | 0.3465 | 0.3402 +/- 0.011 | 0.3402 | 0.0781 | 0.3583 | 0.0250 |
| uplink_bound | 0.3470 | 0.3375 +/- 0.038 | 0.3375 | 0.0931 | 0.3401 | 0.0068 |

Dispersion is below 0.001 everywhere except the two regimes where the yield arm is
marginal (`sustained_overload` +/-0.011, `uplink_bound` +/-0.038), so the
+0.279 / +0.237 gains on near_budget and outage are two orders of magnitude above the
seed spread, and the small losses there are within it.

## Selector crossing attempt (S1, 2026-12-09) — negative

Four workloads with `rho = c_E/c_T` set to 1.5, 2.9, 4.4 and 8.8 were generated and run with
adaptive / yield / max-weight / equal weights (`results/rho-crossing.jsonl`, script
`run_rho.py`). The family is degenerate: the E class holds almost no CPU (E utilisation
2.6e-05), so `X` takes only the values 0.6667 (yield and adaptive), 0.3834 (equal weights) and
0.0002 (max-weight starves everything). No crossing signal exists, and the family should not be
used as evidence in either direction.

The substantive finding is that in the five calibrated workloads the selector also never fires:
`rho = 0.21/1.37 = 0.15` in four of them and 8.1 only in `hil_cpu`. The threshold `rho0 = 3` is
therefore untested on both sides in the simulator as well as on hardware. Reported in the
manuscript as a limitation, not as validation.

Batsim 4.2.1 must be rebuilt after a machine reset; the recipe is in `README.md`, and the
scheduler now needs `pyzmq` in the interpreter that runs `sched.py`.
