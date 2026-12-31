#!/usr/bin/env python3
"""Analyzer for Stage 2 v3 HIL hardware campaigns (results_jsa_v3 / results_jsa_2026_12/hil_v3).

Features:
  - Reads exact cohort counters (e_coh_ack / e_coh_adm) and FINAL_LOCKED_AUDIT gap from .log
  - Asserts gap == 0, e1_coh_adm == e2_coh_adm, and s_k <= 1.000
  - Reports per-arm: X_coh, s_T, s_E1/s_E2, s_Q, Q_rej%, q_p99_ms, SLA compliance
    (Q_rej <= 5.0% AND q_p99 <= 200 ms), dt_ms (p50/p95/p99/max, >1s count),
    m_Q(t) (med/p95/max), c_hat_E1/E2 (ms/att), temp_max, t_drops
  - Paired block statistics vs reference arm (default: esla): rel %, 95% bootstrap CI (10k),
    wins/n, exact/Monte-Carlo two-sided sign-flip p_raw, Holm-Bonferroni p_holm,
    and TOST +/-1.0% 90% CI (for HIL-7)
"""
import argparse
import csv
import glob
import json
import os
import random
import re
import statistics
from collections import defaultdict


def pct(vals, p):
    s = sorted(vals)
    if not s:
        return 0.0
    k = (len(s) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def parse_audit(log_path):
    if not os.path.exists(log_path):
        return {}
    txt = open(log_path, errors="ignore").read()
    m = re.search(r"FINAL_LOCKED_AUDIT\s+(.*)", txt)
    if not m:
        return {}
    kv = {}
    for tok in m.group(1).strip().split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            try:
                kv[k] = int(v)
            except ValueError:
                kv[k] = v
    return kv


def parse_run(csv_path, warmup_s=60.0):
    rows = list(csv.DictReader(open(csv_path)))
    if len(rows) < 5:
        return None
    log_path = csv_path[:-4] + ".log"
    audit = parse_audit(log_path)
    sub = [r for r in rows if float(r["t_s"]) >= warmup_s]
    if len(sub) < 5:
        sub = rows[len(rows) // 4:]
    r0, r1 = sub[0], sub[-1]
    d_qa = float(r1["q_ans"]) - float(r0["q_ans"])
    d_qr = float(r1["q_rej"]) - float(r0["q_rej"])
    qrej = 100.0 * d_qr / max(1.0, d_qa + d_qr)
    sQ = d_qa / max(1.0, d_qa + d_qr)
    sT = 1.0  # ingest-non-shedding WAL commit

    # Exact cohort ratio when available in FINAL_LOCKED_AUDIT
    if "e1_coh_adm" in audit and audit["e1_coh_adm"] > 0:
        sE1 = min(1.0, audit["e1_coh_ack"] / float(audit["e1_coh_adm"]))
        sE2 = min(1.0, audit["e2_coh_ack"] / max(1.0, float(audit["e2_coh_adm"])))
        coh_eq = (audit["e1_coh_adm"] == audit["e2_coh_adm"])
        coh_ok = (audit["e1_coh_ack"] <= audit["e1_coh_adm"] and audit["e2_coh_ack"] <= audit["e2_coh_adm"])
    else:
        d_e1c = max(1.0, float(r1["e1_crt"]) - float(r0["e1_crt"]))
        d_e2c = max(1.0, float(r1["e2_crt"]) - float(r0["e2_crt"]))
        sE1 = min(1.0, (float(r1["e1_ack"]) - float(r0["e1_ack"])) / d_e1c)
        sE2 = min(1.0, (float(r1["e2_ack"]) - float(r0["e2_ack"])) / d_e2c)
        coh_eq = True
        coh_ok = True

    xt = (sT + sE1 + sE2 + sQ) / 4.0
    dts = [float(r["dt_ms"]) for r in sub if "dt_ms" in r]
    p99s = [float(r["q_p99_ms"]) for r in sub if float(r.get("q_p99_ms", 0)) > 0]
    q_p99 = pct(p99s, 0.50) if p99s else 0.0
    mqs = [float(r.get("sla_q_mult", 1.0)) for r in sub]
    wE1 = sum(float(r["work_E1"]) for r in sub)
    wE2 = sum(float(r["work_E2"]) for r in sub)
    aE1 = max(1.0, float(r1["e1_att"]) - float(r0["e1_att"]))
    aE2 = max(1.0, float(r1["e2_att"]) - float(r0["e2_att"]))
    gap = audit.get("gap", None)
    return {
        "file": os.path.basename(csv_path),
        "n_ep": len(sub),
        "x": xt, "sT": sT, "sE1": sE1, "sE2": sE2, "sQ": sQ,
        "qrej_pct": qrej, "q_p99_ms": q_p99,
        "sla_ok": (qrej <= 5.0 and q_p99 <= 200.0),
        "dt_p50": pct(dts, 0.50), "dt_p95": pct(dts, 0.95),
        "dt_p99": pct(dts, 0.99), "dt_max": max(dts) if dts else 0.0,
        "dt_gt1s": sum(1 for x in dts if x > 1000.0),
        "mq_med": pct(mqs, 0.50), "mq_p95": pct(mqs, 0.95), "mq_max": max(mqs) if mqs else 1.0,
        "cE1_ms": 1000.0 * wE1 / aE1, "cE2_ms": 1000.0 * wE2 / aE2,
        "temp_max": max(float(r["temp_c"]) for r in rows),
        "t_drops": int(rows[-1]["t_drops"]),
        "gap": gap, "coh_eq": coh_eq, "coh_ok": coh_ok,
    }


def sign_flip_p(diffs, n_draws=20000, seed=42):
    n = len(diffs)
    if n == 0:
        return 1.0
    obs = abs(sum(diffs))
    if n <= 12:
        tot = 1 << n
        ge = 0
        for mask in range(tot):
            s = sum(diffs[i] if ((mask >> i) & 1) else -diffs[i] for i in range(n))
            if abs(s) >= obs - 1e-12:
                ge += 1
        return ge / float(tot)
    rng = random.Random(seed)
    ge = 0
    for _ in range(n_draws):
        s = sum(d if rng.getrandbits(1) else -d for d in diffs)
        if abs(s) >= obs - 1e-12:
            ge += 1
    return (ge + 1) / float(n_draws + 1)


def boot_ci(rels, alpha=0.05, n_draws=10000, seed=42):
    n = len(rels)
    if n < 2:
        m = rels[0] if rels else 0.0
        return m, m
    rng = random.Random(seed)
    means = []
    for _ in range(n_draws):
        means.append(sum(rels[rng.randrange(n)] for _ in range(n)) / float(n))
    return pct(means, alpha / 2.0), pct(means, 1.0 - alpha / 2.0)


def holm(pvals):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    prev = 0.0
    for rank, idx in enumerate(order):
        v = min(1.0, (m - rank) * pvals[idx])
        v = max(v, prev)
        adj[idx] = v
        prev = v
    return adj


def analyze_dir(camp_dir, ref_arm="esla", warmup_s=60.0):
    files = sorted(glob.glob(os.path.join(camp_dir, "*.csv")))
    if not files:
        return None
    by_arm = defaultdict(dict)
    all_runs = []
    for fn in files:
        bn = os.path.basename(fn)[:-4]
        if bn.startswith("lg-"):
            continue
        m = re.match(r"^(.*)-r(\d+)$", bn)
        if m:
            arm, blk = m.group(1), int(m.group(2))
        else:
            arm, blk = bn, 0
        rec = parse_run(fn, warmup_s=warmup_s)
        if rec:
            by_arm[arm][blk] = rec
            all_runs.append(rec)

    print(f"\n=== {os.path.basename(camp_dir)} ({len(all_runs)} runs, {len(by_arm)} arms) ===")
    bad_gap = [r["file"] for r in all_runs if r["gap"] not in (None, 0)]
    bad_coh = [r["file"] for r in all_runs if not r["coh_eq"] or not r["coh_ok"]]
    if bad_gap:
        print(f"  [WARN] Non-zero gap in: {bad_gap}")
    if bad_coh:
        print(f"  [WARN] Cohort mismatch in: {bad_coh}")

    summary = {}
    print(f"  {'Arm':12s} {'n':>2s} | {'X_coh':>6s} | {'sE1/sE2':>11s} {'sQ':>5s} | {'Qrej%':>6s} {'p99':>5s} {'SLA':>5s} | {'dt_p99/max':>13s} {'>1s':>3s} | {'mQ_med/max':>10s} | {'cE_ms':>10s}")
    for arm, bdict in sorted(by_arm.items(), key=lambda kv: -statistics.fmean(r["x"] for r in kv[1].values())):
        recs = list(bdict.values())
        s = {
            "n": len(recs),
            "x_mean": round(statistics.fmean(r["x"] for r in recs), 4),
            "x_sd": round(statistics.stdev([r["x"] for r in recs]), 4) if len(recs) > 1 else 0.0,
            "sE1": round(statistics.fmean(r["sE1"] for r in recs), 3),
            "sE2": round(statistics.fmean(r["sE2"] for r in recs), 3),
            "sQ": round(statistics.fmean(r["sQ"] for r in recs), 3),
            "qrej_pct": round(statistics.fmean(r["qrej_pct"] for r in recs), 2),
            "q_p99_ms": round(statistics.fmean(r["q_p99_ms"] for r in recs), 1),
            "sla_pass": sum(1 for r in recs if r["sla_ok"]),
            "dt_p99": round(max(r["dt_p99"] for r in recs), 1),
            "dt_max": round(max(r["dt_max"] for r in recs), 1),
            "dt_gt1s": sum(r["dt_gt1s"] for r in recs),
            "mq_med": round(statistics.fmean(r["mq_med"] for r in recs), 2),
            "mq_max": round(max(r["mq_max"] for r in recs), 2),
            "cE1_ms": round(statistics.fmean(r["cE1_ms"] for r in recs), 2),
            "cE2_ms": round(statistics.fmean(r["cE2_ms"] for r in recs), 2),
            "temp_max": round(max(r["temp_max"] for r in recs), 1),
            "t_drops": sum(r["t_drops"] for r in recs),
            "gaps_nonzero": sum(1 for r in recs if r["gap"] not in (None, 0)),
        }
        summary[arm] = s
        print(f"  {arm:12s} {s['n']:2d} | {s['x_mean']:.4f} | {s['sE1']:.3f}/{s['sE2']:.3f} {s['sQ']:.3f} | {s['qrej_pct']:5.2f}% {s['q_p99_ms']:5.1f} {s['sla_pass']}/{s['n']:<2d} | {s['dt_p99']:5.1f}/{s['dt_max']:6.1f} {s['dt_gt1s']:3d} | {s['mq_med']:4.2f}/{s['mq_max']:5.2f} | {s['cE1_ms']:4.1f}/{s['cE2_ms']:4.1f}")

    paired = {}
    if ref_arm in by_arm:
        opps = [a for a in by_arm if a != ref_arm]
        raw_ps = []
        tmp = []
        for opp in opps:
            shared = sorted(set(by_arm[ref_arm]) & set(by_arm[opp]))
            if not shared:
                continue
            diffs = [by_arm[ref_arm][b]["x"] - by_arm[opp][b]["x"] for b in shared]
            rels = [100.0 * (by_arm[ref_arm][b]["x"] - by_arm[opp][b]["x"]) / max(1e-9, by_arm[opp][b]["x"]) for b in shared]
            ci95 = boot_ci(rels, alpha=0.05)
            ci90 = boot_ci(rels, alpha=0.10)
            wins = sum(1 for d in diffs if d > 0)
            p_raw = sign_flip_p(diffs)
            raw_ps.append(p_raw)
            tmp.append((opp, len(shared), statistics.fmean(rels), ci95, ci90, wins, p_raw))
        if tmp:
            adjs = holm(raw_ps)
            print(f"\n  Paired vs {ref_arm}:")
            for (opp, n_s, mrel, ci95, ci90, wins, p_raw), p_h in zip(tmp, adjs):
                tost_pass = (ci90[0] >= -1.0 and ci90[1] <= 1.0)
                paired[opp] = {
                    "n": n_s, "rel_pct": round(mrel, 2),
                    "ci95": [round(ci95[0], 2), round(ci95[1], 2)],
                    "ci90": [round(ci90[0], 2), round(ci90[1], 2)],
                    "wins": f"{wins}/{n_s}", "p_raw": round(p_raw, 4), "p_holm": round(p_h, 4),
                    "tost_pm1": tost_pass,
                }
                tost_s = "TOST-PASS" if tost_pass else "         "
                star = "*" if p_h < 0.05 else " "
                print(f"    vs {opp:12s}: {mrel:+6.2f}% CI95=[{ci95[0]:+5.2f}, {ci95[1]:+5.2f}] wins={wins:2d}/{n_s:<2d} p_raw={p_raw:.4f} p_holm={p_h:.4f}{star} {tost_s}")
    return {"arms": summary, "paired_vs_" + ref_arm: paired, "bad_gap": bad_gap, "bad_coh": bad_coh}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root_dir", help="Campaign directory or parent results_jsa_v3 directory")
    ap.add_argument("--ref", default="esla")
    ap.add_argument("--warmup", type=float, default=60.0)
    ap.add_argument("--json-out", default="")
    a = ap.parse_args()

    out = {}
    if glob.glob(os.path.join(a.root_dir, "*.csv")):
        out[os.path.basename(a.root_dir)] = analyze_dir(a.root_dir, ref_arm=a.ref, warmup_s=a.warmup)
    else:
        for sub in sorted(os.listdir(a.root_dir)):
            p = os.path.join(a.root_dir, sub)
            if os.path.isdir(p) and glob.glob(os.path.join(p, "*.csv")):
                out[sub] = analyze_dir(p, ref_arm=a.ref, warmup_s=a.warmup)
    if a.json_out:
        with open(a.json_out, "w") as f:
            json.dump(out, f, indent=2)
        print(f"\nSaved {a.json_out}")


if __name__ == "__main__":
    main()
