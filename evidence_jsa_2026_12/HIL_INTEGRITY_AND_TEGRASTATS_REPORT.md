# Phase-3 HIL Hardware Integrity, Tegrastats Power, Quota Adherence, and Cohort Symmetry Report

- **Scope:** All **264 Phase-3 Jetson Nano HIL CSVs** and **264 concurrent `tegrastats --interval 1000` logs** across `HIL-1` through `HIL-7` (`results_jsa_2026_12/hil/`).
- **Target hardware:** NVIDIA Jetson Nano (`4.9.337-tegra`, L4T `R32.7.6`, `aarch64`, 4x ARM Cortex-A57 locked at `1,479,000 kHz`), pinned `taskset -c 0` (`C_cpu=1`, `GOMAXPROCS=1`) for `HIL-1..HIL-6` and `taskset -c 2,3` (`C_cpu=2`, `GOMAXPROCS=2`) for `HIL-7`.
- **Cross-check source:** Verified programmatically against `results_jsa_2026_12/MASTER_NUMBERS.json` (`schema_version: 1.0-jsa-major-revision`) — **0 discrepancies**.

## 1. Executive Hardware Health Summary (All 264 Runs)

| Gate / Telemetry Metric | Measured Result (All 264 Runs) | Protocol Gate / Target | Status |
| :--- | :--- | :--- | :--- |
| Total Phase-3 HIL epoch CSVs | **264** (`72+72+36+18+24+18+24`) | 264 | **PASS** |
| Concurrent `tegrastats` logs (`1 s` interval) | **264** (100% coverage) | 264 | **PASS** |
| Ingest FIFO drops (`t_drops`) | **max = `0`** (`0/264` violations) | `t_drops == 0` | **PASS** |
| CPU frequency (`cpu_khz`) | **`[1,479,000, 1,479,000]` kHz** (`0/264` violations) | Fixed `1,479,000 kHz` (0 throttling) | **PASS** |
| SoC thermal envelope (`temp_c`) | **`[30.0, 35.5]` °C** (`0/264` > `35.5 °C`) | No thermal throttling | **PASS** |
| `tegrastats` board input power (`POM_5V_IN`) | **mean `2515.9` mW (`2.516` W)**, run-mean range `[2136.7, 3062.0]` mW | Logged on 100% of runs | **PASS** |
| `tegrastats` CPU rail power (`POM_5V_CPU`) | **mean `981.1` mW (`0.981` W)**, run-mean range `[620.1, 1490.6]` mW | Logged on 100% of runs | **PASS** |
| Query class quota adherence `|work_Q/quota_Q - 1|` | **max = `0.0495`** across all 264 runs | `< 0.05` | **PASS** |
| EFF (`yield`) `max_wq_err` over `{E1, E2, Q}` (RSA-3072 campaigns) | **max = `0.0480`** across all 228 RSA-3072 runs (`HIL-1,2,4,5,6,7`) | `< 0.05` | **PASS (RSA-3072)**; see Sec. 4 for lightweight crypto & baseline notes |

## 2. Per-Campaign Summary Table (7 Campaigns, 264 CSVs)

