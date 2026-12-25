#!/usr/bin/env python3
"""Phase 2 JSA Major Revision — Comprehensive Batsim 4.2.1 / SimGrid 3.35 Campaign.

Runs SIM-1..SIM-6 into results_jsa_2026_12/sim/, renders f_envelope_heatmap.pdf,
and writes PHASE2_SUMMARY.md. Never modifies old logs or .tex files.
"""
import concurrent.futures
import json
import math
import os
import random
import statistics
import subprocess
import sys

ROOT = os.environ.get(
    "CLOUD3_ROOT",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")),
)
BAT_DIR = os.path.join(ROOT, "validation", "batsim")
OUT_DIR = os.path.join(ROOT, "results_jsa_2026_12", "sim")
FIG_DIR = os.path.join(OUT_DIR, "figures")
os.makedirs(FIG_DIR, exist_ok=True)
sys.path.insert(0, BAT_DIR)
sys.path.insert(0, os.path.join(ROOT, "validation", "hil"))

import gen
import pilot_d2_predict as pred

P_OPT = 0.90
T_EPOCH = 0.5
HORIZON = 480   # 480 * 0.5s = 240s = 2 * 120s exact integer multiple!
PERIOD = 240    # 120s
DEGRADED = 120  # 60s
WORKERS = max(4, min(8, os.cpu_count() or 4))


def sign_flip_p(diffs, n_perm=10000, seed=42):
    """Two-sided paired sign-flip permutation p-value."""
    n = len(diffs)
    if n == 0:
        return 1.0
    obs = abs(sum(diffs))
    if obs <= 1e-15:
        return 1.0
    if n <= 12:
        # exact enumeration
        ge = 0
        tot = 1 << n
        for mask in range(tot):
            s = 0.0
            for i, d in enumerate(diffs):
                s += d if ((mask >> i) & 1) else -d
            if abs(s) >= obs - 1e-15:
                ge += 1
        return ge / tot
    rng = random.Random(seed)
    ge = 0
    for _ in range(n_perm):
        s = sum(d if rng.random() < 0.5 else -d for d in diffs)
        if abs(s) >= obs - 1e-15:
            ge += 1
    return (ge + 1) / (n_perm + 1)


def holm_adjust(pvals):
    m = len(pvals)
    idx = sorted(range(m), key=lambda i: pvals[i])
    out = [1.0] * m
    running = 0.0
    for rank, i in enumerate(idx):
        val = min(1.0, (m - rank) * pvals[i])
        running = max(running, val)
        out[i] = running
    return out


def run_one_bat(args):
    wl_name, pol, seed, port, extra_env, tag = args
    env = dict(os.environ)
    env["EWMA_BIAS_CORRECT"] = "1"
    if extra_env:
        env.update(extra_env)
    for att in range(3):
        p = port + att * 4000
        try:
            out = subprocess.check_output(
                [sys.executable, os.path.join(BAT_DIR, "run_pair.py"),
                 "--workload", wl_name, "--policy", pol, "--dynamic",
                 "--port", str(p), "--seed", str(seed)],
                cwd=BAT_DIR, env=env, text=True, timeout=180,
            )
            for line in reversed(out.strip().splitlines()):
                if line.strip().startswith("{"):
                    rec = json.loads(line.strip())
                    # Verify no NaN/Inf
                    assert math.isfinite(rec["X"]), f"Non-finite X for {tag}"
                    return (tag, seed, rec)
        except Exception as e:
            if att == 2:
                raise RuntimeError(f"Failed {tag} seed={seed}: {e}")
    raise RuntimeError(f"No JSON output for {tag} seed={seed}")


