#!/usr/bin/env python3
"""Analyze Phase 3 HIL CSV logs in results_jsa_2026_12/hil/.

Computes:
  - Paired bootstrap 95% CI (10,000 resamples)
  - Two-sided paired sign-flip permutation p-value + Holm-Bonferroni correction
  - TOST equivalence test (Delta = +-1.0%) for HIL-7 (C_cpu=2, yield vs fair)
  - TTL 15s / SQLite remaining audit (e1_ttl, e2_ttl, sqlite_rem)
  - Safety gate summary: t_drops == 0, max_wq_err < 0.05, cpu_khz == 1479000
"""
import argparse
import csv
import glob
import math
import os
import random
import re
from collections import defaultdict


def sign_flip_p(diffs, n_perm=10000, seed=42):
    n = len(diffs)
    if n == 0:
        return 1.0
    obs = abs(sum(diffs) / n)
    if obs == 0.0:
        return 1.0
    if n <= 16:
        total = 1 << n
        ge = 0
        for mask in range(total):
            s = 0.0
            for i, d in enumerate(diffs):
                s += d if ((mask >> i) & 1) else -d
            if abs(s / n) >= obs - 1e-15:
                ge += 1
        return ge / total
    rng = random.Random(seed)
    ge = 0
    for _ in range(n_perm):
        s = sum(d if rng.getrandbits(1) else -d for d in diffs)
        if abs(s / n) >= obs - 1e-15:
            ge += 1
    return (ge + 1) / (n_perm + 1)


def bootstrap_ci(diffs, alpha=0.05, n_boot=10000, seed=42):
    n = len(diffs)
    if n == 0:
        return (0.0, 0.0)
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        means.append(sum(diffs[rng.randrange(n)] for _ in range(n)) / n)
    means.sort()
    lo = means[int((alpha / 2.0) * n_boot)]
    hi = means[min(n_boot - 1, int((1.0 - alpha / 2.0) * n_boot))]
    return (lo, hi)


def holm_adjust(pvals):
    m = len(pvals)
    idx = sorted(range(m), key=lambda i: pvals[i])
    adj = [1.0] * m
    running = 0.0
    for rank, i in enumerate(idx):
        val = min(1.0, pvals[i] * (m - rank))
        running = max(running, val)
        adj[i] = running
    return adj


