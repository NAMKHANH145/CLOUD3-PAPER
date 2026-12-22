#!/usr/bin/env python3
"""Predictive Operating Envelope 2D Sweep on Batsim/SimGrid (replaces post-hoc Table X, M4).

Sweeps q in {0.90, 0.70, 0.50, 0.40, 0.30} x 3 healthy-class demand levels
(underloaded 0.48P, sweet-spot 0.80P, saturated 1.05P) and compares Batsim
measured relative gain (EFF vs fair and EFF vs equal_cb) against the analytical
fluid-limit prediction from pilot_d2_predict.py.
"""
import json
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "validation", "hil"))

import gen
import pilot_d2_predict as pred

Q_GRID = [0.90, 0.70, 0.50, 0.40, 0.30]
# (label, d_T, d_E, d_Q) as fractions of P=0.90
DEMAND_GRID = [
    ("low_0.48P", 0.02, 0.22, 0.24),
    ("sweet_0.80P", 0.03, 0.375, 0.40),
    ("high_1.05P", 0.03, 0.50, 0.52),
]

OUT_PATH = os.path.join(HERE, "results", "d2-envelope-sweep.json")
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

results = []
port = 36000
for d_label, dT, dE, dQ in DEMAND_GRID:
    for q in Q_GRID:
        # 1. Analytical fluid prediction
        p_opt = 0.90
        d_cores = [dT * p_opt, dE * p_opt, dE * p_opt, dQ * p_opt]
        phases = [(0.5, [1.0, q, 1.0, 1.0], [1]), (0.5, [1.0, 1.0, q, 1.0], [2])]
        fl = pred.predict_scenario(d_cores, phases, p_opt)

        # 2. Generate Batsim workload (3 seeds averaged)
        wl_name = f"s2_env_{d_label}_q{int(q*100)}"
        spec = dict(
            d2_mode=True, classes=["T", "E1", "E2", "Q"],
            p_opt=p_opt, t_epoch=0.5, horizon=480,
            d_frac={"T": dT, "E1": dE, "E2": dE, "Q": dQ},
            chunk_cost=0.015, q_deg=q, period=240, degraded=120, e_ttl_ep=30.0,
        )
        wl_path = os.path.join(HERE, "gen", f"{wl_name}.json")
        pol_x = {p: [] for p in ("fair", "offered_rate", "equal_cb", "yield_windowed")}
        for seed in (1, 2, 3):
            gen._write_d2_workload(wl_path, spec, seed, random.Random(seed))
            for pol in ("fair", "offered_rate", "equal_cb", "yield_windowed"):
                port += 1
                out = subprocess.check_output(
                    [sys.executable, os.path.join(HERE, "run_pair.py"),
                     "--workload", wl_name, "--policy", pol, "--dynamic",
                     "--port", str(port), "--seed", str(seed)],
                    cwd=HERE, text=True,
                )
                rec = json.loads(out.strip().splitlines()[-1])
                pol_x[pol].append(rec["X"])

        mx = {p: sum(v) / len(v) for p, v in pol_x.items()}
        eff = mx["yield_windowed"]
        best_base = max(mx["fair"], mx["offered_rate"], mx["equal_cb"])
        row = {
            "demand_regime": d_label,
            "healthy_3class_frac": round(dT + dE + dQ, 3),
            "q": q,
            "batsim_X": {k: round(v, 4) for k, v in mx.items()},
            "batsim_gain_vs_fair_pct": round((eff - mx["fair"]) / mx["fair"] * 100, 2),
            "batsim_gain_vs_off_pct": round((eff - mx["offered_rate"]) / mx["offered_rate"] * 100, 2),
            "batsim_gain_vs_cb_pct": round((eff - mx["equal_cb"]) / mx["equal_cb"] * 100, 2),
            "batsim_gain_vs_best_pct": round((eff - best_base) / best_base * 100, 2),
            "fluid_gain_vs_fair_pct": round(fl["rel_gain_pct"]["fair"], 2),
            "fluid_gain_vs_off_pct": round(fl["rel_gain_pct"]["offered_rate"], 2),
            "fluid_gain_vs_cb_pct": round(fl["rel_gain_pct"]["equal_cb_oracle"], 2),
        }
        results.append(row)
        print(f"{d_label:12s} q={q:.2f} | Batsim: EFF={eff:.4f} vs fair={row['batsim_gain_vs_fair_pct']:+6.2f}% off={row['batsim_gain_vs_off_pct']:+6.2f}% cb={row['batsim_gain_vs_cb_pct']:+6.2f}% | Fluid: fair={row['fluid_gain_vs_fair_pct']:+5.2f}% cb={row['fluid_gain_vs_cb_pct']:+5.2f}%", flush=True)

with open(OUT_PATH, "w") as f:
    json.dump(results, f, indent=2)
print(f"ENVELOPE_SWEEP_DONE -> {OUT_PATH}")
