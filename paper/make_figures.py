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
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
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
    "font.size": 8.0,
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "figure.dpi": 300,
    "axes.grid": True,
    "grid.alpha": 0.18,
    "grid.linestyle": "--",
    "grid.linewidth": 0.6,
    "axes.linewidth": 0.7,
    "axes.edgecolor": "#333333",
    "axes.labelsize": 8.0,
    "xtick.labelsize": 7.0,
    "ytick.labelsize": 7.0,
    "legend.fontsize": 6.8,
    "axes.titlesize": 8.2,
    "axes.titleweight": "bold",
    "axes.prop_cycle": plt.cycler(color=OKABE),
})


def _num(v):
    try:
        float(v)
        return True
    except (ValueError, TypeError):
        return False


def oxy_axes(ax, xlabel=None, ylabel=None, x_pad=-0.13, y_pad=1.03):
    """Add math-style Oxy arrowheads and place axis units at the tips."""
    ax.plot(1, 0, ">k", transform=ax.transAxes, clip_on=False, ms=3.5)
    ax.plot(0, 1, "^k", transform=ax.transAxes, clip_on=False, ms=3.5)
    if ylabel:
        ax.set_ylabel("")
        ax.text(0.02, y_pad, ylabel, transform=ax.transAxes,
                ha="left", va="bottom", fontsize=7.2, fontweight="bold", color="#111111")
    if xlabel:
        ax.set_xlabel("")
        ax.text(1.0, x_pad, xlabel, transform=ax.transAxes,
                ha="right", va="top", fontsize=7.2, fontweight="bold", color="#111111")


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
# F1 - Clean Centered 3-Tier Architecture + Self-Loop Q + Closed-Loop ACK
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.0, 2.05))
ax.axis("off")

nodes = [
    (0.02, 0.27, 0.20, 0.44, "#EDF4FA", "#0072B2",
     "Sensor Nodes", "3x ESP32 Boards\nTLS MQTT Telemetry"),
    (0.34, 0.22, 0.32, 0.54, "#EBF7F2", "#009E73",
     "Edge Gateway (Jetson Nano)", "SQLite WAL Durable Ledger\nEffective-Return Scheduler (500 ms)\nShares CPU across T, E, Q"),
    (0.78, 0.27, 0.20, 0.44, "#FDF3E7", "#D55E00",
     "Cloud Backend", "Ingest Service & TSDB\nDurable Commit + ACK"),
]

for x, y, w, h, fc, ec, title, body in nodes:
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.014,rounding_size=0.028",
        facecolor=fc, edgecolor=ec, linewidth=1.4
    )
    ax.add_patch(box)
    ax.text(x + w / 2, y + h - 0.06, title, ha="center", va="top",
            fontsize=8.2, fontweight="bold", color="#111111")
    ax.text(x + w / 2, y + h * 0.38, body, ha="center", va="center",
            fontsize=7.2, color="#222222", linespacing=1.35)

# Spacious forward arrows with zero border overlap
for x1, x2, lbl in [
    (0.240, 0.320, "Ingest (T)"),
    (0.680, 0.760, "Egress (E)"),
]:
    ax.annotate("", xy=(x2, 0.49), xytext=(x1, 0.49),
                arrowprops=dict(arrowstyle="-|>,head_width=0.26,head_length=0.42",
                                lw=1.6, color="#222222"))
    ax.text((x1 + x2) / 2, 0.545, lbl, ha="center", va="bottom",
            fontsize=7.2, fontweight="bold", color="#222222")

# Self-loop curved arrow for Local Queries (Q) cycling back into Edge Gateway
ax.annotate("", xy=(0.56, 0.78), xytext=(0.44, 0.78),
            arrowprops=dict(arrowstyle="-|>,head_width=0.24,head_length=0.38",
                            lw=1.4, color="#0072B2",
                            connectionstyle="arc3,rad=-0.55"))
ax.text(0.50, 0.965, "Local deadline queries (Q)", ha="center", va="center",
        fontsize=7.3, color="#0072B2", fontweight="bold")

# Closed-loop Terminal ACK arrow (Cloud -> Gateway) cleanly above its text
ax.annotate("", xy=(0.50, 0.195), xytext=(0.88, 0.245),
            arrowprops=dict(arrowstyle="-|>,head_width=0.26,head_length=0.42",
                            lw=1.5, ls="--", color="#D55E00",
                            connectionstyle="arc3,rad=-0.16"))
ax.text(0.69, 0.045, "Terminal ACK (credits earned utility $E_E$)",
        ha="center", va="center", fontsize=7.3, color="#D55E00", fontweight="bold")

ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
save(fig, "f1-architecture.pdf", tight=False)


