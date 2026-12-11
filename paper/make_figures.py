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
# F1 - Architecture & Closed-Loop ACK Data Path (7.0 x 1.85 in)
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.0, 1.65))
ax.axis("off")

nodes = [
    (0.015, 0.30, 0.17, 0.44, "#EDF4FA", "#0072B2",
     "Physical Nodes", "ESP32-S3, ESP32D,\nESP32-CAM\n(telemetry batches)"),
    (0.245, 0.30, 0.17, 0.44, "#F5F5F5", "#555555",
     "MQTT Broker", "TLS :8883 / :1886\nJetson forwarder\n(QoS 1 ingest)"),
    (0.475, 0.24, 0.25, 0.56, "#EBF7F2", "#009E73",
     "IoT Edge Gateway (Go)", "SQLite durable ledger\n500 ms epoch allocator\nT, E, Q, C, X classes"),
    (0.790, 0.30, 0.195, 0.44, "#FDF3E7", "#D55E00",
     "Cloud Backend", "Go ingest service\nTimescaleDB commit\npost-commit ACK"),
]

for x, y, w, h, fc, ec, title, body in nodes:
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.012,rounding_size=0.025",
        facecolor=fc, edgecolor=ec, linewidth=1.2
    )
    ax.add_patch(box)
    ax.text(x + w / 2, y + h - 0.08, title, ha="center", va="top",
            fontsize=7.6, fontweight="bold", color="#111111")
    ax.text(x + w / 2, y + h * 0.40, body, ha="center", va="center",
            fontsize=6.6, color="#222222", linespacing=1.25)

# Forward data arrows
for x1, x2, lbl in [
    (0.197, 0.233, "node/+"),
    (0.427, 0.463, "ingest"),
    (0.737, 0.778, "telemetry/+"),
]:
    ax.annotate("", xy=(x2, 0.52), xytext=(x1, 0.52),
                arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.35",
                                lw=1.3, color="#222222"))
    ax.text((x1 + x2) / 2, 0.57, lbl, ha="center", va="bottom", fontsize=5.6, color="#444444",
            bbox=dict(boxstyle="square,pad=0.05", facecolor="white", edgecolor="none", alpha=0.85))

# Closed-loop ACK feedback arrow (Backend -> Gateway)
ax.annotate("", xy=(0.60, 0.22), xytext=(0.885, 0.28),
            arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.35",
                            lw=1.2, ls="--", color="#D55E00",
                            connectionstyle="arc3,rad=-0.22"))
ax.text(0.745, 0.055, "terminal ACK (credits earned utility $E_T, E_E$)",
        ha="center", va="center", fontsize=6.5, color="#D55E00", fontweight="bold")

# Top banner of 5 classes
ax.text(0.50, 0.93,
        "Work classes:  T (telemetry ingest)  |  E (durable egress)  |  Q (synthetic query)  |  C (protected command)  |  X (coordination)",
        ha="center", va="center", fontsize=7.0, color="#222222",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#F8F9FA", edgecolor="#CCCCCC", lw=0.7))

ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
save(fig, "f1-architecture.pdf", tight=False)


# ---------------------------------------------------------------------------
# F2 - Operating Envelope (3 faceted panels across 59 holdout instances)
# ---------------------------------------------------------------------------
rows = list(csv.DictReader(open(os.path.join(G, "envelope-figure.csv"))))
fig, axes = plt.subplots(1, 3, figsize=(4.8, 1.85), sharey=True,
                         gridspec_kw={"width_ratios": [32, 16, 11], "wspace": 0.10})
panels = [
    ("gate11", "8-node (32)"),
    ("gate10", "Scale (16)"),
    ("gate12", "Real traces (11)"),
]
series = [
    ("delta_semantic", "Semantic-only", "#0072B2", "o"),
    ("delta_backlog", "Backlog-only", "#E69F00", "s"),
    ("delta_both", "Combined", "#009E73", "^"),
]

for ax, (src, ptitle) in zip(axes, panels):
    sub = [r for r in rows if r["source"] == src]
    xs = np.arange(1, len(sub) + 1)
    for col, label, color, marker in series:
        ys = [float(r[col]) for r in sub]
        ax.scatter(xs, ys, s=11, marker=marker, c=color, alpha=0.80,
                   edgecolors="none", label=label if src == "gate11" else None)
    ax.axhline(0.0, color="#222222", lw=0.75)
    ax.axhspan(-0.08, 0.0, color="#D55E00", alpha=0.07, zorder=0)
    ax.set_title(ptitle, fontsize=7.5, pad=4)
    ax.set_xlabel("Instance", fontsize=7.0)
    ax.set_xlim(0, len(sub) + 1)
    ax.set_ylim(-0.065, 0.36)

axes[0].set_ylabel(r"$\Delta\tilde{X}$ vs. fair queueing")
handles, labels = axes[0].get_legend_handles_labels()
fig.subplots_adjust(top=0.78)
fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.53, 1.00),
           ncol=3, frameon=False, handletextpad=0.3, columnspacing=0.9)