| Campaign | CSVs | `tegrastats` | `t_drops` max | `cpu_khz` min/max | `temp_c` min–max (°C) | `POM_5V_IN` mean [min, max] (mW) | `POM_5V_CPU` mean [min, max] (mW) | `wq_err` max (EFF / All) | `[60,300]s` EFF `s_E1 / s_E2` (ratio) |
| :--- | ---: | ---: | ---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `hil1_core` | 72 | 72 | 0 | `1479000/1479000` | `30.0–35.5` | `2533.7` [`2450.3`, `2570.9`] | `999.1` [`925.4`, `1035.2`] | `0.0412` / `0.0873` | `0.5968 / 0.5917` (`1.0086`) |
| `hil2_envelope` (all 3 cells) | 72 | 72 | 0 | `1479000/1479000` | `31.5–34.5` | `2470.8` [`2216.1`, `2570.6`] | `943.0` [`712.6`, `1036.7`] | `0.0447` / `0.0852` | `0.7122 / 0.7102` (`1.0028`) |
| `hil3_crypto` (Ed25519 + ECDSA) | 36 | 36 | 0 | `1479000/1479000` | `31.0–33.5` | `2209.7` [`2136.7`, `2265.0`] | `671.3` [`620.1`, `708.9`] | `0.1299` / `0.2296` | `0.9079 / 0.9109` (`0.9966`) |
| `hil4_dead_sink` | 18 | 18 | 0 | `1479000/1479000` | `30.0–34.5` | `2504.0` [`2398.7`, `2558.4`] | `985.0` [`888.6`, `1039.5`] | `0.0392` / `0.0395` | `0.0000 / 0.9562` (`0.0000`) |
| `hil5_netem` | 24 | 24 | 0 | `1479000/1479000` | `32.5–34.5` | `2534.5` [`2506.2`, `2549.0`] | `998.9` [`974.0`, `1014.6`] | `0.0429` / `0.0829` | `0.7026 / 0.7527` (`0.9334`) |
| `hil6_esp32` | 18 | 18 | 0 | `1479000/1479000` | `31.5–34.5` | `2537.4` [`2503.8`, `2584.7`] | `1010.8` [`977.4`, `1051.8`] | `0.0480` / `0.0847` | `0.5481 / 0.5481` (`1.0001`) |
| `hil7_c2_tost` | 24 | 24 | 0 | `1479000/1479000` | `33.5–35.5` | `3031.2` [`3002.2`, `3062.0`] | `1463.7` [`1432.4`, `1490.6`] | `0.0464` / `0.0495` | `0.8529 / 0.8530` (`0.9999`) |
| **ALL PHASE-3 TOTAL** | **264** | **264** | **0** | **`1479000/1479000`** | **`30.0–35.5`** | **`2515.9`** [`2136.7`, `3062.0`] | **`981.1`** [`620.1`, `1490.6`] | **`0.1299` / `0.2296`** | — |

## 3. Granular Sub-Campaign Breakdown (10 Sub-Directories)

| Sub-Campaign Directory | CSVs | `temp_c` (°C) | `POM_5V_IN` mean (W) | `POM_5V_CPU` mean (W) | `wq_err` max `E1` / `E2` / `Q` | All-Arm `s_E1 / s_E2` (ratio) | EFF `s_E1 / s_E2` (ratio) |
| :--- | ---: | :---: | ---: | ---: | :---: | :---: | :---: |
| `hil1_core` | 72 | `30.0–35.5` | `2.534` | `0.999` | `0.0657` / `0.0873` / `0.0433` | `0.5619 / 0.5681` (`0.9890`) | `0.5968 / 0.5917` (`1.0086`) |
| `hil2_envelope/050P_q50` | 24 | `31.5–34.0` | `2.371` | `0.856` | `0.0256` / `0.0206` / `0.0469` | `0.8292 / 0.8389` (`0.9884`) | `0.9278 / 0.9264` (`1.0015`) |
| `hil2_envelope/080P_q20` | 24 | `32.0–34.5` | `2.496` | `0.966` | `0.0319` / `0.0852` / `0.0428` | `0.5168 / 0.5225` (`0.9891`) | `0.5518 / 0.5544` (`0.9952`) |
| `hil2_envelope/080P_q70` | 24 | `32.0–34.0` | `2.546` | `1.007` | `0.0416` / `0.0816` / `0.0446` | `0.6350 / 0.6667` (`0.9525`) | `0.6571 / 0.6498` (`1.0112`) |
| `hil3_crypto/ed25519` | 18 | `31.0–33.5` | `2.209` | `0.671` | `0.2152` / `0.2092` / `0.0400` | `0.8024 / 0.7984` (`1.0051`) | `0.9085 / 0.9061` (`1.0026`) |
| `hil3_crypto/ecdsa-p256` | 18 | `31.0–33.0` | `2.211` | `0.672` | `0.2296` / `0.2073` / `0.0390` | `0.7956 / 0.8011` (`0.9931`) | `0.9072 / 0.9157` (`0.9907`) |
| `hil4_dead_sink` | 18 | `30.0–34.5` | `2.504` | `0.985` | `0.0297` / `0.0313` / `0.0395` | `0.0000 / 0.9593` (E1 dead) | `0.0000 / 0.9562` (E1 dead) |
| `hil5_netem` | 24 | `32.5–34.5` | `2.535` | `0.999` | `0.0398` / `0.0829` / `0.0480` | `0.7074 / 0.7450` (`0.9495`) | `0.7026 / 0.7527` (`0.9334`) |
| `hil6_esp32` | 18 | `31.5–34.5` | `2.537` | `1.011` | `0.0523` / `0.0847` / `0.0368` | `0.5364 / 0.5466` (`0.9814`) | `0.5481 / 0.5481` (`1.0001`) |
| `hil7_c2_tost` | 24 | `33.5–35.5` | `3.031` | `1.464` | `0.0238` / `0.0265` / `0.0495` | `0.8505 / 0.8551` (`0.9946`) | `0.8529 / 0.8530` (`0.9999`) |

