# Pre-Analysis Simulation Protocol — Phase 2 (JSA Major Revision)

- **Branch:** `jsa-major-revision` (base commit `1459c3e`; `main` untouched)
- **Simulator:** Batsim 4.2.1 / SimGrid 3.35 with shared 1-ULP decision engine (`d2_engine.py`, verified across 84 golden vectors, `max_err = 1.11e-16`)
- **Decision engine changes:** D1 fix (`Work > 1e-12` before prior fallback), Adam-style EWMA bias correction (`EWMA_BIAS_CORRECT=1`, `gamma=0.125`, `gamma_q=0.025`).
- **Phase-flip symmetry:** `period = 240` epochs (`120 s`), `degraded = 120` epochs (`60 s`), `horizon = 480` epochs (`240 s` = exactly `2 × 120 s`).

## Planned Campaigns
1. **SIM-1:** `K=4, q=0.40, 0.80P, n=30` seeds (`1..30`). Policies: `EFF (yield_windowed)`, `B1 (fair)`, `B2 (offered_rate)`, `B5 (fixed_prio)`, `B6 (static_tuned)`, `B7-WC (equal_cb)`, `B8 (aimd_static)`, `B8-rate` (best from SIM-3), `B9-B1 (exp_backoff_b1)`, `B9-B6 (exp_backoff_b6)`, `B10 (b2_qhat)`, `WF2Q (wf2q_clamp)`, `EEVDF (eevdf_clamp)`.
2. **SIM-2:** Dead-from-start sink (`q1=0.0, q2=1.0, n=10` seeds). Compares `yield_old` (D1 bug) vs `yield_windowed` (fixed) vs `fair`, `offered_rate`, `aimd_static`, `exp_backoff_b6`, `b2_qhat`.
3. **SIM-3:** B8 AIMD hyperparameter sweep (`n=10` seeds/cell): `theta_nack in {any-1, 0.15, 0.30, 0.50}`, `min_cap in {1, 2, 4}`, `inc_step in {1, 2, 4}` across `{0.48P, 0.80P, 1.05P}` × `{0.90, 0.70, 0.50, 0.40, 0.30}`.
4. **SIM-4:** Dense 2D Operating Envelope grid (`n=10` seeds/cell): `{0.48P, 0.65P, 0.80P, 0.92P, 1.05P}` × `{1.00, 0.90, 0.70, 0.50, 0.40, 0.30}` (30 cells). Fluid comparison vs BOTH `B2` and `B1`, overall + non-zero-cell + per-regime MAE, and 2D heatmap `figures/f_envelope_heatmap.pdf`.
5. **SIM-5:** Metric weight sensitivity on SIM-1 per-class shares under 4 weight vectors.
6. **SIM-6:** Numerical verification of Proposition 1(a) bound `2/(1+sqrt(K)) = 66.7%` and Proposition 1(c) explicit inequality across all 30 SIM-4 cells.

## Statistical Tests
- Exact paired sign-flip permutation test (two-sided, 10,000 draws or exact for small `n`) with Holm-Bonferroni correction.
- 95% Student `t`-CI across seeds.
