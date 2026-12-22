#!/usr/bin/env python3
"""Statistical analyzer and automated GO / HOLD / NO-GO gate for Direction-2 Pilot."""
import argparse
import itertools
import json
import math
import os
import random
import statistics
from scipy import stats


def exact_sign_flip_p(diffs):
    """Exact two-sided paired sign-flip permutation p-value."""
    n = len(diffs)
    if n == 0:
        return 1.0
    obs = abs(sum(diffs))
    ge = 0
    total = 1 << n
    for signs in itertools.product((-1, 1), repeat=n):
        s = abs(sum(sg * d for sg, d in zip(signs, diffs)))
        if s >= obs - 1e-15:
            ge += 1
    return ge / total


def holm_adjust(pvals):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pvals[idx])
        val = max(prev, val)
        adj[idx] = val
        prev = val
    return adj


def bootstrap_ci(vals, n_boot=10000, alpha=0.05, seed=2026):
    if not vals:
        return (0.0, 0.0)
    rng = random.Random(seed)
    n = len(vals)
    means = []
    for _ in range(n_boot):
        samp = [vals[rng.randrange(n)] for _ in range(n)]
        means.append(sum(samp) / n)
    means.sort()
    lo = means[int((alpha / 2) * n_boot)]
    hi = means[min(n_boot - 1, int((1 - alpha / 2) * n_boot))]
    return (lo, hi)