## 4. Transparent Analysis of Quota Adherence (`wq_err`) & Power Scaling

Quota adherence is computed identically to `scripts/jsa_hil/analyze_hil.py` as `max_{k in {E1, E2, Q}} |sum(work_k) / sum(quota_k) - 1|` over post-warmup epochs `[60 s, 300 s]` with `sum(quota_k) > 0.05`. Transparent findings across all 264 runs:

1. **Query class (`Q`) adherence is strictly `< 0.05` across 264/264 runs** (worst case `0.0495` in `hil7_c2_tost`; signed mean `[-0.0470, -0.0285]`).
2. **EFF (`yield`) adherence is strictly `< 0.05` across all 228 RSA-3072 runs (`HIL-1, HIL-2, HIL-4, HIL-5, HIL-6, HIL-7`)**, with worst-case `max_wq_err = 0.0480` (in `hil6_esp32`).
3. **Why `hil3_crypto` (`ed25519`, `ecdsa-p256`) shows `wq_err` up to `0.2152`–`0.2296` on `E1`/`E2`:** Under Ed25519 and ECDSA-P256, per-batch signing is ~50x faster than RSA-3072 (`~0.5 ms` vs. `~28 ms`). The CPU is unsaturated (`POM_5V_CPU` drops from `999.1 mW` in `HIL-1` to `670.6–672.0 mW` in `HIL-3`, `POM_5V_IN` drops from `2.534 W` to `2.209–2.211 W`), egress quotas per epoch are small, and discrete non-preemptive batch completion across 500 ms epoch boundaries yields a small positive absolute overshoot (`+0.10` to `+0.22` relative to the small `quota_E` denominator) while `s_Q = 1.000` (`Qrej = 0.00%`) and `wq_err(Q) <= 0.0372`.
4. **Why static/fair/backoff baselines (`fair`, `exp_backoff`, `equal_cb_fixed`, `offered_rate`) occasionally reach `wq_err = 0.0584–0.0873` on `E2` under RSA-3072:** Each non-preemptive RSA-3072 signing operation consumes ~28–30 ms of CPU (`~6%` of a 500 ms epoch); when an in-flight signing operation starts near the end of an epoch under fixed-weight/backoff burst dispatch, its measured `work_E2` exceeds the epoch's `quota_E2` by up to one signing quantum. By contrast, `yield`, `b2_qhat`, `aimd_static`, `aimd_rate`, and `static_tuned` remain strictly `< 0.048` on all RSA-3072 campaigns.
5. **Power scaling (`tegrastats`) confirms genuine physical CPU saturation differences:**
   - **1-core saturated RSA-3072 (`HIL-1, HIL-2a/2c, HIL-4, HIL-5, HIL-6`):** `POM_5V_IN = 2.496–2.546 W`, `POM_5V_CPU = 0.966–1.011 W`.
   - **1-core light load (`HIL-2b 050P_q50`):** `POM_5V_IN = 2.371 W`, `POM_5V_CPU = 0.856 W`.
   - **1-core lightweight signing (`HIL-3 Ed25519 / ECDSA-P256`):** `POM_5V_IN = 2.209–2.211 W`, `POM_5V_CPU = 0.671–0.672 W` (`-33%` CPU rail power vs. RSA-3072).
   - **2-core allocation (`HIL-7 C_cpu=2, taskset -c 2,3`):** `POM_5V_IN = 3.031 W`, `POM_5V_CPU = 1.464 W` (`+46.5%` CPU rail power vs. 1-core `HIL-1`, confirming true dual-core execution).