# ---------------------------------------------------------------------------
# F2 - Operating Envelope (Full-width 2-column, 3 spacious panels with Oxy tips)
# ---------------------------------------------------------------------------
rows = list(csv.DictReader(open(os.path.join(G, "envelope-figure.csv"))))
fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.15), sharey=True,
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
    sub = [r for r in rows if r["source"] == src]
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
fig.subplots_adjust(top=0.76, bottom=0.20, left=0.07, right=0.98)
fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.52, 0.99),
           ncol=3, frameon=False, fontsize=7.2, handletextpad=0.3, columnspacing=1.2)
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
ax.set_ylim(0.03, 0.228)
oxy_axes(ax, ylabel=r"Mean $\Delta\tilde{X}$ (ratio)", y_pad=1.03)
ax.legend(loc="upper right", frameon=False, fontsize=6.4, handletextpad=0.3)
save(fig, "f3-ablation.pdf")


# ---------------------------------------------------------------------------
# F13 - Synthetic phase diagram (kept for reproduce.sh compatibility)
# ---------------------------------------------------------------------------
rows = list(csv.DictReader(open(os.path.join(G, "synth-coupled-grid.csv"))))
us = sorted(set(float(r["U"]) for r in rows))
ds = sorted(set(float(r["D"]) for r in rows))
z = np.zeros((len(ds), len(us)))
for r in rows:
    z[ds.index(float(r["D"])), us.index(float(r["U"]))] = 100.0 * float(r["delta"])
fig, ax = plt.subplots(figsize=(4.2, 2.7))
lim = max(abs(z).max(), 0.1)
im = ax.imshow(z, origin="lower", aspect="auto", cmap="RdBu", vmin=-lim, vmax=lim,
               extent=[min(us), max(us), min(ds), max(ds)])
ax.set_xticks(us)
ax.set_yticks(ds)
ax.set_xlabel(r"Egress headroom $U = B/(b\lambda_T)$")
ax.set_ylabel(r"Telemetry deadline $D$ (epochs)")
for i, d in enumerate(ds):
    for j, u in enumerate(us):
        ax.text(u, d, f"{z[i, j]:+.1f}", ha="center", va="center", fontsize=6.2,
                color="white" if abs(z[i, j]) > 0.7 * lim else "black")
ax.set_title("Synthetic phase diagram: yield minus fair (pp)")
fig.colorbar(im, ax=ax, label="Delta (pp)")
save(fig, "f13-phase.pdf")


# ---------------------------------------------------------------------------
# F4 & F5 - HIL epoch dynamics (weights and per-class service ratios)
# ---------------------------------------------------------------------------
def load_epoch(cfg, pol, rnd=1):
    return list(csv.DictReader(open(os.path.join(H, f"epoch-mech-{cfg}-{pol}-{rnd}.csv"))))

fq = load_epoch("H", "fair")
yl = load_epoch("H", "yield")

# F4 - class weights (4 distinct visible lines, large crisp legend, Oxy tips)
fig, ax = plt.subplots(figsize=(3.55, 2.08))
xx = [int(r["epoch"]) for r in yl]
vals_yl = [[float(v) if _num(v) else 0.0 for v in r.values()] for r in yl]
vals_fq = [[float(v) if _num(v) else 0.0 for v in r.values()] for r in fq]
ax.plot(xx, [v[26] for v in vals_yl], "-", color="#E69F00", lw=1.5, label=r"$w_E$ (eff. ret.)")
ax.plot(xx, [v[25] for v in vals_yl], "-", color="#0072B2", lw=1.5, label=r"$w_T$ (eff. ret.)")
ax.plot(xx, [v[27] for v in vals_yl], "-", color="#009E73", lw=1.5, label=r"$w_Q$ (eff. ret.)")
ax.plot(xx, [v[25] for v in vals_fq], "--", color="#666666", lw=1.35, label="Equal split (1/3)")
ax.set_ylim(-0.02, 0.76)
oxy_axes(ax, xlabel="Epoch (500 ms)", ylabel=r"$w_k$ (fraction)", x_pad=-0.16, y_pad=1.03)
ax.legend(loc="upper center", bbox_to_anchor=(0.56, 1.25), ncol=2, frameon=False,
          fontsize=6.8, handlelength=1.6, columnspacing=0.9)
save(fig, "f4-weights.pdf")

# F5 - per-class service ratio (distinct visible curves only, large crisp legend)
fig, ax = plt.subplots(figsize=(3.55, 2.08))
def _s_series(rows_ep, vals_ep, k):
    s_arr = [v[16 + k] if v[16 + k] > 0 else 0 for v in vals_ep]
    e_arr = [v[19 + k] for v in vals_ep]
    return [e_arr[i] / s_arr[i] if s_arr[i] > 0 else 0 for i in range(len(rows_ep))]

