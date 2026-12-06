# P5 — Result: adaptive gap survives the node/egress transport test

**Prereg:** `P5-PREREG.md` (written before the run). Grid: corpus2/corpus3 x
3 traces x nodes {4,8,16} x escale {0.5,1.5,6}, DT=8, seed 7. n=54 paired cells.

## Headline

| Comparison | Mean Δ | Row-bootstrap 95% CI | Positive cells |
|---|---:|---:|---:|
| yield − fair | −0.00364 | [−0.01000, +0.00199] | 6/54 |
| adapt40 − fair | +0.00802 | [−0.00084, +0.01819] | 18/54 |
| adapt40 − yield | **+0.01166** | **[+0.00568, +0.01860]** | 23/54 |

Corpus-cluster bootstrap for adapt40 − yield: **[+0.00792, +0.01602]**.

## Hypothesis verdicts

- **H1 (yield > fair): FAIL.** The pooled effect is negative and the CI
  includes zero. The current yield policy does not transport to this grid.
- **H2 (adapt40 > yield): PASS.** The effect is positive, the row CI excludes
  zero, and the corpus-cluster CI also excludes zero.
- **H3 (same sign in >=5/6 strata): PASS.** adapt40 − yield is positive in all
  six corpus x node strata:

| Corpus | 4 nodes | 8 nodes | 16 nodes |
|---|---:|---:|---:|
| corpus2 | +0.00974 | +0.00187 | +0.01301 |
| corpus3 | +0.00268 | +0.02666 | +0.01597 |

The weakest strata are corpus3/4 nodes (+0.0027) and corpus2/8 nodes
(+0.0019); the advantage is not uniform per cell (23/54 positive).

## Interpretation

The adaptive-gap advantage is **not** a replay of the old 24-cell table. It
reappears on a grid with different node counts and a negative-egress corner
(escale 6). This is evidence that the yield rule is not the best fixed rule on
the trace envelope; the current paper's "best external baseline" framing is
therefore incomplete.

This does **not** yet justify replacing the paper's algorithm:

1. P5 is trace2/synthetic replay, not hardware.
2. adapt40 was already in the codebase; P5 is the first grid where it was
   compared to yield under a preregistered transport hypothesis.
3. The effect is heterogeneous, with many negative individual cells.
4. Gate 12's different trace holdout ranked yield above adapt40, so the
   ranking is context-dependent.

## Decision

Open **P6** as a confirmation on a fresh grid (different node counts, escale
and DT). Only if adapt40 beats yield there should it become a candidate for the
final algorithm. Do not change the paper or the claimed algorithm on P5 alone.
