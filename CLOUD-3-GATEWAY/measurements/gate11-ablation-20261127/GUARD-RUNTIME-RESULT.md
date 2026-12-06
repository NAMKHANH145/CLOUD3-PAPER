# GUARD-RUNTIME-RESULT — runtime `s_T` fallback (post-lock, 03/12/2026)

**Status after P9:** the post-hoc gains below did **not** replicate on the
preregistered fresh P9 grid (guard − yield −0.00043, CI [−0.00348,+0.00282]).
Per `P9-RESULT.md`, the runtime branch is closed. The numbers below are kept
as the exploratory record, not as a deployment case.

## 1. What was implemented

`schedsim.StarvationGuard` is a policy, not a per-cell selector. It starts with
the realised-yield rule and checks the cumulative telemetry share `s_T` at each
epoch:

```
warm-up: t >= D_T + ack_delay + 2
if s_T < 0.30 after warm-up: serve with fair_coalesce this epoch
otherwise: serve with quota_yield_coalesce
```

`s_T` is computed from the same offered/earned counters as `yieldWeights`, so
the guard and the allocator cannot disagree about what starvation means. The
policy is stateless: if the cumulative share recovers, it returns to yield.

The warm-up is deliberate. At t=0 no ack can have arrived, so a guard without
warm-up would call every workload starved and collapse to fair.

## 2. Grids

- Base frozen trace grid: n=24.
- P5 trace: n=54.
- P6 trace: n=48.
- P8 fresh trace: n=24.
- P7 synthetic coalesce: n=36.
- P9 fresh trace (after this post-hoc run): n=48.

All runs use the same policy suite and seed as their original grid. The
threshold 0.30 is the P8 value, and the default warm-up was fixed before the
runtime run. A small variant sweep was diagnostic only and is not used as
evidence; the operating point was not changed after seeing the results.

## 3. Results

| Grid | n | yield − fair | guard − yield | guard − fair |
|---|---:|---:|---:|---:|
| base | 24 | +0.00003 | −0.00004 | −0.00001 |
| P5 trace | 54 | −0.00364 | **+0.00422** | +0.00058 |
| P6 trace | 48 | −0.00006 | **+0.00174** | +0.00168 |
| P8 fresh trace | 24 | −0.00060 | +0.00380 | +0.00320 |
| P7 synthetic | 36 | **+0.10563** | **0.00000** | **+0.10563** |
| P9 fresh trace | 48 | +0.00011 | **−0.00043** | −0.00032 |

Bootstrap 95% CIs for guard − yield:

- P5: [+0.00045, +0.00908]
- P6: [+0.00038, +0.00344]
- P8: [−0.00098, +0.01070]
- pooled trace P5+P6+P8 (n=126): [+0.00114, +0.00575]
- P9: [−0.00348, +0.00282] (H1 fails)

P8 alone remains underpowered, exactly as in the offline P8 test. The pooled
trace interval is post-hoc and cannot be used as a confirmatory claim.

## 4. What the result means

- On the post-hoc trace grids the runtime guard is never worse than fair on
  average and is positive versus yield on P5/P6/P8. On P5 it converts a
  negative yield cell into a small positive one; on P8 it does the same on
  average.
- On the synthetic P7 grid the guard does not trigger at all: guard − yield is
  exactly 0 in 36/36 cells. The locked synthetic result is therefore preserved.
- On the base grid the guard is effectively fair (difference <0.0001), which is
  acceptable because yield and fair are already tied there.
- P9 splits by corpus: corpus2 guard − yield −0.00267, corpus3 +0.00181. The
  fresh corner therefore shows heterogeneity, not a portable gain.
- The guard is not a confirmed improvement. P8's CI includes zero, and the
  preregistered P9 replication is slightly negative with a CI spanning zero.
  The runtime branch is closed under the P9 decision rule.

## 5. Limitations

- Post-hoc, not preregistered. The threshold 0.30 and warm-up formula were
  chosen before this run from the earlier P8 analysis, but the runtime policy
  itself is new.
- Trace-only benefit; no hardware or multi-board measurement. The fresh P9
  corner (nodes 3/20, escale 2/4, DT 9/11) reverses the sign, so the post-hoc
  positive region is not universal.
- The P7 invariance is empirical on this grid, not a theorem.
- A runtime switch can still be brittle if `s_T` is noisy at short horizons;
  the warm-up is a mitigation, not a proof.

## 6. Files

- Cells: `GUARD-RUNTIME-CELLS.csv` (186 cells: base + P5 + P6 + P8 + P7).
- Code: `schedsim.StarvationGuard` in `internal/schedsim/policy.go`.
- Offline P8: `P8-RESULT.md` (H1 failed; not superseded).
- Prospective P9: `P9-PREREG.md`, `P9-RESULT.md`, `P9-CELLS.csv` (H1 failed;
  runtime branch closed).
