#!/usr/bin/env python3
"""Regenerate Fig. 1 (f1-architecture.pdf) synchronized with Table III (HEAD v2)."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_PDF = os.path.join(ROOT, "paper", "figures", "f1-architecture.pdf")

plt.rcParams.update({"font.family": "serif"})

fig, ax = plt.subplots(figsize=(9.4, 2.85))
ax.set_xlim(0, 11.2)
ax.set_ylim(0, 3.30)
ax.axis("off")

def box(x, y, w, h, fc, ec, lw=1.6):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.14",
                       facecolor=fc, edgecolor=ec, linewidth=lw, zorder=2)
    ax.add_patch(p)

# Left box: Telemetry & Query Sources
box(0.12, 0.58, 3.65, 2.55, "#edf5fc", "#1a6fb5")
ax.text(1.945, 2.93, "Telemetry & Query Sources", ha="center", va="center",
        fontsize=9.0, fontweight="bold", color="#0e2a47")
ax.plot([0.28, 3.61], [2.74, 2.74], color="#7fb3d5", lw=1.0, zorder=3)
lines_l = [
    ("• lg-x86 synth. load (isolated TLS :8884)", "#111111", 2.50),
    ("   — HIL-1..5, 7, 8, QShift, NonCache,", "#222222", 2.25),
    ("      Outage-Drain., Storage-Iso.", "#222222", 2.02),
    ("• 3× Live ESP32 (LAN :1886 / TLS :8883)", "#111111", 1.72),
    ("   — HIL-6", "#222222", 1.49),
    ("• 1× ESP32-S3 trace (offline sim)", "#111111", 1.22),
    ("• Local queries Q (40 Hz, 200 ms SLA,", "#145a96", 0.96),
    ("   multi-sink analytics)", "#145a96", 0.73),
]
for txt, col, yy in lines_l:
    ax.text(0.24, yy, txt, ha="left", va="center", fontsize=7.3, color=col, zorder=3)

# Middle box: Edge Gateway
box(4.68, 0.58, 2.74, 2.55, "#e8f8f0", "#118a5c")
ax.text(6.05, 2.94, "Edge Gateway", ha="center", va="center",
        fontsize=9.0, fontweight="bold", color="#0a2e1f")
ax.text(6.05, 2.69, "Jetson Nano, 1.479 GHz", ha="center", va="center",
        fontsize=8.3, fontweight="bold", color="#0c7a50")
ax.plot([4.84, 7.26], [2.52, 2.52], color="#76c7a7", lw=1.0, zorder=3)
lines_m = [
    ("Mosquitto 1.4.15 (core 1)", 2.26, "normal"),
    ("SQLite WAL Ledger (gap=0)", 1.93, "normal"),
    ("500 ms ESLA Scheduler", 1.58, "bold"),
    ("SLA Guard, Hysteresis, Deadline", 1.30, "normal"),
    ("(T, E1, E2, Q)", 0.94, "normal"),
]
for txt, yy, fw in lines_m:
    ax.text(6.05, yy, txt, ha="center", va="center", fontsize=7.0,
            fontweight=fw, color="#111111", zorder=3)

# Right boxes: Egress Sink E1 & E2
box(8.78, 2.00, 2.28, 1.13, "#fdf1e3", "#d46a10")
ax.text(9.92, 2.93, "Egress Sink E1", ha="center", va="center",
        fontsize=8.8, fontweight="bold", color="#3a1c00")
ax.plot([8.94, 10.90], [2.74, 2.74], color="#ebb17e", lw=1.0, zorder=3)
ax.text(9.92, 2.50, "PostgreSQL 16.16 /", ha="center", va="center", fontsize=7.8, color="#111111")
ax.text(9.92, 2.24, "TimescaleDB 2.32.1", ha="center", va="center", fontsize=7.8, color="#111111")

box(8.78, 0.58, 2.28, 1.13, "#fdf1e3", "#d46a10")
ax.text(9.92, 1.51, "Egress Sink E2", ha="center", va="center",
        fontsize=8.8, fontweight="bold", color="#3a1c00")
ax.plot([8.94, 10.90], [1.32, 1.32], color="#ebb17e", lw=1.0, zorder=3)
ax.text(9.92, 1.08, "PostgreSQL 16.16 /", ha="center", va="center", fontsize=7.8, color="#111111")
ax.text(9.92, 0.82, "TimescaleDB 2.32.1", ha="center", va="center", fontsize=7.8, color="#111111")

# Dashed connector between E1 and E2
ax.plot([9.92, 9.92], [1.71, 2.00], color="#d46a10", lw=1.2, ls="--", zorder=1)

# Arrow: Sources -> Gateway
ax.add_patch(FancyArrowPatch((3.84, 1.85), (4.60, 1.85),
                             arrowstyle="-|>,head_length=5,head_width=3",
                             color="#111111", lw=1.5, zorder=3))
ax.text(4.22, 2.15, "Ingest\n(T)", ha="center", va="center", fontsize=7.8, fontweight="bold")

# Arrows: Gateway -> E1 / E2
ax.add_patch(FancyArrowPatch((7.50, 2.50), (8.70, 2.50),
                             arrowstyle="-|>,head_length=5,head_width=3",
                             color="#111111", lw=1.5, zorder=3))
ax.text(8.10, 2.82, "E1\n(TLS :18883)", ha="center", va="center", fontsize=7.5, fontweight="bold")

ax.add_patch(FancyArrowPatch((7.50, 1.15), (8.70, 1.15),
                             arrowstyle="-|>,head_length=5,head_width=3",
                             color="#111111", lw=1.5, zorder=3))
ax.text(8.10, 1.47, "E2\n(TLS :18883)", ha="center", va="center", fontsize=7.5, fontweight="bold")

# Feedback dashed arrow from Sinks back to Gateway
ax.plot([9.92, 9.92, 6.05], [0.58, 0.25, 0.25], color="#d46a10", lw=1.6, ls="--", zorder=1)
ax.add_patch(FancyArrowPatch((6.05, 0.25), (6.05, 0.53),
                             arrowstyle="-|>,head_length=5,head_width=3",
                             color="#d46a10", lw=1.6, ls="--", zorder=3))
ax.text(8.00, 0.08, "Terminal ACK / Backend NACK (q) / tc netem",
        ha="center", va="center", fontsize=8.0, fontweight="bold", color="#a64b00")

fig.savefig(OUT_PDF, dpi=300, bbox_inches="tight", pad_inches=0.04)
plt.close(fig)
print(f"Saved {OUT_PDF}")