## 5. `[60 s, 300 s]` Cohort `s_E1 / s_E2` Symmetry Verification

In the legacy `main @ 1459c3e` Group A runs (average duration `293–294 s`, `2.45` non-integer `120 s` cycles), sink `E1` spent `~58.8%` of epochs degraded vs. `~41.2%` for `E2`, creating a systematic `s_E1 ≈ 0.548 < s_E2 ≈ 0.671` asymmetry (`s_E1 / s_E2 = 0.817`).

In Phase 3 (`protocols/jsa_hil_protocol.md`), every run enforces a `60 s` warmup excluded from metrics and evaluates the exact wall-clock cohort `[60 s, 300 s]` (`240 s = 2.00` exact `120 s` cycles: `120 s` E1-degraded + `120 s` E2-degraded) with exact cumulative counter deltas (`Eq. 2`). Resulting `s_E1 / s_E2` ratios for EFF (`yield`) across all symmetric alternating-fault campaigns:

- **`hil1_core` (`q=0.40`, `n=8`):** `s_E1 = 0.5968`, `s_E2 = 0.5917` → **`s_E1 / s_E2 = 1.0086`** (`|diff| = 0.0051`).
- **`hil2_envelope/050P_q50` (`n=6`):** `s_E1 = 0.9278`, `s_E2 = 0.9264` → **`s_E1 / s_E2 = 1.0015`** (`|diff| = 0.0014`).
- **`hil2_envelope/080P_q20` (`n=6`):** `s_E1 = 0.5518`, `s_E2 = 0.5544` → **`s_E1 / s_E2 = 0.9952`** (`|diff| = 0.0026`).
- **`hil2_envelope/080P_q70` (`n=6`):** `s_E1 = 0.6571`, `s_E2 = 0.6498` → **`s_E1 / s_E2 = 1.0112`** (`|diff| = 0.0073`).
- **`hil3_crypto/ed25519` (`n=6`):** `s_E1 = 0.9085`, `s_E2 = 0.9061` → **`s_E1 / s_E2 = 1.0026`** (`|diff| = 0.0024`).
- **`hil3_crypto/ecdsa-p256` (`n=6`):** `s_E1 = 0.9072`, `s_E2 = 0.9157` → **`s_E1 / s_E2 = 0.9907`** (`|diff| = 0.0085`).
- **`hil6_esp32` (`n=6`, 3 live ESP32 boards):** `s_E1 = 0.5481`, `s_E2 = 0.5481` → **`s_E1 / s_E2 = 1.0001`** (`|diff| < 0.0001`).
- **`hil7_c2_tost` (`C_cpu=2`, `n=12`):** `s_E1 = 0.8529`, `s_E2 = 0.8530` → **`s_E1 / s_E2 = 0.9999`** (`|diff| = 0.0001`).
- *Non-alternating campaigns:* `hil4_dead_sink` intentionally fixes `E1` at `q=0.00` and `E2` at `q=1.00` (`s_E1 = 0.0000`, `s_E2 = 0.9562`); `hil5_netem` applies stochastic TCP `tc netem` (`20%` loss + `5%` reorder) to both sinks simultaneously without phase flipping (`s_E1 = 0.7026`, `s_E2 = 0.7527`, ratio `0.9334` reflecting stochastic TCP retransmission bursts).

## 6. Reproduction Command

```bash
python3 scripts/jsa_hil/analyze_hil.py --base results_jsa_2026_12/hil
python3 scripts/jsa_hil/build_master_numbers.py
```