save(fig, "f2-envelope.pdf", tight=False)


# ---------------------------------------------------------------------------
# F3 - Ablation (8-node vs 1000/1600, sub-additive interaction)
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(3.5, 1.85))
labels_x = ["8-node holdout", "1000/1600-node"]
vals = {
    "Semantic-only": ([0.0721, 0.0525], "#0072B2"),
    "Backlog-only": ([0.1694, 0.0758], "#E69F00"),
    "Combined": ([0.1959, 0.0793], "#009E73"),
}
x = np.arange(2)
w = 0.24
for i, (k, (v, c)) in enumerate(vals.items()):
    bars = ax.bar(x + (i - 1) * w, v, w, label=k, color=c, edgecolor="#222222", linewidth=0.4)
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + 0.005, f"{h:.3f}",
                ha="center", va="bottom", fontsize=6.0)

for xi, inter, top in zip(x, [-0.0456, -0.0490], [0.228, 0.112]):
    ax.text(xi, top, f"interaction {inter:+.4f}", ha="center", va="bottom",
            fontsize=6.4, color="#D55E00", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="#FDF3E7", edgecolor="#D55E00", lw=0.6))

ax.set_xticks(x)
ax.set_xticklabels(labels_x)
ax.set_ylabel(r"Mean $\Delta\tilde{X}$ vs. fair queueing")
ax.set_ylim(0, 0.265)
ax.legend(loc="upper right", frameon=False, fontsize=6.4)
ax.set_title("Ablation: sub-additive mechanism interaction", pad=6)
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

# F4 - class weights
fig, ax = plt.subplots(figsize=(3.5, 1.75))
for rows_ep, label, ls, alpha in [(fq, "fair", "--", 0.65), (yl, "yield", "-", 0.95)]:
    xx = [int(r["epoch"]) for r in rows_ep]
    vals_ep = [[float(v) if _num(v) else 0.0 for v in r.values()] for r in rows_ep]
    for k, c, cname in [(0, "#0072B2", "T"), (1, "#E69F00", "E"), (2, "#009E73", "Q")]:
        ax.plot(xx, [v[25 + k] for v in vals_ep], ls, color=c, lw=1.2, alpha=alpha,
                label=f"$w_{cname}$ ({label})")
ax.set_xlabel("Epoch (500 ms)")
ax.set_ylabel("Class weight")
ax.set_ylim(-0.03, 1.05)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.28), ncol=3,
          frameon=False, fontsize=6.0, handlelength=1.6, columnspacing=0.8)
save(fig, "f4-weights.pdf")

# F5 - per-class service ratio
fig, ax = plt.subplots(figsize=(3.5, 1.75))
for rows_ep, label, ls, alpha in [(fq, "fair", "--", 0.65), (yl, "yield", "-", 0.95)]:
    xx = [int(r["epoch"]) for r in rows_ep]
    vals_ep = [[float(v) if _num(v) else 0.0 for v in r.values()] for r in rows_ep]
    for k, c, cname in [(0, "#0072B2", "T"), (1, "#E69F00", "E"), (2, "#009E73", "Q")]:
        s_arr = [v[16 + k] if v[16 + k] > 0 else 0 for v in vals_ep]
        e_arr = [v[19 + k] for v in vals_ep]
        ax.plot(xx, [e_arr[i] / s_arr[i] if s_arr[i] > 0 else 0 for i in range(len(rows_ep))],
                ls, color=c, lw=1.2, alpha=alpha, label=f"$s_{cname}$ ({label})")
ax.set_xlabel("Epoch (500 ms)")
ax.set_ylabel(r"Service ratio $s_k$")
ax.set_ylim(-0.03, 1.05)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.28), ncol=3,
          frameon=False, fontsize=6.0, handlelength=1.6, columnspacing=0.8)
save(fig, "f5-share.pdf")


# ---------------------------------------------------------------------------
# F6 - 11 real ESP32 traces (clean horizontal dot plot sorted by combined delta)
# ---------------------------------------------------------------------------
rows = []
for f in glob.glob(os.path.join(G, "gate12-*.csv")):
    rows += list(csv.DictReader(open(f)))
by = collections.defaultdict(dict)
for r in rows:
    by[r["workload"]][r["policy"]] = float(r["X_tilde"])

w_sorted = sorted(by, key=lambda k: by[k]["quota_yield_coalesce"] - by[k]["fair_queue"])
short_names = [f"Trace {i + 1}" for i in range(len(w_sorted))]

fig, ax = plt.subplots(figsize=(3.5, 2.0))
y_pos = np.arange(len(w_sorted))
ax.axvline(0.0, color="#222222", lw=0.8)
ax.axvspan(-0.075, 0.0, color="#D55E00", alpha=0.07, zorder=0)

