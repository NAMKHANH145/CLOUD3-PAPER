#!/usr/bin/env python3
"""Generate publication-grade IEEE figures from the frozen measurement artifacts (commit 4fcf644)."""
import csv
import glob
import json
import os
import re
import collections
import statistics as st

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Patch
from matplotlib.colors import TwoSlopeNorm
import numpy as np

BASE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "CLOUD-3-GATEWAY", "measurements"
)
G = os.path.join(BASE, "gate11-ablation-20261127")
M = os.path.join(BASE, "coalesce-multiseed-20261126")
H = os.path.join(BASE, "m5-policy-hardware-20261126")
HILDATA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "validation", "hil", "data"
)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(OUT, exist_ok=True)

# Okabe-Ito colorblind-safe palette
OKABE = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#222222"]

plt.rcParams.update({
    "font.size": 8.5,
    "font.family": "serif",
    "font.serif": ["DejaVu Serif", "Times New Roman"],
    "mathtext.fontset": "stix",
    "figure.dpi": 300,
    "axes.grid": True,
    "grid.alpha": 0.22,
    "grid.linestyle": ":",
    "grid.linewidth": 0.65,
    "axes.linewidth": 0.8,
    "axes.edgecolor": "#333333",
    "axes.labelsize": 8.5,
    "xtick.labelsize": 7.8,
    "ytick.labelsize": 7.8,
    "legend.fontsize": 7.4,
    "axes.titlesize": 8.6,
    "axes.titleweight": "bold",
    "axes.prop_cycle": plt.cycler(color=OKABE),
})


def _num(v):
    try:
        float(v)
        return True
    except (ValueError, TypeError):
        return False


def oxy_axes(ax, xlabel=None, ylabel=None, x_pad=-0.13, y_pad=1.03, fontsize=8.0):
    """Add math-style Oxy arrowheads and place axis units at the tips."""
    ax.plot(1, 0, ">k", transform=ax.transAxes, clip_on=False, ms=3.8)
    ax.plot(0, 1, "^k", transform=ax.transAxes, clip_on=False, ms=3.8)
    if ylabel:
        ax.set_ylabel("")
        ax.text(0.02, y_pad, ylabel, transform=ax.transAxes,
                ha="left", va="bottom", fontsize=fontsize, fontweight="bold", color="#111111")
    if xlabel:
        ax.set_xlabel("")
        ax.text(1.0, x_pad, xlabel, transform=ax.transAxes,
                ha="right", va="top", fontsize=fontsize, fontweight="bold", color="#111111")


def save(fig, name, tight=True):
    for ax in fig.axes:
        if hasattr(ax, "spines"):
            for sp in ("top", "right"):
                if sp in ax.spines:
                    ax.spines[sp].set_visible(False)
            ax.tick_params(direction="out", length=2.8, width=0.7)
    if tight:
        fig.tight_layout(pad=0.6)
    fig.savefig(os.path.join(OUT, name), bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)


# ---------------------------------------------------------------------------
# F1 - Clean 3-Tier Multi-Sink Architecture + LAN/WAN Separation + ACK/NACK Loop
# Exact 1:1 IEEE two-column width: figsize=(7.16, 2.20), all text >= 8.5 pt
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.16, 2.20))
fig.subplots_adjust(left=0.0, right=1.0, bottom=0.0, top=1.0)
ax.set_xlim(0.0, 7.16)
ax.set_ylim(0.0, 2.20)
ax.axis("off")

# Box coordinates in exact inches:
#   Left box  : x=[0.04, 2.52] (w=2.48), y=[0.42, 2.12] (h=1.70)
#   Gap 1     : x=[2.52, 3.12] (w=0.60)  -> "Ingest\n(T)" width ~0.42 in
#   Center box: x=[3.12, 4.82] (w=1.70), y=[0.42, 2.12] (h=1.70)
#   Gap 2     : x=[4.82, 5.80] (w=0.98)  -> "E1\n(TLS :18883)" width ~0.86 in
#   Right E1  : x=[5.80, 7.12] (w=1.32), y=[1.34, 2.12] (h=0.78)
#   Right E2  : x=[5.80, 7.12] (w=1.32), y=[0.42, 1.20] (h=0.78)
#   Feedback  : y=[0.04, 0.42] (h=0.38)  -> clean bottom ACK/NACK return arrow

def _add_box(x, y, w, h, fc, ec, lw=1.35):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.0,rounding_size=0.07",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=2
    )
    ax.add_patch(box)

# Left box: Telemetry & Query Sources
_add_box(0.04, 0.42, 2.48, 1.70, "#EDF4FA", "#0072B2")
ax.text(1.28, 2.02, "Telemetry & Query Sources", ha="center", va="top",
        fontsize=9.0, fontweight="bold", color="#111111", zorder=3)
ax.plot([0.14, 2.42], [1.80, 1.80], color="#0072B2", alpha=0.30, lw=0.8, zorder=3)
left_lines = [
    ("• lg-x86 synth. load (TLS :8883)", 1.66, "#1A1A1A"),
    ("   — HIL-1..5, 7",                 1.48, "#333333"),
    ("• 3× Live ESP32 (LAN :1886)",      1.26, "#1A1A1A"),
    ("   — HIL-6",                       1.08, "#333333"),
    ("• 1× ESP32-S3 recorded trace",     0.86, "#1A1A1A"),
    ("• Local queries Q (40 Hz,",        0.66, "#005A8D"),
    ("   200 ms SLA, multi-sink)",       0.50, "#005A8D"),
]
for txt, y_pos, col in left_lines:
    ax.text(0.11, y_pos, txt, ha="left", va="center",
            fontsize=8.5, color=col, zorder=3)

# Center box: Edge Gateway
_add_box(3.12, 0.42, 1.70, 1.70, "#EBF7F2", "#009E73")
ax.text(3.97, 2.03, "Edge Gateway", ha="center", va="top",
        fontsize=9.0, fontweight="bold", color="#111111", zorder=3)
ax.text(3.97, 1.83, "Jetson Nano, 1.479 GHz", ha="center", va="top",
        fontsize=8.5, fontweight="bold", color="#006B4F", zorder=3)
ax.plot([3.22, 4.72], [1.62, 1.62], color="#009E73", alpha=0.32, lw=0.8, zorder=3)
center_lines = [
    ("Mosquitto 1.4.15",        1.45),
    ("SQLite WAL Ledger",       1.21),
    ("500 ms EFF CPU",          0.95),
    ("Scheduler",               0.77),
    ("(T, E1, E2, Q)",          0.56),
]
for txt, y_pos in center_lines:
    ax.text(3.97, y_pos, txt, ha="center", va="center",
            fontsize=8.5, color="#1A1A1A", zorder=3)

