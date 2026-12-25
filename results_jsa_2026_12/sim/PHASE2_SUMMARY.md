# Phase 2 Simulation Summary (JSA Major Revision)

- **Best B8-rate config (from SIM-3):** `any1_c1_i2` ({'AIMD_NACK_THRESH': 'any-1', 'AIMD_MIN_CAP': '1', 'AIMD_INC_STEP': '2'}), mean `X̃` across 11 cells = `0.7956`
- **SIM-1 fluid upper bound:** `X̃* = 0.8020` (Batsim EFF = `0.8118` = `101.22%` of `X̃*`)
- **SIM-4 MAE vs. B2:** overall = `1.12 pp`, non-zero cells (`n=19`) = `1.75 pp`, vs. B1 = `27.65 pp`
- **SIM-6 Prop. 1(a):** min `X̃_EFF / X̃* = 0.9499`, min `X̃_wf / X̃* = 0.9341` >= `2/(1+sqrt(4)) = 0.6667` (`all_hold=True`, Prop. 1(c) exact cells = `8/30`)

## SIM-1 — Primary Batsim Benchmark (`K=4, q=0.40, n=30` seeds, bias-corrected + D1 fix)
| Policy | X̃ (mean ± SD) | % of X̃* | s_T | s_E1 | s_E2 | s_Q | ω_E1 | ω_E2 | Qrej% | Rel vs EFF | Wins | p_Holm |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EFF | 0.8118 ± 0.0009 | 101.2% | 1.000 | 0.607 | 0.641 | 1.000 | 0.209 | 0.167 | 0.00% | ref | - | - |
| B1_fair | 0.5510 ± 0.0012 | 68.7% | 1.000 | 0.583 | 0.618 | 0.003 | 0.321 | 0.280 | 24.79% | +47.33% | 30/30 | 0.0012 |
| B2_offered | 0.7692 ± 0.0018 | 95.9% | 1.000 | 0.521 | 0.556 | 1.000 | 0.322 | 0.278 | 0.00% | +5.54% | 30/30 | 0.0012 |
| B5_fixed_prio | 0.7754 ± 0.0015 | 96.7% | 1.000 | 0.535 | 0.567 | 1.000 | 0.322 | 0.281 | 0.00% | +4.69% | 30/30 | 0.0012 |
| B6_static | 0.6796 ± 0.0361 | 84.7% | 1.000 | 0.522 | 0.557 | 0.639 | 0.323 | 0.278 | 0.09% | +19.45% | 30/30 | 0.0012 |
| B7WC_cb | 0.7720 ± 0.0113 | 96.3% | 1.000 | 0.598 | 0.612 | 0.878 | 0.063 | 0.070 | 1.15% | +5.16% | 30/30 | 0.0012 |
| B8_aimd_orig | 0.8147 ± 0.0015 | 101.6% | 1.000 | 0.629 | 0.630 | 1.000 | 0.061 | 0.061 | 0.00% | -0.35% | 1/30 | 0.0012 |
| B8r_any1_c1_i2 | 0.8218 ± 0.0013 | 102.5% | 1.000 | 0.643 | 0.644 | 1.000 | 0.070 | 0.070 | 0.00% | -1.22% | 0/30 | 0.0012 |
| B9_B1_expbo | 0.5512 ± 0.0017 | 68.7% | 1.000 | 0.582 | 0.619 | 0.003 | 0.322 | 0.278 | 24.79% | +47.27% | 30/30 | 0.0012 |
| B9_B6_expbo | 0.6798 ± 0.0361 | 84.8% | 1.000 | 0.522 | 0.558 | 0.639 | 0.323 | 0.277 | 0.09% | +19.41% | 30/30 | 0.0012 |
| B10_b2_qhat | 0.8111 ± 0.0010 | 101.1% | 1.000 | 0.604 | 0.641 | 1.000 | 0.209 | 0.167 | 0.00% | +0.08% | 26/30 | 0.0012 |
| WF2Q | 0.7715 ± 0.0016 | 96.2% | 1.000 | 0.530 | 0.561 | 0.995 | 0.322 | 0.278 | 0.00% | +5.22% | 30/30 | 0.0012 |
| EEVDF | 0.7718 ± 0.0018 | 96.2% | 1.000 | 0.529 | 0.564 | 0.995 | 0.323 | 0.278 | 0.00% | +5.18% | 30/30 | 0.0012 |

