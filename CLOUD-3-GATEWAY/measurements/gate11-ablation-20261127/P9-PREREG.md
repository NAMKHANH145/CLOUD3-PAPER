# P9 — Prereg: runtime starvation guard on a fresh trace grid

**Written before the P9 run.** Post-lock exploratory replication. P9 does not
change a locked claim, a threshold, or the paper's headline numbers.

## Background

P8 tested a cell-level `s_T < 0.30` selector and failed its H1 (CI included
zero). A runtime policy, `schedsim.StarvationGuard`, was then implemented and
evaluated post-hoc on P5/P6/P8/P7. It was positive versus yield on trace
(P5 +0.00422, P6 +0.00174, P8 +0.00380) and exactly neutral on the synthetic
P7 grid. This run is the first prospective test of the runtime policy on a
grid that was not used to design or inspect it.

## Policy

`StarvationGuard` starts with `quota_yield_coalesce`. After
`D_T + ack_delay + 2` epochs, if the cumulative telemetry share `s_T` is below
0.30, it serves that epoch with `fair_coalesce`; otherwise it keeps yield. The
rule is stateless and uses the same offered/earned counters as the allocator.

## Fresh grid

- corpora: corpus2, corpus3
- traces: all three in each corpus (6 traces)
- nodes: {3, 20}
- escale: {2, 4}
- DT: {9, 11}
- seed: 7
- cells: 2 x 3 x 2 x 2 x 2 = 48

No cell overlaps P5 (nodes 4/8/16; escale 0.5/1.5/6; DT 8), P6
(nodes 6/12; escale 1/3; DT 6/10), P8 (nodes 5/10; escale 2/4; DT 7), or the
frozen 24-cell grid.

## Hypotheses

- **H1 (gain vs yield).** mean(guard - yield) > 0 and the row-bootstrap 95% CI
  excludes zero.
- **H2 (non-inferiority to fair).** mean(guard - fair) >= -0.001, and no single
  cell is worse than -0.030 versus fair.
- **H3 (comparison to P8).** the P9 point estimate is reported next to P8; a
  sign reversal or a CI that excludes the P8 point is treated as heterogeneity,
  not as a win.

## Decision

- H1 and H2 pass: the runtime guard becomes a candidate for a hardware A/B
  test. It still does not change the paper unless a separate decision is made.
- H1 fails: close the runtime branch; report the negative.
- H1 passes, H2 fails: report as unsafe; no deployment.

## Analysis

Pair by `(corpus, workload, nodes, escale, DT)`. Report n, mean yield - fair,
mean guard - yield, mean guard - fair, row-bootstrap CI, per-corpus direction,
fallback count is not observable in the CSV, and the worst cell. Do not tune
the 0.30 threshold or the warm-up on P9.