# Right boxes: Egress Sink E1 & Egress Sink E2
for y0, title in [(1.34, "Egress Sink E1"), (0.42, "Egress Sink E2")]:
    _add_box(5.80, y0, 1.32, 0.78, "#FDF3E7", "#D55E00")
    ax.text(6.46, y0 + 0.70, title, ha="center", va="top",
            fontsize=9.0, fontweight="bold", color="#111111", zorder=3)
    ax.plot([5.88, 7.04], [y0 + 0.50, y0 + 0.50], color="#D55E00", alpha=0.30, lw=0.8, zorder=3)
    ax.text(6.46, y0 + 0.36, "PostgreSQL 16.16 /", ha="center", va="center",
            fontsize=8.5, color="#222222", zorder=3)
    ax.text(6.46, y0 + 0.16, "TimescaleDB 2.32.1", ha="center", va="center",
            fontsize=8.5, color="#222222", zorder=3)

# Arrow 1: Sources -> Gateway (Ingest (T))
ax.annotate("", xy=(3.10, 1.27), xytext=(2.54, 1.27),
            arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.36",
                            lw=1.55, color="#222222"), zorder=4)
ax.text(2.82, 1.35, "Ingest\n(T)", ha="center", va="bottom",
        fontsize=8.5, fontweight="bold", color="#111111", linespacing=1.12, zorder=4)

# Dual Egress Arrows: Gateway -> E1 and E2
for y_arr, lbl in [(1.70, "E1\n(TLS :18883)"), (0.78, "E2\n(TLS :18883)")]:
    ax.annotate("", xy=(5.78, y_arr), xytext=(4.84, y_arr),
                arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.36",
                                lw=1.55, color="#222222"), zorder=4)
    ax.text(5.31, y_arr + 0.06, lbl, ha="center", va="bottom",
            fontsize=8.5, fontweight="bold", color="#111111", linespacing=1.10, zorder=4)

# Bottom return feedback arrow: Sinks (E1 & E2) -> Edge Gateway
# Connect right-side bus down from E1 & E2 into clean orthogonal dashed return path
ax.plot([6.46, 6.46], [1.34, 1.20], color="#D55E00", lw=1.35, ls="--", zorder=1)
ax.plot([6.46, 6.46], [0.42, 0.23], color="#D55E00", lw=1.45, ls="--", zorder=3)
ax.plot([6.46, 3.97], [0.23, 0.23], color="#D55E00", lw=1.45, ls="--", zorder=3)
ax.annotate("", xy=(3.97, 0.41), xytext=(3.97, 0.22),
            arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.36",
                            lw=1.45, ls="--", color="#D55E00"), zorder=4)
ax.text(5.22, 0.04, "Terminal ACK / Backend NACK ($q$) / tc netem",
        ha="center", va="bottom", fontsize=8.5, fontweight="bold",
        color="#B84B00", zorder=4)

fig.savefig(os.path.join(OUT, "f1-architecture.pdf"), dpi=300)
plt.close(fig)


# ---------------------------------------------------------------------------
# F2 - Operating Envelope (Full-width 2-column, 3 spacious panels with Oxy tips)
# ---------------------------------------------------------------------------
rows = list(csv.DictReader(open(os.path.join(G, "envelope-figure.csv"))))
fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.35), sharey=True,
                         gridspec_kw={"width_ratios": [32, 16, 11], "wspace": 0.14})
panels = [
    ("gate11", "(a) Ablation holdout (32)"),
    ("gate10", "(b) Scale holdout (16)"),
    ("gate12", "(c) Real traces (11)"),
]
series = [
    ("delta_semantic", "Semantic-only", "#0072B2", "o"),
    ("delta_backlog", "Effective return", "#E69F00", "s"),
    ("delta_both", "Combined", "#009E73", "^"),
]

for idx_p, (ax, (src, ptitle)) in enumerate(zip(axes, panels)):
    sub = sorted([r for r in rows if r["source"] == src],
                 key=lambda r: float(r["delta_both"]), reverse=True)
    xs = np.arange(1, len(sub) + 1)
    for col, label, color, marker in series:
        if src == "gate10" and col == "delta_backlog":
            continue  # Pure effective return was not run standalone on gate10
        ys = [float(r[col]) for r in sub]
        ax.scatter(xs, ys, s=18, marker=marker, c=color, alpha=0.88,
                   edgecolors="white", linewidths=0.3,
                   label=label if src == "gate11" else None)
    ax.axhline(0.0, color="#222222", lw=0.8)
    ax.axhspan(-0.07, 0.0, color="#D55E00", alpha=0.07, zorder=0)
    ax.set_title(ptitle, fontsize=7.8, pad=12)
    ax.set_xlim(0, len(sub) + 1)
    ax.set_ylim(-0.06, 0.36)
    oxy_axes(ax, xlabel="Instance", ylabel=(r"$\Delta\tilde{X}$ (ratio)" if idx_p == 0 else None),
             x_pad=-0.14, y_pad=1.02)

handles, labels = axes[0].get_legend_handles_labels()
fig.subplots_adjust(top=0.80, bottom=0.18, left=0.07, right=0.98)
fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.52, 1.005),
           ncol=3, frameon=False, fontsize=7.0, handletextpad=0.3, columnspacing=1.0)
save(fig, "f2-envelope.pdf", tight=False)


# ---------------------------------------------------------------------------
# F3 - Ablation (3 groups = 9 bars, zoomed y-axis, Oxy tip label)
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(3.55, 2.1))
labels_x = ["8-node\nholdout", "1000-1600\nnodes", "11 real\ntraces"]
vals = {
    "Semantic-only": ([0.0721, 0.0525, 0.0564], "#0072B2"),
    "Effective return": ([0.1694, 0.0758, 0.0955], "#E69F00"),
    "Combined": ([0.1959, 0.0793, 0.1053], "#009E73"),
}
x = np.arange(3)
w = 0.25
for i, (k, (v, c)) in enumerate(vals.items()):
    bars = ax.bar(x + (i - 1) * w, v, w, label=k, color=c, edgecolor="#222222", linewidth=0.45)
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + 0.003, f"{h:.3f}",
                ha="center", va="bottom", fontsize=5.8, fontweight="bold")

ax.set_xticks(x)
ax.set_xticklabels(labels_x, fontsize=7.0)
ax.set_ylim(0.0, 0.228)
oxy_axes(ax, ylabel=r"Mean $\Delta\tilde{X}$ (ratio)", y_pad=1.03)
ax.legend(loc="upper right", frameon=False, fontsize=6.4, handletextpad=0.3)
save(fig, "f3-ablation.pdf")


