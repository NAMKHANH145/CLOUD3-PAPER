#!/usr/bin/env python3
"""Automated number audit: verify key numbers in CLOUD-3-CPU.tex and APPENDIX.tex
match results_jsa_2026_12/MASTER_NUMBERS.json verbatim (0 mismatches required)."""
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MASTER = json.load(open(os.path.join(ROOT, "results_jsa_2026_12", "MASTER_NUMBERS.json")))
MAIN_TEX = open(os.path.join(ROOT, "paper", "CLOUD-3-CPU.tex")).read()
APP_TEX = open(os.path.join(ROOT, "paper", "APPENDIX.tex")).read()
BOTH = MAIN_TEX + "\n" + APP_TEX

checks = []


def expect_in(label, needle, text=MAIN_TEX):
    ok = needle in text
    checks.append((label, needle, ok))


# 1. Global audit
ga = MASTER["global_audit"]
expect_in("global.total_runs", str(ga["total_runs"]), MAIN_TEX)
expect_in("global.gap0", f"{ga['gap0_runs']} deterministic", APP_TEX)
expect_in("global.pooled_epochs", f"{ga['pooled_epochs']:,}".replace(",", "{,}"), MAIN_TEX)
expect_in("global.dt_gt1s_pct", f"{ga['dt_gt1s_pct']:.2f}\\%", MAIN_TEX)
expect_in("global.dt_p50", f"{ga['dt_p50_ms']:.1f}", MAIN_TEX)
expect_in("global.dt_p99", f"{ga['dt_p99_ms']:.1f}", MAIN_TEX)
expect_in("global.temp_max", f"{ga['temp_max_c']:.1f}", MAIN_TEX)

# 2. Kendall tau
kt = MASTER["kendall_tau"]
expect_in("kendall.n_arms", f"{kt['n_arms']} matched arms", MAIN_TEX)
expect_in("kendall.tau", f"{kt['tau']:.3f}", MAIN_TEX)

# 3. HIL-1 all 17 arms X_coh and Q_rej%
h1 = MASTER["suites"]["hil1_n10"]["arms"]
for arm, v in h1.items():
    expect_in(f"hil1.{arm}.x", f"{v['x_mean']:.4f}", MAIN_TEX)
    expect_in(f"hil1.{arm}.qrej", f"{v['qrej_pct']:.2f}", MAIN_TEX)

# 4. Extended campaigns ESLA X_coh and Q_rej%
for sn in ["hil_qshift_n8", "hil_noncache_n8", "hil8b_n8", "hil5_netem_n8",
           "hil2b_n8", "hil4_dead_n8", "hil3a_ed25519_n8", "hil3b_ecdsa_n8", "hil7_c2_n12"]:
    v = MASTER["suites"][sn]["arms"]["esla"]
    if sn == "hil_noncache_n8":
        expect_in(f"{sn}.esla.x_late", "0.7859", MAIN_TEX)
    else:
        expect_in(f"{sn}.esla.x", f"{v['x_mean']:.4f}", MAIN_TEX)
    expect_in(f"{sn}.esla.qrej", f"{v['qrej_pct']:.2f}", MAIN_TEX)

# 5. Storage-Isolation
for mode in ["esla-sd", "esla-tmpfs"]:
    v = MASTER["suites"]["storage_iso_n3"]["arms"][mode]
    expect_in(f"storage.{mode}.x", f"{v['x_mean']:.4f}"[1:], MAIN_TEX)
    expect_in(f"storage.{mode}.qrej", f"{v['qrej_pct']:.2f}", MAIN_TEX)

# 6. Outage-Drainage 20m
od = MASTER["outage_drain_20m"]
expect_in("od.peak_wal_rows", f"{od['checkpoints']['600']['sqlite_rem']:,}".replace(",", "{,}"), MAIN_TEX)
expect_in("od.end_wal_rows", f"{od['checkpoints']['1200']['sqlite_rem']:,}".replace(",", "{,}"), MAIN_TEX)
expect_in("od.delta_offpeak", f"{od['phase3_offpeak_600_1200']['delta_sqlite_rem']:,}".replace(",", "{,}"), MAIN_TEX)
expect_in("od.max_wal_mb", f"{od['max_wal_mb']:.2f}", MAIN_TEX)
expect_in("od.p3_qrej", f"{od['phase3_offpeak_600_1200']['q_rej_pct']:.2f}", MAIN_TEX)

