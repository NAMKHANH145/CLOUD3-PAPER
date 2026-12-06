# P8 — Prereg: a starvation guard for the trace envelope

**Written before the P8 run.** Post-lock exploratory test; it does not change
the frozen claims in `STATS-LOCK.md`. The guard is a deployment fallback, not
a new scheduler.

## Motivation

P5/P6 and the 24-cell baseline grid show that the realised-yield rule can lose
to `fair_coalesce` when it starves telemetry. In the pooled trace cells, every
negative yield-minus-fair cell had `s_T < 0.5`; a stricter threshold of 0.3
keeps all P5/P6 negatives and leaves the synthetic P7 grid untouched (P7 has
`s_T ~ 0.41`). The rule is also mechanistically simple: if telemetry is
receiving less than 30% of its offered service, fall back to fair coalescing.

## Guard under test

For each cell, read the yield arm's final `s_T`:

```
if s_T(yield) < 0.30:  choose fair_coalesce
else:                  choose quota_yield_coalesce
```

This is a **cell-level counterfactual**, the same style as P1/P4: it tells us
whether the selector would have helped, not whether a runtime switch is
stable. A runtime implementation is out of scope for P8.

## Fresh grid

- corpora: corpus2, corpus3
- traces: all three in each corpus (6 traces)
- nodes: {5, 10}
- escale: {2, 4}
- DT: 7
- seed: 7
- cells: 2 corpora x 3 traces x 2 nodes x 2 escale = 24

No cell overlaps P5 (nodes 4/8/16; escale 0.5/1.5/6; DT 8), P6 (nodes 6/12;
escale 1/3; DT 6/10), or the frozen 24-cell grid (nodes 8; escale
0.5/1/1.5; DT 8).

## Hypotheses

- **H1 (pooled gain).** mean(guard - yield) > 0 with a row-bootstrap 95% CI
  excluding zero.
- **H2 (strata).** guard - yield is non-negative in at least 3 of the 4
  corpus x node strata.
- **H3 (selectivity).** the guard falls back in fewer than 60% of cells and
  the sum of losses on false fallbacks is smaller than the sum of gains on
  true fallbacks.

## Decision

- All three pass: the guard becomes a candidate for a runtime test; still no
  paper claim until a runtime switch is measured.
- H1 fails: close the guard branch and report the negative.
- H1 passes but H2/H3 fails: report as heterogeneous/unsafe, no deployment.

## Analysis

Use paired cells keyed by `(corpus, workload, nodes, escale)`. Report:
n, mean yield-fair, mean guard-yield, row-bootstrap CI, fallback count,
true/false fallbacks, and the worst cell. Do not fit the 0.30 threshold on P8.