# ---------------------------------------------------------------------------
# F13 - 2D Operating Envelope Regime Map (U_cpu = max(U_core, work/(P*T)) vs A)
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(4.25, 3.45))
# Decision regions:
#   U < 0.45 (all rows) & Window-limited (all U): EQUAL (safe default)
#   0.45 <= U < 0.75: Hysteresis band
#   ACK-coupled & U >= 0.75: EFF feasible envelope
#   Decoupled spool & U >= 0.75: BACKLOG feasible envelope
ax.add_patch(plt.Rectangle((0.0, 0.0), 0.45, 1.0, facecolor="#F5F5F5", edgecolor="none", zorder=0))
ax.add_patch(plt.Rectangle((0.45, 0.0), 0.30, 1.0, facecolor="#E8E8E8", edgecolor="none", zorder=0))
ax.add_patch(plt.Rectangle((0.75, 0.34), 0.27, 0.32, facecolor="#F0F0F0", edgecolor="none", zorder=0))
# Highlighted feasible envelopes with crisp boundaries (RGBA fill + opaque border)
ax.add_patch(plt.Rectangle((0.75, 0.66), 0.266, 0.336,
                           facecolor=(0.902, 0.624, 0.0, 0.22),
                           edgecolor="#C45A00", lw=1.4, zorder=1))
ax.add_patch(plt.Rectangle((0.75, 0.004), 0.266, 0.336,
                           facecolor=(0.0, 0.447, 0.698, 0.16),
                           edgecolor="#005A8D", lw=1.3, zorder=1))

ax.axvline(0.45, color="#666666", ls=":", lw=1.0, zorder=2)
ax.axvline(0.75, color="#222222", ls="--", lw=1.25, zorder=2)
ax.axhline(0.34, color="#888888", ls="-", lw=0.75, zorder=2)
ax.axhline(0.66, color="#888888", ls="-", lw=0.75, zorder=2)

# Clean in-region labels (no redundant region legend needed)
ax.text(0.225, 0.91, "EQUAL\n(safe default)", ha="center", va="center",
        fontsize=6.9, fontweight="bold", color="#444444", zorder=3)
ax.text(0.60, 0.14, "Hysteresis\n(0.45-0.75)", ha="center", va="center",
        fontsize=6.4, color="#444444", zorder=3)
ax.text(0.885, 0.945, "EFF envelope", ha="center", va="center",
        fontsize=6.9, fontweight="bold", color="#8A4B00", zorder=3)
ax.text(0.885, 0.50, "EQUAL\n(win-lim.)", ha="center", va="center",
        fontsize=6.6, fontweight="bold", color="#444444", zorder=3)
ax.text(0.885, 0.275, "BACKLOG\n(no SLA)", ha="center", va="center",
        fontsize=6.6, fontweight="bold", color="#004477", zorder=3)
ax.text(0.44, 0.02, r"$U_{\mathrm{lo}}$", ha="right", va="bottom", fontsize=6.5, color="#444444", zorder=3)
ax.text(0.74, 0.02, r"$U_{\mathrm{hi}}$", ha="right", va="bottom", fontsize=6.5, color="#111111", zorder=3)

# Distinct marker per operating point, referenced via external legend below plot
pts = [
    (0.22, 0.76, "o", "#444444", 36, "Jetson nominal"),
    (0.18, 0.50, "D", "#555555", 34, "Win-512 / ACK-lim."),
    (0.18, 0.17, "v", "#666666", 38, "Jetson spool"),
    (0.62, 0.50, "P", "#333333", 40, "Win-64 scarce"),
    (0.96, 0.86, "s", "#D55E00", 36, "3-tier drain"),
    (0.96, 0.79, "^", "#C0392B", 40, "Jetson scarce"),
    (0.79, 0.82, "X", "#E67E22", 42, "Jetson synth 79%"),
    (0.99, 0.72, "p", "#A04000", 42, "x86 gzip-9"),
    (0.94, 0.71, "*", "#7E5109", 56, "150s / 45s stall"),
    (0.84, 0.11, "h", "#0072B2", 44, "x86 CPU spool"),
]
for u, y, mk, col, sz, lbl in pts:
    ax.scatter([u], [y], c=col, marker=mk, s=sz,
               edgecolors="white", linewidths=0.55, zorder=5, label=lbl)

ax.set_xlim(0.0, 1.02)
ax.set_ylim(0.0, 1.0)
ax.set_yticks([0.17, 0.50, 0.83])
ax.set_yticklabels(["Decoupled\n(spool)", "Window-\nlimited", "ACK-coupled\n(open)"], fontsize=7.0)
oxy_axes(ax, xlabel=r"$U_{\mathrm{cpu}}$ (core utilization)", ylabel=r"Coupling $A$",
         x_pad=-0.16, y_pad=1.03, fontsize=7.6)
ax.legend(loc="upper center", bbox_to_anchor=(0.48, -0.22), ncol=2, frameon=True,
          facecolor="#FAFAFA", edgecolor="#CCCCCC", framealpha=0.95,
          fontsize=6.5, handletextpad=0.35, columnspacing=1.1, labelspacing=0.32,
          markerscale=0.95)
save(fig, "f13-phase.pdf")


# ---------------------------------------------------------------------------
# F4 & F5 - HIL epoch dynamics (revised n=10 scarce cell, mean +/- range)
# ---------------------------------------------------------------------------
REVEP = os.path.join(HILDATA, "revised-epoch")

def _rev_epochs(arm):
    files = sorted(glob.glob(os.path.join(REVEP, f"scarce-{arm}-r*.csv")))
    out = []
    for f in files:
        out.append(list(csv.DictReader(open(f))))
    return out

def _band(runs, col, n=None):
    if n is None:
        n = min(len(r) for r in runs) if runs else 0
    vals = np.array([[float(r[i][col] or 0) for i in range(n)] for r in runs])
    return vals.mean(axis=0), vals.min(axis=0), vals.max(axis=0)

def _s_band(runs, k, n=None):
    if n is None:
        n = min(len(r) for r in runs) if runs else 0
    arr = []
    for r in runs:
        row = []
        for i in range(n):
            o = float(r[i]["offered_" + k] or 0)
            e = float(r[i]["earned_" + k] or 0)
            row.append(e / o if o > 0 else 0.0)
        arr.append(row)
    vals = np.array(arr)
    return vals.mean(axis=0), vals.min(axis=0), vals.max(axis=0)

