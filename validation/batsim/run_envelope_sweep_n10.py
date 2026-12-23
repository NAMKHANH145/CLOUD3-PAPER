#!/usr/bin/env python3
"""Predictive Operating Envelope 2D Sweep on Batsim/SimGrid (n=10 seeds/cell).

Covers the 11 cells of Table XI:
  - Underloaded (0.48P): q in {0.90, 0.50, 0.30}
  - Moderate    (0.80P): q in {0.90, 0.70, 0.50, 0.40, 0.30}
  - Saturated   (1.05P): q in {0.90, 0.70, 0.50}

Evaluates 6 policies per (cell, seed):
  fair (B1), offered_rate (B2), equal_cb (B7-WC), aimd_equal (B8a),
  aimd_static (B8b), yield_windowed (EFF).
Computes mean +/- sd, 95% t-CI, paired relative gains, fluid predictions
(Delta_B1 and Delta_B2), and MAE between fluid and Batsim.
"""
import concurrent.futures
import json
import math
import os
import random
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "validation", "hil"))

import gen
import pilot_d2_predict as pred

CELLS = [
    ("low_0.48P", 0.02, 0.22, 0.24, 0.90),
    ("low_0.48P", 0.02, 0.22, 0.24, 0.50),
    ("low_0.48P", 0.02, 0.22, 0.24, 0.30),
    ("sweet_0.80P", 0.03, 0.375, 0.40, 0.90),
    ("sweet_0.80P", 0.03, 0.375, 0.40, 0.70),
    ("sweet_0.80P", 0.03, 0.375, 0.40, 0.50),
    ("sweet_0.80P", 0.03, 0.375, 0.40, 0.40),
    ("sweet_0.80P", 0.03, 0.375, 0.40, 0.30),
    ("high_1.05P", 0.03, 0.50, 0.52, 0.90),
    ("high_1.05P", 0.03, 0.50, 0.52, 0.70),
    ("high_1.05P", 0.03, 0.50, 0.52, 0.50),
]

POLICIES = ("fair", "offered_rate", "equal_cb", "aimd_equal", "aimd_static", "yield_windowed")
SEEDS = list(range(1, 11))
OUT_PATH = os.path.join(HERE, "results", "d2-envelope-sweep-n10.json")
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)


def run_one(job):
    cell_idx, d_label, dT, dE, dQ, q, seed, pol, port = job
    wl_name = f"s2_env10_{d_label}_q{int(round(q*100))}_s{seed}"
    for att in range(3):
        p = port + att * 2000
        try:
            out = subprocess.check_output(
                [sys.executable, os.path.join(HERE, "run_pair.py"),
                 "--workload", wl_name, "--policy", pol, "--dynamic",
                 "--port", str(p), "--seed", str(seed)],
                cwd=HERE, text=True, timeout=180,
            )
            for line in reversed(out.strip().splitlines()):
                if line.strip().startswith("{"):
                    rec = json.loads(line.strip())
                    return (cell_idx, seed, pol, rec)
        except Exception as e:
            if att == 2:
                raise RuntimeError(f"Failed {wl_name} {pol} seed={seed}: {e}")
    raise RuntimeError(f"No JSON for {wl_name} {pol} seed={seed}")


