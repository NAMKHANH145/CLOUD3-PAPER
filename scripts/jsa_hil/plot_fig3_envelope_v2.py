#!/usr/bin/env python3
"""Generate publication-quality Fig. 3 (30-cell Batsim 4.2.1 / SimGrid 3.35 operating envelope):
  (a) EFF+AIMD (c_min=2) vs. pure EFF
  (b) EFF+AIMD (c_min=2) vs. Rate-Threshold AIMD (theta=0.15, c_min=1)
Marks statistically significant cells (two-sided paired sign-flip p < 0.05) with '*'."""
import json
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TH05_PATH = os.path.join(ROOT, "results_jsa_2026_12", "sim_v3", "th05_sim4_30cell_n10.json")
OLD_PATH = os.path.join(ROOT, "results_jsa_2026_12", "sim", "jsa_upgrade_sim4_30cell.json")
SIM4_PATH = TH05_PATH if os.path.exists(TH05_PATH) else OLD_PATH
OUT_PDF = os.path.join(ROOT, "paper", "figures", "f_envelope_heatmap.pdf")

d = json.load(open(SIM4_PATH))
cells = d["cells"]
is_th05 = ("vsEFF_pct" in cells[0])

regimes = ["0.48P", "0.65P", "0.80P", "0.92P", "1.05P"]
qs = [1.0, 0.9, 0.7, 0.5, 0.4, 0.3]

mat_a = np.zeros((len(regimes), len(qs)))
p_a = np.ones((len(regimes), len(qs)))
mat_b = np.zeros((len(regimes), len(qs)))
p_b = np.ones((len(regimes), len(qs)))

for c in cells:
    ri = regimes.index(c.get("regime", c.get("load")))
    qi = qs.index(c["q"])
    if is_th05:
        mat_a[ri, qi] = c["vsEFF_pct"]
        p_a[ri, qi] = c["p_ESLA_vs_EFF"]
        mat_b[ri, qi] = c["vsB8_pct"]
        p_b[ri, qi] = c["p_ESLA_vs_B8"]
    else:
        mat_a[ri, qi] = c["EA_vs_EFF_pct"]
        p_a[ri, qi] = c["p_EA_vs_EFF"]
        mat_b[ri, qi] = c["EA_vs_AIMD15_pct"]
        p_b[ri, qi] = c["p_EA_vs_AIMD15"]

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8.5,
    "axes.titlesize": 9.0,
    "axes.labelsize": 8.5,
})

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.6, 2.65), sharey=True, constrained_layout=True)

# Panel (a): EFF+SLA+AIMD vs EFF (range 0.00% to +6.55%)
norm_a = TwoSlopeNorm(vmin=-1.0, vcenter=0.0, vmax=6.5)
im1 = ax1.imshow(mat_a, cmap="RdYlGn", norm=norm_a, aspect="auto")
ax1.set_title(r"(a) ESLA vs. pure EFF")
ax1.set_xticks(range(len(qs)))
ax1.set_xticklabels([f"{q:.2f}" for q in qs])
ax1.set_yticks(range(len(regimes)))
ax1.set_yticklabels(regimes)
ax1.set_xlabel(r"Degraded-phase ACK probability $q$")
ax1.set_ylabel("Offered load regime")

for i in range(len(regimes)):
    for j in range(len(qs)):
        v = mat_a[i, j]
        star = "*" if p_a[i, j] < 0.05 else ""
        txt = f"{v:+.1f}%{star}" if abs(v) >= 0.05 else "0.0%"
        color = "white" if v > 4.2 or v < -1.4 else "black"
        ax1.text(j, i, txt, ha="center", va="center", fontsize=6.5, fontweight="bold" if star else "normal", color=color)

cb1 = fig.colorbar(im1, ax=ax1, fraction=0.046, pad=0.03)
cb1.set_label(r"$\Delta \tilde X$ (%)", fontsize=7.5)
cb1.ax.tick_params(labelsize=7.0)

# Panel (b): EFF+SLA+AIMD vs AIMD(theta=0.15, c_min=1) (range -0.71% to +19.99%)
norm_b = TwoSlopeNorm(vmin=-1.5, vcenter=0.0, vmax=20.0)
im2 = ax2.imshow(np.clip(mat_b, -1.5, 20.0), cmap="RdYlGn", norm=norm_b, aspect="auto")
ax2.set_title(r"(b) ESLA vs. AIMD ($\theta=0.15, c_{\min}=1$)")
ax2.set_xticks(range(len(qs)))
ax2.set_xticklabels([f"{q:.2f}" for q in qs])
ax2.set_xlabel(r"Degraded-phase ACK probability $q$")

for i in range(len(regimes)):
    for j in range(len(qs)):
        v = mat_b[i, j]
        star = "*" if p_b[i, j] < 0.05 else ""
        txt = f"{v:+.1f}%{star}" if abs(v) >= 0.05 else "0.0%"
        color = "white" if v > 13.0 or v < -1.4 else "black"
        ax2.text(j, i, txt, ha="center", va="center", fontsize=6.3, fontweight="bold" if star else "normal", color=color)

cb2 = fig.colorbar(im2, ax=ax2, fraction=0.046, pad=0.03)
cb2.set_label(r"$\Delta \tilde X$ (%)", fontsize=7.5)
cb2.ax.tick_params(labelsize=7.0)

fig.savefig(OUT_PDF, dpi=300, bbox_inches="tight")
print(f"Saved {OUT_PDF}")