for p, lbl, c, mk in [
    ("fair_coalesce", "Semantic-only", "#0072B2", "o"),
    ("quota_yield", "Backlog-only", "#E69F00", "s"),
    ("quota_yield_coalesce", "Combined", "#009E73", "^"),
]:
    xs = [by[k][p] - by[k]["fair_queue"] for k in w_sorted]
    ax.scatter(xs, y_pos, s=22, c=c, marker=mk, label=lbl, zorder=3, edgecolors="white", linewidths=0.3)

ax.set_yticks(y_pos)
ax.set_yticklabels(short_names, fontsize=6.5)
ax.set_xlabel(r"$\Delta\tilde{X}$ vs. fair queueing")
ax.set_xlim(-0.075, 0.34)
ax.legend(loc="upper center", bbox_to_anchor=(0.48, 1.17), ncol=3,
          frameon=False, fontsize=6.2, handletextpad=0.2, columnspacing=0.7)
ax.text(-0.068, 7.2, "uplink-bound\nlosses (3)", fontsize=6.0, color="#D55E00", va="center")
save(fig, "f6-traces.pdf")


# ---------------------------------------------------------------------------
# F7 - Confidence intervals + exact 3-run HIL H range (3.5 x 2.15 in)
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(3.6, 1.85))
items = [
    ("Semantic, 36-inst", 0.0964, 0.0687, 0.1241, True),
    ("Combined, 36-inst", 0.2020, 0.1800, 0.2240, True),
    ("Backlog add-on, 36-inst", 0.1056, 0.0808, 0.1305, True),
    ("Scale holdout (Gate 10)", 0.0171, 0.0020, 0.0322, True),
    ("Yield vs. fair HIL H (3-run range)", 0.1027, 0.0118, 0.2052, False),
]
for i, (lab, m, lo, hi, is_ci) in enumerate(items):
    c = "#0072B2" if is_ci else "#D55E00"
    ls = "-" if is_ci else "--"
    mk = "o" if is_ci else "D"
    ax.plot([lo, hi], [i, i], ls=ls, color=c, lw=1.6)
    ax.plot([lo, hi], [i, i], "|", color=c, ms=7, mew=1.3)
    ax.plot(m, i, marker=mk, color=c, ms=4.5)
    ax.text(hi + 0.006, i, f"{m:+.4f}", fontsize=6.5, va="center", color="#111111")

ax.axvline(0.0, color="#222222", lw=0.8)
ax.set_yticks(range(len(items)))
ax.set_yticklabels([x[0] for x in items], fontsize=6.6)
ax.set_xlim(-0.02, 0.275)
ax.set_ylim(-0.6, len(items) - 0.4)
ax.set_xlabel(r"$\Delta\tilde{X}$ (95% CI, or 3-run range for HIL H)")
ax.set_title("Frozen intervals and hardware paired range", pad=5)
save(fig, "f7-ci.pdf")


# ---------------------------------------------------------------------------
# F8 - HIL committed samples across plumbing and mechanism sweeps
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(3.5, 1.85))
sets = [
    ("Plumbing\n(nominal)", {"fair": 28706.7, "backlog": 29506.7}),
    ("Plumbing\n(scarce)", {"fair": 14586.7, "backlog": 22586.7}),
    ("Mechanism\n(nominal)", {"fair": 13867.0, "backlog": 13027.0, "yield": 19787.0}),
    ("Mechanism\n(scarce)", {"fair": 9547.0, "backlog": 22613.0, "yield": 14480.0}),
]
x = np.arange(len(sets))
w = 0.24
pols = [
    ("fair", "Equal split", "#0072B2"),
    ("backlog", "Approximation", "#E69F00"),
    ("yield", "Realised yield", "#009E73"),
]
for i, (p, lbl, c) in enumerate(pols):
    vals_b = [s[1].get(p, 0) / 1000.0 for s in sets]
    bars = ax.bar(x + (i - 1) * w, vals_b, w, label=lbl, color=c, edgecolor="#222222", linewidth=0.4)
    for b, v_raw in zip(bars, [s[1].get(p, 0) for s in sets]):
        if v_raw > 0:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.45,
                    f"{v_raw / 1000.0:.1f}k", ha="center", va="bottom", fontsize=5.6)

ax.set_xticks(x)
ax.set_xticklabels([s[0] for s in sets], fontsize=6.6)
ax.set_ylabel("Committed samples (thousands)")
ax.set_ylim(0, 38.5)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.00), frameon=False, fontsize=6.0, ncol=3, columnspacing=0.8, handletextpad=0.3)
ax.set_title("Hardware throughput under nominal vs. scarce CPU", pad=5)
save(fig, "f8-hil.pdf")