def ensure_workload(wl_name, dT, dE, dQ, q, seed, dead_e1=False):
    wl_path = os.path.join(BAT_DIR, "gen", f"{wl_name}.json")
    if os.path.exists(wl_path) and os.path.exists(wl_path.replace(".json", ".meta.json")):
        return
    if dead_e1:
        spec = dict(
            d2_mode=True, classes=["T", "E1", "E2", "Q"],
            p_opt=P_OPT, t_epoch=T_EPOCH, horizon=HORIZON,
            d_frac={"T": dT, "E1": dE, "E2": dE, "Q": dQ},
            chunk_cost=0.015, q_deg=0.0, period=HORIZON * 2, degraded=HORIZON * 2, e_ttl_ep=30.0,
        )
        gen._write_d2_workload(wl_path, spec, seed, random.Random(seed))
        # Override fault_schedule so E1 is dead (q=0.0) from t=0 and E2 is healthy (q=1.0)
        meta_path = wl_path.replace(".json", ".meta.json")
        meta = json.load(open(meta_path))
        meta["fault_schedule"] = {
            "E1": {"q": 0.0, "period": 10000, "degraded": 10000, "offset": 0, "tau_ack": 0.0},
            "E2": {"q": 1.0, "period": 10000, "degraded": 0, "offset": 0, "tau_ack": 0.0},
        }
        json.dump(meta, open(meta_path, "w"))
    else:
        spec = dict(
            d2_mode=True, classes=["T", "E1", "E2", "Q"],
            p_opt=P_OPT, t_epoch=T_EPOCH, horizon=HORIZON,
            d_frac={"T": dT, "E1": dE, "E2": dE, "Q": dQ},
            chunk_cost=0.015, q_deg=q, period=PERIOD, degraded=DEGRADED, e_ttl_ep=30.0,
        )
        gen._write_d2_workload(wl_path, spec, seed, random.Random(seed))


def fluid_opt_s2(dT, dE, dQ, q):
    d_cores = [dT * P_OPT, dE * P_OPT, dE * P_OPT, dQ * P_OPT]
    phases = [(0.5, [1.0, q, 1.0, 1.0], [1]), (0.5, [1.0, 1.0, q, 1.0], [2])]
    return pred.predict_scenario(d_cores, phases, P_OPT)


def lp_opt_s2(dT, dE, dQ, q, p_opt=P_OPT):
    """True fractional-knapsack LP optimum X_tilde* (Eqs. 11-12), duty-averaged over the 2 symmetric phases."""
    d_cores = [dT * p_opt, dE * p_opt, dE * p_opt, dQ * p_opt]
    phases = [(0.5, [1.0, q, 1.0, 1.0]), (0.5, [1.0, 1.0, q, 1.0])]
    K = 4
    x_tot = 0.0
    for phi, q_vec in phases:
        dem = [d_cores[k] / max(q_vec[k], 1e-12) for k in range(K)]
        delta = [q_vec[k] / max(d_cores[k], 1e-12) for k in range(K)]
        order = sorted(range(K), key=lambda k: -delta[k])
        rem = p_opt
        f = [0.0] * K
        for k in order:
            alloc = min(dem[k], rem)
            f[k] = alloc
            rem -= alloc
        s = [min(1.0, f[k] / dem[k]) for k in range(K)]
        x_tot += phi * (sum(s) / K)
    return x_tot


