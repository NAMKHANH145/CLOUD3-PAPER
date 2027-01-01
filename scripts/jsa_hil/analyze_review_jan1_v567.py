#!/usr/bin/env python3
"""Analyzer for Review-Jan1 follow-up HIL campaigns (Viec 5, 6, 7).

Usage:
  python3 scripts/jsa_hil/analyze_review_jan1_v567.py <results_dir> \
    [--out-md paper/review-Jan1/Answer/02_ket_qua_viec_5_6_7.md] \
    [--out-json results_jsa_2026_12/hil_jan1_v567_summary.json]

Implements exact query-side metrics matching the advisor's recompute_queries.py
(counting q_late_exec as SLA violations, reporting dual p99 with exact run-level
nearest-rank bounds, and missed queries vs nominal QPS) plus paired sign-flip
tests, Holm-Bonferroni correction, bootstrap 95%/90% CIs, TOST +/-1.0%, the
Viec 6 asymmetric cost breakdown, and the Viec 7 2x2 storage x reader-DB matrix.
"""
import argparse
import csv
import glob
import json
import math
import os
import random
import re
import statistics as st
from collections import defaultdict

NOMINAL_QPS = {
    "v5_hil1_gas_n8": 40,
    "v5_qshift_gas_n8": 72,
    "v6_easym_n8": 40,
    "v7_storage_2x2_n5": 40,
}

EXPECTED_RUNS = {
    "v5_hil1_gas_n8": 24,
    "v5_qshift_gas_n8": 24,
    "v6_easym_n8": 24,
    "v7_storage_2x2_n5": 20,
}

V7_MODES = ["sd_single", "sd_qdb_sd", "tmpfs_single", "tmpfs_qdb_tmpfs"]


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
    kv = {}
    if m:
        for tok in m.group(1).strip().split():
            if "=" in tok:
                k, v = tok.split("=", 1)
                try:
                    kv[k] = int(v)
                except ValueError:
                    kv[k] = v
    m_clk = re.search(r"clock[:=]\s*(\d+)", txt, re.IGNORECASE)
    if m_clk:
        kv["cpu_khz"] = int(m_clk.group(1))
    return kv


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
    means = [sum(rels[rng.randrange(n)] for _ in range(n)) / float(n) for _ in range(n_draws)]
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