# ---------------------------------------------------------------------------
# F9 - 3x3 parameter cell heatmap (yield - semantic)
# ---------------------------------------------------------------------------
rows = []
for f in glob.glob(os.path.join(M, "ci36", "*.csv")):
    rows += list(csv.DictReader(open(f)))
d = {(r["workload"], r["policy"]): float(r["X_tilde"]) for r in rows}
cells = {}
for (w, p), v in d.items():
    m = re.search(r"_r(\d+)_e(\d+)$", w)
    if not m or p not in ("fair_coalesce", "quota_yield_coalesce"):
        continue
    cells.setdefault((m.group(1), m.group(2)), []).append(v - d[(w, "fair_coalesce")])
rm = sorted({k[0] for k in cells}, key=int)
em = sorted({k[1] for k in cells}, key=int)
mat = np.array([[st.mean(cells[(r, e)]) for e in em] for r in rm])

fig, ax = plt.subplots(figsize=(3.5, 1.85))
norm = TwoSlopeNorm(vmin=-0.02, vcenter=0.0, vmax=0.10)
im = ax.imshow(mat, cmap="RdBu_r", norm=norm, aspect="auto")
for i in range(len(rm)):
    for j in range(len(em)):
        val = mat[i, j]
        ax.text(j, i, f"{val:+.3f}", ha="center", va="center", fontsize=7.0,
                fontweight="bold" if val > 0.12 else "normal",
                color="white" if val > 0.13 else "black")
ax.set_xticks(range(len(em)))
ax.set_xticklabels([f"{int(e)/100:g}x" for e in em])
ax.set_yticks(range(len(rm)))
ax.set_yticklabels([f"{int(r)/100:g}x" for r in rm])
ax.set_xlabel("Egress volume multiplier")
ax.set_ylabel("Arrival rate multiplier")
ax.set_title("Backlog-specific gain per parameter cell", pad=5)
fig.colorbar(im, ax=ax, label=r"$\Delta\tilde{X}$", shrink=0.92)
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
    ("fair", "Equal weights", OKABE[7]),
    ("yield", "Realised yield", OKABE[1]),
    ("edf", "EDF", OKABE[5]),
    ("strict_priority", "Fixed priority", OKABE[2]),
    ("greedy", "Greedy density", OKABE[0]),
    ("adaptive", "Adaptive selector", OKABE[3]),
    ("max_weight", "Max-weight", OKABE[4]),
]
means = [st.mean(by_a4[k]) / 1000.0 for k, _, _ in seq]
errs = [T975[len(by_a4[k])] * st.stdev(by_a4[k]) / (len(by_a4[k]) ** 0.5) / 1000.0 for k, _, _ in seq]
bars = ax1.barh(range(len(seq)), means, xerr=errs, color=[c for _, _, c in seq], height=0.62,
                edgecolor="#222222", linewidth=0.4, error_kw={"elinewidth": 0.9, "capsize": 2.0})
for y_i, (m_v, e_v) in enumerate(zip(means, errs)):
    ax1.text(m_v + e_v + 0.35, y_i, f"{m_v:.1f}k", va="center", ha="left", fontsize=6.3)

ax1.set_yticks(range(len(seq)))
ax1.set_yticklabels([lab for _, lab, _ in seq], fontsize=6.8)
ax1.set_xlabel("Samples delivered (thousands)")
ax1.set_xlim(22.0, 37.5)
ax1.set_title("(a) CPU-saturated (79% of 1 core, $n=6$)")

rho = _jsonl(os.path.join(HILDATA, "rho-sweep.jsonl"))
cells_rho = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rho:
    cells_rho[r["ce"] * 1000.0][r["arm"]].append(r["samples_per_s"])
xs_rho = sorted(cells_rho)
for arm, lbl, c, mk in [
    ("adaptive", "Adaptive selector", OKABE[3], "o"),
    ("max_weight", "Max-weight", OKABE[4], "s"),
    ("fair", "Equal weights", OKABE[7], "^"),
]:
    ys_rho = [st.mean(cells_rho[x][arm]) for x in xs_rho]
    ax2.plot(xs_rho, ys_rho, marker=mk, ms=3.8, lw=1.3, color=c, label=lbl)

ax2.axvline(6.0, color="#666666", lw=0.8, ls=":")
ax2.text(6.6, 3000, "crossover\n~6 ms", fontsize=6.3, color="#444444", va="bottom")
ax2.set_xscale("log")
ax2.set_yscale("log")
ax2.set_xlabel("Egress cost $c_E$ (ms), declared and real")
ax2.set_ylabel("Samples per second")
ax2.set_title("(b) Declared and real egress-cost sweep")
ax2.legend(loc="lower left", frameon=False, fontsize=6.4)
save(fig, "f14-hardware.pdf")

print("figures:", sorted(os.listdir(OUT)))