def main():
    port_ctr = 47000
    def next_port():
        nonlocal port_ctr
        port_ctr += 1
        return port_ctr

    # =========================================================================
    # SIM-3: B8 AIMD hyperparameter sweep (run FIRST to pick best B8-rate)
    # =========================================================================
    print("=== [SIM-3] B8 AIMD sweep ===", flush=True)
    sim3_regimes = [
        ("0.48P", 0.02, 0.22, 0.24),
        ("0.80P", 0.03, 0.375, 0.40),
        ("1.05P", 0.03, 0.50, 0.52),
    ]
    sim3_qs = [0.90, 0.70, 0.50, 0.40, 0.30]
    sim3_seeds = list(range(1, 11))
    # Focused factorial covering threshold, min-cap, and inc-step
    b8_configs = [
        ("any1_c1_i1", {"AIMD_NACK_THRESH": "any-1", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
        ("th15_c1_i1", {"AIMD_NACK_THRESH": "0.15",  "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
        ("th30_c1_i1", {"AIMD_NACK_THRESH": "0.30",  "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
        ("th50_c1_i1", {"AIMD_NACK_THRESH": "0.50",  "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
        ("any1_c2_i1", {"AIMD_NACK_THRESH": "any-1", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "1"}),
        ("any1_c4_i1", {"AIMD_NACK_THRESH": "any-1", "AIMD_MIN_CAP": "4", "AIMD_INC_STEP": "1"}),
        ("any1_c1_i2", {"AIMD_NACK_THRESH": "any-1", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "2"}),
        ("any1_c1_i4", {"AIMD_NACK_THRESH": "any-1", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "4"}),
    ]
    # Run representative 3x3 + sweet spot across all 5 qs = 9 cells
    sim3_cells = [
        ("0.48P", 0.02, 0.22, 0.24, 0.90),
        ("0.48P", 0.02, 0.22, 0.24, 0.50),
        ("0.48P", 0.02, 0.22, 0.24, 0.30),
        ("0.80P", 0.03, 0.375, 0.40, 0.90),
        ("0.80P", 0.03, 0.375, 0.40, 0.70),
        ("0.80P", 0.03, 0.375, 0.40, 0.50),
        ("0.80P", 0.03, 0.375, 0.40, 0.40),
        ("0.80P", 0.03, 0.375, 0.40, 0.30),
        ("1.05P", 0.03, 0.50, 0.52, 0.90),
        ("1.05P", 0.03, 0.50, 0.52, 0.70),
        ("1.05P", 0.03, 0.50, 0.52, 0.50),
    ]
    jobs3 = []
    for rlab, dT, dE, dQ, q in sim3_cells:
        for seed in sim3_seeds:
            wl = f"s2_jsa_{rlab}_q{int(round(q*100))}_s{seed}"
            ensure_workload(wl, dT, dE, dQ, q, seed)
            for cname, env_d in b8_configs:
                jobs3.append((wl, "aimd_rate", seed, next_port(), env_d, f"{rlab}|q={q:.2f}|{cname}"))
    res3 = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for tag, seed, rec in ex.map(run_one_bat, jobs3):
            res3.setdefault(tag, {})[seed] = rec
    # Score each config by mean X across all 11 cells
    cfg_scores = {}
    for cname, env_d in b8_configs:
        vals = []
        for rlab, _, _, _, q in sim3_cells:
            tag = f"{rlab}|q={q:.2f}|{cname}"
            vals.extend(rec["X"] for rec in res3[tag].values())
        cfg_scores[cname] = statistics.fmean(vals)
    best_b8_name = max(cfg_scores, key=cfg_scores.get)
    best_b8_env = dict(b8_configs)[best_b8_name]
    print(f"SIM-3 done ({len(jobs3)} runs). Best B8-rate = {best_b8_name} (mean X={cfg_scores[best_b8_name]:.4f})", flush=True)
    sim3_summary = {
        "configs": {k: {"env": v, "mean_X_all_11_cells": round(cfg_scores[k], 5)} for k, v in b8_configs},
        "best_b8_rate": best_b8_name,
        "by_cell": {
            f"{rlab}|q={q:.2f}": {
                cname: round(statistics.fmean(r["X"] for r in res3[f"{rlab}|q={q:.2f}|{cname}"].values()), 5)
                for cname, _ in b8_configs
            }
            for rlab, _, _, _, q in sim3_cells
        },
    }
    json.dump(sim3_summary, open(os.path.join(OUT_DIR, "sim3_b8_sweep.json"), "w"), indent=2)

    # =========================================================================
    # SIM-1: Primary multi-sink Batsim benchmark (K=4, q=0.40, 0.80P, n=30)
    # =========================================================================
    print("=== [SIM-1] Primary 30-seed benchmark ===", flush=True)
    sim1_seeds = list(range(1, 31))
    sim1_pols = [
        ("yield_windowed", "EFF", None),
        ("fair", "B1_fair", None),
        ("offered_rate", "B2_offered", None),
        ("fixed_prio", "B5_fixed_prio", None),
        ("static_tuned", "B6_static", None),
        ("equal_cb", "B7WC_cb", None),
        ("aimd_static", "B8_aimd_orig", None),
        ("aimd_rate", f"B8r_{best_b8_name}", best_b8_env),
        ("exp_backoff_b1", "B9_B1_expbo", None),
        ("exp_backoff_b6", "B9_B6_expbo", None),
        ("b2_qhat", "B10_b2_qhat", None),
        ("wf2q_clamp", "WF2Q", None),
        ("eevdf_clamp", "EEVDF", None),
    ]
    jobs1 = []
    for seed in sim1_seeds:
        wl = f"s2_jsa_0.80P_q40_s{seed}"
        ensure_workload(wl, 0.03, 0.375, 0.40, 0.40, seed)
        for pol, label, env_d in sim1_pols:
            jobs1.append((wl, pol, seed, next_port(), env_d, label))
    res1 = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for label, seed, rec in ex.map(run_one_bat, jobs1):
            res1.setdefault(label, {})[seed] = rec
    eff_xs = [res1["EFF"][s]["X"] for s in sim1_seeds]
    fl_sim1 = fluid_opt_s2(0.03, 0.375, 0.40, 0.40)
    x_star_sim1 = fl_sim1["policies"]["yield"]["X"]
    labels_cmp = [l for _, l, _ in sim1_pols if l != "EFF"]
    raw_ps = []
    sim1_rows = {}
    for pol, label, _ in sim1_pols:
        recs = [res1[label][s] for s in sim1_seeds]
        xs = [r["X"] for r in recs]
        m = statistics.fmean(xs)
        sd = statistics.stdev(xs)
        row = {
            "policy": label, "n": len(recs),
            "X_mean": round(m, 5), "X_sd": round(sd, 5),
            "pct_of_Xstar": round(100.0 * m / x_star_sim1, 2),
            "s_T": round(statistics.fmean(r["s"]["T"] for r in recs), 4),
            "s_E1": round(statistics.fmean(r["s"]["E1"] for r in recs), 4),
            "s_E2": round(statistics.fmean(r["s"]["E2"] for r in recs), 4),
            "s_Q": round(statistics.fmean(r["s"]["Q"] for r in recs), 4),
            "omega_E1": round(statistics.fmean(r["omega_e"]["E1"] for r in recs), 4),
            "omega_E2": round(statistics.fmean(r["omega_e"]["E2"] for r in recs), 4),
            "q_rej_pct": round(100.0 * statistics.fmean(r["q_rejected"] / max(1, r["q_ans"] + r["q_rejected"] + r["q_late_exec"]) for r in recs), 2),
            "abs_sE1_minus_sE2": round(abs(statistics.fmean(r["s"]["E1"] for r in recs) - statistics.fmean(r["s"]["E2"] for r in recs)), 4),
        }
        if label != "EFF":
            diffs = [e - b for e, b in zip(eff_xs, xs)]
            rel_pct = (statistics.fmean(eff_xs) - m) / m * 100.0
            wins = sum(1 for d in diffs if d > 0)
            p_raw = sign_flip_p(diffs, n_perm=10000, seed=2026)
            raw_ps.append(p_raw)
            row.update({"rel_gain_EFF_pct": round(rel_pct, 2), "eff_wins": wins, "p_raw": p_raw})
        sim1_rows[label] = row
    p_holms = holm_adjust(raw_ps)
    for label, ph in zip(labels_cmp, p_holms):
        sim1_rows[label]["p_holm"] = round(ph, 6)
        sim1_rows[label]["p_raw"] = round(sim1_rows[label]["p_raw"], 6)
    sim1_out = {"X_star_fluid": round(x_star_sim1, 5), "rows": sim1_rows}
    json.dump(sim1_out, open(os.path.join(OUT_DIR, "sim1_30seed.json"), "w"), indent=2)
    print(f"SIM-1 done ({len(jobs1)} runs). X_star_fluid={x_star_sim1:.4f}", flush=True)

    # =========================================================================
    # SIM-2: Dead-from-start sink (t=0, q1=0.0, q2=1.0, n=10)
    # =========================================================================
    print("=== [SIM-2] Dead-from-start sink ===", flush=True)
    sim2_seeds = list(range(1, 11))
    sim2_pols = [
        ("yield_windowed", "EFF_fixed", None),
        ("yield_old", "EFF_old_D1bug", None),
        ("fair", "B1_fair", None),
        ("offered_rate", "B2_offered", None),
        ("aimd_static", "B8_aimd_orig", None),
        ("exp_backoff_b6", "B9_B6_expbo", None),
        ("b2_qhat", "B10_b2_qhat", None),
    ]
    jobs2 = []
    for seed in sim2_seeds:
        wl = f"s2_jsa_deadE1_s{seed}"
        ensure_workload(wl, 0.03, 0.375, 0.40, 0.0, seed, dead_e1=True)
        for pol, label, env_d in sim2_pols:
            jobs2.append((wl, pol, seed, next_port(), env_d, label))
    res2 = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for label, seed, rec in ex.map(run_one_bat, jobs2):
            res2.setdefault(label, {})[seed] = rec
    sim2_rows = {}
    for _, label, _ in sim2_pols:
        recs = [res2[label][s] for s in sim2_seeds]
        sim2_rows[label] = {
            "X_mean": round(statistics.fmean(r["X"] for r in recs), 5),
            "X_sd": round(statistics.stdev(r["X"] for r in recs), 5),
            "s_T": round(statistics.fmean(r["s"]["T"] for r in recs), 4),
            "s_E1": round(statistics.fmean(r["s"]["E1"] for r in recs), 4),
            "s_E2": round(statistics.fmean(r["s"]["E2"] for r in recs), 4),
            "s_Q": round(statistics.fmean(r["s"]["Q"] for r in recs), 4),
            "omega_E1": round(statistics.fmean(r["omega_e"]["E1"] for r in recs), 4),
            "q_rej_pct": round(100.0 * statistics.fmean(r["q_rejected"] / max(1, r["q_ans"] + r["q_rejected"] + r["q_late_exec"]) for r in recs), 2),
        }
    json.dump(sim2_rows, open(os.path.join(OUT_DIR, "sim2_dead_from_start.json"), "w"), indent=2)
    print(f"SIM-2 done ({len(jobs2)} runs).", flush=True)

    # =========================================================================
    # SIM-4: Dense 2D Operating Envelope grid (5 loads x 6 qs = 30 cells, n=10)
    # =========================================================================
    print("=== [SIM-4] Dense 30-cell 2D Operating Envelope ===", flush=True)
    loads = [
        ("0.48P", 0.02, 0.22, 0.24),
        ("0.65P", 0.025, 0.30, 0.325),
        ("0.80P", 0.03, 0.375, 0.40),
        ("0.92P", 0.03, 0.435, 0.455),
        ("1.05P", 0.03, 0.50, 0.52),
    ]
    qs = [1.00, 0.90, 0.70, 0.50, 0.40, 0.30]
    sim4_seeds = list(range(1, 11))
    sim4_pols = [
        ("yield_windowed", "EFF", None),
        ("fair", "B1", None),
        ("offered_rate", "B2", None),
        ("aimd_static", "B8", None),
        ("aimd_rate", "B8r", best_b8_env),
    ]
    jobs4 = []
    for rlab, dT, dE, dQ in loads:
        for q in qs:
            for seed in sim4_seeds:
                wl = f"s2_jsa_{rlab}_q{int(round(q*100))}_s{seed}"
                ensure_workload(wl, dT, dE, dQ, q, seed)
                for pol, label, env_d in sim4_pols:
                    jobs4.append((wl, pol, seed, next_port(), env_d, f"{rlab}|q={q:.2f}|{label}"))
    res4 = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for tag, seed, rec in ex.map(run_one_bat, jobs4):
            res4.setdefault(tag, {})[seed] = rec
    sim4_cells = []
    errs_b2_all, errs_b2_nz, errs_b1_all = [], [], []
    prop1_a_min = 999.0
    prop1_a_min_wf = 999.0
    prop1_c_checks = []
    for rlab, dT, dE, dQ in loads:
        for q in qs:
            fl = fluid_opt_s2(dT, dE, dQ, q)
            x_wf = fl["policies"]["yield"]["X"]
            x_star = lp_opt_s2(dT, dE, dQ, q)
            eff_recs = [res4[f"{rlab}|q={q:.2f}|EFF"][s] for s in sim4_seeds]
            b1_recs = [res4[f"{rlab}|q={q:.2f}|B1"][s] for s in sim4_seeds]
            b2_recs = [res4[f"{rlab}|q={q:.2f}|B2"][s] for s in sim4_seeds]
            b8_recs = [res4[f"{rlab}|q={q:.2f}|B8"][s] for s in sim4_seeds]
            b8r_recs = [res4[f"{rlab}|q={q:.2f}|B8r"][s] for s in sim4_seeds]
            eff_m = statistics.fmean(r["X"] for r in eff_recs)
            b1_m = statistics.fmean(r["X"] for r in b1_recs)
            b2_m = statistics.fmean(r["X"] for r in b2_recs)
            b8_m = statistics.fmean(r["X"] for r in b8_recs)
            b8r_m = statistics.fmean(r["X"] for r in b8r_recs)
            g_b2 = (eff_m - b2_m) / b2_m * 100.0
            g_b1 = (eff_m - b1_m) / b1_m * 100.0
            g_b8 = (eff_m - b8_m) / b8_m * 100.0
            g_b8r = (eff_m - b8r_m) / b8r_m * 100.0
            fl_b2 = fl["rel_gain_pct"]["offered_rate"]
            fl_b1 = fl["rel_gain_pct"]["fair"]
            om_m = statistics.fmean(0.5 * (r["omega_e"]["E1"] + r["omega_e"]["E2"]) for r in eff_recs)
            unmet_m = max(0.0, (dT + dE + dQ) - (1.0 - q) * 0.0)
            errs_b2_all.append(abs(g_b2 - fl_b2))
            if abs(fl_b2) > 1e-6:
                errs_b2_nz.append(abs(g_b2 - fl_b2))
            errs_b1_all.append(abs(g_b1 - fl_b1))
            ratio = eff_m / x_star
            ratio_wf = x_wf / x_star
            prop1_a_min = min(prop1_a_min, ratio)
            prop1_a_min_wf = min(prop1_a_min_wf, ratio_wf)
            # Prop 1(c) check: saturated AND strict dominance AND Eq. (16)
            d_cores = [dT * P_OPT, dE * P_OPT, dE * P_OPT, dQ * P_OPT]
            q_vec = [1.0, 1.0, q, 1.0]
            dem_vec = [d_cores[i] / max(q_vec[i], 1e-12) for i in range(4)]
            delta_vec = [q_vec[i] / max(d_cores[i], 1e-12) for i in range(4)]
            saturated = sum(dem_vec) > P_OPT + 1e-12
            strict_dom = min(delta_vec[i] for i in (0, 1, 3)) > delta_vec[2] + 1e-12
            lhs = max(dem_vec[i] / delta_vec[i] for i in (0, 1, 3))
            rhs = (P_OPT - (dem_vec[0] + dem_vec[1] + dem_vec[3])) / delta_vec[2]
            c_holds = bool(saturated and strict_dom and (lhs <= rhs + 1e-12))
            prop1_c_checks.append({
                "regime": rlab, "q": q, "saturated": saturated, "strict_dom": strict_dom,
                "lhs": round(lhs, 5), "rhs": round(rhs, 5), "holds": c_holds,
                "X_star": round(x_star, 5), "X_wf": round(x_wf, 5),
                "eff_over_xstar": round(ratio, 4), "wf_over_xstar": round(ratio_wf, 4),
            })
            sim4_cells.append({
                "regime": rlab, "q": q, "healthy_frac": round(dT + dE + dQ, 3),
                "omega_e_mean": round(om_m, 4),
                "X_star": round(x_star, 5), "X_wf": round(x_wf, 5), "EFF": round(eff_m, 4),
                "B1": round(b1_m, 4), "B2": round(b2_m, 4), "B8": round(b8_m, 4), "B8r": round(b8r_m, 4),
                "gain_vs_B2_pct": round(g_b2, 2), "fluid_vs_B2_pct": round(fl_b2, 2),
                "gain_vs_B1_pct": round(g_b1, 2), "fluid_vs_B1_pct": round(fl_b1, 2),
                "gain_vs_B8_pct": round(g_b8, 2), "gain_vs_B8r_pct": round(g_b8r, 2),
                "eff_over_xstar": round(ratio, 4), "wf_over_xstar": round(ratio_wf, 4),
            })
    mae_b2_all = statistics.fmean(errs_b2_all)
    mae_b2_nz = statistics.fmean(errs_b2_nz) if errs_b2_nz else 0.0
    mae_b1_all = statistics.fmean(errs_b1_all)
    mae_by_regime = {}
    for rlab, _, _, _ in loads:
        sub = [abs(c["gain_vs_B2_pct"] - c["fluid_vs_B2_pct"]) for c in sim4_cells if c["regime"] == rlab]
        mae_by_regime[rlab] = round(statistics.fmean(sub), 2)
    sim4_out = {
        "mae_vs_B2_all_pp": round(mae_b2_all, 2),
        "mae_vs_B2_nonzero_pp": round(mae_b2_nz, 2),
        "n_nonzero_cells": len(errs_b2_nz),
        "mae_vs_B1_all_pp": round(mae_b1_all, 2),
        "mae_vs_B2_by_regime_pp": mae_by_regime,
        "cells": sim4_cells,
    }
    json.dump(sim4_out, open(os.path.join(OUT_DIR, "sim4_envelope_30cell.json"), "w"), indent=2)
    print(f"SIM-4 done ({len(jobs4)} runs). MAE_B2={mae_b2_all:.2f}pp (nz={mae_b2_nz:.2f}pp)", flush=True)

    # =========================================================================
    # SIM-5: Metric weight sensitivity on SIM-1 per-class shares
    # =========================================================================
    weight_sets = {
        "equal_4class": (0.25, 0.25, 0.25, 0.25),
        "grouped_3class": (1/3, 1/6, 1/6, 1/3),
        "query_heavy": (0.15, 0.175, 0.175, 0.50),
        "egress_heavy": (0.10, 0.35, 0.35, 0.20),
    }
    sim5 = {}
    for wname, (aT, aE1, aE2, aQ) in weight_sets.items():
        scores = {}
        for _, label, _ in sim1_pols:
            r = sim1_rows[label]
            scores[label] = round(aT*r["s_T"] + aE1*r["s_E1"] + aE2*r["s_E2"] + aQ*r["s_Q"], 4)
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        sim5[wname] = {"weights": [round(x, 3) for x in (aT, aE1, aE2, aQ)], "ranked": ranked}
    json.dump(sim5, open(os.path.join(OUT_DIR, "sim5_weight_sensitivity.json"), "w"), indent=2)

    # =========================================================================
    # SIM-6: Proposition 1(a)-(c) verification
    # =========================================================================
    bound_a = 2.0 / (1.0 + math.sqrt(4.0))  # 2/3 = 0.6667
    sim6 = {
        "prop1a_theoretical_lower_bound": round(bound_a, 4),
        "prop1a_min_observed_ratio": round(prop1_a_min, 4),
        "prop1a_min_wf_ratio": round(prop1_a_min_wf, 4),
        "prop1a_all_hold": (prop1_a_min >= bound_a) and (prop1_a_min_wf >= bound_a),
        "prop1c_checks": prop1_c_checks,
    }
    json.dump(sim6, open(os.path.join(OUT_DIR, "sim6_prop1_verify.json"), "w"), indent=2)

    # =========================================================================
    # Plot 2D Operating Envelope Heatmap (f_envelope_heatmap.pdf)
    # =========================================================================
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    plt.rcParams.update({"font.family": "serif", "font.size": 8.5})
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 2.7), sharey=True)
    rlabs = [x[0] for x in loads]
    mat_eff_b2 = np.zeros((len(rlabs), len(qs)))
    mat_eff_b8 = np.zeros((len(rlabs), len(qs)))
    for i, rlab in enumerate(rlabs):
        for j, q in enumerate(qs):
            c = next(x for x in sim4_cells if x["regime"] == rlab and abs(x["q"] - q) < 1e-6)
            mat_eff_b2[i, j] = c["gain_vs_B2_pct"]
            mat_eff_b8[i, j] = c["gain_vs_B8_pct"]

    im0 = axes[0].imshow(mat_eff_b2, cmap="YlGnBu", aspect="auto", vmin=0, vmax=max(5.0, float(mat_eff_b2.max())))
    axes[0].set_title("(a) EFF vs. Offered-rate (B2), %", fontsize=9)
    axes[0].set_xticks(range(len(qs)))
    axes[0].set_xticklabels([f"{q:.2f}" for q in qs])
    axes[0].set_yticks(range(len(rlabs)))
    axes[0].set_yticklabels(rlabs)
    axes[0].set_xlabel("Degraded-sink delivery prob. q")
    axes[0].set_ylabel("Healthy 3-class load")
    for i in range(len(rlabs)):
        for j in range(len(qs)):
            v = mat_eff_b2[i, j]
            if abs(v) < 0.05:
                v = 0.0
            axes[0].text(j, i, f"{v:+.1f}", ha="center", va="center", fontsize=6.5,
                         color="white" if v > float(mat_eff_b2.max()) * 0.55 else "black")
    fig.colorbar(im0, ax=axes[0], shrink=0.88, pad=0.03)

    vlim = max(3.0, float(np.max(np.abs(mat_eff_b8))))
    im1 = axes[1].imshow(mat_eff_b8, cmap="RdBu", aspect="auto", vmin=-vlim, vmax=vlim)
    axes[1].set_title("(b) EFF vs. AIMD (B8 orig.), %", fontsize=9)
    axes[1].set_xticks(range(len(qs)))
    axes[1].set_xticklabels([f"{q:.2f}" for q in qs])
    axes[1].set_xlabel("Degraded-sink delivery prob. q")
    for i in range(len(rlabs)):
        for j in range(len(qs)):
            v = mat_eff_b8[i, j]
            if abs(v) < 0.05:
                v = 0.0
            axes[1].text(j, i, f"{v:+.1f}", ha="center", va="center", fontsize=6.5,
                         color="white" if abs(v) > vlim * 0.55 else "black")
    fig.colorbar(im1, ax=axes[1], shrink=0.88, pad=0.03)

    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "f_envelope_heatmap.pdf"), dpi=300, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)

    # =========================================================================
    # Write PHASE2_SUMMARY.md
    # =========================================================================
    lines = [
        "# Phase 2 Simulation Summary (JSA Major Revision)",
        "",
        f"- **Best B8-rate config (from SIM-3):** `{best_b8_name}` ({best_b8_env}), mean `X̃` across 11 cells = `{cfg_scores[best_b8_name]:.4f}`",
        f"- **SIM-1 fluid upper bound:** `X̃* = {x_star_sim1:.4f}` (Batsim EFF = `{sim1_rows['EFF']['X_mean']:.4f}` = `{sim1_rows['EFF']['pct_of_Xstar']:.2f}%` of `X̃*`)",
        f"- **SIM-4 MAE vs. B2:** overall = `{mae_b2_all:.2f} pp`, non-zero cells (`n={len(errs_b2_nz)}`) = `{mae_b2_nz:.2f} pp`, vs. B1 = `{mae_b1_all:.2f} pp`",
        f"- **SIM-6 Prop. 1(a):** min `X̃_EFF / X̃* = {prop1_a_min:.4f}`, min `X̃_wf / X̃* = {prop1_a_min_wf:.4f}` >= `2/(1+sqrt(4)) = 0.6667` (`all_hold={(prop1_a_min >= bound_a) and (prop1_a_min_wf >= bound_a)}`)",
        "",
        "## SIM-1 — Primary Batsim Benchmark (`K=4, q=0.40, n=30` seeds, bias-corrected + D1 fix)",
        "| Policy | X̃ (mean ± SD) | % of X̃* | s_T | s_E1 | s_E2 | s_Q | ω_E1 | ω_E2 | Qrej% | Rel vs EFF | Wins | p_Holm |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, label, _ in sim1_pols:
        r = sim1_rows[label]
        rg = f"{r['rel_gain_EFF_pct']:+.2f}%" if "rel_gain_EFF_pct" in r else "ref"
        wn = f"{r['eff_wins']}/30" if "eff_wins" in r else "-"
        ph = f"{r['p_holm']:.4f}" if "p_holm" in r else "-"
        lines.append(f"| {label} | {r['X_mean']:.4f} ± {r['X_sd']:.4f} | {r['pct_of_Xstar']:.1f}% | {r['s_T']:.3f} | {r['s_E1']:.3f} | {r['s_E2']:.3f} | {r['s_Q']:.3f} | {r['omega_E1']:.3f} | {r['omega_E2']:.3f} | {r['q_rej_pct']:.2f}% | {rg} | {wn} | {ph} |")

    lines += ["", "## SIM-2 — Dead-from-start sink (`q1=0.0, q2=1.0, n=10` seeds)",
              "| Policy | X̃ (mean ± SD) | s_T | s_E1 | s_E2 | s_Q | ω_E1 | Qrej% |",
              "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for _, label, _ in sim2_pols:
        r = sim2_rows[label]
        lines.append(f"| {label} | {r['X_mean']:.4f} ± {r['X_sd']:.4f} | {r['s_T']:.3f} | {r['s_E1']:.3f} | {r['s_E2']:.3f} | {r['s_Q']:.3f} | {r['omega_E1']:.3f} | {r['q_rej_pct']:.2f}% |")

    lines += ["", "## SIM-3 — B8 AIMD Sweep Summary (mean `X̃` across 11 cells)",
              "| Config | env | mean X̃ |", "| :--- | :--- | ---: |"]
    for cname, env_d in sorted(b8_configs, key=lambda kv: -cfg_scores[kv[0]]):
        lines.append(f"| {cname} | `{env_d}` | {cfg_scores[cname]:.5f} |")

    lines += ["", "## SIM-4 — 30-cell Envelope MAE vs B2 by regime (pp)",
              f"- {mae_by_regime}", "",
              "## SIM-5 — Weight Sensitivity (top 5)",]
    for wname, d in sim5.items():
        top5 = ", ".join(f"{k}:{v:.4f}" for k, v in d["ranked"][:5])
        lines.append(f"- **{wname}** `{d['weights']}`: {top5}")

    lines += ["", "## Artifacts",
              "- `sim1_30seed.json`, `sim2_dead_from_start.json`, `sim3_b8_sweep.json`, `sim4_envelope_30cell.json`, `sim5_weight_sensitivity.json`, `sim6_prop1_verify.json`",
              "- `figures/f_envelope_heatmap.pdf`"]
    open(os.path.join(OUT_DIR, "PHASE2_SUMMARY.md"), "w").write("\n".join(lines) + "\n")
    print("=== PHASE 2 COMPLETE ===", flush=True)


if __name__ == "__main__":
    main()
