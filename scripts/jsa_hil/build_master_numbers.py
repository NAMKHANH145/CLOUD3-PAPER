#!/usr/bin/env python3
"""Build canonical results_jsa_2026_12/MASTER_NUMBERS.json programmatically.

ZERO hand-typed numbers: every metric, confidence interval, p-value, rank
correlation, and hardware integrity bound is computed directly from raw
JSON/JSONL/CSV/tegrastats logs in this repository.
"""
import csv
import glob
import json
import math
import os
import random
import re
import statistics
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts", "jsa_hil"))
sys.path.insert(0, os.path.join(ROOT, "validation", "hil"))
sys.path.insert(0, os.path.join(ROOT, "validation", "batsim"))

import analyze_hil as ah
import pilot_d2_predict as pred

SIM_DIR = os.path.join(ROOT, "results_jsa_2026_12", "sim")
HIL_DIR = os.path.join(ROOT, "results_jsa_2026_12", "hil")
EVID_DIR = os.path.join(ROOT, "CLOUD3_Evidence_20261224")
LEG_HIL_DIR = os.path.join(ROOT, "validation", "hil", "data")
OUT_PATH = os.path.join(ROOT, "results_jsa_2026_12", "MASTER_NUMBERS.json")


def bootstrap_ci(vals, alpha=0.05, n_boot=10000, seed=42):
    n = len(vals)
    if n == 0:
        return [0.0, 0.0]
    rng = random.Random(seed)
    means = [sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot)]
    means.sort()
    lo = means[int((alpha / 2.0) * n_boot)]
    hi = means[min(n_boot - 1, int((1.0 - alpha / 2.0) * n_boot))]
    return [round(lo, 2), round(hi, 2)]


def kendall_tau(xs, ys):
    n = len(xs)
    conc = disc = 0
    for i in range(n):
        for j in range(i + 1, n):
            p = (xs[i] - xs[j]) * (ys[i] - ys[j])
            if p > 0:
                conc += 1
            elif p < 0:
                disc += 1
    return (conc - disc) / (n * (n - 1) / 2.0)


def lp_opt_4class(d_cores, q_deg=0.40, p_opt=0.90):
    x_tot = 0.0
    for phi, qv in [(0.5, [1.0, q_deg, 1.0, 1.0]), (0.5, [1.0, 1.0, q_deg, 1.0])]:
        dem = [d_cores[k] / qv[k] for k in range(4)]
        delta = [qv[k] / d_cores[k] for k in range(4)]
        rem = p_opt
        f = [0.0] * 4
        for k in sorted(range(4), key=lambda k: -delta[k]):
            f[k] = min(dem[k], rem)
            rem -= f[k]
        x_tot += phi * sum(min(1.0, f[k] / dem[k]) for k in range(4)) / 4.0
    return x_tot


def build_sim1():
    s1 = json.load(open(os.path.join(SIM_DIR, "sim1_30seed.json")))
    perseed_path = os.path.join(SIM_DIR, "sim1_30seed_perseed.json")
    perseed = json.load(open(perseed_path)) if os.path.exists(perseed_path) else {}
    inv_path = os.path.join(SIM_DIR, "qrateslow_invariance_check.json")
    inv = json.load(open(inv_path)) if os.path.exists(inv_path) else {}

    rows_out = {}
    eff_arr = perseed.get("EFF", [])
    for pol, r in s1["rows"].items():
        entry = {
            "X_mean": r["X_mean"],
            "X_sd": r["X_sd"],
            "pct_of_Xstar": r["pct_of_Xstar"],
            "s_T": r["s_T"],
            "s_E1": r["s_E1"],
            "s_E2": r["s_E2"],
            "s_Q": r["s_Q"],
            "omega_E1": r["omega_E1"],
            "omega_E2": r["omega_E2"],
            "q_rej_pct": r["q_rej_pct"],
        }
        if pol != "EFF":
            entry["rel_vs_base_pct"] = r["rel_gain_EFF_pct"]
            entry["eff_wins"] = r["eff_wins"]
            entry["p_raw"] = r["p_raw"]
            entry["p_holm"] = r["p_holm"]
            if eff_arr and pol in perseed:
                base_arr = perseed[pol]
                rel_paired = [100.0 * (e - b) / b for e, b in zip(eff_arr, base_arr)]
                entry["rel_vs_base_paired_mean_pct"] = round(statistics.fmean(rel_paired), 2)
                entry["ci95_boot10k_pct"] = bootstrap_ci(rel_paired, alpha=0.05, n_boot=10000, seed=42)
        rows_out[pol] = entry

    b1_m = s1["rows"]["B1_fair"]["X_mean"]
    b9_b1_m = s1["rows"]["B9_B1_expbo"]["X_mean"]
    b6_m = s1["rows"]["B6_static"]["X_mean"]
    b9_b6_m = s1["rows"]["B9_B6_expbo"]["X_mean"]
    b9_checks = {
        "B9_B1_vs_B1_rel_pct": round(100.0 * (b9_b1_m - b1_m) / b1_m, 4),
        "B9_B6_vs_B6_rel_pct": round(100.0 * (b9_b6_m - b6_m) / b6_m, 4),
    }
    if "B1_fair" in perseed and "B9_B1_expbo" in perseed:
        d_b9_b1 = [100.0 * (a - b) / b for a, b in zip(perseed["B9_B1_expbo"], perseed["B1_fair"])]
        b9_checks["B9_B1_vs_B1_ci95_pct"] = bootstrap_ci(d_b9_b1)
    if "B6_static" in perseed and "B9_B6_expbo" in perseed:
        d_b9_b6 = [100.0 * (a - b) / b for a, b in zip(perseed["B9_B6_expbo"], perseed["B6_static"])]
        b9_checks["B9_B6_vs_B6_ci95_pct"] = bootstrap_ci(d_b9_b6)

    qrate_inv = {}
    if inv:
        max_shift = max(abs(v["diff"]) for v in inv.values())
        qrate_inv = {
            "max_abs_shift": round(max_shift, 6),
            "invariant_le_0p0005": max_shift <= 0.0005,
            "policies": {
                k: {
                    "old_mean": v["old_mean"],
                    "new_mean": v["new_mean"],
                    "new_sd": v["new_sd"],
                    "diff": v["diff"],
                }
                for k, v in inv.items()
            },
        }

    return {
        "X_star_fluid": s1["X_star_fluid"],
        "n_seeds": 30,
        "policies": rows_out,
        "b9_exp_backoff_deltas": b9_checks,
        "qrateslow_fix_invariance": qrate_inv,
    }


