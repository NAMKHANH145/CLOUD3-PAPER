#!/usr/bin/env python3
"""Regenerate Fig. 2 (f_d2_mechanism.pdf) from clean v3 ESLA trace (HIL-1 r1)
and Fig. 3 (f_outage_recovery.pdf) from 20-min Outage-Drainage v3 trace."""
import csv
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HIL_V3 = os.path.join(ROOT, "results_jsa_2026_12", "hil_v3")
OUT_DIR = os.path.join(ROOT, "paper", "figures")

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8.0,
    "axes.titlesize": 8.5,
    "axes.labelsize": 8.0,
    "legend.fontsize": 7.0,
})


def rolling(arr, win):
    arr = np.asarray(arr, dtype=float)
    out = np.empty_like(arr)
    for i in range(len(arr)):
        lo = max(0, i - win + 1)
        out[i] = arr[lo:i + 1].mean()
    return out


def make_fig2():
    p = os.path.join(HIL_V3, "hil1_n10", "esla-r1.csv")
    with open(p) as f:
        all_rows = list(csv.DictReader(f))
    win = 10
    t_l, w1_l, w2_l, wq_l, f1_l, f2_l, fq_l, om1_l, om2_l, mq_l = [], [], [], [], [], [], [], [], [], []
    e1_wa = np.array([float(r["e1_w_ack"]) for r in all_rows])
    e1_ww = np.array([float(r["e1_w_waste"]) for r in all_rows])
    e2_wa = np.array([float(r["e2_w_ack"]) for r in all_rows])
    e2_ww = np.array([float(r["e2_w_waste"]) for r in all_rows])
    for i, r in enumerate(all_rows):
        ti = float(r["t_s"])
        if ti < 60.0 or ti > 300.0:
            continue
        lo = max(0, i - win)
        d1a, d1w = e1_wa[i] - e1_wa[lo], e1_ww[i] - e1_ww[lo]
        d2a, d2w = e2_wa[i] - e2_wa[lo], e2_ww[i] - e2_ww[lo]
        t_l.append(ti)
        w1_l.append(float(r["w_E1"]))
        w2_l.append(float(r["w_E2"]))
        wq_l.append(float(r["w_Q"]))
        f1_l.append(float(r["f_E1"]))
        f2_l.append(float(r["f_E2"]))
        fq_l.append(float(r["f_Q"]))
        om1_l.append(d1w / (d1a + d1w) if (d1a + d1w) > 1e-9 else 0.0)
        om2_l.append(d2w / (d2a + d2w) if (d2a + d2w) > 1e-9 else 0.0)
        mq_l.append(float(r.get("sla_q_mult", 1.0)))
    t = np.array(t_l)
    w1, w2, wq = np.array(w1_l), np.array(w2_l), np.array(wq_l)
    ws = w1 + w2 + wq + 1e-12
    f1 = rolling(f1_l, 5)
    f2 = rolling(f2_l, 5)
    fq = rolling(fq_l, 5)
    om1 = np.array(om1_l)
    om2 = np.array(om2_l)

    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.25), sharex=True, constrained_layout=True)
    for ax in axes:
        for lo, hi, col in [(60, 120, "#fdebd0"), (120, 180, "#fadbd8"), (180, 240, "#fdebd0"), (240, 300, "#fadbd8")]:
            ax.axvspan(lo, hi, color=col, alpha=0.45, zorder=0)
        ax.grid(True, linestyle=":", alpha=0.4)
        ax.set_xlim(60, 300)
        ax.set_xticks([60, 120, 180, 240, 300])
        ax.set_xlabel("Time $t$ (s)")

    axes[0].plot(t, w1 / ws, label=r"$E_1$", color="#c0392b", lw=1.2)
    axes[0].plot(t, w2 / ws, label=r"$E_2$", color="#2980b9", lw=1.2)
    axes[0].plot(t, wq / ws, label=r"$Q$", color="#27ae60", lw=1.1, ls="--")
    axes[0].set_title(r"(a) Contended weight share")
    axes[0].set_ylabel(r"$w_k/(w_{E_1}+w_{E_2}+w_Q)$")
    axes[0].set_ylim(0.0, 0.90)
    axes[0].legend(loc="upper right", frameon=True, framealpha=0.85, ncol=3, handlelength=1.2, columnspacing=0.6)

    axes[1].plot(t, f1, label=r"$f_{E_1}$", color="#c0392b", lw=1.2)
    axes[1].plot(t, f2, label=r"$f_{E_2}$", color="#2980b9", lw=1.2)
    axes[1].plot(t, fq, label=r"$f_Q$", color="#27ae60", lw=1.1, ls="--")
    axes[1].set_title(r"(b) Granted CPU share $f_k$")
    axes[1].set_ylabel("Cores (2.5 s mean)")
    axes[1].set_ylim(0.0, 0.65)
    axes[1].legend(loc="upper right", frameon=True, framealpha=0.85, ncol=3, handlelength=1.2, columnspacing=0.6)

    axes[2].plot(t, om1, label=r"$\omega_{E_1}$", color="#c0392b", lw=1.2)
    axes[2].plot(t, om2, label=r"$\omega_{E_2}$", color="#2980b9", lw=1.2)
    axes[2].set_title(r"(c) 5 s windowed retry waste $\omega_{E_j}$")
    axes[2].set_ylabel("Waste fraction (5 s)")
    axes[2].set_ylim(-0.02, 0.85)
    axes[2].legend(loc="upper right", frameon=True, framealpha=0.85, ncol=2, handlelength=1.2)

    out = os.path.join(OUT_DIR, "f_d2_mechanism.pdf")
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out}")