ax.plot(xx, _s_series(yl, vals_yl, 2), "-", color="#009E73", lw=1.5, label=r"$s_Q$ (both)")
ax.plot(xx, _s_series(yl, vals_yl, 1), "-", color="#E69F00", lw=1.6, label=r"$s_T, s_E$ (eff. ret.)")
ax.plot(xx, _s_series(fq, vals_fq, 1), "--", color="#666666", lw=1.45, label=r"$s_T, s_E$ (equal split)")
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
    ("Grid: combined", 0.2020, 0.1800, 0.2240, True),
    ("Grid: eff. ret. add-on", 0.1056, 0.0808, 0.1305, True),
    ("Scale: eff. ret. add-on", 0.0171, 0.0020, 0.0322, True),
    ("Board (scarce)", 0.1027, 0.0118, 0.2052, False),
]
for i, (lab, m, lo, hi, is_ci) in enumerate(items):
    c = "#0072B2" if is_ci else "#D55E00"
    ls = "-" if is_ci else "--"
    mk = "o" if is_ci else "D"
    lbl = ("95% CI" if is_ci else "3-run range") if i in (0, 4) else None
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
# F8 - Hardware committed volume: two clean panels (samples vs DB rows)
# ---------------------------------------------------------------------------
fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(3.55, 2.08),
                                 gridspec_kw={"width_ratios": [1.0, 1.25], "wspace": 0.34})
dp_sets = [
    ("Nominal", {"fair": 28706.7, "backlog": 29506.7}),
    ("Scarce", {"fair": 14586.7, "backlog": 22586.7}),
]
mech_sets = [
    ("Nominal", {"fair": 13867.0, "backlog": 13027.0, "yield": 19787.0}),
    ("Scarce", {"fair": 9547.0, "backlog": 22613.0, "yield": 14480.0}),
]
pols_l = [("fair", "Equal split", "#0072B2"), ("backlog", "Demand-prop.", "#E69F00")]
pols_r = [
    ("fair", "Equal split", "#0072B2"),
    ("backlog", "Demand-prop.", "#E69F00"),
    ("yield", "Effective return", "#009E73"),
]

xl = np.arange(len(dp_sets))
wl = 0.34
for i, (p, lbl, c) in enumerate(pols_l):
    vals_b = [s[1][p] / 1000.0 for s in dp_sets]
    bars = ax_l.bar(xl + (i - 0.5) * wl, vals_b, wl, color=c, edgecolor="#222222", linewidth=0.45)
    for b in bars:
        ax_l.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.6,
                  f"{b.get_height():.1f}", ha="center", va="bottom", fontsize=5.5, fontweight="bold")
ax_l.set_xticks(xl)
ax_l.set_xticklabels([s[0] for s in dp_sets], fontsize=6.6)
ax_l.set_ylim(0, 36.0)
ax_l.set_title("(a) Data-path", fontsize=7.2, pad=16)
oxy_axes(ax_l, ylabel=r"Samples ($\times 10^3$)", y_pad=1.02)

xr = np.arange(len(mech_sets))
wr = 0.25
for i, (p, lbl, c) in enumerate(pols_r):
    vals_b = [s[1][p] / 1000.0 for s in mech_sets]
    bars = ax_r.bar(xr + (i - 1) * wr, vals_b, wr, label=lbl, color=c, edgecolor="#222222", linewidth=0.45)
    for b in bars:
        ax_r.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.5,
                  f"{b.get_height():.1f}", ha="center", va="bottom", fontsize=5.4, fontweight="bold")
ax_r.set_xticks(xr)
ax_r.set_xticklabels([s[0] for s in mech_sets], fontsize=6.6)
ax_r.set_ylim(0, 28.5)
ax_r.set_title("(b) Mechanism", fontsize=7.2, pad=16)
oxy_axes(ax_r, ylabel=r"DB rows ($\times 10^3$)", y_pad=1.02)

handles, labels = ax_r.get_legend_handles_labels()
fig.subplots_adjust(top=0.71, bottom=0.14, left=0.12, right=0.98)
fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.53, 0.995),
           ncol=3, frameon=False, fontsize=6.0, handletextpad=0.25, columnspacing=0.7)
save(fig, "f8-hil.pdf", tight=False)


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
oxy_axes(ax2, xlabel=r"$c_E$ (ms)", ylabel="Throughput (samples/s)", x_pad=-0.16, y_pad=1.03)
ax2.set_title("(b) Egress-cost crossover sweep", fontsize=7.8, pad=12)
ax2.legend(loc="upper right", frameon=False, fontsize=6.6)
save(fig, "f14-hardware.pdf")

print("figures:", sorted(os.listdir(OUT)))