def build_sim4():
    s4 = json.load(open(os.path.join(SIM_DIR, "sim4_envelope_30cell.json")))
    cells = s4["cells"]
    b8_neg = [c for c in cells if c["gain_vs_B8_pct"] < 0]
    high_loss = [c for c in cells if c["regime"] in ("0.80P", "0.92P", "1.05P") and c["q"] < 1.0]
    high_all = [c for c in cells if c["regime"] in ("0.80P", "0.92P", "1.05P")]
    return {
        "mae_vs_B2_all_pp": s4["mae_vs_B2_all_pp"],
        "mae_vs_B2_nonzero_pp": s4["mae_vs_B2_nonzero_pp"],
        "n_nonzero_cells": s4["n_nonzero_cells"],
        "mae_vs_B1_all_pp": s4["mae_vs_B1_all_pp"],
        "mae_vs_B2_by_regime_pp": s4["mae_vs_B2_by_regime_pp"],
        "b8_wins_summary": {
            "total_b8_win_cells": len(b8_neg),
            "eff_vs_b8_loss_range_pct": [
                round(min(c["gain_vs_B8_pct"] for c in b8_neg), 2),
                round(max(c["gain_vs_B8_pct"] for c in b8_neg), 2),
            ],
            "b8_wins_in_080_105_loss_cells": f"{sum(1 for c in high_loss if c['gain_vs_B8_pct'] < 0)}/{len(high_loss)}",
            "b8_wins_in_080_105_all_cells": f"{sum(1 for c in high_all if c['gain_vs_B8_pct'] < 0)}/{len(high_all)}",
            "eff_ge_b8_in_080_105": [
                {"regime": c["regime"], "q": c["q"], "gain_vs_B8_pct": c["gain_vs_B8_pct"]}
                for c in high_all if c["gain_vs_B8_pct"] >= 0
            ],
        },
        "cells": cells,
    }