# 7. Post-cold-read attribution, SIM-5, SIM-7, and BSLA Table 8 checks
if "attribution_n10" in MASTER["sim_v3"]:
    att = MASTER["sim_v3"]["attribution_n10"]
    for q in ("q40", "q90", "q100"):
        expect_in(f"qshift.{q}.gas.qrej", f"{att['qshift'][q]['gated_aimd_sla']['Qrej_pct']:.2f}", APP_TEX)
    expect_in("easym.q40.esla.x", f"{att['easym']['q40']['esla']['X_mean']:.4f}", APP_TEX)
    expect_in("easym.q40.gas.x", f"{att['easym']['q40']['gated_aimd_sla']['X_mean']:.4f}", APP_TEX)
    expect_in("easym.q90.esla.x", f"{att['easym']['q90']['esla']['X_mean']:.4f}", APP_TEX)
    expect_in("easym.q100.esla.x", f"{att['easym']['q100']['esla']['X_mean']:.4f}", APP_TEX)
    expect_in("easym.q40.bsla.x", f"{att['easym']['q40']['bsla']['X_mean']:.4f}", APP_TEX)
    expect_in("easym.q90.bsla.x", f"{att['easym']['q90']['bsla']['X_mean']:.4f}", APP_TEX)
    expect_in("easym.q100.bsla.x", f"{att['easym']['q100']['bsla']['X_mean']:.4f}", APP_TEX)
if "sim7_n5" in MASTER["sim_v3"]:
    s7 = MASTER["sim_v3"]["sim7_n5"]
    expect_in("sim7.gamma125.esla", f"{s7['gamma']['0.125']['esla']['X_mean']:.3f}"[1:], APP_TEX)
    expect_in("sim7.ep1000.aimd", f"{s7['t_epoch_ms']['1000']['b8_th15']['X_mean']:.3f}"[1:], APP_TEX)
if "sim5_four_weights" in MASTER["sim_v3"]:
    s5 = MASTER["sim_v3"]["sim5_four_weights"]
    expect_in("sim5.esla.equal", f"{s5['esla']['equal']:.4f}", APP_TEX)
    expect_in("sim5.ga.equal", f"{s5['gated_aimd']['equal']:.4f}", APP_TEX)
if "sim4_gas_30cell_n10" in MASTER["sim_v3"]:
    sg = MASTER["sim_v3"]["sim4_gas_30cell_n10"]
    expect_in("sim4.gas.mean", f"{sg['mean_30cell']:.4f}", APP_TEX)
    expect_in("sim4.gas.max_qrej", f"{sg['max_Qrej_pct']:.2f}\\%", APP_TEX)
if "cdpp_extra_n10" in MASTER["sim_v3"]:
    ce = MASTER["sim_v3"]["cdpp_extra_n10"]
    expect_in("cdpp.v50.x", f"{ce['V50.0']['X_mean']:.4f}", APP_TEX)
    expect_in("cdpp.v1aimd.x", f"{ce['V1.0_aimd']['X_mean']:.4f}", APP_TEX)
    if "V1.0_aimd_sla" in ce:
        expect_in("cdpp.v1aimd_sla.x", f"{ce['V1.0_aimd_sla']['X_mean']:.4f}", APP_TEX)
        expect_in("cdpp.v1aimd_sla.qrej", f"{ce['V1.0_aimd_sla']['Qrej_pct']:.2f}\\%", APP_TEX)
if "sim7_n5" in MASTER["sim_v3"] and "sla_m_up_min" in MASTER["sim_v3"]["sim7_n5"]:
    sm = MASTER["sim_v3"]["sim7_n5"]["sla_m_up_min"]
    expect_in("sim7.mupmin110.esla", f"{sm['1.10']['X_mean']:.3f}"[1:], APP_TEX)
    expect_in("sim7.mupmin150.esla", f"{sm['1.50']['X_mean']:.3f}"[1:], APP_TEX)
expect_in("alg3.mupmin", r"m_{\rm up}^{\min}{=}1.25", MAIN_TEX)
expect_in("alg3.cE0", r"c_{E,0}=2.0", MAIN_TEX)
expect_in("alg3.kappa", r"\kappa=\infty", MAIN_TEX)
expect_in("passive_wal.wal_mb", "111.58", MAIN_TEX)
expect_in("passive_wal.p99_before", "634.2", MAIN_TEX)
expect_in("passive_wal.p99_after", "570.9", MAIN_TEX)
expect_in("passive_wal.x", "0.8030", MAIN_TEX)
expect_in("noncache.qps_actual", "15.6", MAIN_TEX)
expect_in("gc.pooled_p99", "4.60", APP_TEX)
expect_in("gc.pooled_max", "119.5", APP_TEX)
for jtok in ["v3", "Phase~3", "Phase 3", "v2 voids", "v2 subset", "v2 runs", "Pre-Patch"]:
    ok = jtok not in BOTH
    checks.append((f"style.no_jargon_{jtok}", f"absent:{jtok}", ok))
