# P6 — Confirmation of adaptive gap on a fresh trace grid

**Status:** preregistered before any P6 run. No P5 cell is reused.

## Question

P5 found `quota_adapt40_coalesce` above `quota_yield_coalesce` by
+0.01166 (95% CI [+0.00568, +0.01860]) on nodes {4,8,16}, escale {0.5,1.5,6}.
P6 asks whether that ordering survives new node counts, a new egress range and
a deadline axis.

## Design

- Corpora: corpus2 and corpus3, all traces (3 each).
- Nodes: 6, 12.
- Escale: 1.0, 3.0.
- DT: 6, 10.
- Seed 7; trace2 is deterministic in the seed.
- n = 2 x 3 x 2 x 2 x 2 = 48 paired cells.
- Primary policies: `fair_coalesce`, `quota_yield_coalesce`,
  `quota_adapt40_coalesce`.

No cell overlaps P5: P5 used nodes {4,8,16}, escale {0.5,1.5,6}, DT=8.

## Hypotheses

- **H1:** mean `X(adapt40) - X(yield)` > 0, row-bootstrap 95% CI above 0.
- **H2:** mean `X(adapt40) - X(fair)` > 0.
- **H3:** the sign of H1 is positive in at least 6 of the 8
  corpus x node-count x DT strata.

## Decision

- If H1 passes and H2 is positive: adapt40 becomes the candidate algorithm for
  a separate paper-level decision. It still may not replace the current rule
  until the 36-cell synthetic claims and the P1–P4 diagnostics are re-run.
- If H1 fails: keep yield; record adapt40 as a grid-specific alternative.
- No hardware, field, or detector claim follows from P6.