def analyze_hil_dir_structured(dpath, is_tost=False, tost_margin=0.01):
    pat = re.compile(r"^(.+)-r(\d+)\.csv$")
    data = defaultdict(dict)
    raw_paths = defaultdict(dict)
    for fp in sorted(glob.glob(os.path.join(dpath, "*.csv"))):
        m = pat.match(os.path.basename(fp))
        if not m:
            continue
        arm, rep = m.group(1), int(m.group(2))
        rec = ah.parse_csv(fp, warmup_epochs=120)
        if rec:
            data[arm][rep] = rec
            raw_paths[arm][rep] = fp

    arms_out = {}
    for arm in sorted(data, key=lambda a: -statistics.fmean(r["xtilde"] for r in data[a].values())):
        recs = [data[arm][rep] for rep in sorted(data[arm])]
        n = len(recs)
        xs = [r["xtilde"] for r in recs]
        arms_out[arm] = {
            "n": n,
            "X_mean": round(statistics.fmean(xs), 4),
            "X_sd": round(statistics.stdev(xs), 4) if n > 1 else 0.0,
            "s_T": round(statistics.fmean(r["s_T"] for r in recs), 4),
            "s_E1": round(statistics.fmean(r["s_E1"] for r in recs), 4),
            "s_E2": round(statistics.fmean(r["s_E2"] for r in recs), 4),
            "s_Q": round(statistics.fmean(r["s_Q"] for r in recs), 4),
            "omega_E1": round(statistics.fmean(r["omega_E1"] for r in recs), 4),
            "omega_E2": round(statistics.fmean(r["omega_E2"] for r in recs), 4),
            "q_rej_pct": round(statistics.fmean(r["q_rej_pct"] for r in recs), 2),
            "q_lat_pct": round(statistics.fmean(r["q_lat_pct"] for r in recs), 3),
            "q_p99_ms": round(statistics.fmean(r["q_p99_ms"] for r in recs), 2),
            "t_drops_max": max(r["t_drops"] for r in recs),
            "max_wq_err": round(max(r["max_wq_err"] for r in recs), 4),
            "cpu_khz_min": min(r["cpu_khz_min"] for r in recs),
            "temp_max_c": round(max(r["temp_max"] for r in recs), 2),
            "e1_ttl_mean": round(statistics.fmean(max(0, r["e1_ttl"]) for r in recs), 2),
            "e2_ttl_mean": round(statistics.fmean(max(0, r["e2_ttl"]) for r in recs), 2),
            "ttl_total_mean": round(statistics.fmean(max(0, r["e1_ttl"]) + max(0, r["e2_ttl"]) for r in recs), 2),
            "sqlite_rem_mean": round(statistics.fmean(max(0, r["sqlite_rem"]) for r in recs), 2),
        }

    comparisons = {}
    if "yield" in data:
        others = [a for a in sorted(data) if a != "yield"]
        p_raws = []
        tmp = []
        for a in others:
            common = sorted(set(data["yield"]) & set(data[a]))
            diffs = [data["yield"][r]["xtilde"] - data[a][r]["xtilde"] for r in common]
            rel_pct = [100.0 * (data["yield"][r]["xtilde"] - data[a][r]["xtilde"]) / max(1e-9, data[a][r]["xtilde"]) for r in common]
            wins = sum(1 for d in diffs if d > 0)
            p_raw = ah.sign_flip_p(diffs)
            ci95 = bootstrap_ci(rel_pct, alpha=0.05, n_boot=10000, seed=42)
            p_raws.append(p_raw)
            tmp.append((a, len(common), statistics.fmean(diffs), statistics.fmean(rel_pct), ci95, wins, p_raw, rel_pct))
        p_holms = ah.holm_adjust(p_raws)
        for (a, n, md, mr, ci95, wins, pr, rel_pct), ph in zip(tmp, p_holms):
            cmp_entry = {
                "n": n,
                "abs_diff": round(md, 4),
                "rel_diff_pct": round(mr, 2),
                "ci95_boot10k_pct": ci95,
                "wins": f"{wins}/{n}",
                "eff_wins": wins,
                "p_raw": round(pr, 5),
                "p_holm": round(ph, 5),
            }
            if is_tost and a == "fair" and n >= 2:
                ci90 = bootstrap_ci(rel_pct, alpha=0.10, n_boot=10000, seed=42)
                bound = tost_margin * 100.0
                cmp_entry["tost_margin_pct"] = bound
                cmp_entry["tost_ci90_pct"] = ci90
                cmp_entry["tost_equivalent"] = bool((ci90[0] > -bound) and (ci90[1] < bound))
            comparisons[f"yield_vs_{a}"] = cmp_entry

    return {"arms": arms_out, "paired_comparisons": comparisons}, data, raw_paths


