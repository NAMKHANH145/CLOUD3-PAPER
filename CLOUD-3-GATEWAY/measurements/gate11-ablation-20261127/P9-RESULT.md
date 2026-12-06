# P9 — Result: runtime guard does not replicate on the fresh grid

**Status:** preregistered fresh-grid test, 03/12/2026. **H1 FAIL; H2 PASS;**
the runtime-guard branch is closed under the P9 decision rule. No paper claim
changes.

## Result

| Comparison | n | Mean Δ | Row-bootstrap 95% CI | Positive cells |
|---|---:|---:|---:|---:|
| guard − yield | 48 | **−0.00043** | [−0.00348, +0.00282] | 10/48 |
| guard − fair | 48 | −0.00032 | [−0.00187, +0.00121] | 10/48 |
| yield − fair | 48 | +0.00011 | [−0.00372, +0.00407] | 8/48 |

- **H1 fails:** the mean is slightly negative and the CI includes zero. The
  post-hoc runtime gains on P5/P6/P8 do not generalize to the fresh P9 grid.
- **H2 passes:** guard − fair is −0.00032, within the −0.001 non-inferiority
  bound; the worst cell is −0.01242, inside the −0.030 limit.
- **H3:** the P8 point (+0.00380) lies just outside the P9 CI, and the P9 point
  reverses sign. By the preregistered rule this is heterogeneity, not a win.

## Heterogeneity

| Corpus | n | guard − yield | guard − fair |
|---|---:|---:|---:|
| corpus2 | 24 | −0.00267 | −0.00077 |
| corpus3 | 24 | +0.00181 | +0.00014 |

The sign differs by corpus. This is consistent with the larger P5/P6/P7
picture: the beneficial region is workload-specific, and P9's node/DT/escale
corner is outside it. There is no evidence for a universal runtime switch.

## Decision

Per `P9-PREREG.md`, H1 failure closes the runtime branch. `StarvationGuard` is
left in the simulator as a documented negative/exploratory policy, not as a
deployment candidate. Do not tune the threshold or warm-up on P9 and do not
add a P9 cell to the paper.

## Files

- `P9-PREREG.md`
- `P9-CELLS.csv` (48 cells)
- `GUARD-RUNTIME-RESULT.md` (post-hoc grids; now read together with this
  negative)
