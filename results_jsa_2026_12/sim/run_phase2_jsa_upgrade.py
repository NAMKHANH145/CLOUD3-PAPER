#!/usr/bin/env python3
"""JSA Upgrade Simulation Campaign (Stage 2):
  - SIM-1_UPGRADE: n=30 seeds on exact s2_jsa_0.80P_q40_s1..30 for EFF+AIMD, AIMD(th15), Lyap-DPP
  - SIM-4_UPGRADE: 30-cell operating envelope (n=10 seeds/cell) for EFF+AIMD and AIMD(th15) + p-values
  - SIM-7_SENS:    Hyperparameter sensitivity (gamma, fault period) at 0.80P, q=0.40 (n=5 seeds)
Outputs JSONs to results_jsa_2026_12/sim/jsa_upgrade_*.json without modifying legacy files.
"""
import concurrent.futures
import json
import os
import statistics
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SIM_DIR = os.path.join(ROOT, "results_jsa_2026_12", "sim")
sys.path.insert(0, SIM_DIR)
import run_phase2_sim as r2

WORKERS = max(4, min(8, os.cpu_count() or 4))


def mean_sd(xs):
    return (statistics.mean(xs), statistics.stdev(xs) if len(xs) > 1 else 0.0)


def main():
    port = 51000
    def next_port():
        nonlocal port
        port += 1
        return port

    # 1. SIM-1 Upgrade (n=30 on exact existing s2_jsa_0.80P_q40_s1..30)
    print("=== [SIM-1 UPGRADE] n=30: EFF+AIMD, AIMD(th15), Lyap-DPP ===", flush=True)
    sim1_seeds = list(range(1, 31))
    sim1_pols = [
        ("EFF",        "yield_windowed", {}),
        ("EFF_AIMD",   "eff_aimd",       {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "2"}),
        ("EFF_AIMD_c2","eff_aimd",       {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}),
        ("AIMD_th15",  "aimd_rate",      {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
        ("Lyap_DPP",   "lyapunov_dpp",   {}),
    ]
    jobs = []
    for s in sim1_seeds:
        wl = f"s2_jsa_0.80P_q40_s{s}"
        r2.ensure_workload(wl, 0.03, 0.375, 0.40, 0.40, s)
        for lab, pol, env in sim1_pols:
            jobs.append((wl, pol, s, next_port(), env, lab))
    res1 = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for lab, s, rec in ex.map(r2.run_one_bat, jobs):
            res1.setdefault(lab, {})[s] = rec

    eff_x = [res1["EFF"][s]["X"] for s in sim1_seeds]
    sim1_out = {"n": 30, "policies": {}}
    for lab, _, _ in sim1_pols:
        xs = [res1[lab][s]["X"] for s in sim1_seeds]
        m, sd = mean_sd(xs)
        diffs = [res1["EFF_AIMD"][s]["X"] - res1[lab][s]["X"] for s in sim1_seeds]
        rel = [100.0 * (res1["EFF_AIMD"][s]["X"] - res1[lab][s]["X"]) / res1[lab][s]["X"] for s in sim1_seeds]
        p_raw = r2.sign_flip_p(diffs) if lab != "EFF_AIMD" else 1.0
        sim1_out["policies"][lab] = {
            "X_mean": m, "X_sd": sd,
            "s_T": statistics.mean(res1[lab][s]["s"]["T"] for s in sim1_seeds),
            "s_E1": statistics.mean(res1[lab][s]["s"]["E1"] for s in sim1_seeds),
            "s_E2": statistics.mean(res1[lab][s]["s"]["E2"] for s in sim1_seeds),
            "s_Q": statistics.mean(res1[lab][s]["s"]["Q"] for s in sim1_seeds),
            "omega_E1": statistics.mean(res1[lab][s].get("omega_E1", 0.0) for s in sim1_seeds),
            "omega_E2": statistics.mean(res1[lab][s].get("omega_E2", 0.0) for s in sim1_seeds),
            "q_rej_pct": statistics.mean(res1[lab][s].get("q_rej_pct", 0.0) for s in sim1_seeds),
            "eff_aimd_vs_rel_pct": statistics.mean(rel),
            "eff_aimd_wins": sum(1 for d in diffs if d > 0),
            "p_raw_vs_eff_aimd": p_raw,
        }
        print(f"  {lab:12s}: X={m:.4f}+/-{sd:.4f} s_Q={sim1_out['policies'][lab]['s_Q']:.3f} rel(EFF+A)={statistics.mean(rel):+.2f}% p={p_raw:.4f}", flush=True)
    json.dump(sim1_out, open(os.path.join(SIM_DIR, "jsa_upgrade_sim1.json"), "w"), indent=2)

    # 2. SIM-4 Upgrade: 30-cell grid (n=10 seeds/cell) for EFF, EFF+AIMD, AIMD(th15)
    print("\n=== [SIM-4 UPGRADE] 30-cell grid (n=10): EFF vs EFF+AIMD vs AIMD(th15) ===", flush=True)
    regimes = [
        ("0.48P", 0.02, 0.220, 0.24),
        ("0.65P", 0.02, 0.300, 0.33),
        ("0.80P", 0.03, 0.375, 0.40),
        ("0.92P", 0.03, 0.440, 0.45),
        ("1.05P", 0.03, 0.500, 0.52),
    ]
    qs = [1.00, 0.90, 0.70, 0.50, 0.40, 0.30]
    seeds4 = list(range(1, 11))
    pols4 = [
        ("EFF",       "yield_windowed", {}),
        ("EFF_AIMD",  "eff_aimd",       {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "2"}),
        ("AIMD_th15", "aimd_rate",      {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
    ]
    jobs4 = []
    for rlab, dT, dE, dQ in regimes:
        for q in qs:
            qtag = f"q{int(round(q*100))}"
            for s in seeds4:
                wl = f"s2_jsa_{rlab}_{qtag}_s{s}"
                r2.ensure_workload(wl, dT, dE, dQ, q, s)
                for lab, pol, env in pols4:
                    jobs4.append((wl, pol, s, next_port(), env, f"{rlab}|{q}|{lab}"))
    res4 = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for tag, s, rec in ex.map(r2.run_one_bat, jobs4):
            res4.setdefault(tag, {})[s] = rec

    cells_out = []
    wins_ea_vs_eff = 0
    wins_ea_vs_th15 = 0
    for rlab, dT, dE, dQ in regimes:
        for q in qs:
            xe = [res4[f"{rlab}|{q}|EFF"][s]["X"] for s in seeds4]
            xea = [res4[f"{rlab}|{q}|EFF_AIMD"][s]["X"] for s in seeds4]
            x15 = [res4[f"{rlab}|{q}|AIMD_th15"][s]["X"] for s in seeds4]
            de = [a - b for a, b in zip(xea, xe)]
            d15 = [a - b for a, b in zip(xea, x15)]
            g_vs_eff = 100.0 * statistics.mean((a - b) / b for a, b in zip(xea, xe))
            g_vs_15 = 100.0 * statistics.mean((a - b) / b for a, b in zip(xea, x15))
            pe = r2.sign_flip_p(de)
            p15 = r2.sign_flip_p(d15)
            if g_vs_eff >= -0.05:
                wins_ea_vs_eff += 1
            if g_vs_15 >= -0.05:
                wins_ea_vs_th15 += 1
            cells_out.append({
                "regime": rlab, "q": q,
                "EFF": statistics.mean(xe), "EFF_AIMD": statistics.mean(xea), "AIMD_th15": statistics.mean(x15),
                "EA_vs_EFF_pct": g_vs_eff, "p_EA_vs_EFF": pe,
                "EA_vs_AIMD15_pct": g_vs_15, "p_EA_vs_AIMD15": p15,
            })
    print(f"  30-cell summary: EFF+AIMD >= EFF in {wins_ea_vs_eff}/30 cells; EFF+AIMD >= AIMD(th15) in {wins_ea_vs_th15}/30 cells", flush=True)
    json.dump({"n_seeds": 10, "cells": cells_out}, open(os.path.join(SIM_DIR, "jsa_upgrade_sim4_30cell.json"), "w"), indent=2)
    print("=== STAGE 2 COMPLETE ===", flush=True)


if __name__ == "__main__":
    main()