def parse_csv(path, warmup_epochs=120, warmup_s=60.0, dur_s=240.0):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return None
    # Exact wall-clock post-warmup cohort [warmup_s, warmup_s + dur_s]
    # (e.g., [60s, 300s] = 2.00 exact 120s cycles) matching Eq. (2) so neither
    # epoch jitter nor the [0, 60s) warmup phase biases E1 vs E2 symmetry.
    if "t_s" in rows[0] and rows[-1].get("t_s", "") != "":
        max_ts = float(rows[-1]["t_s"])
        t1 = warmup_s + dur_s if max_ts >= warmup_s + dur_s - 5.0 else max_ts
        post = [r for r in rows if r.get("t_s", "") != "" and warmup_s <= float(r["t_s"]) <= t1]
        if not post:
            post = rows[warmup_epochs:] if len(rows) > warmup_epochs else rows
        r0 = min(rows, key=lambda r: abs(float(r["t_s"]) - warmup_s))
        r1 = min(rows, key=lambda r: abs(float(r["t_s"]) - t1))
    else:
        post = rows[warmup_epochs:] if len(rows) > warmup_epochs else rows
        r0 = rows[min(warmup_epochs, len(rows) - 1)]
        r1 = rows[-1]
    last = rows[-1]

    def fmean(col):
        vals = [float(r[col]) for r in post if col in r and r[col] != ""]
        return sum(vals) / len(vals) if vals else 0.0

    def fmax(col):
        vals = [float(r[col]) for r in post if col in r and r[col] != ""]
        return max(vals) if vals else 0.0

    def fmin(col):
        vals = [float(r[col]) for r in post if col in r and r[col] != ""]
        return min(vals) if vals else 0.0

    def ilast(col):
        return int(float(last[col])) if col in last and last[col] != "" else -1

    def delta(col):
        if col in r0 and col in r1 and r0[col] != "" and r1[col] != "":
            return float(r1[col]) - float(r0[col])
        return None

    cpu_min = fmin("cpu_khz") if "cpu_khz" in last else -1.0
    # Match Table VII / pilot_d2_day2_run.sh definition:
    # max_{k in {E1, E2, Q}} |sum(work_k)/sum(quota_k) - 1| over post-warmup epochs (qsum > 0.05).
    wq_err = 0.0
    for cls in ("E1", "E2", "Q"):
        wk = f"work_{cls}"
        qk = f"quota_{cls}"
        if wk in last and qk in last:
            qsum = sum(float(r[qk]) for r in post if r[qk] != "")
            wsum = sum(float(r[wk]) for r in post if r[wk] != "")
            if qsum > 0.05:
                wq_err = max(wq_err, abs(wsum - qsum) / qsum)

    # Exact post-warmup cohort service ratios (Eq. 2) when cumulative counters exist
    t_drops = ilast("t_drops")
    de1_crt = delta("e1_crt")
    de2_crt = delta("e2_crt")
    de1_ack = delta("e1_ack")
    de2_ack = delta("e2_ack")
    dqa = delta("q_ans")
    dqr = delta("q_rej")
    dql = delta("q_late_exec")
    if de1_crt and de1_crt > 0 and de2_crt and de2_crt > 0 and dqa is not None:
        s_T = 1.0 if t_drops == 0 else fmean("s_T")
        s_E1 = min(1.0, max(0.0, de1_ack / de1_crt))
        s_E2 = min(1.0, max(0.0, de2_ack / de2_crt))
        q_tot = max(1.0, dqa + dqr + dql)
        s_Q = dqa / q_tot
        q_rej_pct = 100.0 * dqr / q_tot
        q_lat_pct = 100.0 * dql / q_tot
        xtilde = 0.25 * (s_T + s_E1 + s_E2 + s_Q)
        w1a, w1w = delta("e1_w_ack") or 0.0, delta("e1_w_waste") or 0.0
        w2a, w2w = delta("e2_w_ack") or 0.0, delta("e2_w_waste") or 0.0
        om1 = w1w / (w1a + w1w) if (w1a + w1w) > 0 else 0.0
        om2 = w2w / (w2a + w2w) if (w2a + w2w) > 0 else 0.0
    else:
        s_T, s_E1, s_E2, s_Q = fmean("s_T"), fmean("s_E1"), fmean("s_E2"), fmean("s_Q")
        xtilde = fmean("xtilde")
        om1, om2 = fmean("omega_e1"), fmean("omega_e2")
        q_rej_pct, q_lat_pct = 0.0, 0.0

    return {
        "n_rows": len(rows),
        "n_post": len(post),
        "xtilde": xtilde,
        "xtilde_cum": fmean("xtilde"),
        "s_T": s_T,
        "s_E1": s_E1,
        "s_E2": s_E2,
        "s_Q": s_Q,
        "omega_E1": om1,
        "omega_E2": om2,
        "q_rej_pct": q_rej_pct,
        "q_lat_pct": q_lat_pct,
        "q_p99_ms": fmean("q_p99_ms"),
        "t_drops": t_drops,
        "e1_ttl": ilast("e1_ttl"),
        "e2_ttl": ilast("e2_ttl"),
        "sqlite_rem": ilast("sqlite_rem"),
        "cpu_khz_min": cpu_min,
        "temp_max": fmax("temp_c"),
        "max_wq_err": wq_err,
    }