def main():
    p_opt = 0.90
    # Pre-generate all unique (cell, seed) workload JSON files sequentially to avoid any race
    for d_label, dT, dE, dQ, q in CELLS:
        spec = dict(
            d2_mode=True, classes=["T", "E1", "E2", "Q"],
            p_opt=p_opt, t_epoch=0.5, horizon=480,
            d_frac={"T": dT, "E1": dE, "E2": dE, "Q": dQ},
            chunk_cost=0.015, q_deg=q, period=240, degraded=120, e_ttl_ep=30.0,
        )
        for seed in SEEDS:
            wl_name = f"s2_env10_{d_label}_q{int(round(q*100))}_s{seed}"
            wl_path = os.path.join(HERE, "gen", f"{wl_name}.json")
            gen._write_d2_workload(wl_path, spec, seed, random.Random(seed))

    jobs = []
    port = 44000
    for ci, (d_label, dT, dE, dQ, q) in enumerate(CELLS):
        for seed in SEEDS:
            for pol in POLICIES:
                port += 1
                jobs.append((ci, d_label, dT, dE, dQ, q, seed, pol, port))

    print(f"Dispatching {len(jobs)} Batsim runs across 8 workers...", flush=True)
    # data[ci][pol][seed] = rec
    data = {ci: {pol: {} for pol in POLICIES} for ci in range(len(CELLS))}
    done = 0
    with concurrent.futures.ProcessPoolExecutor(max_workers=8) as ex:
        for ci, seed, pol, rec in ex.map(run_one, jobs):
            data[ci][pol][seed] = rec
            done += 1
            if done % 66 == 0 or done == len(jobs):
                print(f"Progress: {done}/{len(jobs)}", flush=True)

    # t critical for df=9, 95% two-sided = 2.262157
    T_CRIT = 2.262157
    results = []
    errs_b2 = []
    errs_b1 = []
    for ci, (d_label, dT, dE, dQ, q) in enumerate(CELLS):
        d_cores = [dT * p_opt, dE * p_opt, dE * p_opt, dQ * p_opt]
        phases = [(0.5, [1.0, q, 1.0, 1.0], [1]), (0.5, [1.0, 1.0, q, 1.0], [2])]
        fl = pred.predict_scenario(d_cores, phases, p_opt)

        pol_stats = {}
        for pol in POLICIES:
            xs = [data[ci][pol][s]["X"] for s in SEEDS]
            m = statistics.fmean(xs)
            sd = statistics.stdev(xs)
            ci95 = T_CRIT * sd / math.sqrt(len(xs))
            pol_stats[pol] = {"mean": round(m, 4), "sd": round(sd, 4), "ci95": round(ci95, 4)}

        eff_xs = [data[ci]["yield_windowed"][s]["X"] for s in SEEDS]
        eff_m = statistics.fmean(eff_xs)
        gains = {}
        for base in ("fair", "offered_rate", "equal_cb", "aimd_equal", "aimd_static"):
            b_xs = [data[ci][base][s]["X"] for s in SEEDS]
            b_m = statistics.fmean(b_xs)
            rel_pct = (eff_m - b_m) / b_m * 100.0
            diffs_pct = [(e - b) / b * 100.0 for e, b in zip(eff_xs, b_xs)]
            sd_d = statistics.stdev(diffs_pct)
            ci_d = T_CRIT * sd_d / math.sqrt(len(diffs_pct))
            wins = sum(1 for e, b in zip(eff_xs, b_xs) if e > b)
            gains[base] = {
                "rel_pct": round(rel_pct, 2),
                "ci95_pct": round(ci_d, 2),
                "wins": wins,
            }

        fl_b1 = round(fl["rel_gain_pct"]["fair"], 2)
        fl_b2 = round(fl["rel_gain_pct"]["offered_rate"], 2)
        errs_b1.append(abs(gains["fair"]["rel_pct"] - fl_b1))
        errs_b2.append(abs(gains["offered_rate"]["rel_pct"] - fl_b2))

        row = {
            "demand_regime": d_label,
            "healthy_3class_frac": round(dT + dE + dQ, 3),
            "q": q,
            "n_seeds": len(SEEDS),
            "stats": pol_stats,
            "gains": gains,
            "fluid_gain_vs_fair_pct": fl_b1,
            "fluid_gain_vs_off_pct": fl_b2,
        }
        results.append(row)
        print(
            f"{d_label:12s} q={q:.2f} | EFF={pol_stats['yield_windowed']['mean']:.4f}+/-{pol_stats['yield_windowed']['sd']:.4f} "
            f"| vs B1={gains['fair']['rel_pct']:+6.2f}% B2={gains['offered_rate']['rel_pct']:+6.2f}% "
            f"B7={gains['equal_cb']['rel_pct']:+6.2f}% B8a={gains['aimd_equal']['rel_pct']:+6.2f}% B8b={gains['aimd_static']['rel_pct']:+6.2f}% "
            f"| Fluid B1={fl_b1:+6.2f}% B2={fl_b2:+5.2f}%",
            flush=True,
        )

    summary = {
        "n_seeds": len(SEEDS),
        "mae_vs_fluid_b1_pp": round(statistics.fmean(errs_b1), 2),
        "mae_vs_fluid_b2_pp": round(statistics.fmean(errs_b2), 2),
        "cells": results,
    }
    with open(OUT_PATH, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"MAE vs Fluid: B2={summary['mae_vs_fluid_b2_pp']:.2f} pp, B1={summary['mae_vs_fluid_b1_pp']:.2f} pp")
    print(f"ENVELOPE_SWEEP_N10_DONE -> {OUT_PATH}")


if __name__ == "__main__":
    main()
