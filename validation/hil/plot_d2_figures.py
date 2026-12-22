#!/usr/bin/env python3
"""Generate publication-ready Direction-2 PDF figures from real HIL + Batsim JSONL/JSON."""
import argparse
import json
import os
import statistics
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot_paired_ci(hil_path, batsim_path, out_pdf):
    hrows = [json.loads(l) for l in open(hil_path) if l.strip()]
    hmap = {}
    for r in hrows:
        hmap.setdefault(r["arm"], {})[r["rep"]] = r["xtilde"]

    brows = [json.loads(l) for l in open(batsim_path) if l.strip()] if batsim_path and os.path.exists(batsim_path) else []
    bmap = {}
    for r in brows:
        bmap.setdefault(r["policy"], []).append(r["X"])

    arms = [
        ("equal_cb", "Equal+CB (B7)"),
        ("offered_rate", "Offered-Rate (B2)"),
        ("fair", "Equal (B1)"),
        ("fixed_prio", "Fixed-Prio (B5)"),
        ("eevdf_clamp", "EEVDF-clamp (B3)"),
        ("wf2q_clamp", "WF2Q+-clamp (B4)"),
        ("static_tuned", "Static-Tuned (B6)"),
    ]
    present = [a for a in arms if a[0] in hmap or a[0] in bmap]
    y = np.arange(len(present))
    fig, ax = plt.subplots(figsize=(5.6, 2.8))

    hil_vals, hil_err, bat_vals = [], [], []
    for k, _ in present:
        if k in hmap and "yield" in hmap:
            reps = sorted(set(hmap["yield"]) & set(hmap[k]))
            rel = [100.0 * (hmap["yield"][i] / hmap[k][i] - 1.0) for i in reps]
            m = statistics.fmean(rel)
            se = (statistics.stdev(rel) / np.sqrt(len(rel)) * 1.96) if len(rel) > 1 else 0.0
            hil_vals.append(m)
            hil_err.append(se)
        else:
            hil_vals.append(np.nan)
            hil_err.append(0.0)
        if k in bmap and "yield_windowed" in bmap:
            bm = 100.0 * (statistics.fmean(bmap["yield_windowed"]) / statistics.fmean(bmap[k]) - 1.0)
            bat_vals.append(bm)
        else:
            bat_vals.append(np.nan)

    h_arr = np.array(hil_vals)
    b_arr = np.array(bat_vals)
    ax.axvline(0.0, color="black", lw=0.8, ls="--")
    ax.barh(y - 0.18, np.nan_to_num(h_arr), xerr=hil_err, height=0.34, label="Jetson HIL", color="#1f77b4", capsize=2.5)
    ax.barh(y + 0.18, np.nan_to_num(b_arr), height=0.34, label="Batsim/SimGrid", color="#ff7f0e", alpha=0.85)
    ax.set_yticks(y)
    ax.set_yticklabels([lbl for _, lbl in present], fontsize=8)
    ax.set_xlabel(r"Relative $\Delta\tilde{X}$ of Effective Return vs. Baseline (%)", fontsize=8.5)
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(axis="x", alpha=0.3)
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_pdf), exist_ok=True)
    plt.savefig(out_pdf, bbox_inches="tight")
    plt.close()
    print(f"Saved {out_pdf}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hil", required=True)
    ap.add_argument("--batsim", default="")
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args()
    plot_paired_ci(a.hil, a.batsim, os.path.join(a.out_dir, "f_d2_paired_ci.pdf"))


if __name__ == "__main__":
    main()