def wilson_ci(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def required_n_paired(effect_rel, sd_rel, m_holm=7, alpha=0.05, power=0.90):
    if effect_rel <= 0:
        return 999
    if sd_rel <= 1e-9:
        return 3
    d = effect_rel / sd_rel
    a_eff = alpha / m_holm
    for n in range(3, 200):
        df = n - 1
        tcrit = stats.t.ppf(1 - a_eff / 2, df)
        nc = d * math.sqrt(n)
        pw = 1.0 - stats.nct.cdf(tcrit, df, nc) + stats.nct.cdf(-tcrit, df, nc)
        if pw >= power:
            return n
    return 200


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hil", required=True, help="HIL pilot/confirmation JSONL")
    ap.add_argument("--batsim", default="", help="Batsim JSONL (optional)")
    ap.add_argument("--pred", default="", help="Locked prediction JSON (optional)")
    ap.add_argument("--emit-tex", default="", help="Directory to emit LaTeX tables (optional)")
    a = ap.parse_args()

    rows = [json.loads(line) for line in open(a.hil) if line.strip()]
    by_arm = {}
    for r in rows:
        by_arm.setdefault(r["arm"], []).append(r)

    all_arms = ("yield", "fair", "offered_rate", "eevdf_clamp", "wf2q_clamp", "fixed_prio", "static_tuned", "equal_cb")
    print("=== UNIFIED HIL METRICS ===")
    header = f"{'Arm':14s} {'n':>2s} {'X_tilde':>8s} {'s_T':>6s} {'s_E1':>6s} {'s_E2':>6s} {'s_Q':>6s} {'omE1':>6s} {'omE2':>6s} {'Qmiss%':>7s} {'Qrej%':>6s} {'Qlat%':>6s} {'p99ms':>6s} {'wqMax':>6s} {'tail>5%':>10s}"
    print(header)
    arm_summary = {}
    for arm in all_arms:
        rs = sorted(by_arm.get(arm, []), key=lambda x: x["rep"])
        if not rs:
            continue
        mean = lambda k: statistics.fmean(r[k] for r in rs)
        xs = [r["xtilde"] for r in rs]
        qmiss = [100.0 * (r["q_rej"] + r["q_late_exec"]) / max(1, r["q_ans"] + r["q_rej"] + r["q_late_exec"]) for r in rs]
        qrej = [100.0 * r["q_rej"] / max(1, r["q_ans"] + r["q_rej"] + r["q_late_exec"]) for r in rs]
        qlat = [100.0 * r["q_late_exec"] / max(1, r["q_ans"] + r["q_rej"] + r["q_late_exec"]) for r in rs]
        k_tail = sum(1 for ql in qlat if ql > 5.0)
        wlo, whi = wilson_ci(k_tail, len(rs))
        arm_summary[arm] = {
            "n": len(rs), "X": mean("xtilde"), "X_ci": bootstrap_ci(xs),
            "s_T": mean("s_T"), "s_E1": mean("s_E1"), "s_E2": mean("s_E2"), "s_Q": mean("s_Q"),
            "omE1": mean("omega_e1"), "omE2": mean("omega_e2"),
            "qmiss": statistics.fmean(qmiss), "qrej": statistics.fmean(qrej), "qlat": statistics.fmean(qlat),
            "qmiss_ci": bootstrap_ci(qmiss), "tail_k": k_tail, "tail_wci": (wlo, whi),
            "p99": mean("q_p99_ms"), "wq_err": max(r.get("max_wq_err", 0.0) for r in rs),
            "rows": rs,
        }
        print(f"{arm:14s} {len(rs):2d} {mean('xtilde'):8.4f} {mean('s_T'):6.3f} {mean('s_E1'):6.3f} {mean('s_E2'):6.3f} {mean('s_Q'):6.3f} "
              f"{mean('omega_e1'):6.3f} {mean('omega_e2'):6.3f} {statistics.fmean(qmiss):7.2f} {statistics.fmean(qrej):6.2f} {statistics.fmean(qlat):6.2f} "
              f"{mean('q_p99_ms'):6.1f} {arm_summary[arm]['wq_err']:6.3f} {k_tail:2d}/{len(rs):2d}")

    # Paired comparisons EFF vs all present baselines
    eff_by_rep = {r["rep"]: r for r in arm_summary["yield"]["rows"]}
    baselines = [b for b in all_arms if b != "yield" and b in arm_summary]
    p_raw = []
    pair_res = {}
    print("\n=== PAIRED COMPARISONS (EFF vs BASELINES) ===")
    for b in baselines:
        b_by_rep = {r["rep"]: r for r in arm_summary[b]["rows"]}
        reps = sorted(set(eff_by_rep) & set(b_by_rep))
        diffs = [eff_by_rep[i]["xtilde"] - b_by_rep[i]["xtilde"] for i in reps]
        rel = [100.0 * (eff_by_rep[i]["xtilde"] / b_by_rep[i]["xtilde"] - 1.0) for i in reps]
        pos = sum(1 for d in diffs if d > 0)
        sd_rel = statistics.stdev(rel) if len(rel) > 1 else 0.0
        mean_rel = statistics.fmean(rel)
        n_est = required_n_paired(max(mean_rel, 5.0) / 100.0 if mean_rel >= 5.0 else mean_rel / 100.0, sd_rel / 100.0)
        pv = exact_sign_flip_p(diffs)
        p_raw.append(pv)
        pair_res[b] = {"mean_rel": mean_rel, "ci_rel": bootstrap_ci(rel), "pos": pos, "n": len(reps),
                       "sd_rel": sd_rel, "n_est": n_est, "p_raw": pv}
    p_holm = holm_adjust(p_raw)
    for b, ph in zip(baselines, p_holm):
        pr = pair_res[b]
        pr["p_holm"] = ph
        print(f"EFF vs {b:12s}: {pr['mean_rel']:+6.2f}% [95% boot {pr['ci_rel'][0]:+5.2f}%, {pr['ci_rel'][1]:+5.2f}%] | "
              f"pos={pr['pos']}/{pr['n']} | sd={pr['sd_rel']:.2f}% -> n_est={pr['n_est']} | "
              f"p_perm={pr['p_raw']:.4f} (p_Holm={ph:.4f}; note min p at n=5 is 0.0625)")

    # Gates G1-G5
    b1 = arm_summary["fair"]
    eff = arm_summary["yield"]
    g1_om = max(b1["omE1"], b1["omE2"])
    g1 = g1_om >= 0.25

    worst_b = min(baselines, key=lambda b: pair_res[b]["mean_rel"])
    g2_rel = pair_res[worst_b]["mean_rel"]
    g2_pos = all(pair_res[b]["pos"] == pair_res[b]["n"] for b in baselines)
    g2_nest = max(pair_res[b]["n_est"] for b in baselines)
    g2 = (g2_rel >= 5.0) and g2_pos and (g2_nest <= 27)

    g3 = (eff["qmiss"] <= b1["qmiss"] + 1.0) and (eff["p99"] <= b1["p99"] * 1.10 + 0.5)

    g4 = True
    g4_note = "no batsim file"
    if a.batsim and os.path.exists(a.batsim):
        brows = [json.loads(l) for l in open(a.batsim) if l.strip()]
        bmap = {}
        for br in brows:
            bmap.setdefault(br["policy"], []).append(br["X"])
        if "yield_windowed" in bmap and "fair" in bmap:
            bat_rel = 100.0 * (statistics.fmean(bmap["yield_windowed"]) / statistics.fmean(bmap["fair"]) - 1.0)
            hil_rel = pair_res["fair"]["mean_rel"]
            ratio = bat_rel / hil_rel if abs(hil_rel) > 1e-6 else 0.0
            g4 = (bat_rel > 0) and (0.5 <= ratio <= 2.0)
            g4_note = f"Batsim vs fair={bat_rel:+.2f}%, HIL vs fair={hil_rel:+.2f}%, ratio={ratio:.2f}x"

    g5_wq = max(arm_summary[a_k]["wq_err"] for a_k in arm_summary) <= 0.05
    g5_pred = True
    g5_note = f"max |work/quota-1|={max(arm_summary[a_k]['wq_err'] for a_k in arm_summary):.3f}"
    if a.pred and os.path.exists(a.pred):
        pred = json.load(open(a.pred))
        pred_rel = pred["s2_q40"]["rel_gain_pct"]["fair"]
        hil_rel = pair_res["fair"]["mean_rel"]
        pratio = hil_rel / pred_rel if abs(pred_rel) > 1e-6 else 0.0
        g5_pred = 0.5 <= pratio <= 2.0
        g5_note += f", HIL/pred={pratio:.2f}x (pred={pred_rel:+.2f}%)"
    g5 = g5_wq and g5_pred

    print("\n=== GO / NO-GO GATE VERDICT ===")
    print(f"G1 (omega_E >= 25% under B1): {'PASS' if g1 else 'FAIL'} (max omega_E={g1_om:.3f})")
    print(f"G2 (EFF >= +5% vs best baseline, 5/5 pos, n_est<=27): {'PASS' if g2 else 'FAIL'} (worst={worst_b}: {g2_rel:+.2f}%, pos={g2_pos}, max_n_est={g2_nest})")
    print(f"G3 (Q non-inferiority): {'PASS' if g3 else 'FAIL'} (EFF qmiss={eff['qmiss']:.2f}% vs B1={b1['qmiss']:.2f}%, p99={eff['p99']:.1f} vs {b1['p99']:.1f}ms)")
    print(f"G4 (Batsim cross-check): {'PASS' if g4 else 'FAIL'} ({g4_note})")
    print(f"G5 (Quota fidelity & pred): {'PASS' if g5 else 'FAIL'} ({g5_note})")

    if g1 and g2 and g3 and g4 and g5:
        print("\n>>> VERDICT: GO — Proceed to Phases 5-7 (B3-B6, OSF/Zenodo pre-reg, n=20 confirmation) <<<")
    elif g1 and g3 and g4 and g5 and pair_res["fair"]["mean_rel"] >= 5.0 and pair_res.get("offered_rate", {}).get("mean_rel", 0) >= 5.0 and worst_b == "equal_cb":
        print("\n>>> VERDICT: HOLD — Beats B1 & B2, ties B7; run 1-day q in {0.30, 0.50} sweep <<<")
    else:
        print("\n>>> VERDICT: NO-GO — Pivot immediately to Direction 1 (Systems-Design & Measurement Paper) <<<")


    if a.emit_tex:
        os.makedirs(a.emit_tex, exist_ok=True)
        labels = {
            "yield": r"\textbf{Eff.\ return (EFF)}", "equal_cb": "Equal + CB (B7)",
            "fair": "Equal split (B1)", "offered_rate": "Offered-rate (B2)",
            "eevdf_clamp": "EEVDF-clamp (B3)", "wf2q_clamp": r"$\text{WF}^2\text{Q}+$-clamp (B4)",
            "fixed_prio": "Fixed priority (B5)", "static_tuned": "Static-tuned (B6)",
        }
        tex_path = os.path.join(a.emit_tex, "table_d2_hil_rows.tex")
        with open(tex_path, "w") as f:
            order = ["yield"] + sorted(baselines, key=lambda b: -arm_summary[b]["X"])
            for arm in order:
                s = arm_summary[arm]
                if arm == "yield":
                    delta_s, win_s, ph_s = "--", "--", "--"
                    x_s = f"\\textbf{{{s['X']:.4f}}}"
                else:
                    pr = pair_res[arm]
                    delta_s = f"${pr['mean_rel']:+.2f}\\%$ [${pr['ci_rel'][0]:+.2f}, {pr['ci_rel'][1]:+.2f}$]"
                    win_s = f"{pr['pos']}/{pr['n']}"
                    ph_s = f"{pr['p_holm']:.4f}"
                    x_s = f"{s['X']:.4f}"
                f.write(f"{labels.get(arm, arm)} & {x_s} & {delta_s} & {win_s} & {ph_s} & "
                        f"{s['s_T']:.3f} & {s['s_E1']:.3f} & {s['s_E2']:.3f} & {s['s_Q']:.3f} & "
                        f"{s['omE1']:.3f}/{s['omE2']:.3f} & {s['qrej']:.2f} & {s['qlat']:.2f} & {s['p99']:.1f} \\\\\n")
        print(f"Emitted LaTeX rows -> {tex_path}")


if __name__ == "__main__":
    main()