yl_runs = _rev_epochs("yield")
fq_runs = _rev_epochs("fair")
if yl_runs and fq_runs:
    n = min(min(len(r) for r in yl_runs), min(len(r) for r in fq_runs))
    xx = np.arange(1, n + 1)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(3.50, 3.05), sharex=True,
                                   gridspec_kw={"hspace": 0.38})
    for col, lbl, c in [("w_E", r"$w_E$", "#E69F00"),
                        ("w_T", r"$w_T$", "#0072B2"),
                        ("w_Q", r"$w_Q$", "#009E73")]:
        m, lo, hi = _band(yl_runs, col, n)
        ax1.plot(xx, m, "-", color=c, lw=1.4, label=lbl)
        ax1.fill_between(xx, lo, hi, color=c, alpha=0.16, lw=0)
    ax1.plot(xx, np.full(len(xx), 1.0 / 3.0), "--", color="#666666", lw=1.2, label="Equal (1/3)")
    ax1.set_ylim(-0.02, 1.05)
    oxy_axes(ax1, ylabel=None)
    ax1.set_ylabel(r"$w_k$ (weight)", fontsize=8.5, fontweight="bold")
    ax1.set_title("(a) Pre-allocator weights $w_k$", fontsize=9.0, pad=6)
    ax1.legend(loc="center right", bbox_to_anchor=(0.99, 0.56), ncol=2, frameon=False, fontsize=7.8, handlelength=1.4, columnspacing=0.7)

    for col, lbl, c in [("f_E", r"$f_E$", "#E69F00"),
                        ("f_T", r"$f_T$", "#0072B2"),
                        ("f_Q", r"$f_Q$", "#009E73")]:
        m, lo, hi = _band(yl_runs, col, n)
        ax2.plot(xx, m, "-", color=c, lw=1.4, label=lbl)
        ax2.fill_between(xx, lo, hi, color=c, alpha=0.16, lw=0)
    ax2.set_ylim(-0.01, 0.72)
    oxy_axes(ax2, xlabel="Epoch (500 ms)", ylabel=None, x_pad=-0.22, fontsize=8.5)
    ax2.set_ylabel(r"$f_k$ (core share)", fontsize=8.5, fontweight="bold")
    ax2.set_title("(b) Post-water-fill CPU shares $f_k$", fontsize=9.0, pad=6)
    h2, l2 = ax2.get_legend_handles_labels()
    h2.append(Patch(facecolor="#888888", alpha=0.24, label="Min-max range"))
    l2.append("Min-max range")
    ax2.legend(h2, l2, loc="upper left", ncol=2, frameon=False, fontsize=7.5, handlelength=1.3, columnspacing=0.8)
    save(fig, "f4-weights.pdf", tight=False)

    fig, ax = plt.subplots(figsize=(3.55, 2.08))
    m, lo, hi = _s_band(yl_runs, "Q", n)
    ax.plot(xx, m, "-", color="#009E73", lw=1.4, label=r"$s_Q$ (eff. ret.)")
    ax.fill_between(xx, lo, hi, color="#009E73", alpha=0.16, lw=0)
    m, lo, hi = _s_band(yl_runs, "T", n)
    ax.plot(xx, m, "-", color="#E69F00", lw=1.5, label=r"$s_T, s_E$ (eff. ret.)")
    ax.fill_between(xx, lo, hi, color="#E69F00", alpha=0.16, lw=0)
    m, lo, hi = _s_band(fq_runs, "T", n)
    ax.plot(xx, m, "--", color="#666666", lw=1.35, label=r"$s_T, s_E$ (equal split)")
    ax.fill_between(xx, lo, hi, color="#666666", alpha=0.10, lw=0)
    ax.set_ylim(-0.02, 1.08)
    oxy_axes(ax, xlabel="Epoch (500 ms)", ylabel=r"$s_k$ (ratio)", x_pad=-0.16, y_pad=1.03)
    ax.legend(loc="upper center", bbox_to_anchor=(0.56, 1.24), ncol=2, frameon=False,
              fontsize=6.6, handlelength=1.5, columnspacing=0.8)
    save(fig, "f5-share.pdf")


# ---------------------------------------------------------------------------
# F6 - 11 real ESP32 traces (Oxy axis tips)
# ---------------------------------------------------------------------------
rows = []
for f in glob.glob(os.path.join(G, "gate12-*.csv")):
    rows += list(csv.DictReader(open(f)))
by = collections.defaultdict(dict)
for r in rows:
    by[r["workload"]][r["policy"]] = float(r["X_tilde"])

w_sorted = sorted(by, key=lambda k: by[k]["quota_yield_coalesce"] - by[k]["fair_queue"])
short_names = [f"T{i + 1}" for i in range(len(w_sorted))]

fig, ax = plt.subplots(figsize=(3.55, 2.15))
y_pos = np.arange(len(w_sorted))
ax.axvline(0.0, color="#222222", lw=0.8)
ax.axvspan(-0.065, 0.0, color="#D55E00", alpha=0.07, zorder=0)

for p, lbl, c, mk in [
    ("fair_coalesce", "Semantic-only", "#0072B2", "o"),
    ("quota_yield", "Effective return", "#E69F00", "s"),
    ("quota_yield_coalesce", "Combined", "#009E73", "^"),
]:
    xs = [by[k][p] - by[k]["fair_queue"] for k in w_sorted]
    ax.scatter(xs, y_pos, s=24, c=c, marker=mk, label=lbl, zorder=3, edgecolors="white", linewidths=0.3)

ax.set_yticks(y_pos)
ax.set_yticklabels(short_names, fontsize=6.6)
ax.set_xlim(-0.065, 0.32)
oxy_axes(ax, xlabel=r"$\Delta\tilde{X}$ (ratio)", ylabel="Trace", x_pad=-0.15, y_pad=1.02)
ax.legend(loc="lower right", frameon=False, fontsize=6.2, handletextpad=0.2)
save(fig, "f6-traces.pdf")


# ---------------------------------------------------------------------------
# F7 - Confidence intervals + 3-run board scarce range (Oxy x-axis tip)
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(3.55, 2.1))
items = [
    ("Grid: semantic", 0.0964, 0.0687, 0.1241, True),
    ("Grid: combined", 0.2036, 0.1816, 0.2255, True),
    ("Grid: eff. ret. add-on", 0.1071, 0.0823, 0.1320, True),
    ("Scale (fixed): combined", 0.0779, 0.0614, 0.0944, True),
    ("Scale (fixed): add-on", 0.0229, 0.0030, 0.0427, True),
]
for i, (lab, m, lo, hi, is_ci) in enumerate(items):
    c = "#0072B2" if is_ci else "#D55E00"
    ls = "-" if is_ci else "--"
    mk = "o" if is_ci else "D"
    lbl = ("95% CI" if is_ci else "Range") if i == 0 else None
    ax.plot([lo, hi], [i, i], ls=ls, color=c, lw=1.7, label=lbl)
    ax.plot([lo, hi], [i, i], "|", color=c, ms=7, mew=1.3)
    ax.plot(m, i, marker=mk, color=c, ms=4.8)
    ax.text(hi + 0.006, i, f"{m:+.4f}", fontsize=6.4, va="center", color="#111111", fontweight="bold")