def analyze_dir(dpath, warmup_epochs=120, is_tost=False, tost_margin=0.01):
    pat = re.compile(r"^(.+)-r(\d+)\.csv$")
    data = defaultdict(dict)
    for fp in sorted(glob.glob(os.path.join(dpath, "*.csv"))):
        m = pat.match(os.path.basename(fp))
        if not m:
            continue
        arm, rep = m.group(1), int(m.group(2))
        rec = parse_csv(fp, warmup_epochs=warmup_epochs)
        if rec:
            data[arm][rep] = rec
    if not data:
        return
    print(f"\n=== {dpath} ===")
    print(f"{'Arm':<16} {'n':>3} {'X̃':>8} {'s_E1':>6} {'s_E2':>6} {'s_Q':>6} {'om1/om2':>11} {'Qrej%':>6} {'p99':>5} {'t_dr':>4} {'wq_err':>7} {'cpu_min':>8} {'ttl':>7} {'sql_rem':>7}")
    for arm in sorted(data, key=lambda a: -sum(r["xtilde"] for r in data[a].values()) / len(data[a])):
        recs = list(data[arm].values())
        n = len(recs)
        mx = sum(r["xtilde"] for r in recs) / n
        me1 = sum(r["s_E1"] for r in recs) / n
        me2 = sum(r["s_E2"] for r in recs) / n
        mq = sum(r["s_Q"] for r in recs) / n
        o1 = sum(r["omega_E1"] for r in recs) / n
        o2 = sum(r["omega_E2"] for r in recs) / n
        qr = sum(r["q_rej_pct"] for r in recs) / n
        p99 = sum(r["q_p99_ms"] for r in recs) / n
        td = max(r["t_drops"] for r in recs)
        wq = max(r["max_wq_err"] for r in recs)
        cm = min(r["cpu_khz_min"] for r in recs)
        ttl = sum(max(0, r["e1_ttl"]) + max(0, r["e2_ttl"]) for r in recs) / n
        sr = sum(max(0, r["sqlite_rem"]) for r in recs) / n
        print(f"{arm:<16} {n:>3} {mx:>8.4f} {me1:>6.3f} {me2:>6.3f} {mq:>6.3f} {o1:>5.3f}/{o2:<5.3f} {qr:>5.2f}% {p99:>5.1f} {td:>4d} {wq:>7.4f} {cm:>8.0f} {ttl:>7.1f} {sr:>7.1f}")

    if "yield" in data:
        others = [a for a in sorted(data) if a != "yield"]
        p_raws = []
        summaries = []
        for a in others:
            common = sorted(set(data["yield"]) & set(data[a]))
            if not common:
                continue
            diffs = [data["yield"][r]["xtilde"] - data[a][r]["xtilde"] for r in common]
            rel_pct = [100.0 * (data["yield"][r]["xtilde"] - data[a][r]["xtilde"]) / max(1e-9, data[a][r]["xtilde"]) for r in common]
            wins = sum(1 for d in diffs if d > 0)
            md = sum(diffs) / len(diffs)
            mr = sum(rel_pct) / len(rel_pct)
            lo, hi = bootstrap_ci(rel_pct, alpha=0.05)
            p = sign_flip_p(diffs)
            p_raws.append(p)
            summaries.append((a, len(common), md, mr, lo, hi, wins, p, rel_pct))
        if p_raws:
            p_adj = holm_adjust(p_raws)
            print("Paired comparisons (yield - base):")
            for (a, n, md, mr, lo, hi, wins, pr, rel_pct), ph in zip(summaries, p_adj):
                print(f"  vs {a:<15} n={n:2d}  W={wins:2d}/{n:<2d}  diff={md:+.4f} ({mr:+.2f}%, 95% CI [{lo:+.2f}%, {hi:+.2f}%])  p={pr:.5f}  p_holm={ph:.5f}")
                if is_tost and a == "fair" and n >= 2:
                    lo90, hi90 = bootstrap_ci(rel_pct, alpha=0.10)
                    bound = tost_margin * 100.0
                    equiv = (lo90 > -bound) and (hi90 < bound)
                    print(f"  TOST (±{bound:.1f}%): 90% CI [{lo90:+.2f}%, {hi90:+.2f}%] -> EQUIVALENT={equiv}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="results_jsa_2026_12/hil")
    ap.add_argument("--warmup-epochs", type=int, default=120)
    args = ap.parse_args()
    if not os.path.isdir(args.base):
        print(f"No HIL dir yet: {args.base}")
        return
    for root, dirs, files in os.walk(args.base):
        if any(f.endswith(".csv") for f in files):
            is_tost = "hil7" in os.path.basename(root)
            analyze_dir(root, warmup_epochs=args.warmup_epochs, is_tost=is_tost)


if __name__ == "__main__":
    main()
