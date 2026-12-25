# Evidence Package V2 Manifest (`evidence_jsa_2026_12/`)

**Branch:** `jsa-major-revision` (`main @ 1459c3e` untouched for legacy cross-check)
**Canonical Numbers Source:** `results_jsa_2026_12/MASTER_NUMBERS.json` (generated programmatically via `scripts/jsa_hil/build_master_numbers.py` from raw simulation JSONs and 264 Phase-3 HIL CSVs)

---

## 1. Provenance & Code-Parity Notes (Full Transparency)

1. **Commit Lineage:**
   - **`main @ 1459c3e`:** Legacy single-sink negative-control campaigns (Supplementary Tables S-I–S-III), Go `schedsim` Table V sweeps, legacy multi-sink Group A (`n=12`), Group B (`n=7`), initial buggy B7, 45-min endurance, and prior fluid calibration ($\tilde X^\star = 0.8077$). Archived verbatim in `CLOUD3_Evidence_20261224/`.
   - **`jsa-major-revision @ ead0cb7`:** Collected all **264 Phase-3 HIL CSVs** (`HIL-1..HIL-7`) with D1 dead-from-start fix, Adam-style EWMA bias correction, phase-aligned `[60 s, 300 s]` (`2.00` complete 120 s cycles), `B8-rate`, `B9`, `B10`, `--sign-alg`, and `e1_crt / e2_crt / sqlite_rem` audit counters.
   - **`jsa-major-revision @ HEAD`:** Closes every remaining P0/P1 forensic audit finding:
     * **P0-2 (`qRateSlow` cold-seed removal):** Removed redundant `if qRateSlow <= 0 { qRateSlow = dO }` in `d2.go` and `sched.py` so zero-init EWMA + `BiasCorrectEWMA` matches Eq. (5) & (8) cleanly. On pre-patch `ead0cb7`, the post-warmup ($t \ge 120$) residual was $\le 4.8\%$ decaying to $< 0.05\%$ by mid-run; 30-seed SIM-1 invariance test (`results_jsa_2026_12/sim/qrateslow_invariance_check.json`) verified `max_abs_shift = 0.000145 <= 0.0005`.
     * **P0-1 (`d2.go:613, 650, 782` `prior[k]` offered scaling):** Documented verbatim in `d2.go` without altering the runtime formula so all 264 HIL CSVs remain 100% reproducible; cancels identically in `r_k / ewOffered[k]` whenever `r_k` is measured, while inadvertently clamping `yield_old`'s fallback `prior / (B * prior)` to `w_min` in `HIL-4`, making `SIM-2` (`0.2628 -> 0.7499`) the primary D1 regression proof.
     * **P0-4 (`SIM-6` true greedy fractional-knapsack LP $\tilde X^\star$):** Fixed `run_phase2_sim.py` + `recompute_sim6.py` so `X_star` is the true Eq. (11)–(12) LP optimum (distinct from water-filling `X_wf` in 16/30 cells): `min(X_EFF / X*) = 0.9499`, `min(X_wf / X*) = 0.9341 >= 0.6667`, and `Prop. 1(c)` holds in `8/30` saturated cells (`wf/X* == 1.0000` in all 8).

---

## 2. Artifact-to-Paper 1-to-1 Traceability Map

