#!/usr/bin/env python3
"""Pre-registered fluid-limit predictor for Direction-2 (S2 K=4 & S1 K=3).

Computes duty-cycle averaged, demand-clamped X-tilde and relative gains of EFF
against B1 (Equal), B2 (Offered-rate-only), B6 (Best static weight), and oracle
B7 (Circuit breaker) from Day-1 measured device parameters.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "batsim"))
from d2_engine import allocate_cpu  # noqa: E402


def eval_phase(d_cores, q_vec, w_vec, p_opt, cb_open_idx=None, probe_frac=0.02):
    K = len(d_cores)
    if cb_open_idx is not None:
        # Oracle B7: pauses degraded sink(s) except probe_frac, redistributes rest equally
        f = [0.0] * K
        rem = p_opt
        for idx in cb_open_idx:
            f[idx] = min(d_cores[idx] / max(q_vec[idx], 1e-6), probe_frac * p_opt)
            rem -= f[idx]
        healthy = [k for k in range(K) if k not in cb_open_idx]
        w_h = [1.0 / len(healthy)] * len(healthy)
        d_h = [d_cores[k] for k in healthy]
        f_h, _, _ = allocate_cpu(d_h, rem, 1.0, w_h)
        for i, k in enumerate(healthy):
            f[k] = f_h[i]
    else:
        dem = [d_cores[k] / max(q_vec[k], 1e-6) for k in range(K)]
        f, _, _ = allocate_cpu(dem, p_opt, 1.0, w_vec)
    s = [min(1.0, q_vec[k] * f[k] / max(d_cores[k], 1e-12)) for k in range(K)]
    return sum(s) / K, s, f


def predict_scenario(d_cores, phases, p_opt):
    """phases: list of (duty_frac, q_vec, cb_open_idx_list)."""
    K = len(d_cores)
    out = {}
    for pol in ("fair", "offered_rate", "yield", "equal_cb_oracle"):
        x_tot = 0.0
        s_avg = [0.0] * K
        for phi, q_vec, cb_idx in phases:
            if pol == "fair":
                w = [1.0 / K] * K
                x, s, _ = eval_phase(d_cores, q_vec, w, p_opt)
            elif pol == "offered_rate":
                raw = [1.0 / max(d_cores[k], 1e-12) for k in range(K)]
                sw = sum(raw)
                w = [r / sw for r in raw]
                x, s, _ = eval_phase(d_cores, q_vec, w, p_opt)
            elif pol == "yield":
                raw = [q_vec[k] / max(d_cores[k], 1e-12) for k in range(K)]
                sw = sum(raw)
                w = [r / sw for r in raw]
                x, s, _ = eval_phase(d_cores, q_vec, w, p_opt)
            else:
                x, s, _ = eval_phase(d_cores, q_vec, [1.0 / K] * K, p_opt, cb_open_idx=cb_idx)
            x_tot += phi * x
            for k in range(K):
                s_avg[k] += phi * s[k]
        out[pol] = {"X": x_tot, "s": s_avg}

    # Best static weight (B6) on coarse simplex
    best_st = 0.0
    if K == 4:
        for a in range(1, 20):
            w = [a / 40.0, (20 - a) / 40.0, (20 - a) / 40.0, a / 40.0]
            xs = sum(phi * eval_phase(d_cores, q_vec, w, p_opt)[0] for phi, q_vec, _ in phases)
            if xs > best_st:
                best_st = xs
    else:
        for i in range(1, 20):
            for j in range(1, 20 - i):
                w = [i / 20.0, j / 20.0, (20 - i - j) / 20.0]
                xs = sum(phi * eval_phase(d_cores, q_vec, w, p_opt)[0] for phi, q_vec, _ in phases)
                if xs > best_st:
                    best_st = xs
    out["static_best"] = {"X": best_st}

    x_eff = out["yield"]["X"]
    gains = {}
    for b in ("fair", "offered_rate", "equal_cb_oracle", "static_best"):
        xb = out[b]["X"]
        gains[b] = ((x_eff / xb) - 1.0) * 100.0 if xb > 0 else 0.0
    return {"policies": out, "rel_gain_pct": gains}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calib-json", default="", help="Day-1 calibration JSON (optional; uses default S2/S1 targets if omitted)")
    ap.add_argument("--out", default=os.path.join(HERE, "data", "d2-pilot-prediction.json"))
    a = ap.parse_args()

    if a.calib_json and os.path.exists(a.calib_json):
        cal = json.load(open(a.calib_json))
        p_opt = float(cal["p_opt"])
        s2_d = [float(cal["d_T"]), float(cal["d_E1"]), float(cal["d_E2"]), float(cal["d_Q"])]
        q_deg = float(cal.get("q_deg", 0.40))
    else:
        p_opt = 0.90
        s2_d = [0.16 * p_opt, 0.46 * p_opt, 0.46 * p_opt, 0.16 * p_opt]
        q_deg = 0.40

    s2_phases = [
        (0.5, [1.0, q_deg, 1.0, 1.0], [1]),
        (0.5, [1.0, 1.0, q_deg, 1.0], [2]),
    ]
    s1_d = [0.42 * p_opt, 0.50 * p_opt, 0.42 * p_opt]
    s1_phases = [
        (0.5, [1.0, 0.30, 1.0], [1]),
        (0.5, [1.0, 1.0, 1.0], []),
    ]

    rep = {
        "p_opt": p_opt,
        "s2_q40": {"d_cores": s2_d, "q_deg": q_deg, **predict_scenario(s2_d, s2_phases, p_opt)},
        "s1_q30": {"d_cores": s1_d, "q_deg": 0.30, **predict_scenario(s1_d, s1_phases, p_opt)},
    }
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(rep, f, indent=2)
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
