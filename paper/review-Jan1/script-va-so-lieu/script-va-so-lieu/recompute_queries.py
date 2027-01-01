#!/usr/bin/env python3
"""Recompute query-side metrics of the 517 v3 HIL runs with late queries counted as SLA violations.

Usage: python3 -I recompute_queries.py <A3_v3_hil_517runs dir> <analyze_hil_v3.py> <out dir>
Window, cohort, bootstrap, sign-flip and Holm code are the authors' own (imported from analyze_hil_v3.py).
"""
import csv, glob, importlib.util, json, math, os, re, statistics as st, sys
from collections import defaultdict
root, ana, out = sys.argv[1:4]
spec = importlib.util.spec_from_file_location("ana", ana); A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)
QPS = defaultdict(lambda: 40, hil2b_n8=25, hil_qshift_n8=72)
fm = st.fmean

def run(path, qps):
    base = A.parse_run(path)
    rows = list(csv.DictReader(open(path)))
    sub = [r for r in rows if float(r["t_s"]) >= 60.0]
    r0, r1 = sub[0], sub[-1]
    d = lambda k: float(r1[k]) - float(r0[k])
    ans, rej, late = d("q_ans"), d("q_rej"), d("q_late_exec")
    span = float(r1["t_s"]) - float(r0["t_s"])
    rec = ans + rej + late
    viol = 100 * (rej + late) / max(1, rec)
    base.update(ans=ans, rej=rej, late=late, span=span, viol=viol, sQ2=ans / max(1, rec),
                x2=(base["sT"] + base["sE1"] + base["sE2"] + ans / max(1, rec)) / 4,
                rec_qps=rec / span, miss_d=100 * (1 - ans / (qps * span)))
    base["xd"] = (base["sT"] + base["sE1"] + base["sE2"] + min(1, ans / (qps * span))) / 4
    # per-epoch executed counts and percentiles. Epochs hold <100 queries, so nearest-rank p99 = epoch max.
    ep = []
    for a, b in zip(sub, sub[1:]):
        n = (float(b["q_ans"]) - float(a["q_ans"])) + (float(b["q_late_exec"]) - float(a["q_late_exec"]))
        j = float(b["q_rej"]) - float(a["q_rej"])
        ep.append((n, j, float(b["q_p99_ms"]), float(b["q_p50_ms"]), float(b["dt_ms"]), float(b["quota_Q"]), float(b["work_Q"]), float(b["sla_q_mult"])))
    base["ep"] = ep
    mx = sorted((e[2] for e in ep if e[0] > 0), reverse=True)
    N = sum(e[0] for e in ep); k = math.floor(0.01 * N) + 1
    # lower bound: nearest-rank run p99 is the k-th largest latency, which is >= the k-th largest epoch max
    base["p99_lo"] = mx[min(k, len(mx)) - 1] if mx else 0
    # upper bound: an epoch with max > x contributes at most n - ceil(n/2) (its p50 <= x) or n queries above x
    cand = sorted({e[2] for e in ep if e[0] > 0}); hi = cand[-1] if cand else 0
    lo_i, hi_i = 0, len(cand) - 1
    def above(x): return sum((e[0] - math.ceil(e[0] / 2) if e[3] <= x else e[0]) for e in ep if e[0] > 0 and e[2] > x)
    while lo_i < hi_i:
        m = (lo_i + hi_i) // 2
        if above(cand[m]) <= 0.01 * N: hi_i = m
        else: lo_i = m + 1
    base["p99_hi"] = cand[lo_i] if cand else 0
    base["p99_med"] = base["q_p99_ms"]; base["p99_ep95"] = A.pct(mx, .95); base["p99_max"] = mx[0] if mx else 0
    return base

res = {}
for camp in sorted(os.listdir(root)):
    p = os.path.join(root, camp)
    if not os.path.isdir(p): continue
    arms = defaultdict(dict)
    for f in sorted(glob.glob(p + "/*.csv")):
        m = re.match(r"^(.*)-r(\d+)$", os.path.basename(f)[:-4])
        arm, blk = (m.group(1), int(m.group(2))) if m else (os.path.basename(f)[:-4], 0)
        arms[arm][blk] = run(f, QPS[camp])
    res[camp] = arms
import pickle; pickle.dump({c: {a: dict(b) for a, b in v.items()} for c, v in res.items()}, open(out + "/runs.pkl", "wb"))

cols = ["campaign", "arm", "n", "answered", "rejected", "late", "recorded_qps", "Qrej_pct_paper", "Qviol_pct_with_late", "min_viol", "max_viol",
        "sla5_paper", "sla5_with_late", "X_paper", "X_with_late", "missed_vs_nominal_pct", "X_vs_nominal",
        "p99_median_of_epochs", "p99_run_lower", "p99_run_upper", "p99_epoch_p95", "p99_worst_epoch"]
with open(out + "/query_metrics.csv", "w", newline="") as fo:
    w = csv.writer(fo); w.writerow(cols)
    for c, arms in res.items():
        for a, b in sorted(arms.items()):
            R = list(b.values()); g = lambda k: fm(r[k] for r in R)
            w.writerow([c, a, len(R), *(round(g(k), 1) for k in ("ans", "rej", "late", "rec_qps")), round(g("qrej_pct"), 2), round(g("viol"), 2),
                        round(min(r["viol"] for r in R), 2), round(max(r["viol"] for r in R), 2),
                        sum(r["qrej_pct"] <= 5 for r in R), sum(r["viol"] <= 5 for r in R), round(g("x"), 4), round(g("x2"), 4), round(g("miss_d"), 1), round(g("xd"), 4),
                        *(round(g(k), 1) for k in ("p99_med", "p99_lo", "p99_hi", "p99_ep95")), round(max(r["p99_max"] for r in R), 1)])
with open(out + "/paired_vs_esla.csv", "w", newline="") as fo:
    w = csv.writer(fo); w.writerow(["campaign", "metric", "arm", "n", "rel_pct", "ci95_lo", "ci95_hi", "ci90_lo", "ci90_hi", "wins", "p_raw", "p_holm", "tost_pm1"])
    for c, arms in res.items():
        if "esla" not in arms: continue
        for met in ("x", "x2", "xd"):
            T = []
            for a in sorted(arms):
                if a == "esla": continue
                s = sorted(set(arms["esla"]) & set(arms[a]))
                e = [arms["esla"][i][met] for i in s]; o = [arms[a][i][met] for i in s]
                rel = [100 * (x - y) / y for x, y in zip(e, o)]
                T.append((a, len(s), fm(rel), A.boot_ci(rel), A.boot_ci(rel, .10), sum(x > y for x, y in zip(e, o)), A.sign_flip_p([x - y for x, y in zip(e, o)])))
            for t, h in zip(T, A.holm([t[-1] for t in T])):
                w.writerow([c, {"x": "paper", "x2": "with_late", "xd": "vs_nominal"}[met], t[0], t[1], round(t[2], 2), *(round(v, 2) for v in t[3] + t[4]), t[5], round(t[6], 4), round(h, 4), t[4][0] >= -1 and t[4][1] <= 1])
