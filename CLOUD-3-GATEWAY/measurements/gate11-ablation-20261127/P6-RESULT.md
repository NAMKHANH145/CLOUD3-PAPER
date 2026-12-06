# P6 — Result: adaptive gap confirms on a fresh grid

**Prereg:** `P6-PREREG.md` (written before the run).
Grid: corpus2/corpus3 x 3 traces x nodes {6,12} x escale {1,3} x DT {6,10}.
n=48 paired cells; no P5 cell reused.

## Headline

| Comparison | Mean Δ | Row-bootstrap 95% CI | Positive cells |
|---|---:|---:|---:|
| yield − fair | −0.00006 | [−0.00353, +0.00407] | 4/48 |
| adapt40 − yield | **+0.00839** | **[+0.00428, +0.01306]** | 24/48 |
| adapt40 − fair | **+0.00833** | **[+0.00236, +0.01551]** | 20/48 |

Corpus-cluster bootstrap for adapt40 − yield: **[+0.00463, +0.01146]**.

## Hypothesis verdicts

- **H1 (adapt40 > yield): PASS.** CI excludes zero.
- **H2 (adapt40 > fair): PASS.** CI excludes zero.
- **H3 (sign in >=6/8 strata): PASS.** adapt40 − yield is positive in all
  eight corpus x node x DT strata:

| Corpus | Nodes | DT | Mean Δ |
|---|---:|---:|---:|
| corpus2 | 6 | 6 | +0.00619 |
| corpus2 | 6 | 10 | +0.00622 |
| corpus2 | 12 | 6 | +0.00392 |
| corpus2 | 12 | 10 | +0.00477 |
| corpus3 | 6 | 6 | +0.00447 |
| corpus3 | 6 | 10 | +0.00447 |
| corpus3 | 12 | 6 | +0.02316 |
| corpus3 | 12 | 10 | +0.01395 |

The effect is still cell-heterogeneous (24/48 positive) and smaller than P5
(+0.01166). The consistency is in the stratum means, not in every cell.

## What this establishes

On two independent trace grids (P5: 54 cells; P6: 48 cells), with node counts
4/6/8/12/16, egress scales 0.5–6, and DT 6/8/10, the adaptive-gap policy
`quota_adapt40_coalesce` has a positive mean advantage over the current
`quota_yield_coalesce`:

- P5: +0.01166, CI [+0.00568, +0.01860]
- P6: +0.00839, CI [+0.00428, +0.01306]

The current yield rule is **not** better than fair coalescing on either new
grid (P5 −0.00364; P6 −0.00006). Its Gate 10 result (+0.0171) therefore does not
transport to the trace envelope.

## What this does not establish

- Not hardware, not field, not a new detector.
- P5/P6 are exploratory under `STATS-LOCK.md`, not part of the locked paper
  claims.
- adapt40 was already implemented; these runs test it, they do not invent it.
- The paper's 36-cell synthetic claims and P1–P4 diagnostics have not been
  re-run with adapt40.

## Decision

`quota_adapt40_coalesce` is now a **candidate replacement** for the trace
envelope, not yet the paper's algorithm. A paper-level switch requires:

1. Re-run the 36-cell synthetic claim grid with adapt40 and compare to the
   locked +0.0171/+0.0964/+0.2020.
2. Re-run P1–P4 diagnostics; the detector was built around yield and may not
   apply.
3. Decide whether the theoretical story (realised-yield allocation) still
   describes the deployed policy; if not, the paper must change its mechanism
   claim, not just its numbers.

Until then, keep the current paper claims and report adapt40 as an exploratory
stronger trace variant.