## SIM-2 — Dead-from-start sink (`q1=0.0, q2=1.0, n=10` seeds)
| Policy | X̃ (mean ± SD) | s_T | s_E1 | s_E2 | s_Q | ω_E1 | Qrej% |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EFF_fixed | 0.7499 ± 0.0001 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.00% |
| EFF_old_D1bug | 0.2628 ± 0.0004 | 1.000 | 0.000 | 0.049 | 0.002 | 1.000 | 99.45% |
| B1_fair | 0.4654 ± 0.0003 | 1.000 | 0.000 | 0.858 | 0.003 | 1.000 | 24.78% |
| B2_offered | 0.6921 ± 0.0009 | 1.000 | 0.000 | 0.769 | 1.000 | 1.000 | 0.00% |
| B8_aimd_orig | 0.7500 ± 0.0000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.00% |
| B9_B6_expbo | 0.6050 ± 0.0374 | 1.000 | 0.000 | 0.771 | 0.648 | 1.000 | 0.09% |
| B10_b2_qhat | 0.7499 ± 0.0001 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.00% |

## SIM-3 — B8 AIMD Sweep Summary (mean `X̃` across 11 cells)
| Config | env | mean X̃ |
| :--- | :--- | ---: |
| any1_c1_i2 | `{'AIMD_NACK_THRESH': 'any-1', 'AIMD_MIN_CAP': '1', 'AIMD_INC_STEP': '2'}` | 0.79564 |
| th15_c1_i1 | `{'AIMD_NACK_THRESH': '0.15', 'AIMD_MIN_CAP': '1', 'AIMD_INC_STEP': '1'}` | 0.79384 |
| any1_c1_i1 | `{'AIMD_NACK_THRESH': 'any-1', 'AIMD_MIN_CAP': '1', 'AIMD_INC_STEP': '1'}` | 0.79363 |
| any1_c2_i1 | `{'AIMD_NACK_THRESH': 'any-1', 'AIMD_MIN_CAP': '2', 'AIMD_INC_STEP': '1'}` | 0.79275 |
| th30_c1_i1 | `{'AIMD_NACK_THRESH': '0.30', 'AIMD_MIN_CAP': '1', 'AIMD_INC_STEP': '1'}` | 0.78777 |
| any1_c1_i4 | `{'AIMD_NACK_THRESH': 'any-1', 'AIMD_MIN_CAP': '1', 'AIMD_INC_STEP': '4'}` | 0.77994 |
| th50_c1_i1 | `{'AIMD_NACK_THRESH': '0.50', 'AIMD_MIN_CAP': '1', 'AIMD_INC_STEP': '1'}` | 0.77279 |
| any1_c4_i1 | `{'AIMD_NACK_THRESH': 'any-1', 'AIMD_MIN_CAP': '4', 'AIMD_INC_STEP': '1'}` | 0.76074 |

## SIM-4 — 30-cell Envelope MAE vs B2 by regime (pp)
- {'0.48P': 0.02, '0.65P': 1.24, '0.80P': 0.53, '0.92P': 1.74, '1.05P': 2.08}

## SIM-5 — Weight Sensitivity (top 5)
- **equal_4class** `[0.25, 0.25, 0.25, 0.25]`: B8r_any1_c1_i2:0.8218, B8_aimd_orig:0.8147, EFF:0.8118, B10_b2_qhat:0.8111, B5_fixed_prio:0.7754
- **grouped_3class** `[0.333, 0.167, 0.167, 0.333]`: B8r_any1_c1_i2:0.8810, B8_aimd_orig:0.8762, EFF:0.8742, B10_b2_qhat:0.8737, B5_fixed_prio:0.8500
- **query_heavy** `[0.15, 0.175, 0.175, 0.5]`: B8r_any1_c1_i2:0.8752, B8_aimd_orig:0.8703, EFF:0.8681, B10_b2_qhat:0.8676, B5_fixed_prio:0.8428
- **egress_heavy** `[0.1, 0.35, 0.35, 0.2]`: B8r_any1_c1_i2:0.7506, B8_aimd_orig:0.7406, EFF:0.7366, B10_b2_qhat:0.7356, B7WC_cb:0.6991

## Artifacts
- `sim1_30seed.json`, `sim2_dead_from_start.json`, `sim3_b8_sweep.json`, `sim4_envelope_30cell.json`, `sim5_weight_sensitivity.json`, `sim6_prop1_verify.json`
- `figures/f_envelope_heatmap.pdf`