def make_outage_fig():
    p = os.path.join(HIL_V3, "outage_drain_20m", "outage_drain_20m.csv")
    with open(p) as f:
        rows = list(csv.DictReader(f))
    t = np.array([float(r["t_s"]) for r in rows])
    e1_ack = np.array([float(r["e1_ack"]) for r in rows])
    e2_ack = np.array([float(r["e2_ack"]) for r in rows])
    q_ans = np.array([float(r["q_ans"]) for r in rows])
    q_rej = np.array([float(r["q_rej"]) for r in rows])
    dt_ms = np.array([float(r["dt_ms"]) for r in rows])
    wal_mb = np.array([float(r["wal_bytes"]) / 1e6 for r in rows])
    rem = np.array([float(r["sqlite_rem"]) / 1e3 for r in rows])

    step = 10
    ts, r_e1, r_e2, r_qrej = [], [], [], []
    for i in range(step, len(rows)):
        dt_w = t[i] - t[i - step]
        if dt_w <= 0:
            continue
        ts.append(t[i])
        r_e1.append((e1_ack[i] - e1_ack[i - step]) / dt_w)
        r_e2.append((e2_ack[i] - e2_ack[i - step]) / dt_w)
        dqa = q_ans[i] - q_ans[i - step]
        dqr = q_rej[i] - q_rej[i - step]
        r_qrej.append(100.0 * dqr / (dqa + dqr) if (dqa + dqr) > 0 else 0.0)
    ts = np.array(ts)

    fig, axes = plt.subplots(2, 2, figsize=(7.4, 3.4), sharex=True, constrained_layout=True)
    for ax in axes.flat:
        ax.axvspan(0, 300, color="#fadbd8", alpha=0.45, zorder=0)
        ax.axvspan(300, 600, color="#fdebd0", alpha=0.38, zorder=0)
        ax.axvspan(600, 1200, color="#d5f5e3", alpha=0.32, zorder=0)
        ax.axvline(300, color="#7f8c8d", ls="--", lw=0.8)
        ax.axvline(600, color="#7f8c8d", ls="--", lw=0.8)
        ax.grid(True, linestyle=":", alpha=0.4)
        ax.set_xlim(0, 1200)
        ax.set_xticks([0, 300, 600, 900, 1200])

    axes[0, 0].plot(ts, r_e1, label=r"$E_1$ ACK/s", color="#c0392b", lw=1.0)
    axes[0, 0].plot(ts, r_e2, label=r"$E_2$ ACK/s", color="#2980b9", lw=1.0, ls="--")
    axes[0, 0].set_title("(a) Confirmed egress rate (5 s window)")
    axes[0, 0].set_ylabel("ACK / s")
    axes[0, 0].set_ylim(0, 12.8)
    axes[0, 0].legend(loc="upper left", frameon=True, framealpha=0.85, ncol=2, fontsize=6.4)
    axes[0, 0].text(150, 5.2, "Outage\n($q=0$)", ha="center", va="center", fontsize=6.3, color="#922b21")
    axes[0, 0].text(450, 2.2, "Hot\n($q=1$)", ha="center", va="center", fontsize=6.3, color="#7e5109")
    axes[0, 0].text(900, 10.7, "Off-peak drain (4 b/s, $q=1$)", ha="center", va="center", fontsize=6.3, color="#196f3d")

    axes[0, 1].plot(ts, r_qrej, color="#27ae60", lw=1.0)
    axes[0, 1].axhline(5.0, color="#c0392b", ls=":", lw=0.8, label="5% SLA")
    axes[0, 1].set_title(r"(b) Query rejection rate $Q_{\rm rej}\%$ (5 s)")
    axes[0, 1].set_ylabel(r"$Q_{\rm rej}$ (%)")
    axes[0, 1].set_ylim(0, 22)
    axes[0, 1].legend(loc="upper right", frameon=True, framealpha=0.85, fontsize=6.5)

    axes[1, 0].plot(t, dt_ms, color="#8e44ad", lw=0.75)
    axes[1, 0].axhline(500, color="#2c3e50", ls=":", lw=0.8)
    axes[1, 0].set_title(r"(c) Realized epoch period $\Delta t$ (ms)")
    axes[1, 0].set_ylabel(r"$\Delta t$ (ms)")
    axes[1, 0].set_xlabel("Elapsed time $t$ (s)")
    dt_max_idx = int(np.argmax(dt_ms))
    axes[1, 0].annotate(
        f"WAL ckpt\n({dt_ms[dt_max_idx]/1000:.2f} s)",
        xy=(t[dt_max_idx], dt_ms[dt_max_idx]),
        xytext=(min(980, t[dt_max_idx] + 150), max(1300, dt_ms[dt_max_idx] - 350)),
        arrowprops=dict(arrowstyle="->", lw=0.7, color="#5b2c6f"),
        fontsize=6.5, color="#5b2c6f",
    )

    ax_w = axes[1, 1]
    l1 = ax_w.plot(t, rem, color="#d35400", lw=1.2, label="WAL rows ($\\times 10^3$)")
    ax_w.set_ylabel("Retained rows ($\\times 10^3$)", color="#d35400")
    ax_w.set_xlabel("Elapsed time $t$ (s)")
    ax_w.set_title("(d) Durable WAL backlog & off-peak drain")
    ax_r = ax_w.twinx()
    l2 = ax_r.plot(t, wal_mb, color="#16a085", lw=1.0, ls="--", label="WAL size (MB)")
    ax_r.set_ylabel("WAL size (MB)", color="#16a085")
    ax_r.set_ylim(0, 6.0)
    lines = l1 + l2
    ax_w.legend(lines, [l.get_label() for l in lines], loc="lower right", frameon=True, framealpha=0.85, fontsize=6.5)

    out = os.path.join(OUT_DIR, "f_outage_recovery.pdf")
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out}")


if __name__ == "__main__":
    make_fig2()
    make_outage_fig()
