# P8 — Result: starvation guard is positive but underpowered

**Prereg:** `P8-PREREG.md`, written before the run. Fresh trace grid:
corpus2/corpus3 x nodes {5,10} x escale {2,4} x DT=7; n=24 cells.

## Headline

| Comparison | Mean Δ | Row-bootstrap 95% CI |
|---|---:|---:|
| yield − fair | −0.00060 | — |
| guard − yield | **+0.00423** | **[−0.00113, +0.01119]** |

The guard is `fair_coalesce` when the yield arm's final `s_T < 0.30`, otherwise
`quota_yield_coalesce`. It falls back in 9/24 cells: 5 true fallbacks,
3 false fallbacks, 1 tie. Sum of gains on true fallbacks is +0.1301; sum of
losses on false fallbacks is −0.0286.

## Hypothesis verdicts

- **H1 (pooled CI excludes zero): FAIL.** The mean is positive (+0.00423), but
  the 95% CI includes zero. The preregistered bar is not met.
- **H2 (>=3/4 strata non-negative): PASS.** corpus2/node5 +0.0091,
  corpus2/node10 +0.0038, corpus3/node5 −0.0031, corpus3/node10 +0.0072.
- **H3 (selectivity): PASS.** Fallback rate 37.5%, below the 60% ceiling;
  true-fallback gain exceeds false-fallback loss by 4.5x.

## Decision

Per the prereg, H1 failure closes the guard branch: **do not deploy**. The
direction is consistent with the earlier grids (base +0.0074, P5 +0.0056,
P6 +0.0024), but the prospective test is underpowered at n=24 and the point
estimate is not distinguishable from zero. A larger replication would need a
new prereg; it cannot be obtained by adding cells after seeing this result.

## Follow-up runtime implementation (post-hoc)

The offline selector above is not a deployable policy. A runtime version,
`schedsim.StarvationGuard`, now applies the same `s_T < 0.30` rule at each epoch
after a one-deadline warm-up. It was positive versus yield on P5/P6/P8 and
exactly neutral on the P7 synthetic grid post hoc, but the pre-registered P9
replication failed H1 (guard − yield −0.00043, CI [−0.00348,+0.00282]). The
runtime branch is therefore closed. See `GUARD-RUNTIME-RESULT.md` and
`P9-RESULT.md`; this does not change the P8 H1 failure or create a paper claim.

## Post-hoc context (not a confirmatory test)

Pooling P8 with the frozen 24-cell grid, P5 and P6 gives a guard effect of
+0.00304 (row-bootstrap 95% CI [+0.00103, +0.00529], n=150); all four grid
means are positive. This is exploratory and does not overturn the P8 H1
failure. It only says the branch may be underpowered, not that the guard is
ready.

## Limitations

- Cell-level counterfactual, not a runtime switch. It measures whether the
  selector would have chosen the better arm on each frozen cell, not whether
  switching mid-run is stable.
- The 0.30 threshold was chosen on P5/P6/base and frozen for P8; it is not
  re-tuned here.
- The guard uses the yield arm's final `s_T`, which is observable only after
  the run in this analysis. A runtime implementation needs an online estimate.

## Files

- Raw cells: `P8-CELLS.csv` (n=24); generated from
  `/tmp/p8_corpus{2,3}_n{5,10}_g{2,4}_dt7.csv`.
- Prereg: `P8-PREREG.md`