ax.set_yticks(range(len(items)))
ax.set_yticklabels([x[0] for x in items], fontsize=6.8)
ax.set_xlim(0.0, 0.275)
ax.set_ylim(-0.6, len(items) - 0.4)
oxy_axes(ax, xlabel=r"$\Delta\tilde{X}$ (ratio)", ylabel="Campaign", x_pad=-0.16, y_pad=1.03)
ax.legend(loc="upper center", bbox_to_anchor=(0.68, 1.15), ncol=2, frameon=False, fontsize=6.4)
save(fig, "f7-ci.pdf")


# ---------------------------------------------------------------------------
# F8 - Revised hardware campaigns (n=10): x86 gzip, Jetson scarce, nominal Q
# Exact 1:1 IEEE two-column width: figsize=(7.16, 2.30), all text >= 8.5 pt
# ---------------------------------------------------------------------------
def _load_rev(name):
    path = os.path.join(HILDATA, name)
    return [json.loads(l) for l in open(path) if l.strip()]

e4 = _load_rev("revised-e4.jsonl")
jt = _load_rev("revised-jetson.jsonl")

fig, (ax_l, ax_m, ax_r) = plt.subplots(1, 3, figsize=(7.16, 2.30),
                                        gridspec_kw={"width_ratios": [1.44, 0.94, 1.44],
                                                     "wspace": 0.25})
T975 = {2: 12.71, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447,
        8: 2.365, 9: 2.306, 10: 2.262}
e4_arms = [("fair", "Equal", "#B0B0B0"), ("yield", "Eff. ret.", OKABE[1]),
           ("yield_legacy", "Cumul.", OKABE[5]), ("eevdf", "EEVDF", OKABE[2]),
           ("wf2q", "WF$^2$Q", OKABE[3]), ("greedy", "Greedy", OKABE[0]),
           ("max_weight", "Max-wt", OKABE[4])]
by_e4 = collections.defaultdict(list)
for r in e4:
    if "batches" in r:
        by_e4[r["arm"]].append(r["batches"])
labs, means, errs, cols = [], [], [], []
for key, lab, c in e4_arms:
    v = by_e4.get(key, [])
    if not v:
        continue
    labs.append(lab)
    means.append(st.mean(v) / 1000.0)
    errs.append((T975.get(len(v), 1.96) * st.stdev(v) / (len(v) ** 0.5) / 1000.0) if len(v) > 1 else 0.0)
    cols.append(c)
x = np.arange(len(labs))
ax_l.bar(x, means, width=0.62, yerr=errs, color=cols, edgecolor="#222222", linewidth=0.5,
         error_kw={"elinewidth": 0.9, "capsize": 2.0})
for i, m in enumerate(means):
    ax_l.text(i, m + (errs[i] if errs[i] else 0) + 0.05, f"{m:.2f}",
              ha="center", va="bottom", fontsize=8.5, color="#111111")
ax_l.set_xticks(x)
ax_l.set_xticklabels(labs, rotation=28, ha="right", fontsize=8.5)
ax_l.set_xlim(-0.55, len(labs) - 0.45)
ax_l.set_ylim(0, max(means + errs) * 1.28)
ax_l.tick_params(axis="y", labelsize=8.5)
ax_l.set_title("(a) x86 gzip-9 ($n=10$)", fontsize=9.0, fontweight="bold", pad=16)
oxy_axes(ax_l, ylabel=r"Batches ($\times 10^3$)", y_pad=1.02, fontsize=8.5)

jscar = [r for r in jt if r.get("cell") == "scarce" and "acked" in r]
by_j = collections.defaultdict(list)
for r in jscar:
    by_j[r["arm"]].append(r["acked"])
j_arms = [("fair", "Equal", "#B0B0B0"), ("yield", "Eff. ret.", OKABE[1]),
          ("yield_legacy", "Cumul.", OKABE[5]), ("eevdf", "EEVDF", OKABE[2]),
          ("wf2q", "WF$^2$Q", OKABE[3])]
labs2, means2, errs2, cols2 = [], [], [], []
for key, lab, c in j_arms:
    v = by_j.get(key, [])
    if not v:
        continue
    labs2.append(lab)
    means2.append(st.mean(v))
    errs2.append((T975.get(len(v), 1.96) * st.stdev(v) / (len(v) ** 0.5)) if len(v) > 1 else 0.0)
    cols2.append(c)
x2 = np.arange(len(labs2))
ax_m.bar(x2, means2, width=0.62, yerr=errs2, color=cols2, edgecolor="#222222", linewidth=0.5,
         error_kw={"elinewidth": 0.9, "capsize": 2.0})
for i, m in enumerate(means2):
    ax_m.text(i, m + (errs2[i] if errs2[i] else 0) + 6, f"{m:.0f}",
              ha="center", va="bottom", fontsize=8.5, color="#111111")
ax_m.set_xticks(x2)
ax_m.set_xticklabels(labs2, rotation=28, ha="right", fontsize=8.5)
ax_m.set_xlim(-0.55, len(labs2) - 0.45)
ax_m.set_ylim(0, max(means2 + errs2) * 1.28)
ax_m.tick_params(axis="y", labelsize=8.5)
ax_m.set_title("(b) Jetson scarce ($n=10$)", fontsize=9.0, fontweight="bold", pad=16)
oxy_axes(ax_m, ylabel="Committed batches", y_pad=1.02, fontsize=8.5)

# (c) x86 gzip-9 late-query rate (%) across all 7 arms (n=10)
by_e4_late = collections.defaultdict(list)
for r in e4:
    tot = r.get("q_answered", 0) + r.get("q_late", 0)
    if tot > 0:
        by_e4_late[r["arm"]].append(100.0 * r["q_late"] / tot)
labs3, means3, errs3, cols3 = [], [], [], []
for key, lab, c in e4_arms:
    v = by_e4_late.get(key, [])
    if not v:
        continue
    labs3.append(lab)
    means3.append(st.mean(v))
    errs3.append((T975.get(len(v), 1.96) * st.stdev(v) / (len(v) ** 0.5)) if len(v) > 1 else 0.0)
    cols3.append(c)