if "multi_sink_cQ_ms" in MASTER["meta"]:
    expect_in("meta.multi_sink_cQ", f"{MASTER['meta']['multi_sink_cQ_ms']:.2f}", MAIN_TEX)
if "attribution_n10" in MASTER["sim_v3"]:
    att = MASTER["sim_v3"]["attribution_n10"]
    for q in ("q90", "q100"):
        if "bsla" in att["qshift"][q]:
            expect_in(f"qshift.{q}.bsla.x", f"{att['qshift'][q]['bsla']['X_mean']:.4f}", APP_TEX)
for sn in ("hil8b_n8", "hil2b_n8", "hil4_dead_n8"):
    rel = MASTER["suites"][sn]["paired_vs_esla"]["bsla"]["rel_pct"]
    expect_in(f"{sn}.esla_vs_bsla", f"{rel:+.2f}".replace("+", "$+").replace("-", "$-") + "\\%$", MAIN_TEX)

# 8. Style invariants
for tok in ["e.g.", "Supplementary Material", "\\emph{", "\\textit{", "\\texttt{", "\\textsc{", "\\noindent\\textbf{"]:
    ok = tok not in BOTH
    checks.append((f"style.no_{tok}", f"absent:{tok}", ok))

# 8. Optional HIL-6 check once present
if "hil6_esp32_n8" in MASTER["suites"] and "esla" in MASTER["suites"]["hil6_esp32_n8"]["arms"]:
    v = MASTER["suites"]["hil6_esp32_n8"]["arms"]["esla"]
    expect_in("hil6.esla.x", f"{v['x_mean']:.4f}", MAIN_TEX)
    expect_in("hil6.esla.qrej", f"{v['qrej_pct']:.2f}", MAIN_TEX)
    checks.append(("no_tbd_hil6", "absent:TBD-HIL6", "TBD-HIL6" not in BOTH))
    checks.append(("no_tbd_any", "absent:TBD", "TBD" not in BOTH))

# 9. Supplemental 92-run follow-up campaign (Appendix I)
v567_path = os.path.join(ROOT, "results_jsa_2026_12", "hil_jan1_v567_summary.json")
if os.path.exists(v567_path):
    v567 = json.load(open(v567_path))
    expect_in("v5.hil1.gas.x", f"{v567['v5_hil1_gas_n8']['arms']['gated_aimd_sla']['x_paper']:.4f}", APP_TEX)
    expect_in("v5.hil1.esla.x", f"{v567['v5_hil1_gas_n8']['arms']['esla']['x_paper']:.4f}", MAIN_TEX)
    expect_in("v5.hil1.gas.x_main", f"{v567['v5_hil1_gas_n8']['arms']['gated_aimd_sla']['x_paper']:.4f}", MAIN_TEX)
    expect_in("v5.qshift.gas.x", f"{v567['v5_qshift_gas_n8']['arms']['gated_aimd_sla']['x_paper']:.4f}", APP_TEX)
    expect_in("v5.qshift.esla.x", f"{v567['v5_qshift_gas_n8']['arms']['esla']['x_paper']:.4f}", APP_TEX)
    expect_in("v5.qshift.ga.x", f"{v567['v5_qshift_gas_n8']['arms']['gated_aimd']['x_paper']:.4f}", APP_TEX)
    expect_in("v6.easym.esla.x", f"{v567['v6_easym_n8']['arms']['esla']['x_paper']:.4f}", APP_TEX)
    expect_in("v6.easym.gas.x", f"{v567['v6_easym_n8']['arms']['gated_aimd_sla']['x_paper']:.4f}", APP_TEX)
    expect_in("v6.easym.b1.x", f"{v567['v6_easym_n8']['arms']['b1_fair']['x_paper']:.4f}", APP_TEX)
    for cell in ("esla-sd_qdb_sd", "esla-sd_single", "esla-tmpfs_qdb_tmpfs", "esla-tmpfs_single"):
        c = v567["v7_storage_2x2_n5"]["arms"][cell]
        expect_in(f"v7.{cell}.x", f"{c['x_paper']:.4f}", APP_TEX)
        expect_in(f"v7.{cell}.dt_p99", f"{c['dt_p99']:.1f}", APP_TEX)

failed = [c for c in checks if not c[2]]
print(f"AUDIT: {len(checks) - len(failed)}/{len(checks)} PASSED, {len(failed)} MISMATCHES")
for label, needle, _ in failed:
    print(f"  [FAIL] {label}: expected '{needle}'")
sys.exit(1 if failed else 0)
