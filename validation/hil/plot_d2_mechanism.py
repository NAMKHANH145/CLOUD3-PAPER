#!/usr/bin/env python3
"""Plot Multi-Sink HIL (S2, K=4, q=0.40) 60s/60s phase-shift mechanism time-series.

Unified IEEEtran 1:1 style matching paper/make_figures.py:
  - Serif font (DejaVu Serif / STIX mathtext), 8.5-9 pt
  - Open axes (no top/right spines) with black Oxy triangle arrowheads
  - Okabe-Ito palette: E1=#D55E00 (vermilion), E2=#0072B2 (blue), Q=#009E73 (green, dashed)
  - 1:1 two-column physical size: figsize=(7.16, 2.40), DPI=300
"""
import argparse
import csv
import os
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt


def rolling_mean(arr, win):
    out = []
    s = 0.0
    for i, v in enumerate(arr):
        s += v
        if i >= win:
            s -= arr[i - win]
        out.append(s / min(i + 1, win))
    return out


def oxy_axes(ax, xlabel=None, ylabel=None, x_pad=-0.20, y_pad=1.03, fontsize=8.5):
    ax.plot(1, 0, ">k", transform=ax.transAxes, clip_on=False, ms=3.8)
    ax.plot(0, 1, "^k", transform=ax.transAxes, clip_on=False, ms=3.8)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(direction="out", length=2.8, width=0.7)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=fontsize, fontweight="bold", color="#111111")
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=fontsize, fontweight="bold", color="#111111")