x3 = np.arange(len(labs3))
ax_r.bar(x3, means3, width=0.62, yerr=errs3, color=cols3, edgecolor="#222222", linewidth=0.5,
         error_kw={"elinewidth": 0.9, "capsize": 2.0})
for i, m in enumerate(means3):
    ax_r.text(i, m + (errs3[i] if errs3[i] else 0) + 2.0, f"{m:.1f}",
              ha="center", va="bottom", fontsize=8.5, color="#111111")
ax_r.set_xticks(x3)
ax_r.set_xticklabels(labs3, rotation=28, ha="right", fontsize=8.5)
ax_r.set_xlim(-0.55, len(labs3) - 0.45)
ax_r.set_ylim(0, 100)
ax_r.set_yticks([0, 25, 50, 75, 100])
ax_r.tick_params(axis="y", labelsize=8.5)
ax_r.set_title("(c) x86 late queries ($n=10$)", fontsize=9.0, fontweight="bold", pad=16)
oxy_axes(ax_r, ylabel="Late queries (%)", y_pad=1.02, fontsize=8.5)

for ax in (ax_l, ax_m, ax_r):
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(direction="out", length=2.8, width=0.7)

fig.subplots_adjust(left=0.055, right=0.992, bottom=0.24, top=0.80)
png_path = os.path.join(OUT, "f8-hil.png")
fig.savefig(png_path, dpi=600, facecolor="white", transparent=False)
try:
    from PIL import Image
    im = Image.open(png_path)
    if im.mode != "RGB":
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[3] if len(im.split()) == 4 else None)
        bg.save(png_path, format="PNG", optimize=True)
except Exception:
    pass
fig.savefig(os.path.join(OUT, "f8-hil.pdf"), dpi=300)
plt.close(fig)


# ---------------------------------------------------------------------------
# F9 - 3x3 parameter cell heatmap (clean sequential colormap + Oxy tips)
# ---------------------------------------------------------------------------
rows = []
for f in glob.glob(os.path.join(M, "ci36", "*.csv")):
    rows += list(csv.DictReader(open(f)))
d = {(r["workload"], r["policy"]): float(r["X_tilde"]) for r in rows}
cells = {}
for (w, p), v in d.items():
    m = re.search(r"_r(\d+)_e(\d+)$", w)
    if not m or p != "quota_yield_coalesce":
        continue
    cells.setdefault((m.group(1), m.group(2)), []).append(v - d[(w, "fair_coalesce")])
rm = sorted({k[0] for k in cells}, key=int)
em = sorted({k[1] for k in cells}, key=int)
mat = np.array([[st.mean(cells[(r, e)]) for e in em] for r in rm])

fig, ax = plt.subplots(figsize=(3.55, 2.1))
im = ax.imshow(mat, cmap="YlOrRd", vmin=0.0, vmax=0.19, aspect="auto")
for i in range(len(rm)):
    for j in range(len(em)):
        val = mat[i, j]
        ax.text(j, i, f"{val:+.3f}", ha="center", va="center", fontsize=7.4,
                fontweight="bold",
                color="white" if val > 0.125 else "#111111")
ax.set_xticks(range(len(em)))
ax.set_xticklabels([f"{int(e)/100:g}x" for e in em], fontsize=7.2)
ax.set_yticks(range(len(rm)))
ax.set_yticklabels([f"{int(r)/100:g}x" for r in rm], fontsize=7.2)
oxy_axes(ax, xlabel=r"Egress ($\times$)", ylabel=r"Arrival rate ($\times$)", x_pad=-0.16, y_pad=1.03)
cb = fig.colorbar(im, ax=ax, shrink=0.88)
cb.ax.set_title(r"$\Delta\tilde{X}$", fontsize=7.2, fontweight="bold", pad=4)
save(fig, "f9-cellmap.pdf")


# ---------------------------------------------------------------------------
# F10, F11, F12 - extra figures (kept for reproduce.sh compatibility)
# ---------------------------------------------------------------------------
res = {}
for f in glob.glob(os.path.join(G, "gate13-*.csv")):
    h = re.search(r"-h([\d.]+)-", f).group(1)
    u = re.search(r"-u(\d+)-", f).group(1)
    by_w = collections.defaultdict(dict)
    for r in csv.DictReader(open(f)):
        by_w[r["workload"]][r["policy"]] = float(r["X_tilde"])
    for p in ["fair_coalesce", "quota_yield", "quota_yield_coalesce"]:
        ds_p = [by_w[w][p] - by_w[w]["fair_queue"] for w in by_w if "fair_queue" in by_w[w]]
        res.setdefault((h, u), {})[p] = st.mean(ds_p)
hs = sorted({k[0] for k in res}, key=float)
us = sorted({k[1] for k in res})
fig, ax = plt.subplots(figsize=(4.4, 2.5))
x = np.arange(len(hs) * len(us))
w = 0.25
for i, p in enumerate(["fair_coalesce", "quota_yield", "quota_yield_coalesce"]):
    ax.bar(x + (i - 1) * w, [res[(h, u)][p] for h in hs for u in us], w, label=p)
ax.set_xticks(x)
ax.set_xticklabels([f"H{h}/U{u}" for h in hs for u in us], rotation=45, ha="right", fontsize=6)
ax.set_ylabel(r"Mean $\Delta\tilde X$")
ax.legend(fontsize=6)
ax.set_title("Metric sensitivity: sign is stable across H and U")
save(fig, "f10-sensitivity.pdf")

rows_ci = []
for f in glob.glob(os.path.join(M, "ci36", "*.csv")):
    rows_ci += list(csv.DictReader(open(f)))
fig, ax = plt.subplots(figsize=(4.4, 2.5))
ps = ["fair_queue", "fair_coalesce", "quota_gapdrop_coalesce", "quota_yield_coalesce"]
x = np.arange(4)
drops = [st.mean(float(r["node_dropped"]) for r in rows_ci if r["policy"] == p) for p in ps]
ax.bar(x, drops, color="#0072B2")
ax.set_xticks(x)
ax.set_xticklabels(ps, rotation=20, ha="right", fontsize=6)
ax.set_ylabel("Mean node drops")
ax.set_title("Node-side drops by policy (36 instances)")
save(fig, "f11-drops.pdf")

