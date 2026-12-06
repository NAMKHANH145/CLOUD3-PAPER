# P5 — Transportability of the policy ranking across node count and egress scale

**Status:** preregistered before any P5 run. This is a new grid, not a re-analysis of P1–P4.

## Question

The external-baseline table (24 cells, 8 nodes, escale 0.5/1/1.5) ranks
`quota_yield_coalesce` first among the external baselines, but the same CSV
also contains internal adaptive-gap variants that score higher
(`quota_adapt40_coalesce`). Gate 12's trace holdout ranks yield above those
variants. The ranking therefore flips between trace grids.

P5 asks whether either ranking survives a change in **node count** and
**egress scale** that was not used to tune either policy.

## Hypotheses

- **H1 (yield vs fair):** on the pooled P5 grid, mean
  `X(quota_yield_coalesce) - X(fair_coalesce)` is positive.
- **H2 (adaptive gap vs yield):** on the pooled P5 grid, mean
  `X(quota_adapt40_coalesce) - X(quota_yield_coalesce)` is positive.
- **H3 (transportability):** the sign of H2 is the same in at least 5 of the
  6 corpus x node-count strata.

H2 is deliberately two-sided in interpretation: a negative result is evidence
that the adaptive-gap advantage is grid-specific, not a failure of the paper's
current policy.

## Design

- Trace corpora: `esp32-trace-20261126-corpus2`, `esp32-trace-20261126-corpus3`
  (both already holdout relative to the original calibration corpus).
- All traces in each corpus (3 per corpus).
- Nodes: 4, 8, 16.
- Egress scale: 0.5, 1.5, 6.0.
- `DT=8`, one seed (7). In trace2 mode the seed does not change the workload,
  so the independent unit is `(corpus, trace, nodes, escale)`.
- Policies: the full eval suite; primary comparisons are
  `fair_coalesce`, `quota_yield_coalesce`, `quota_adapt40_coalesce`,
  `quota_hybrid_drop_coalesce`.
- n = 2 corpora x 3 traces x 3 node counts x 3 escales = 54 paired cells.

## Analysis

- Paired differences within cell.
- Row bootstrap 95% CI over the 54 cells (10,000 resamples).
- Corpus-cluster bootstrap as a sensitivity check (3 clusters is small; report,
  do not treat as definitive).
- Per-node and per-escale means.
- No per-cell policy selection; all policies run on every cell.

## Decision rule

- H1 supported if the row-bootstrap 95% CI for yield - fair lies above 0.
- H2 supported if the row-bootstrap 95% CI for adapt40 - yield lies above 0.
- H3 supported if H2's sign is consistent in >= 5/6 strata.
- If H2 is supported and H3 holds, `quota_adapt40_coalesce` becomes a candidate
  for the final algorithm and must be tested prospectively on another grid.
- If H2 is not supported, the current yield policy stays; the adaptive-gap
  advantage is reported as grid-specific.
- No claim about field performance, hardware, or a new detector from P5.

## Why this is not p-hacking

The grid, policies, hypotheses, and decision rule are written before the run.
The 54 cells are not used to choose a threshold. H2 is allowed to fail.