| Paper Element | Commit / Provenance | Raw Data / Artifact Path | Generating / Audit Script |
| :--- | :--- | :--- | :--- |
| **84 Golden Vectors (1 ULP)** | `HEAD` | `CLOUD-3-GATEWAY/src/internal/schedsim/policy.go` | `python3 validation/batsim/test_parity.py` (`max_err = 0.0`) |
| **Table V (Exogenous / 11 ESP32)** | `1459c3e` | `CLOUD-3-GATEWAY/measurements/` (`gate11-ablation-20261127`, `coalesce-multiseed-20261126`) | Go `schedsim` (`CLOUD-3-GATEWAY/src/internal/schedsim/`) |
| **Table VI (`SIM-1`, $n=30$)** | `ead0cb7` + `HEAD` | `results_jsa_2026_12/sim/sim1_30seed.json`, `sim1_30seed_perseed.json`, `qrateslow_invariance_check.json` | `results_jsa_2026_12/sim/run_phase2_sim.py` + `build_master_numbers.py` |
| **SIM-2, SIM-3, SIM-5, SIM-6** | `ead0cb7` + `HEAD` | `results_jsa_2026_12/sim/sim{2,3,5,6}_*.json` | `run_phase2_sim.py` + `recompute_sim6.py` |
| **Fig. 1 (Testbed Architecture)** | `HEAD` | `paper/figures/f1-architecture.pdf` | `python3 paper/make_figures.py` |
| **Table VII Panel A (`HIL-1`, $n=8$)** | `ead0cb7` | `results_jsa_2026_12/hil/hil1_core/` (72 CSVs + 72 `tegrastats`) | `scripts/jsa_hil/run_batch2.sh` + `analyze_hil.py` + `build_master_numbers.py` |
| **Table VII Panel B (Group A, $n=12$) & Group B ($n=7$)** | `1459c3e` | `CLOUD3_Evidence_20261224/A3_groupA/`, `A3_groupB/`, `A3_groupA_initial_B7/` | Legacy confirmation harness + `build_master_numbers.py` |
| **Fig. 2 (Multi-Sink HIL-1 Dynamics)** | `ead0cb7` + `HEAD` | `results_jsa_2026_12/hil/hil1_core/yield-r1.csv` → `paper/figures/f_d2_mechanism.pdf` | `python3 validation/hil/plot_d2_mechanism.py` |
| **Table VIII (`HIL-2..HIL-7`, 192 CSVs)** | `ead0cb7` | `results_jsa_2026_12/hil/{hil2_envelope,hil3_crypto,hil4_dead_sink,hil5_netem,hil6_esp32,hil7_c2_tost}/` | `run_batch1.sh`, `run_batch2.sh`, `run_hil6_esp32.sh`, `analyze_hil.py` |
| **Fig. 3 (30-Cell Envelope Heatmap)** | `ead0cb7` + `HEAD` | `results_jsa_2026_12/sim/sim4_envelope_30cell.json` → `paper/figures/f_envelope_heatmap.pdf` | `python3 results_jsa_2026_12/sim/plot_envelope_heatmap.py` |
| **Fig. 4 & Supp. Tables S-I–S-III** | `1459c3e` | `validation/hil/data/revised-{e4,jetson,3tier-backlog-n10}.jsonl` → `paper/figures/f8-hil.pdf` | `python3 paper/make_figures.py` + `build_master_numbers.py` |
| **Fig. 5 (150 s Durability)** | `1459c3e` | `validation/hil/data/durability-epoch/` → `paper/figures/f16-durability-w.pdf` | `python3 paper/make_figures.py` |
| **Bibliography Audit (59 entries)** | `HEAD` | `paper/ccloud3.bib` → `evidence_jsa_2026_12/E2_bib_doi_audit.csv` | 49 DOIs + 10 URLs (0 missing both, 0 missing year/pages) |

---

## 3. Contents of `evidence_jsa_2026_12/`

- `EVIDENCE_MANIFEST.md` (this file)
- `HIL_INTEGRITY_AND_TEGRASTATS_REPORT.md` (264/264 CSV + `tegrastats` clock/temp/power/`wq_err`/symmetry audit)
- `TTL_AND_WAL_LEDGER_AUDIT.csv` (per-campaign, per-policy TTL expiration & SQLite WAL retention + disk growth audit)
- `E2_bib_doi_audit.csv` (full 59-entry bibliography DOI/URL audit synced to `paper/ccloud3.bib`)
- `VOIDED_RUNS_AND_PREANALYSIS_LOG.md` (complete pre-analysis protocol & voided run archive)