fig, ax = plt.subplots(figsize=(4.4, 2.5))
for p, c in [("fair_queue", "#999999"), ("fair_coalesce", "#0072B2"),
             ("quota_gapdrop_coalesce", "#E69F00"), ("quota_yield_coalesce", "#009E73")]:
    v = [st.mean(float(r[k]) for r in rows_ci if r["policy"] == p) for k in ["latp99_T", "latp99_E", "latp99_Q"]]
    ax.plot(["T", "E", "Q"], v, "o-", label=p, color=c, lw=1.2, ms=3)
ax.set_yscale("log")
ax.set_ylabel("p99 latency [epochs]")
ax.legend(fontsize=6)
ax.set_title("Tail latency by class (36 instances)")
save(fig, "f12-latency.pdf")


# ---------------------------------------------------------------------------
# F14 - Hardware: CPU-saturated arm comparison + rho cost sweep (7.0 x 2.25 in)
# ---------------------------------------------------------------------------
def _jsonl(path):
    return [json.loads(l) for l in open(path)]

T975 = {2: 12.71, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571}
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 1.95), gridspec_kw={"wspace": 0.28})

a4 = _jsonl(os.path.join(HILDATA, "a4-cpu-bound.jsonl"))
by_a4 = collections.defaultdict(list)
for r in a4:
    by_a4[r["arm"]].append(r["samples"])
seq = [
    ("fair", "Equal weights", "#B0B0B0"),
    ("yield", "Effective return", OKABE[1]),
    ("edf", "EDF", OKABE[5]),
    ("strict_priority", "Fixed priority", OKABE[2]),
    ("greedy", "Greedy density", OKABE[0]),
    ("adaptive", "Cost-ratio selector", OKABE[3]),
    ("max_weight", "Max-weight", OKABE[4]),
]
means = [st.mean(by_a4[k]) / 1000.0 for k, _, _ in seq]
errs = [T975[len(by_a4[k])] * st.stdev(by_a4[k]) / (len(by_a4[k]) ** 0.5) / 1000.0 for k, _, _ in seq]
bars = ax1.barh(range(len(seq)), means, xerr=errs, color=[c for _, _, c in seq], height=0.62,
                edgecolor="#222222", linewidth=0.45, error_kw={"elinewidth": 0.9, "capsize": 2.2})
for y_i, (m_v, e_v) in enumerate(zip(means, errs)):
    ax1.text(m_v + e_v + 0.35, y_i, f"{m_v:.1f}k", va="center", ha="left", fontsize=6.6, fontweight="bold")

ax1.set_yticks(range(len(seq)))
ax1.set_yticklabels([lab for _, lab, _ in seq], fontsize=7.0)
ax1.set_xlim(22.0, 38.0)
oxy_axes(ax1, xlabel=r"Samples ($\times 10^3$)", ylabel="Policy", x_pad=-0.16, y_pad=1.03)
ax1.set_title("(a) CPU-saturated, 79% core ($n=6$)", fontsize=7.8, pad=12)

rho = _jsonl(os.path.join(HILDATA, "rho-sweep.jsonl"))
cells_rho = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rho:
    cells_rho[r["ce"] * 1000.0][r["arm"]].append(r["samples_per_s"])
xs_rho = sorted(cells_rho)
for arm, lbl, c, mk in [
    ("adaptive", "Cost-ratio selector", OKABE[3], "o"),
    ("max_weight", "Max-weight", OKABE[4], "s"),
    ("fair", "Equal weights", "#666666", "^"),
]:
    ys_rho = [st.mean(cells_rho[x][arm]) for x in xs_rho]
    ax2.plot(xs_rho, ys_rho, marker=mk, ms=4.0, lw=1.4, color=c, label=lbl)

ax2.axvline(6.0, color="#666666", lw=0.85, ls=":")
ax2.set_xscale("log")
ax2.set_yscale("log")
ax2.set_xticks([3, 6, 12, 25, 50])
ax2.set_xticklabels(["3", "6", "12", "25", "50"])
ax2.set_yticks([250, 500, 1000, 2000, 4000])
ax2.set_yticklabels(["250", "500", "1000", "2000", "4000"])
ax2.minorticks_off()
oxy_axes(ax2, xlabel=r"$c_E$ (ms, log scale)", ylabel="Throughput (samples/s, log scale)", x_pad=-0.16, y_pad=1.03)
ax2.set_title("(b) Egress-cost crossover sweep", fontsize=7.8, pad=12)
ax2.legend(loc="upper right", frameon=False, fontsize=6.6)
save(fig, "f14-hardware.pdf")