def parse_run(csv_path, qps, warmup_s=60.0):
    with open(csv_path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    if len(rows) < 5:
        return None
    log_path = csv_path[:-4] + ".log"
    audit = parse_audit(log_path)
    sub = [r for r in rows if float(r["t_s"]) >= warmup_s]
    if len(sub) < 5:
        sub = rows[len(rows) // 4:]
    r0, r1 = sub[0], sub[-1]
    span = max(1e-9, float(r1["t_s"]) - float(r0["t_s"]))

    def delta(col):
        return float(r1.get(col, 0.0)) - float(r0.get(col, 0.0))

    ans = delta("q_ans")
    rej = delta("q_rej")
    late = delta("q_late_exec")
    rec = max(1.0, ans + rej + late)

    qrej_paper = 100.0 * rej / max(1.0, ans + rej)
    qviol_late = 100.0 * (rej + late) / rec
    sQ = ans / max(1.0, ans + rej)
    sQ_late = ans / rec
    rec_qps = (ans + rej + late) / span
    miss_nom = 100.0 * (1.0 - ans / max(1.0, qps * span))
    sQ_nom = min(1.0, ans / max(1.0, qps * span))
    sT = 1.0

    if "e1_coh_adm" in audit and audit["e1_coh_adm"] > 0:
        sE1 = min(1.0, audit["e1_coh_ack"] / float(audit["e1_coh_adm"]))
        sE2 = min(1.0, audit["e2_coh_ack"] / max(1.0, float(audit["e2_coh_adm"])))
        coh_eq = audit["e1_coh_adm"] == audit["e2_coh_adm"]
        coh_ok = (
            audit["e1_coh_ack"] <= audit["e1_coh_adm"]
            and audit["e2_coh_ack"] <= audit["e2_coh_adm"]
        )
    else:
        d_e1c = max(1.0, delta("e1_crt"))
        d_e2c = max(1.0, delta("e2_crt"))
        sE1 = min(1.0, delta("e1_ack") / d_e1c)
        sE2 = min(1.0, delta("e2_ack") / d_e2c)
        coh_eq = True
        coh_ok = True

    x_paper = (sT + sE1 + sE2 + sQ) / 4.0
    x_late = (sT + sE1 + sE2 + sQ_late) / 4.0
    x_nom = (sT + sE1 + sE2 + sQ_nom) / 4.0

    # Per-epoch executed counts and latency bounds (matching recompute_queries.py)
    ep = []
    for a, b in zip(sub, sub[1:]):
        n_ex = (float(b["q_ans"]) - float(a["q_ans"])) + (
            float(b.get("q_late_exec", 0.0)) - float(a.get("q_late_exec", 0.0))
        )
        j_ep = float(b["q_rej"]) - float(a["q_rej"])
        ep.append((
            n_ex,
            j_ep,
            float(b.get("q_p99_ms", 0.0)),
            float(b.get("q_p50_ms", 0.0)),
        ))

    mx = sorted((e[2] for e in ep if e[0] > 0), reverse=True)
    total_exec = sum(e[0] for e in ep)
    k = math.floor(0.01 * total_exec) + 1
    p99_lo = mx[min(k, len(mx)) - 1] if mx else 0.0

    cand = sorted({e[2] for e in ep if e[0] > 0})
    lo_i, hi_i = 0, max(0, len(cand) - 1)

    def above(x):
        return sum(
            (e[0] - math.ceil(e[0] / 2) if e[3] <= x else e[0])
            for e in ep
            if e[0] > 0 and e[2] > x
        )

    while lo_i < hi_i:
        mid = (lo_i + hi_i) // 2
        if above(cand[mid]) <= 0.01 * total_exec:
            hi_i = mid
        else:
            lo_i = mid + 1
    p99_hi = cand[lo_i] if cand else 0.0
    p99s_pos = [float(r["q_p99_ms"]) for r in sub if float(r.get("q_p99_ms", 0.0)) > 0]
    p99_med = pct(p99s_pos, 0.50) if p99s_pos else 0.0
    p99_ep95 = pct(mx, 0.95) if mx else 0.0
    p99_max = mx[0] if mx else 0.0

    dts = [float(r["dt_ms"]) for r in sub if "dt_ms" in r]
    dt_gt1s = sum(1 for x in dts if x > 1000.0)
    mqs = [float(r.get("sla_q_mult", 1.0)) for r in sub]

    work_e1 = st.fmean(float(r.get("work_E1", 0.0)) for r in sub)
    work_e2 = st.fmean(float(r.get("work_E2", 0.0)) for r in sub)
    w_e1 = st.fmean(float(r.get("w_E1", 0.0)) for r in sub)
    w_e2 = st.fmean(float(r.get("w_E2", 0.0)) for r in sub)
    sum_we1 = sum(float(r.get("work_E1", 0.0)) for r in sub)
    sum_we2 = sum(float(r.get("work_E2", 0.0)) for r in sub)
    att_e1 = max(1.0, delta("e1_att"))
    att_e2 = max(1.0, delta("e2_att"))

    return {
        "file": os.path.basename(csv_path),
        "n_ep": len(sub),
        "span_s": span,
        "ans": ans,
        "rej": rej,
        "late": late,
        "rec_qps": rec_qps,
        "sT": sT,
        "sE1": sE1,
        "sE2": sE2,
        "sQ": sQ,
        "sQ_late": sQ_late,
        "x_paper": x_paper,
        "x_late": x_late,
        "x_nom": x_nom,
        "qrej_paper": qrej_paper,
        "qviol_late": qviol_late,
        "miss_nom": miss_nom,
        "sla_paper_ok": qrej_paper <= 5.0 and p99_med <= 200.0,
        "sla_late_ok": qviol_late <= 5.0 and p99_med <= 200.0,
        "p99_med": p99_med,
        "p99_lo": p99_lo,
        "p99_hi": p99_hi,
        "p99_ep95": p99_ep95,
        "p99_max": p99_max,
        "dt_mean": st.fmean(dts) if dts else 0.0,
        "dt_p50": pct(dts, 0.50),
        "dt_p95": pct(dts, 0.95),
        "dt_p99": pct(dts, 0.99),
        "dt_max": max(dts) if dts else 0.0,
        "dt_gt1s": dt_gt1s,
        "dt_gt1s_pct": 100.0 * dt_gt1s / max(1, len(dts)),
        "mq_med": pct(mqs, 0.50),
        "mq_p95": pct(mqs, 0.95),
        "mq_max": max(mqs) if mqs else 1.0,
        "work_E1": work_e1,
        "work_E2": work_e2,
        "w_E1": w_e1,
        "w_E2": w_e2,
        "cE1_ms": 1000.0 * sum_we1 / att_e1,
        "cE2_ms": 1000.0 * sum_we2 / att_e2,
        "temp_max": max(float(r.get("temp_c", 0.0)) for r in rows),
        "t_drops": int(float(rows[-1].get("t_drops", 0))),
        "gap": audit.get("gap", None),
        "coh_eq": coh_eq,
        "coh_ok": coh_ok,
        "cpu_khz": audit.get("cpu_khz", None),
    }


def summarize_arm(recs):
    fm = st.fmean
    n = len(recs)
    return {
        "n": n,
        "x_paper": round(fm(r["x_paper"] for r in recs), 4),
        "x_paper_sd": round(st.stdev([r["x_paper"] for r in recs]), 4) if n > 1 else 0.0,
        "x_late": round(fm(r["x_late"] for r in recs), 4),
        "x_late_sd": round(st.stdev([r["x_late"] for r in recs]), 4) if n > 1 else 0.0,
        "x_nom": round(fm(r["x_nom"] for r in recs), 4),
        "sE1": round(fm(r["sE1"] for r in recs), 3),
        "sE2": round(fm(r["sE2"] for r in recs), 3),
        "sQ": round(fm(r["sQ"] for r in recs), 3),
        "sQ_late": round(fm(r["sQ_late"] for r in recs), 3),
        "rec_qps": round(fm(r["rec_qps"] for r in recs), 1),
        "ans": round(fm(r["ans"] for r in recs), 1),
        "rej": round(fm(r["rej"] for r in recs), 1),
        "late": round(fm(r["late"] for r in recs), 1),
        "qrej_paper": round(fm(r["qrej_paper"] for r in recs), 2),
        "qviol_late": round(fm(r["qviol_late"] for r in recs), 2),
        "miss_nom": round(fm(r["miss_nom"] for r in recs), 2),
        "sla_paper_pass": sum(1 for r in recs if r["sla_paper_ok"]),
        "sla_late_pass": sum(1 for r in recs if r["sla_late_ok"]),
        "p99_med": round(fm(r["p99_med"] for r in recs), 1),
        "p99_lo": round(fm(r["p99_lo"] for r in recs), 1),
        "p99_hi": round(fm(r["p99_hi"] for r in recs), 1),
        "p99_ep95": round(fm(r["p99_ep95"] for r in recs), 1),
        "p99_max": round(max(r["p99_max"] for r in recs), 1),
        "dt_mean": round(fm(r["dt_mean"] for r in recs), 1),
        "dt_p50": round(fm(r["dt_p50"] for r in recs), 1),
        "dt_p95": round(fm(r["dt_p95"] for r in recs), 1),
        "dt_p99": round(fm(r["dt_p99"] for r in recs), 1),
        "dt_p99_max_run": round(max(r["dt_p99"] for r in recs), 1),
        "dt_max": round(max(r["dt_max"] for r in recs), 1),
        "dt_gt1s": sum(r["dt_gt1s"] for r in recs),
        "n_ep_total": sum(r["n_ep"] for r in recs),
        "dt_gt1s_pct": round(
            100.0 * sum(r["dt_gt1s"] for r in recs) / max(1, sum(r["n_ep"] for r in recs)), 3
        ),
        "mq_med": round(fm(r["mq_med"] for r in recs), 2),
        "mq_max": round(max(r["mq_max"] for r in recs), 2),
        "work_E1": round(fm(r["work_E1"] for r in recs), 5),
        "work_E2": round(fm(r["work_E2"] for r in recs), 5),
        "w_E1": round(fm(r["w_E1"] for r in recs), 4),
        "w_E2": round(fm(r["w_E2"] for r in recs), 4),
        "cE1_ms": round(fm(r["cE1_ms"] for r in recs), 2),
        "cE2_ms": round(fm(r["cE2_ms"] for r in recs), 2),
        "temp_max": round(max(r["temp_max"] for r in recs), 1),
        "t_drops": sum(r["t_drops"] for r in recs),
        "gaps_nonzero": sum(1 for r in recs if r["gap"] not in (None, 0)),
        "gaps_missing": sum(1 for r in recs if r["gap"] is None),
        "coh_bad": sum(1 for r in recs if not r["coh_eq"] or not r["coh_ok"]),
    }


def paired_table(by_arm, ref_arm="esla"):
    results = {}
    if ref_arm not in by_arm:
        return results
    opps = sorted(a for a in by_arm if a != ref_arm)
    for met, label in [("x_paper", "paper"), ("x_late", "with_late"), ("x_nom", "vs_nominal")]:
        rows = []
        raw_ps = []
        for opp in opps:
            shared = sorted(set(by_arm[ref_arm]) & set(by_arm[opp]))
            if not shared:
                continue
            ref_v = [by_arm[ref_arm][b][met] for b in shared]
            opp_v = [by_arm[opp][b][met] for b in shared]
            diffs = [x - y for x, y in zip(ref_v, opp_v)]
            rels = [100.0 * (x - y) / max(1e-9, y) for x, y in zip(ref_v, opp_v)]
            p_raw = sign_flip_p(diffs)
            raw_ps.append(p_raw)
            rows.append((opp, len(shared), st.fmean(rels), boot_ci(rels, 0.05), boot_ci(rels, 0.10), sum(d > 0 for d in diffs), p_raw))
        adjs = holm(raw_ps) if raw_ps else []
        met_out = {}
        for (opp, n_s, mrel, ci95, ci90, wins, p_raw), p_h in zip(rows, adjs):
            met_out[opp] = {
                "n": n_s,
                "rel_pct": round(mrel, 2),
                "ci95": [round(ci95[0], 2), round(ci95[1], 2)],
                "ci90": [round(ci90[0], 2), round(ci90[1], 2)],
                "wins": f"{wins}/{n_s}",
                "p_raw": round(p_raw, 4),
                "p_holm": round(p_h, 4),
                "tost_pm1": bool(ci90[0] >= -1.0 and ci90[1] <= 1.0),
            }
        results[label] = met_out
    return results


def analyze_campaign(camp_dir, camp_name, warmup_s=60.0):
    files = sorted(glob.glob(os.path.join(camp_dir, "*.csv")))
    qps = NOMINAL_QPS.get(camp_name, 40)
    by_arm = defaultdict(dict)
    all_runs = []
    for fn in files:
        bn = os.path.basename(fn)[:-4]
        if bn.startswith("lg-"):
            continue
        m = re.match(r"^(.*)-r(\d+)$", bn)
        arm, blk = (m.group(1), int(m.group(2))) if m else (bn, 0)
        rec = parse_run(fn, qps=qps, warmup_s=warmup_s)
        if rec:
            by_arm[arm][blk] = rec
            all_runs.append(rec)

    arms_summary = {a: summarize_arm(list(b.values())) for a, b in sorted(by_arm.items())}
    integrity = {
        "n_runs": len(all_runs),
        "expected": EXPECTED_RUNS.get(camp_name, len(all_runs)),
        "t_drops_total": sum(r["t_drops"] for r in all_runs),
        "gaps_nonzero": [r["file"] for r in all_runs if r["gap"] not in (None, 0)],
        "gaps_missing": [r["file"] for r in all_runs if r["gap"] is None],
        "coh_bad": [r["file"] for r in all_runs if not r["coh_eq"] or not r["coh_ok"]],
        "cpu_khz_seen": sorted({r["cpu_khz"] for r in all_runs if r["cpu_khz"] is not None}),
    }
    out = {
        "nominal_qps": qps,
        "integrity": integrity,
        "arms": arms_summary,
        "paired_vs_esla": paired_table(by_arm) if camp_name != "v7_storage_2x2_n5" else {},
    }

    if camp_name == "v7_storage_2x2_n5":
        keys = [f"esla-{m}" for m in V7_MODES]
        decomp = {}
        if all(k in arms_summary for k in keys):
            def dlt(a, b, field):
                return round(arms_summary[a][field] - arms_summary[b][field], 3)

            decomp = {
                "medium_effect_on_single_db": {
                    "label": "microSD - tmpfs (single DB)",
                    "d_dt_p99_ms": dlt("esla-sd_single", "esla-tmpfs_single", "dt_p99"),
                    "d_dt_max_ms": dlt("esla-sd_single", "esla-tmpfs_single", "dt_max"),
                    "d_gt1s_pct": dlt("esla-sd_single", "esla-tmpfs_single", "dt_gt1s_pct"),
                    "d_qviol_pct": dlt("esla-sd_single", "esla-tmpfs_single", "qviol_late"),
                    "d_x_late": dlt("esla-sd_single", "esla-tmpfs_single", "x_late"),
                },
                "medium_effect_on_qdb": {
                    "label": "microSD - tmpfs (-q-db-path)",
                    "d_dt_p99_ms": dlt("esla-sd_qdb_sd", "esla-tmpfs_qdb_tmpfs", "dt_p99"),
                    "d_dt_max_ms": dlt("esla-sd_qdb_sd", "esla-tmpfs_qdb_tmpfs", "dt_max"),
                    "d_gt1s_pct": dlt("esla-sd_qdb_sd", "esla-tmpfs_qdb_tmpfs", "dt_gt1s_pct"),
                    "d_qviol_pct": dlt("esla-sd_qdb_sd", "esla-tmpfs_qdb_tmpfs", "qviol_late"),
                    "d_x_late": dlt("esla-sd_qdb_sd", "esla-tmpfs_qdb_tmpfs", "x_late"),
                },
                "qdb_effect_on_sd": {
                    "label": "single DB - (-q-db-path) (microSD)",
                    "d_dt_p99_ms": dlt("esla-sd_single", "esla-sd_qdb_sd", "dt_p99"),
                    "d_dt_max_ms": dlt("esla-sd_single", "esla-sd_qdb_sd", "dt_max"),
                    "d_gt1s_pct": dlt("esla-sd_single", "esla-sd_qdb_sd", "dt_gt1s_pct"),
                    "d_qviol_pct": dlt("esla-sd_single", "esla-sd_qdb_sd", "qviol_late"),
                    "d_x_late": dlt("esla-sd_single", "esla-sd_qdb_sd", "x_late"),
                },
                "qdb_effect_on_tmpfs": {
                    "label": "single DB - (-q-db-path) (tmpfs)",
                    "d_dt_p99_ms": dlt("esla-tmpfs_single", "esla-tmpfs_qdb_tmpfs", "dt_p99"),
                    "d_dt_max_ms": dlt("esla-tmpfs_single", "esla-tmpfs_qdb_tmpfs", "dt_max"),
                    "d_gt1s_pct": dlt("esla-tmpfs_single", "esla-tmpfs_qdb_tmpfs", "dt_gt1s_pct"),
                    "d_qviol_pct": dlt("esla-tmpfs_single", "esla-tmpfs_qdb_tmpfs", "qviol_late"),
                    "d_x_late": dlt("esla-tmpfs_single", "esla-tmpfs_qdb_tmpfs", "x_late"),
                },
            }
        out["decomposition_2x2"] = decomp
    return out


def render_markdown(data):
    lines = [
        "# Kết quả thực nghiệm bổ sung Review-Jan1 (Việc 5, 6, 7)",
        "",
        "Tạo tự động bởi `scripts/jsa_hil/analyze_review_jan1_v567.py` theo chuẩn đo của `recompute_queries.py` (tính cả `q_late_exec` vào vi phạm SLA, báo cáo song song `p99` median-epoch + bounds + max).",
        "",
    ]

    for camp in ["v5_hil1_gas_n8", "v5_qshift_gas_n8", "v6_easym_n8", "v7_storage_2x2_n5"]:
        if camp not in data:
            continue
        cd = data[camp]
        ig = cd["integrity"]
        lines.append(f"## {camp} ({ig['n_runs']}/{ig['expected']} runs, nominal {cd['nominal_qps']} qps)")
        lines.append("")
        lines.append(
            f"- **Toàn vẹn:** `gap!=0`: {len(ig['gaps_nonzero'])}, `gap missing`: {len(ig['gaps_missing'])}, "
            f"`cohort bad`: {len(ig['coh_bad'])}, `t_drops`: {ig['t_drops_total']}, `cpu_khz`: {ig['cpu_khz_seen']}"
        )
        lines.append("")
        lines.append("| Arm | n | X_paper | X_late | sE1/sE2 | sQ_late | Qrej% | Qviol% | SLA5_late | p99 med [lo–hi] / max (ms) | dt p99/max (>1s%) | mQ med/max |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for arm, s in cd["arms"].items():
            lines.append(
                f"| `{arm}` | {s['n']} | {s['x_paper']:.4f} | {s['x_late']:.4f} | "
                f"{s['sE1']:.3f}/{s['sE2']:.3f} | {s['sQ_late']:.3f} | "
                f"{s['qrej_paper']:.2f} | {s['qviol_late']:.2f} | {s['sla_late_pass']}/{s['n']} | "
                f"{s['p99_med']:.1f} [{s['p99_lo']:.1f}–{s['p99_hi']:.1f}] / {s['p99_max']:.1f} | "
                f"{s['dt_p99']:.1f}/{s['dt_max']:.1f} ({s['dt_gt1s_pct']:.2f}%) | {s['mq_med']:.2f}/{s['mq_max']:.2f} |"
            )
        lines.append("")

        if camp == "v6_easym_n8":
            lines.append("### Phân tách chi phí bất đối xứng 2 sink (E1: ed25519 vs E2: rsa3072)")
            lines.append("")
            lines.append("| Arm | work_E1 | work_E2 | Ratio E2/E1 | w_E1 | w_E2 | cE1 (ms/att) | cE2 (ms/att) |")
            lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
            for arm, s in cd["arms"].items():
                ratio = s["work_E2"] / max(1e-9, s["work_E1"])
                lines.append(
                    f"| `{arm}` | {s['work_E1']:.5f} | {s['work_E2']:.5f} | {ratio:.2f}x | "
                    f"{s['w_E1']:.4f} | {s['w_E2']:.4f} | {s['cE1_ms']:.2f} | {s['cE2_ms']:.2f} |"
                )
            lines.append("")

        if cd["paired_vs_esla"]:
            lines.append("### So sánh cặp so với `esla`")
            lines.append("")
            lines.append("| Metric | vs Arm | n | Rel% | 95% CI | 90% CI | Wins | p_raw | p_holm | TOST ±1% |")
            lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |")
            for met, opps in cd["paired_vs_esla"].items():
                for opp, p in opps.items():
                    star = "*" if p["p_holm"] < 0.05 else ""
                    tost = "PASS" if p["tost_pm1"] else "FAIL"
                    lines.append(
                        f"| `{met}` | `{opp}` | {p['n']} | {p['rel_pct']:+.2f}% | "
                        f"[{p['ci95'][0]:+.2f}, {p['ci95'][1]:+.2f}] | [{p['ci90'][0]:+.2f}, {p['ci90'][1]:+.2f}] | "
                        f"{p['wins']} | {p['p_raw']:.4f} | {p['p_holm']:.4f}{star} | {tost} |"
                    )
            lines.append("")

        if camp == "v7_storage_2x2_n5" and cd.get("decomposition_2x2"):
            lines.append("### Phân rã 2×2 (môi trường lưu trữ × `-q-db-path`)")
            lines.append("")
            lines.append("| So sánh | Δ dt_p99 (ms) | Δ dt_max (ms) | Δ >1s (%) | Δ Qviol (%) | Δ X_late |")
            lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
            for _, d in cd["decomposition_2x2"].items():
                lines.append(
                    f"| {d['label']} | {d['d_dt_p99_ms']:+.1f} | {d['d_dt_max_ms']:+.1f} | "
                    f"{d['d_gt1s_pct']:+.3f} | {d['d_qviol_pct']:+.2f} | {d['d_x_late']:+.4f} |"
                )
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(description="Analyze Review-Jan1 Viec 5/6/7 HIL campaigns.")
    ap.add_argument("results_dir", help="Directory containing v5_hil1_gas_n8, v5_qshift_gas_n8, v6_easym_n8, v7_storage_2x2_n5")
    ap.add_argument("--warmup", type=float, default=60.0, help="Warmup seconds to exclude (default: 60)")
    ap.add_argument("--out-md", default="", help="Optional markdown report output path")
    ap.add_argument("--out-json", default="", help="Optional JSON summary output path")
    args = ap.parse_args()

    if not os.path.isdir(args.results_dir):
        raise SystemExit(f"ERROR: directory not found: {args.results_dir}")

    data = {}
    for camp in ["v5_hil1_gas_n8", "v5_qshift_gas_n8", "v6_easym_n8", "v7_storage_2x2_n5"]:
        p = os.path.join(args.results_dir, camp)
        if os.path.isdir(p) and glob.glob(os.path.join(p, "*.csv")):
            data[camp] = analyze_campaign(p, camp, warmup_s=args.warmup)

    if not data:
        raise SystemExit(f"ERROR: no campaign CSV folders found under {args.results_dir}")

    md = render_markdown(data)
    if args.out_md:
        os.makedirs(os.path.dirname(os.path.abspath(args.out_md)), exist_ok=True)
        with open(args.out_md, "w") as f:
            f.write(md)
        print(f"Wrote {args.out_md}")
    else:
        print(md)

    if args.out_json:
        os.makedirs(os.path.dirname(os.path.abspath(args.out_json)), exist_ok=True)
        with open(args.out_json, "w") as f:
            json.dump(data, f, indent=2)
        print(f"Wrote {args.out_json}")


if __name__ == "__main__":
    main()
