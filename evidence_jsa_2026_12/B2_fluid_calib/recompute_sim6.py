#!/usr/bin/env python3
"""Deterministic recomputation of SIM-6 true LP optimum X_tilde* and Prop. 1(a)-(c).

Loads existing Batsim means from sim4_envelope_30cell.json (does NOT re-run Batsim),
computes the true fractional-knapsack LP optimum X_star (Eqs. 11-12) alongside the
water-filling fluid benchmark X_wf, updates sim4_envelope_30cell.json,
sim6_prop1_verify.json, and PHASE2_SUMMARY.md.
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "validation", "hil"))
sys.path.insert(0, os.path.join(ROOT, "validation", "batsim"))

from run_phase2_sim import P_OPT, fluid_opt_s2, lp_opt_s2

LOADS = {
    "0.48P": (0.02, 0.22, 0.24),
    "0.65P": (0.025, 0.30, 0.325),
    "0.80P": (0.03, 0.375, 0.40),
    "0.92P": (0.03, 0.435, 0.455),
    "1.05P": (0.03, 0.50, 0.52),
}


def main():
    s4_path = os.path.join(HERE, "sim4_envelope_30cell.json")
    s6_path = os.path.join(HERE, "sim6_prop1_verify.json")
    md_path = os.path.join(HERE, "PHASE2_SUMMARY.md")

    s4 = json.load(open(s4_path))
    prop1_a_min = 999.0
    prop1_a_min_wf = 999.0
    prop1_c_checks = []

    for c in s4["cells"]:
        rlab = c["regime"]
        q = float(c["q"])
        dT, dE, dQ = LOADS[rlab]
        fl = fluid_opt_s2(dT, dE, dQ, q)
        x_wf = fl["policies"]["yield"]["X"]
        x_star = lp_opt_s2(dT, dE, dQ, q)
        eff_m = float(c["EFF"])
        ratio = eff_m / x_star
        ratio_wf = x_wf / x_star
        prop1_a_min = min(prop1_a_min, ratio)
        prop1_a_min_wf = min(prop1_a_min_wf, ratio_wf)

        c["X_star"] = round(x_star, 5)
        c["X_wf"] = round(x_wf, 5)
        c["eff_over_xstar"] = round(ratio, 4)
        c["wf_over_xstar"] = round(ratio_wf, 4)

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
            "regime": rlab,
            "q": q,
            "saturated": saturated,
            "strict_dom": strict_dom,
            "lhs": round(lhs, 5),
            "rhs": round(rhs, 5),
            "holds": c_holds,
            "X_star": round(x_star, 5),
            "X_wf": round(x_wf, 5),
            "eff_over_xstar": round(ratio, 4),
            "wf_over_xstar": round(ratio_wf, 4),
        })

    # Verify exact analytical targets
    c_080 = next(x for x in prop1_c_checks if x["regime"] == "0.80P" and abs(x["q"] - 0.40) < 1e-6)
    c_105 = next(x for x in prop1_c_checks if x["regime"] == "1.05P" and abs(x["q"] - 0.40) < 1e-6)
    assert abs(c_080["X_star"] - 0.80200) < 1e-5, c_080
    assert abs(c_105["X_star"] - 0.72596) < 1e-5, c_105
    assert abs(c_105["X_wf"] - 0.67811) < 1e-5, c_105
    assert abs(round(prop1_a_min_wf, 4) - 0.9341) < 1e-6, prop1_a_min_wf
    assert abs(round(prop1_a_min, 4) - 0.9499) < 1e-6, prop1_a_min

    bound_a = 2.0 / (1.0 + math.sqrt(4.0))
    sim6 = {
        "prop1a_theoretical_lower_bound": round(bound_a, 4),
        "prop1a_min_observed_ratio": round(prop1_a_min, 4),
        "prop1a_min_wf_ratio": round(prop1_a_min_wf, 4),
        "prop1a_all_hold": (prop1_a_min >= bound_a) and (prop1_a_min_wf >= bound_a),
        "prop1c_num_holds": sum(1 for x in prop1_c_checks if x["holds"]),
        "prop1c_checks": prop1_c_checks,
    }

    with open(s4_path, "w") as f:
        json.dump(s4, f, indent=2)
        f.write("\n")
    with open(s6_path, "w") as f:
        json.dump(sim6, f, indent=2)
        f.write("\n")

    # Update PHASE2_SUMMARY.md line for SIM-6 Prop. 1(a)
    md = open(md_path).read()
    new_line = (
        f"- **SIM-6 Prop. 1(a):** min `X̃_EFF / X̃* = {prop1_a_min:.4f}`, "
        f"min `X̃_wf / X̃* = {prop1_a_min_wf:.4f}` >= `2/(1+sqrt(4)) = 0.6667` "
        f"(`all_hold={sim6['prop1a_all_hold']}`, Prop. 1(c) exact cells = `{sim6['prop1c_num_holds']}/30`)"
    )
    md_new, nsub = re.subn(r"^- \*\*SIM-6 Prop\. 1\(a\):\*\*.*$", new_line, md, flags=re.M)
    assert nsub == 1, "Failed to update SIM-6 line in PHASE2_SUMMARY.md"
    with open(md_path, "w") as f:
        f.write(md_new)

    print(f"OK: 0.80P q=0.40 X*={c_080['X_star']:.5f}, X_wf={c_080['X_wf']:.5f}, holds={c_080['holds']}")
    print(f"OK: 1.05P q=0.40 X*={c_105['X_star']:.5f}, X_wf={c_105['X_wf']:.5f}, wf/X*={c_105['wf_over_xstar']:.4f}, EFF/X*={c_105['eff_over_xstar']:.4f}")
    print(f"OK: min(X_EFF/X*)={prop1_a_min:.4f}, min(X_wf/X*)={prop1_a_min_wf:.4f}, Prop1c holds={sim6['prop1c_num_holds']}/30")


if __name__ == "__main__":
    main()
