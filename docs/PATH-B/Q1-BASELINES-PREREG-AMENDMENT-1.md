# Q1 baselines — Amendment 1 (separation failure in the first grid)

The first grid (S0/S1/S2 × seeds 1–5) is recorded as **separation-failed,
exploratory only**: in S0/S1 total demand is far below `P_opt`, so every
quota variant completes all offered work (`X_tilde = 1`) regardless of
weights; in S2 the binding limits are node drops/uplink, not CPU, so all
quota variants again coincide. Seeds do not change the outcome (arrivals
are deterministic at the registered rates). A grid where the weight rule
cannot matter cannot confront anything, so this amendment replaces the
scenarios. Policy code is **not** changed by this amendment.

## Amended scenarios (contention by construction, seed 1, horizon 40)

| Config | nodes | rate/node | cpu | why it binds |
|---|---|---|---|---|
| G1 | 8 | 250 | 0.25 | POpt ≈ 0.10 core vs T demand alone ≈ 0.025 + E/Q rounds |
| G2 | 8 | 1000 | 0.25 | T demand ≈ 0.10 core, above budget with E/Q |
| G3 | 50 | 250 | 1.15 | T demand ≈ 0.155 core/epoch plus E/Q at POpt = 1.0 |
| G4 | 50 | 1000 | 1.15 | T demand ≈ 0.62 core, strong contention |
| G5 | 1500 | 250 | 4 | T demand ≈ 4.65 core > POpt 3.85 (scale-gate regime) |
| G6 | 1500 | 250 | 1.15 | Same scale, POpt = 1.0 (hard scarcity) |

Metrics and paired analysis are unchanged from the original preregistration:
primary `X_tilde`, delta = yield − baseline per config, win/tie/loss counts,
no tuning afterwards. The failed first grid stays in the record.