# ---------------------------------------------------------------------------
# F15 - Online FSM time-series trace (Jetson, saturated 20 s EQUAL->EFF->EQUAL)
# ---------------------------------------------------------------------------
fsm_csv = os.path.join(HILDATA, "fsm-sat-epoch", "fsm-r1.csv")
if os.path.exists(fsm_csv):
    frows = list(csv.DictReader(open(fsm_csv)))
    ep_x = np.array([int(r["epoch"]) * 0.5 for r in frows])
    u_arr = np.array([float(r.get("u_cpu") or 0) for r in frows])
    b_arr = np.array([float(r.get("b_frac") or 0) for r in frows])
    st_arr = [r.get("fsm_state", "EQUAL") for r in frows]
    ft_arr = np.array([float(r["f_T"]) for r in frows])
    fe_arr = np.array([float(r["f_E"]) for r in frows])
    fq_arr = np.array([float(r["f_Q"]) for r in frows])
    fsum_arr = ft_arr + fe_arr + fq_arr

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(3.95, 3.25), sharex=True,
                                   gridspec_kw={"hspace": 0.56})
    bg_col = {"EQUAL": "#ECECEC", "EFF": "#E69F00", "BACKLOG": "#0072B2"}
    bg_alp = {"EQUAL": 0.75, "EFF": 0.22, "BACKLOG": 0.18}
    i0 = 0
    while i0 < len(st_arr):
        i1 = i0 + 1
        while i1 < len(st_arr) and st_arr[i1] == st_arr[i0]:
            i1 += 1
        for ax in (ax1, ax2):
            ax.axvspan(ep_x[i0] - 0.25, ep_x[i1 - 1] + 0.25,
                       color=bg_col.get(st_arr[i0], "#ECECEC"),
                       alpha=bg_alp.get(st_arr[i0], 0.3), lw=0, zorder=0)
        if i1 - i0 >= 3:
            ax1.text(0.5 * (ep_x[i0] + ep_x[i1 - 1]), 1.15, st_arr[i0],
                     ha="center", va="center", fontsize=6.9, fontweight="bold",
                     color="#8A4B00" if st_arr[i0] == "EFF" else "#333333")
        i0 = i1

    ax1.plot(ep_x, u_arr, "-", color="#0072B2", lw=1.45, label=r"$U_{\mathrm{cpu}}$")
    ax1.plot(ep_x, b_arr, "--", color="#D55E00", lw=1.35, label="Blocked frac.")
    ax1.axhline(0.75, color="#333333", ls=":", lw=0.95)
    ax1.axhline(0.45, color="#777777", ls=":", lw=0.95)
    ax1.text(0.4, 0.78, r"$U_{\mathrm{hi}}=0.75$", fontsize=6.2, color="#222222", va="bottom")
    ax1.text(0.4, 0.48, r"$U_{\mathrm{lo}}=0.45$", fontsize=6.2, color="#555555", va="bottom")
    ax1.set_ylim(-0.03, 1.24)
    ax1.set_yticks([0.0, 0.5, 1.0])
    oxy_axes(ax1, ylabel=None)
    ax1.set_ylabel("Signal", fontsize=8.0, fontweight="bold")
    ax1.set_title("(a) FSM signals and active state", fontsize=8.2, pad=18)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.50, 1.00), ncol=2, frameon=False, fontsize=7.0, handlelength=1.4)

    ax2.plot(ep_x, ft_arr, "-", color="#0072B2", lw=1.35, label=r"$f_T$")
    ax2.plot(ep_x, fe_arr, "-", color="#E69F00", lw=1.35, label=r"$f_E$")
    ax2.plot(ep_x, fq_arr, "-", color="#009E73", lw=1.35, label=r"$f_Q$")
    ax2.plot(ep_x, fsum_arr, ":", color="#222222", lw=1.25, label=r"$\sum f_k$")
    ax2.axhline(0.90, color="#666666", ls="--", lw=0.8)
    ax2.text(0.4, 0.92, r"$P=0.90$", fontsize=6.2, color="#444444", va="bottom")
    ax2.set_ylim(-0.02, 1.08)
    ax2.set_yticks([0.0, 0.5, 1.0])
    oxy_axes(ax2, xlabel="Time (s)", ylabel=None, x_pad=-0.22)
    ax2.set_ylabel(r"$f_k$ (cores)", fontsize=8.0, fontweight="bold")
    ax2.set_title(r"(b) Post-water-fill CPU shares ($P=0.90$ cores)", fontsize=8.2, pad=18)
    ax2.legend(loc="lower center", bbox_to_anchor=(0.50, 1.00), ncol=4, frameon=False, fontsize=6.8, handlelength=1.1, columnspacing=0.7)
    save(fig, "f15-fsm-trace.pdf", tight=False)


# ---------------------------------------------------------------------------
# F16 - 150s Durability weight evolution (2 stacked panels: w_Q and w_E)
# Exact 1:1 IEEE single-column width: figsize=(3.45, 2.55), all text >= 8.5 pt
# ---------------------------------------------------------------------------
dur_w = os.path.join(HILDATA, "durability-epoch", "yield-r1.csv")
dur_l = os.path.join(HILDATA, "durability-epoch", "yield_legacy-r1.csv")
if os.path.exists(dur_w) and os.path.exists(dur_l):
    rw = list(csv.DictReader(open(dur_w)))
    rl = list(csv.DictReader(open(dur_l)))
    n_d = min(len(rw), len(rl))
    start_ep = 60  # trim cold-start transient (t < 30 s, including t=25 s legacy step)
    tx = np.arange(start_ep + 1, n_d + 1) * 0.5
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(3.45, 2.55), sharex=True,
                                   gridspec_kw={"hspace": 0.42})
    for ax in (ax1, ax2):
        ax.axvspan(100, 115, color="#FDEBD0", alpha=0.85, lw=0, zorder=0)
        ax.axvline(100, color="#D55E00", ls=":", lw=0.85, zorder=1)
        ax.axvline(115, color="#D55E00", ls=":", lw=0.85, zorder=1)
        ax.set_xlim(30, 150)
        ax.set_xticks([30, 60, 90, 120, 150])
        ax.tick_params(labelsize=8.5, direction="out", length=2.8, width=0.7)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)

    wq_win = [float(rw[i]["w_Q"]) for i in range(start_ep, n_d)]
    wq_leg = [float(rl[i]["w_Q"]) for i in range(start_ep, n_d)]
    l_win, = ax1.plot(tx, wq_win, "-", color="#009E73", lw=1.55, label="Windowed (EWMA)")
    l_leg, = ax1.plot(tx, wq_leg, "--", color="#D55E00", lw=1.40, label="Cumulative")
    ax1.text(107.5, 0.25, "15 s\nstall", ha="center", va="center",
             fontsize=8.5, fontweight="bold", color="#A04000", linespacing=1.05)
    ax1.set_ylim(0.0, 1.02)
    ax1.set_yticks([0.0, 0.5, 1.0])
    ax1.plot(1, 0, ">k", transform=ax1.transAxes, clip_on=False, ms=3.5)
    ax1.plot(0, 1, "^k", transform=ax1.transAxes, clip_on=False, ms=3.5)
    ax1.set_ylabel(r"$w_Q$", fontsize=9.0, fontweight="bold")
    ax1.set_title("(a) Query weight $w_Q$", fontsize=9.0, fontweight="bold", pad=5)

    we_win = [float(rw[i]["w_E"]) for i in range(start_ep, n_d)]
    we_leg = [float(rl[i]["w_E"]) for i in range(start_ep, n_d)]
    ax2.plot(tx, we_win, "-", color="#009E73", lw=1.55)
    ax2.plot(tx, we_leg, "--", color="#D55E00", lw=1.40)
    ax2.set_ylim(0.0, 0.50)
    ax2.set_yticks([0.0, 0.25, 0.50])
    ax2.plot(1, 0, ">k", transform=ax2.transAxes, clip_on=False, ms=3.5)
    ax2.plot(0, 1, "^k", transform=ax2.transAxes, clip_on=False, ms=3.5)
    ax2.set_ylabel(r"$w_E$", fontsize=9.0, fontweight="bold")
    ax2.set_xlabel("Time (s)", fontsize=9.0, fontweight="bold", labelpad=3)
    ax2.set_title("(b) Egress weight $w_E$", fontsize=9.0, fontweight="bold", pad=5)

    fig.legend(handles=[l_win, l_leg], loc="upper center", bbox_to_anchor=(0.54, 1.005),
               ncol=2, frameon=False, fontsize=8.5, handlelength=1.6, columnspacing=1.0)
    fig.subplots_adjust(left=0.19, right=0.97, bottom=0.16, top=0.83)
    fig.savefig(os.path.join(OUT, "f16-durability-w.pdf"), dpi=300)
    plt.close(fig)

print("figures:", sorted(os.listdir(OUT)))