def main():
    repo_root = os.environ.get(
        "CLOUD3_ROOT",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")),
    )
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--csv",
        default=os.path.join(repo_root, "results_jsa_2026_12", "hil", "hil1_core", "yield-r1.csv"),
    )
    ap.add_argument(
        "--out",
        default=os.path.join(repo_root, "paper", "figures", "f_d2_mechanism.pdf"),
    )
    ap.add_argument("--t-start", type=float, default=60.0)
    ap.add_argument("--t-end", type=float, default=300.0)
    args = ap.parse_args()

    all_rows = list(csv.DictReader(open(args.csv)))
    win_om = 20
    om1_win, om2_win = [], []
    for i in range(len(all_rows)):
        j = max(0, i - win_om)
        dw1 = float(all_rows[i]["e1_w_waste"]) - float(all_rows[j]["e1_w_waste"])
        da1 = float(all_rows[i]["e1_w_ack"]) - float(all_rows[j]["e1_w_ack"])
        om1_win.append(dw1 / (da1 + dw1) if (da1 + dw1) > 1e-9 else 0.0)
        dw2 = float(all_rows[i]["e2_w_waste"]) - float(all_rows[j]["e2_w_waste"])
        da2 = float(all_rows[i]["e2_w_ack"]) - float(all_rows[j]["e2_w_ack"])
        om2_win.append(dw2 / (da2 + dw2) if (da2 + dw2) > 1e-9 else 0.0)

    idx_pw = [i for i, r in enumerate(all_rows) if args.t_start <= float(r["t_s"]) <= args.t_end]
    rows = [all_rows[i] for i in idx_pw]
    om_e1 = [om1_win[i] for i in idx_pw]
    om_e2 = [om2_win[i] for i in idx_pw]

    t = [float(r["t_s"]) for r in rows]
    w_e1, w_e2, w_q = [], [], []
    for r in rows:
        a, b, c = float(r["w_E1"]), float(r["w_E2"]), float(r["w_Q"])
        s = a + b + c
        if s > 1e-12:
            w_e1.append(a / s)
            w_e2.append(b / s)
            w_q.append(c / s)
        else:
            w_e1.append(0.0); w_e2.append(0.0); w_q.append(0.0)

    f_e1 = [float(r["f_E1"]) for r in rows]
    f_e2 = [float(r["f_E2"]) for r in rows]
    f_q = [float(r["f_Q"]) for r in rows]
    f_e1_sm = rolling_mean(f_e1, 5)
    f_e2_sm = rolling_mean(f_e2, 5)
    f_q_sm = rolling_mean(f_q, 5)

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
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.fontsize": 8.5,
        "axes.titlesize": 9.0,
        "axes.titleweight": "bold",
    })

    C_E1 = "#D55E00"  # Okabe-Ito vermilion
    C_E2 = "#0072B2"  # Okabe-Ito blue
    C_Q  = "#009E73"  # Okabe-Ito bluish green

    fig, axes = plt.subplots(
        1, 3, figsize=(7.16, 2.35), sharex=True,
        gridspec_kw={"wspace": 0.36}
    )

    t0, t1 = args.t_start, args.t_end
    for ax in axes:
        for k in range(1, 5):
            a, b = k * 60.0, (k + 1) * 60.0
            if k % 2 == 0:
                ax.axvspan(a, b, color=C_E1, alpha=0.07, lw=0, zorder=0)
            else:
                ax.axvspan(a, b, color=C_E2, alpha=0.07, lw=0, zorder=0)
        ax.set_xlim(t0, t1)
        ax.set_xticks([60, 120, 180, 240, 300])

    # Panel (a): Normalized contended-class weight shares
    l1, = axes[0].plot(t, w_e1, color=C_E1, lw=1.35, label=r"$E_1$ (sink 1)")
    l2, = axes[0].plot(t, w_e2, color=C_E2, lw=1.35, label=r"$E_2$ (sink 2)")
    l3, = axes[0].plot(t, w_q,  color=C_Q,  lw=1.35, ls="--", label=r"$Q$ (queries)")
    axes[0].set_ylim(0.0, 0.72)
    axes[0].set_yticks([0.0, 0.2, 0.4, 0.6])
    axes[0].set_title(r"(a) Contended weight share", pad=8)
    oxy_axes(axes[0], xlabel="Elapsed time (s)", ylabel="Contended share")

    # Panel (b): Granted CPU f_k (5-epoch rolling mean bold + faint raw)
    axes[1].plot(t, f_e1, color=C_E1, lw=0.6, alpha=0.22)
    axes[1].plot(t, f_e2, color=C_E2, lw=0.6, alpha=0.22)
    axes[1].plot(t, f_q,  color=C_Q,  lw=0.6, alpha=0.22)
    axes[1].plot(t, f_e1_sm, color=C_E1, lw=1.40)
    axes[1].plot(t, f_e2_sm, color=C_E2, lw=1.40)
    axes[1].plot(t, f_q_sm,  color=C_Q,  lw=1.40, ls="--")
    axes[1].set_ylim(0.0, 0.58)
    axes[1].set_yticks([0.0, 0.2, 0.4])
    axes[1].set_title(r"(b) Granted CPU $f_k$ (2.5 s avg)", pad=8)
    oxy_axes(axes[1], xlabel="Elapsed time (s)", ylabel=r"Granted cores $f_k$")

    # Panel (c): 20-epoch rolling waste omega_{E_j}
    axes[2].plot(t, om_e1, color=C_E1, lw=1.35)
    axes[2].plot(t, om_e2, color=C_E2, lw=1.35)
    axes[2].set_ylim(0.0, 0.98)
    axes[2].set_yticks([0.0, 0.25, 0.50, 0.75])
    axes[2].set_title(r"(c) Windowed waste $\omega_{E_j}$", pad=8)
    oxy_axes(axes[2], xlabel="Elapsed time (s)", ylabel=r"Waste $\omega_{E_j}$")

    # Compact phase labels cleanly in top whitespace above curves
    for ax in axes:
        ylo, yhi = ax.get_ylim()
        y_txt = yhi - 0.03 * (yhi - ylo)
        for k in range(1, 5):
            mid = k * 60.0 + 30.0
            if k % 2 == 0:
                ax.text(mid, y_txt, r"$E_1$ deg.", ha="center", va="top", fontsize=7.8, color="#9A3E00", fontweight="bold")
            else:
                ax.text(mid, y_txt, r"$E_2$ deg.", ha="center", va="top", fontsize=7.8, color="#004C78", fontweight="bold")

    fig.legend(
        handles=[l1, l2, l3],
        loc="upper center",
        bbox_to_anchor=(0.51, 1.02),
        ncol=3,
        frameon=False,
        fontsize=8.5,
        handlelength=1.8,
        columnspacing=1.8,
    )
    fig.subplots_adjust(left=0.07, right=0.985, bottom=0.19, top=0.80, wspace=0.36)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    fig.savefig(args.out, dpi=300, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print("Saved:", args.out)


if __name__ == "__main__":
    main()
