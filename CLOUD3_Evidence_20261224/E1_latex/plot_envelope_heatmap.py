#!/usr/bin/env python3
"""Plot 30-cell Batsim/SimGrid Operating Envelope Heatmap (1:1 IEEE two-column width, >=8.5pt text)."""
import json
import math
import os
import shutil
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SIM4_JSON = os.path.join(ROOT, "results_jsa_2026_12", "sim", "sim4_envelope_30cell.json")
OUT_SIM = os.path.join(ROOT, "results_jsa_2026_12", "sim", "figures", "f_envelope_heatmap.pdf")
OUT_PAPER = os.path.join(ROOT, "paper", "figures", "f_envelope_heatmap.pdf")


def _fmt_pct(v):
    if abs(v) < 0.05:
        return "0.0"
    r = math.copysign(math.floor(abs(v) * 10.0 + 0.5 + 1e-12) / 10.0, v)
    return f"{r:+.1f}"


def main():
    d = json.load(open(SIM4_JSON))
    cells = d["cells"]
    rlabs = ["0.48P", "0.65P", "0.80P", "0.92P", "1.05P"]
    qs = [1.00, 0.90, 0.70, 0.50, 0.40, 0.30]

    mat_b2 = np.zeros((len(rlabs), len(qs)))
    mat_b8 = np.zeros((len(rlabs), len(qs)))
    for i, rlab in enumerate(rlabs):
        for j, q in enumerate(qs):
            c = next(x for x in cells if x["regime"] == rlab and abs(x["q"] - q) < 1e-6)
            v2 = float(c["gain_vs_B2_pct"])
            mat_b2[i, j] = 0.0 if abs(v2) < 0.05 else v2
            v8 = float(c["gain_vs_B8_pct"])
            mat_b8[i, j] = 0.0 if abs(v8) < 0.05 else v8

    plt.rcParams.update({
        "font.size": 8.5,
        "font.family": "serif",
        "font.serif": ["DejaVu Serif", "Times New Roman"],
        "mathtext.fontset": "stix",
        "figure.dpi": 300,
        "axes.labelsize": 9.0,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "axes.titlesize": 9.5,
        "axes.titleweight": "bold",
    })

    fig, axes = plt.subplots(1, 2, figsize=(7.16, 2.50), sharey=True,
                             gridspec_kw={"wspace": 0.14})

    vmax_b2 = max(5.0, float(mat_b2.max()))
    im0 = axes[0].imshow(mat_b2, cmap="YlGnBu", aspect="auto", vmin=0.0, vmax=vmax_b2)
    axes[0].set_title("(a) EFF vs. Offered-rate (B2), %", pad=6)
    axes[0].set_xticks(range(len(qs)))
    axes[0].set_xticklabels([f"{q:.2f}" for q in qs])
    axes[0].set_yticks(range(len(rlabs)))
    axes[0].set_yticklabels(rlabs)
    axes[0].set_xlabel(r"Degraded-sink delivery prob. $q$ ($\omega_E = 1 - q$)")
    axes[0].set_ylabel("Healthy 3-class load")
    for i in range(len(rlabs)):
        for j in range(len(qs)):
            v = mat_b2[i, j]
            txt = _fmt_pct(v)
            axes[0].text(j, i, txt, ha="center", va="center", fontsize=8.5,
                         fontweight="bold" if v >= 3.0 else "normal",
                         color="white" if v > vmax_b2 * 0.55 else "#111111")
    cb0 = fig.colorbar(im0, ax=axes[0], shrink=0.90, pad=0.03)
    cb0.ax.tick_params(labelsize=8.5)

    vlim = max(3.0, float(np.max(np.abs(mat_b8))))
    im1 = axes[1].imshow(mat_b8, cmap="RdBu", aspect="auto", vmin=-vlim, vmax=vlim)
    axes[1].set_title("(b) EFF vs. AIMD (B8 orig.), %", pad=6)
    axes[1].set_xticks(range(len(qs)))
    axes[1].set_xticklabels([f"{q:.2f}" for q in qs])
    axes[1].set_xlabel(r"Degraded-sink delivery prob. $q$ ($\omega_E = 1 - q$)")
    for i in range(len(rlabs)):
        for j in range(len(qs)):
            v = mat_b8[i, j]
            txt = _fmt_pct(v)
            axes[1].text(j, i, txt, ha="center", va="center", fontsize=8.5,
                         fontweight="bold" if abs(v) >= 6.0 or v < -0.05 else "normal",
                         color="white" if abs(v) > vlim * 0.55 else "#111111")
            # Highlight all 13 AIMD-win cells with a crisp dashed border so pale cells stand out
            if v < -0.05:
                axes[1].add_patch(Rectangle(
                    (j - 0.46, i - 0.46), 0.92, 0.92,
                    fill=False, edgecolor="#8B0000", linewidth=1.05,
                    linestyle=(0, (3, 1.5)), zorder=4
                ))
    cb1 = fig.colorbar(im1, ax=axes[1], shrink=0.90, pad=0.03)
    cb1.ax.tick_params(labelsize=8.5)

    fig.subplots_adjust(left=0.085, right=0.975, bottom=0.20, top=0.87, wspace=0.14)
    os.makedirs(os.path.dirname(OUT_SIM), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_PAPER), exist_ok=True)
    fig.savefig(OUT_SIM, dpi=300, bbox_inches="tight", pad_inches=0.04)
    shutil.copy2(OUT_SIM, OUT_PAPER)
    plt.close(fig)
    print("Saved:", OUT_SIM, "and", OUT_PAPER)


if __name__ == "__main__":
    main()