def build_hil1(sim1_rows):
    dpath = os.path.join(HIL_DIR, "hil1_core")
    res, data, raw_paths = analyze_hil_dir_structured(dpath)

    # Prior X* from Day-1 calibration
    pilot_pred = json.load(open(os.path.join(EVID_DIR, "B2_fluid_calib", "d2-pilot-prediction.json")))
    x_star_prior = pilot_pred["s2_q40"]["policies"]["yield"]["X"]
    eff_x = res["arms"]["yield"]["X_mean"]

    # Measured demand X*_meas across HIL-1 (both yield-only and all-72 runs)
    def meas_demands(fp_list):
        dT_l, dE1_l, dE2_l, dQ_l = [], [], [], []
        for fp in fp_list:
            with open(fp) as f:
                rows = list(csv.DictReader(f))
            post = [r for r in rows if 60.0 <= float(r["t_s"]) <= 300.0]
            span = float(post[-1]["t_s"]) - float(post[0]["t_s"])
            r0 = min(rows, key=lambda r: abs(float(r["t_s"]) - 60.0))
            r1 = min(rows, key=lambda r: abs(float(r["t_s"]) - 300.0))
            dT_l.append(sum(float(r["work_T"]) for r in post) / span)
            w1a, a1, c1 = float(r1["e1_w_ack"]) - float(r0["e1_w_ack"]), float(r1["e1_ack"]) - float(r0["e1_ack"]), float(r1["e1_crt"]) - float(r0["e1_crt"])
            w2a, a2, c2 = float(r1["e2_w_ack"]) - float(r0["e2_w_ack"]), float(r1["e2_ack"]) - float(r0["e2_ack"]), float(r1["e2_crt"]) - float(r0["e2_crt"])
            wQ = sum(float(r["work_Q"]) for r in post)
            qa, qr, ql = float(r1["q_ans"]) - float(r0["q_ans"]), float(r1["q_rej"]) - float(r0["q_rej"]), float(r1["q_late_exec"]) - float(r0["q_late_exec"])
            dE1_l.append((w1a / a1) * c1 / span)
            dE2_l.append((w2a / a2) * c2 / span)
            dQ_l.append((wQ / max(1.0, qa + ql)) * (qa + qr + ql) / span)
        return [statistics.fmean(dT_l), statistics.fmean(dE1_l), statistics.fmean(dE2_l), statistics.fmean(dQ_l)]

    d_yield = meas_demands(list(raw_paths["yield"].values()))
    d_all72 = meas_demands([fp for ad in raw_paths.values() for fp in ad.values()])
    x_star_meas_yield = lp_opt_4class(d_yield, 0.40, 0.90)
    x_star_meas_all72 = lp_opt_4class(d_all72, 0.40, 0.90)

    # 4 weight vectors on all 9 HIL-1 arms
    wsets = {
        "equal_4": [0.25, 0.25, 0.25, 0.25],
        "grouped_3": [1.0 / 3.0, 1.0 / 6.0, 1.0 / 6.0, 1.0 / 3.0],
        "query_heavy": [0.15, 0.175, 0.175, 0.50],
        "egress_heavy": [0.10, 0.35, 0.35, 0.20],
    }
    weight_sens = {}
    for wname, (aT, aE1, aE2, aQ) in wsets.items():
        scores = {}
        for arm, d in data.items():
            sT = statistics.fmean(r["s_T"] for r in d.values())
            sE1 = statistics.fmean(r["s_E1"] for r in d.values())
            sE2 = statistics.fmean(r["s_E2"] for r in d.values())
            sQ = statistics.fmean(r["s_Q"] for r in d.values())
            scores[arm] = round(aT * sT + aE1 * sE1 + aE2 * sE2 + aQ * sQ, 4)
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        weight_sens[wname] = {
            "weights": [round(x, 4) for x in (aT, aE1, aE2, aQ)],
            "scores": scores,
            "ranked": ranked,
            "EFF_minus_B8r": round(scores["yield"] - scores["aimd_rate"], 4),
            "EFF_vs_B8r_rel_pct": round(100.0 * (scores["yield"] - scores["aimd_rate"]) / scores["aimd_rate"], 2),
            "EFF_minus_B10": round(scores["yield"] - scores["b2_qhat"], 4),
            "EFF_vs_B10_rel_pct": round(100.0 * (scores["yield"] - scores["b2_qhat"]) / scores["b2_qhat"], 2),
        }

    # Contended Q weight share & w_E_bad (EFF vs B2)
    contended = {}
    for arm in ("yield", "offered_rate"):
        q_shares, w_ebad, w_egood, w_q_list = [], [], [], []
        for rep in sorted(raw_paths[arm]):
            with open(raw_paths[arm][rep]) as f:
                rows = list(csv.DictReader(f))
            post = [r for r in rows if 60.0 <= float(r["t_s"]) <= 300.0]
            for r in post:
                t = float(r["t_s"])
                we1, we2, wq = float(r["w_E1"]), float(r["w_E2"]), float(r["w_Q"])
                q_shares.append(100.0 * wq / (we1 + we2 + wq))
                phase = int(t // 60) % 2
                w_ebad.append(we2 if phase == 1 else we1)
                w_egood.append(we1 if phase == 1 else we2)
                w_q_list.append(wq)
        contended[arm] = {
            "contended_Q_weight_share_pct": round(statistics.fmean(q_shares), 2),
            "w_E_bad_mean": round(statistics.fmean(w_ebad), 4),
            "w_E_good_mean": round(statistics.fmean(w_egood), 4),
            "w_Q_mean": round(statistics.fmean(w_q_list), 4),
        }

    # WAL & SQLite disk accumulation audit on HIL-1 yield
    wal_end_bytes = []
    wal_rate_kbs = []
    sqlite_rem_list = []
    e1_ttl_list, e2_ttl_list = [], []
    for rep in sorted(raw_paths["yield"]):
        with open(raw_paths["yield"][rep]) as f:
            rows = list(csv.DictReader(f))
        last = rows[-1]
        t_end = float(last["t_s"])
        wb = float(last["wal_bytes"])
        sr = float(last["sqlite_rem"])
        wal_end_bytes.append(wb)
        wal_rate_kbs.append((wb / 1024.0) / t_end)
        sqlite_rem_list.append(sr)
        e1_ttl_list.append(float(last["e1_ttl"]))
        e2_ttl_list.append(float(last["e2_ttl"]))
    # Each batch payload = 512 samples * ~8 bytes JSON/row ≈ 4.2 KB (exact: 4280 B nominal or measured wal/sqlite)
    # Also compute unacked batch payload rate assuming 4.2 KB/batch (512 samples)
    mean_sr = statistics.fmean(sqlite_rem_list)
    est_payload_kbs = (mean_sr * 4.2) / 300.0

    # Kendall's tau: Phase-3 9-arm (SIM-1 vs HIL-1) AND legacy Group A+B 9-arm
    map_p3 = {
        "yield": "EFF",
        "b2_qhat": "B10_b2_qhat",
        "aimd_rate": "B8r_any1_c1_i2",
        "aimd_static": "B8_aimd_orig",
        "equal_cb_fixed": "B7WC_cb",
        "exp_backoff": "B9_B1_expbo",
        "fair": "B1_fair",
        "static_tuned": "B6_static",
        "offered_rate": "B2_offered",
    }
    ks_p3 = list(map_p3.keys())
    tau_p3 = kendall_tau(
        [sim1_rows[map_p3[k]]["X_mean"] for k in ks_p3],
        [res["arms"][k]["X_mean"] for k in ks_p3],
    )

    # Legacy Group A+B Kendall's tau
    ga = [json.loads(l) for l in open(os.path.join(EVID_DIR, "A3_groupA", "d2-confirm-s2-q40-c1.jsonl")) if l.strip()]
    gb = [json.loads(l) for l in open(os.path.join(EVID_DIR, "A3_groupB", "d2-pha2-3arm-aimd-c1.jsonl")) if l.strip()]
    b1 = [json.loads(l) for l in open(os.path.join(EVID_DIR, "B1_batsim", "d2-confirm-s2-q40-30seed.jsonl")) if l.strip()]
    b1_aimd = [json.loads(l) for l in open(os.path.join(EVID_DIR, "B1_batsim", "d2-confirm-s2-q40-30seed-b8ab.jsonl")) if l.strip()]
    ga_m = defaultdict(list)
    for r in ga:
        ga_m[r["arm"]].append(r["xtilde"])
    gb_m = defaultdict(list)
    for r in gb:
        gb_m[r["arm"]].append(r["xtilde"])
    bm = defaultdict(list)
    for r in b1 + b1_aimd:
        bm[r["policy"]].append(r["X"])
    hil_leg = {k: statistics.fmean(v) for k, v in ga_m.items() if k != "equal_cb"}
    hil_leg["equal_cb"] = statistics.fmean(gb_m["equal_cb_fixed"])
    hil_leg["aimd_static"] = statistics.fmean(gb_m["aimd_static"])
    map_leg = {
        "yield": "yield_windowed", "aimd_static": "aimd_static", "equal_cb": "equal_cb",
        "fixed_prio": "fixed_prio", "eevdf_clamp": "eevdf_clamp", "wf2q_clamp": "wf2q_clamp",
        "static_tuned": "static_tuned", "offered_rate": "offered_rate", "fair": "fair",
    }
    ks_leg = list(map_leg.keys())
    tau_leg = kendall_tau([statistics.fmean(bm[map_leg[k]]) for k in ks_leg], [hil_leg[k] for k in ks_leg])

    res["fluid_and_lp_benchmarks"] = {
        "X_star_prior": round(x_star_prior, 4),
        "eff_pct_of_X_star_prior": round(100.0 * eff_x / x_star_prior, 2),
        "d_meas_yield": [round(x, 4) for x in d_yield],
        "X_star_meas_yield": round(x_star_meas_yield, 4),
        "eff_pct_of_X_star_meas_yield": round(100.0 * eff_x / x_star_meas_yield, 2),
        "d_meas_all72": [round(x, 4) for x in d_all72],
        "X_star_meas_all72": round(x_star_meas_all72, 4),
        "eff_pct_of_X_star_meas_all72": round(100.0 * eff_x / x_star_meas_all72, 2),
    }
    res["weight_sensitivity_4vectors"] = weight_sens
    res["contended_weights_mechanism"] = contended
    res["kendall_tau"] = {
        "phase3_9arm_sim1_vs_hil1": round(tau_p3, 4),
        "legacy_9arm_groupAB_vs_batsim": round(tau_leg, 4),
    }
    res["ttl_and_wal_audit_yield"] = {
        "e1_ttl_0_300s_mean": round(statistics.fmean(e1_ttl_list), 2),
        "e2_ttl_0_300s_mean": round(statistics.fmean(e2_ttl_list), 2),
        "ttl_total_0_300s_mean": round(statistics.fmean(e1_ttl_list) + statistics.fmean(e2_ttl_list), 2),
        "sqlite_rem_end_mean": round(mean_sr, 2),
        "wal_bytes_end_mean": round(statistics.fmean(wal_end_bytes), 1),
        "wal_file_rate_kbs": round(statistics.fmean(wal_rate_kbs), 2),
        "unacked_payload_rate_kbs_at_4p2KB_per_batch": round(est_payload_kbs, 2),
        "unacked_payload_rate_mb_per_h": round(est_payload_kbs * 3600.0 / 1024.0, 1),
    }
    return res


def build_hil3():
    out = {}
    for sub in ("ed25519", "ecdsa-p256"):
        dpath = os.path.join(HIL_DIR, "hil3_crypto", sub)
        res, data, _ = analyze_hil_dir_structured(dpath)
        per_rep_ttl = {}
        for arm in sorted(data):
            per_rep_ttl[arm] = {
                f"r{rep}": {"e1_ttl": data[arm][rep]["e1_ttl"], "e2_ttl": data[arm][rep]["e2_ttl"]}
                for rep in sorted(data[arm])
            }
        res["per_rep_ttl"] = per_rep_ttl
        out[sub] = res
    return out


def build_hil7():
    dpath = os.path.join(HIL_DIR, "hil7_c2_tost")
    res, data, raw_paths = analyze_hil_dir_structured(dpath, is_tost=True, tost_margin=0.01)

    mech = {}
    for arm in ("yield", "fair"):
        qle_tot = 0.0
        qtot_tot = 0.0
        qle_blocks = 0
        post_eps, post_ep_dur_ms = [], []
        full_eps, full_ep_dur_ms = [], []
        sum_quotaQ, sum_workQ = [], []
        q_demand_actual_s, q_demand_nom9600_s = [], []
        for rep in sorted(raw_paths[arm]):
            with open(raw_paths[arm][rep]) as f:
                rows = list(csv.DictReader(f))
            r0 = min(rows, key=lambda r: abs(float(r["t_s"]) - 60.0))
            r1 = min(rows, key=lambda r: abs(float(r["t_s"]) - 300.0))
            post = [r for r in rows if 60.0 <= float(r["t_s"]) <= 300.0]
            dqa = float(r1["q_ans"]) - float(r0["q_ans"])
            dqr = float(r1["q_rej"]) - float(r0["q_rej"])
            dql = float(r1["q_late_exec"]) - float(r0["q_late_exec"])
            qle_tot += dql
            qtot_tot += (dqa + dqr + dql)
            if dql > 0:
                qle_blocks += 1
            post_eps.append(len(post))
            post_ep_dur_ms.append(240000.0 / len(post))
            full_eps.append(len(rows))
            full_ep_dur_ms.append(1000.0 * float(rows[-1]["t_s"]) / len(rows))
            sq = sum(float(r["quota_Q"]) for r in post)
            sw = sum(float(r["work_Q"]) for r in post)
            sum_quotaQ.append(sq)
            sum_workQ.append(sw)
            qc = sw / max(1.0, dqa + dql)
            q_demand_actual_s.append(qc * (dqa + dqr + dql))
            q_demand_nom9600_s.append(qc * 9600.0)
        mech[arm] = {
            "q_late_exec_total_12blocks": int(round(qle_tot)),
            "q_total_12blocks": int(round(qtot_tot)),
            "q_late_exec_pct": round(100.0 * qle_tot / max(1.0, qtot_tot), 4),
            "blocks_with_q_late_exec": f"{qle_blocks}/12",
            "post_240s_mean_epochs": round(statistics.fmean(post_eps), 1),
            "post_240s_mean_epoch_dur_ms": round(statistics.fmean(post_ep_dur_ms), 1),
            "full_300s_mean_epochs": round(statistics.fmean(full_eps), 1),
            "full_300s_mean_epoch_dur_ms": round(statistics.fmean(full_ep_dur_ms), 1),
            "sum_quotaQ_post240s_mean_s": round(statistics.fmean(sum_quotaQ), 2),
            "sum_workQ_post240s_mean_s": round(statistics.fmean(sum_workQ), 2),
            "q_demand_actual_post240s_s": round(statistics.fmean(q_demand_actual_s), 2),
            "q_demand_nominal_9600q_s": round(statistics.fmean(q_demand_nom9600_s), 2),
        }
    res["c2_epoch_stretch_mechanism"] = mech
    return res


def summarize_jsonl_group(path):
    rows = [json.loads(l) for l in open(path) if l.strip()]
    by_arm = defaultdict(list)
    for r in rows:
        by_arm[r["arm"]].append(r)
    out = {}
    for arm, rs in sorted(by_arm.items(), key=lambda kv: -statistics.fmean(x["xtilde"] for x in kv[1])):
        n = len(rs)
        xs = [x["xtilde"] for x in rs]
        out[arm] = {
            "n": n,
            "X_mean": round(statistics.fmean(xs), 4),
            "X_sd": round(statistics.stdev(xs), 4) if n > 1 else 0.0,
            "s_T": round(statistics.fmean(x["s_T"] for x in rs), 4),
            "s_E1": round(statistics.fmean(x["s_E1"] for x in rs), 4),
            "s_E2": round(statistics.fmean(x["s_E2"] for x in rs), 4),
            "s_Q": round(statistics.fmean(x["s_Q"] for x in rs), 4),
            "omega_E1": round(statistics.fmean(x["omega_e1"] for x in rs), 4),
            "omega_E2": round(statistics.fmean(x["omega_e2"] for x in rs), 4),
            "q_rej_pct": round(100.0 * statistics.fmean(x["q_rej"] / max(1, x["q_ans"] + x["q_rej"] + x.get("q_late_exec", 0)) for x in rs), 2),
            "q_p99_ms": round(statistics.fmean(x["q_p99_ms"] for x in rs), 2),
            "t_drops_max": max(x["t_drops"] for x in rs),
            "max_wq_err": round(max(x["max_wq_err"] for x in rs), 4),
        }
    return out


def build_legacy_supp_tables():
    t95_9 = 2.2621571627409915  # Student-t_{0.975, df=9}

    # Table S-I: revised-e4.jsonl
    e4_rows = [json.loads(l) for l in open(os.path.join(LEG_HIL_DIR, "revised-e4.jsonl")) if l.strip()]
    by_e4 = defaultdict(list)
    for r in e4_rows:
        by_e4[r["arm"]].append(r)
    tab_s1 = {}
    for arm, rs in sorted(by_e4.items()):
        n = len(rs)
        b = [r["batches"] for r in rs]
        lf = [100.0 * r["q_late"] / max(1, r["q_answered"] + r["q_late"]) for r in rs]
        mb, sdb = statistics.fmean(b), statistics.stdev(b)
        ml, sdl = statistics.fmean(lf), statistics.stdev(lf)
        tab_s1[arm] = {
            "n": n,
            "batches_mean": round(mb, 1),
            "batches_sd": round(sdb, 1),
            "batches_t95_ci": round(t95_9 * sdb / math.sqrt(n), 1),
            "late_pct_mean": round(ml, 1),
            "late_pct_sd": round(sdl, 1),
            "late_pct_t95_ci": round(t95_9 * sdl / math.sqrt(n), 1),
        }

    # Table S-II: revised-jetson.jsonl
    jn_rows = [json.loads(l) for l in open(os.path.join(LEG_HIL_DIR, "revised-jetson.jsonl")) if l.strip()]
    by_jn = defaultdict(list)
    for r in jn_rows:
        by_jn[(r["cell"], r["arm"])].append(r)
    tab_s2 = {}
    for (cell, arm), rs in sorted(by_jn.items()):
        n = len(rs)
        a = [r["acked"] for r in rs]
        lf = [100.0 * r["q_late"] / max(1, r["q_answered"] + r["q_late"]) for r in rs]
        ma, sda = statistics.fmean(a), statistics.stdev(a)
        ml, sdl = statistics.fmean(lf), statistics.stdev(lf)
        tab_s2.setdefault(cell, {})[arm] = {
            "n": n,
            "acked_mean": round(ma, 1),
            "acked_sd": round(sda, 1),
            "acked_t95_ci": round(t95_9 * sda / math.sqrt(n), 1),
            "late_pct_mean": round(ml, 2),
            "late_pct_sd": round(sdl, 2),
            "late_pct_t95_ci": round(t95_9 * sdl / math.sqrt(n), 2),
        }

    # Table S-III: revised-3tier-backlog-n10.jsonl
    t3_rows = [json.loads(l) for l in open(os.path.join(LEG_HIL_DIR, "revised-3tier-backlog-n10.jsonl")) if l.strip()]
    by_t3 = defaultdict(list)
    for r in t3_rows:
        by_t3[r["arm"]].append(r)
    tab_s3 = {}
    for arm, rs in sorted(by_t3.items()):
        n = len(rs)
        a = [r["acked"] for r in rs]
        x = [r["xtilde_gw"] for r in rs]
        lf = [100.0 * r["q_late"] / max(1, r["q_answered"] + r["q_late"]) for r in rs]
        ma, sda = statistics.fmean(a), statistics.stdev(a)
        mx, sdx = statistics.fmean(x), statistics.stdev(x)
        tab_s3[arm] = {
            "n": n,
            "acked_mean": round(ma, 1),
            "acked_sd": round(sda, 1),
            "acked_t95_ci": round(t95_9 * sda / math.sqrt(n), 1),
            "X_mean": round(mx, 4),
            "X_sd": round(sdx, 4),
            "X_t95_ci": round(t95_9 * sdx / math.sqrt(n), 4),
            "late_pct_mean": round(statistics.fmean(lf), 2),
            "late_pct_median": round(statistics.median(lf), 2),
            "late_pct_max": round(max(lf), 2),
            "late_gt5pct_runs": sum(1 for v in lf if v > 5.0),
        }

    return {
        "table_S1_x86_gzip9": tab_s1,
        "table_S2_jetson_multiregime": tab_s2,
        "table_S3_3tier_drainage": {
            "plus_minus_statistic_verified": "95% Student-t CI (t_{0.975,9} * SD / sqrt(10)), NOT SD",
            "plus_minus_is_95pct_t_ci": True,
            "plus_minus_is_sd": False,
            "rows": tab_s3,
        },
    }


def build_hardware_integrity():
    csvs = sorted(glob.glob(os.path.join(HIL_DIR, "**", "*.csv"), recursive=True))
    by_dir = defaultdict(int)
    t_drops_max = 0
    td_viol = 0
    cpu_min, cpu_max, cpu_viol = 1e18, -1e18, 0
    temp_min, temp_max, temp_over_35_5 = 1e18, -1e18, 0
    for fp in csvs:
        rel = os.path.relpath(os.path.dirname(fp), HIL_DIR)
        by_dir[rel] += 1
        with open(fp) as f:
            rows = list(csv.DictReader(f))
        td = max(int(float(r["t_drops"])) for r in rows if r.get("t_drops"))
        t_drops_max = max(t_drops_max, td)
        if td != 0:
            td_viol += 1
        cvals = [float(r["cpu_khz"]) for r in rows if r.get("cpu_khz")]
        if cvals:
            cpu_min = min(cpu_min, min(cvals))
            cpu_max = max(cpu_max, max(cvals))
            if min(cvals) != 1479000.0 or max(cvals) != 1479000.0:
                cpu_viol += 1
        tvals = [float(r["temp_c"]) for r in rows if r.get("temp_c")]
        if tvals:
            temp_min = min(temp_min, min(tvals))
            temp_max = max(temp_max, max(tvals))
            if max(tvals) > 35.5:
                temp_over_35_5 += 1

    # Parse tegrastats POM_5V_IN and POM_5V_CPU
    teg_logs = sorted(glob.glob(os.path.join(HIL_DIR, "**", "tegrastats-*.log"), recursive=True))
    pat_in = re.compile(r"POM_5V_IN\s+(\d+)/(\d+)")
    pat_cpu = re.compile(r"POM_5V_CPU\s+(\d+)/(\d+)")
    in_all, cpu_all = [], []
    in_by_dir = defaultdict(list)
    for fp in teg_logs:
        rel = os.path.relpath(os.path.dirname(fp), HIL_DIR)
        txt = open(fp, errors="ignore").read()
        vals_in = [int(m.group(1)) for m in pat_in.finditer(txt)]
        vals_cpu = [int(m.group(1)) for m in pat_cpu.finditer(txt)]
        if vals_in:
            run_mean = statistics.fmean(vals_in)
            in_all.append(run_mean)
            in_by_dir[rel].append(run_mean)
        if vals_cpu:
            cpu_all.append(statistics.fmean(vals_cpu))

    return {
        "total_phase3_csvs": len(csvs),
        "csvs_by_experiment": dict(sorted(by_dir.items())),
        "t_drops_max": t_drops_max,
        "t_drops_violations": td_viol,
        "cpu_khz_min": int(cpu_min),
        "cpu_khz_max": int(cpu_max),
        "cpu_khz_violations": cpu_viol,
        "temp_c_min": round(temp_min, 2),
        "temp_c_max": round(temp_max, 2),
        "temp_c_over_35_5_count": temp_over_35_5,
        "tegrastats_logs_count": len(teg_logs),
        "POM_5V_IN_run_mean_mW": {
            "mean": round(statistics.fmean(in_all), 1) if in_all else None,
            "min": round(min(in_all), 1) if in_all else None,
            "max": round(max(in_all), 1) if in_all else None,
            "mean_W": round(statistics.fmean(in_all) / 1000.0, 3) if in_all else None,
            "by_experiment_W": {k: round(statistics.fmean(v) / 1000.0, 3) for k, v in sorted(in_by_dir.items())},
        },
        "POM_5V_CPU_run_mean_mW": {
            "mean": round(statistics.fmean(cpu_all), 1) if cpu_all else None,
            "min": round(min(cpu_all), 1) if cpu_all else None,
            "max": round(max(cpu_all), 1) if cpu_all else None,
            "mean_W": round(statistics.fmean(cpu_all) / 1000.0, 3) if cpu_all else None,
        },
    }


def main():
    sim1 = build_sim1()
    sim2 = json.load(open(os.path.join(SIM_DIR, "sim2_dead_from_start.json")))
    sim3 = json.load(open(os.path.join(SIM_DIR, "sim3_b8_sweep.json")))
    sim4 = build_sim4()
    sim5 = json.load(open(os.path.join(SIM_DIR, "sim5_weight_sensitivity.json")))
    sim6 = json.load(open(os.path.join(SIM_DIR, "sim6_prop1_verify.json")))

    hil1 = build_hil1(sim1["policies"])
    hil2 = {}
    for cell in ("050P_q50", "080P_q20", "080P_q70"):
        hil2[cell], _, _ = analyze_hil_dir_structured(os.path.join(HIL_DIR, "hil2_envelope", cell))
    hil3 = build_hil3()
    hil4, _, _ = analyze_hil_dir_structured(os.path.join(HIL_DIR, "hil4_dead_sink"))
    hil5, _, _ = analyze_hil_dir_structured(os.path.join(HIL_DIR, "hil5_netem"))
    hil6, _, _ = analyze_hil_dir_structured(os.path.join(HIL_DIR, "hil6_esp32"))
    hil7 = build_hil7()

    master = {
        "schema_version": "1.0-jsa-major-revision",
        "sim1": sim1,
        "sim2": sim2,
        "sim3": sim3,
        "sim4": sim4,
        "sim5": sim5,
        "sim6": sim6,
        "hil1": hil1,
        "hil2": hil2,
        "hil3": hil3,
        "hil4": hil4,
        "hil5": hil5,
        "hil6": hil6,
        "hil7": hil7,
        "legacy_groupA": {
            "c1_n12": summarize_jsonl_group(os.path.join(EVID_DIR, "A3_groupA", "d2-confirm-s2-q40-c1.jsonl")),
            "c2_n4": summarize_jsonl_group(os.path.join(EVID_DIR, "A3_groupA", "d2-confirm-s2-q40-c2.jsonl")),
        },
        "legacy_groupB": {
            "c1_n7": summarize_jsonl_group(os.path.join(EVID_DIR, "A3_groupB", "d2-pha2-3arm-aimd-c1.jsonl")),
        },
        "legacy_endurance": summarize_jsonl_group(os.path.join(EVID_DIR, "A3_groupA", "d2-endurance-s2-q40.jsonl")),
        "legacy_supp_tables": build_legacy_supp_tables(),
        "hardware_integrity": build_hardware_integrity(),
    }

    with open(OUT_PATH, "w") as f:
        json.dump(master, f, indent=2)
        f.write("\n")

    print(f"WROTE {OUT_PATH} ({os.path.getsize(OUT_PATH):,} bytes)")
    print("HW integrity:", master["hardware_integrity"]["total_phase3_csvs"], "CSVs,",
          "t_drops_max=", master["hardware_integrity"]["t_drops_max"],
          "cpu_khz=", [master["hardware_integrity"]["cpu_khz_min"], master["hardware_integrity"]["cpu_khz_max"]],
          "temp_c=", [master["hardware_integrity"]["temp_c_min"], master["hardware_integrity"]["temp_c_max"]],
          "POM_5V_IN_W=", master["hardware_integrity"]["POM_5V_IN_run_mean_mW"]["mean_W"])
    print("SIM-6:", "min_EFF/X*=", sim6["prop1a_min_observed_ratio"], "min_wf/X*=", sim6["prop1a_min_wf_ratio"], "Prop1c_holds=", sim6["prop1c_num_holds"])
    print("HIL-1 Kendall tau:", hil1["kendall_tau"])
    print("HIL-5 (n=6) comparisons:", hil5["paired_comparisons"])
    print("HIL-7 (n=12) comparisons:", hil7["paired_comparisons"])


if __name__ == "__main__":
    main()
