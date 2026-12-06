# P7 — Exploratory: the ranking inverts on the 36-cell synthetic grid

**Status:** exploratory, run after P5/P6 and after `STATS-LOCK.md`. This is
**not** a preregistered confirmation and must not be added to the locked claim
table as a new positive.

## Grid

The registered 36-cell coalesce grid (Gate 5/11 family):
`ci36` shape, 4 workloads x 9 (rate-mult x ebytes-mult) cells, `-mode coalesce`,
seed 7. Re-run with the full policy suite so that the adaptive-gap variants are
present.

## Result

| Comparison | Mean Δ | Row-bootstrap 95% CI | Positive cells |
|---|---:|---:|---:|
| yield − fair | **+0.10563** | [+0.08114, +0.12897] | 33/36 |
| adapt40 − yield | **−0.05058** | [−0.07376, −0.02734] | 9/36 |
| adapt40 − fair | +0.05505 | [+0.03900, +0.07079] | 31/36 |

The inversion is not confined to one rate stratum: adapt40 − yield is
−0.03418, −0.05714, −0.06040 at rate-mult 0.75, 1.0, 1.25.

The tails reinforce the point. On P5, adapt40 − yield has minimum −0.0053
and 90th percentile +0.0460; on P6, minimum −0.0060 and 90th percentile
+0.0243. On P7, the same comparison has minimum −0.1935 and 10th percentile
−0.1417. The adaptive variant is a low-downside improvement on trace and a
high-downside choice on the synthetic grid, not a universal upgrade.

## Why this matters

P5/P6 (trace envelope) and P7 (synthetic coalesce grid) point in opposite
directions:

| Grid | yield − fair | adapt40 − yield |
|---|---:|---:|
| P5 trace, 54 cells | −0.00364 | **+0.01166** |
| P6 trace, 48 cells | −0.00006 | **+0.00839** |
| P7 synthetic, 36 cells | **+0.10563** | **−0.05058** |

There is no single fixed rule that wins both families. This is direct evidence
for the paper's operating-envelope thesis and against a universal "ours is
best" claim. It also explains why a counter-based switch is hard: the optimal
weight rule depends on the workload family, and the counters that separate the
families are not the ones the detector uses.

## Paper implications

1. **Do not replace** `quota_yield_coalesce` with `quota_adapt40_coalesce`.
   The synthetic claims (+0.0171, +0.0964, +0.2020) belong to the yield family
   and would be invalidated by a switch.
2. The trace table should not imply that fair coalescing is the strongest
   possible internal competitor. If adaptive-gap is disclosed, it is a
   stronger trace competitor but a weaker synthetic one.
3. The envelope section can state the inversion explicitly: the same
   mechanism that helps under trace/egress pressure hurts on the synthetic
   E-dominant coalesce grid. That is a stronger scientific contribution than a
   fragile "best" claim.
4. No new locked claim is created. P7 is exploratory.

## Consequence for the detector

P1–P4 tuned and tested a detector for the yield/fair decision. P5–P7 show that
the more important decision may be **which weight family**, not whether to fall
back to fair. A future selector must be trained and tested across workload
families, not only across egress scales. This is a new hypothesis, not a result.
