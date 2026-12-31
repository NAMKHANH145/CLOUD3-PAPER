#!/usr/bin/env python3
"""Analyze all 227 clean patched-HEAD-v2 hardware runs + JSA simulation upgrade,
and merge results into results_jsa_2026_12/MASTER_NUMBERS.json without altering legacy keys."""
import csv
import glob
import json
import math
import os
import random
import re
import statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HIL_V2 = os.path.join(ROOT, "results_jsa_2026_12", "hil_v2_head")
SIM_DIR = os.path.join(ROOT, "results_jsa_2026_12", "sim")
MASTER_PATH = os.path.join(ROOT, "results_jsa_2026_12", "MASTER_NUMBERS.json")


def pct(arr, q):
    if not arr:
        return 0.0
    s = sorted(arr)
    idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[idx]


def load_run_v2(path, lo=60.0, hi=300.0):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    pre = [r for r in rows if float(r["t_s"]) < lo]
    ss = [r for r in rows if lo <= float(r["t_s"]) <= hi]
    r0, r1, rl = pre[-1], ss[-1], rows[-1]

    d_adm = sum(float(r["t_admitted"]) for r in ss)
    d_drops = sum(float(r["t_drops"]) for r in ss)
    d1a = float(r1["e1_ack"]) - float(r0["e1_ack"])
    d2a = float(r1["e2_ack"]) - float(r0["e2_ack"])
    d1_att = float(r1["e1_att"]) - float(r0["e1_att"])
    d2_att = float(r1["e2_att"]) - float(r0["e2_att"])
    d1_to = float(r1["e1_to"]) - float(r0["e1_to"])
    d2_to = float(r1["e2_to"]) - float(r0["e2_to"])
    d1_ttl = float(r1["e1_ttl"]) - float(r0["e1_ttl"])
    d2_ttl = float(r1["e2_ttl"]) - float(r0["e2_ttl"])
    d1_wack = float(r1["e1_w_ack"]) - float(r0["e1_w_ack"])
    d1_wwst = float(r1["e1_w_waste"]) - float(r0["e1_w_waste"])
    d2_wack = float(r1["e2_w_ack"]) - float(r0["e2_w_ack"])
    d2_wwst = float(r1["e2_w_waste"]) - float(r0["e2_w_waste"])

    qa = float(r1["q_ans"]) - float(r0["q_ans"])
    qr = float(r1["q_rej"]) - float(r0["q_rej"])
    span = float(r1["t_s"]) - float(r0["t_s"])
    sT = d_adm / (d_adm + d_drops) if (d_adm + d_drops) > 0 else 1.0
    s1 = d1a / d_adm if d_adm > 0 else 0.0
    s2 = d2a / d_adm if d_adm > 0 else 0.0
    sQ = qa / (qa + qr) if (qa + qr) > 0 else 0.0
    x = 0.25 * (sT + s1 + s2 + sQ)
    sig_e = (d_adm * 512.0 + (d1a + d2a) * 3848.0 * 0.02 + qa * 400.0) / span if span > 0 else 0.0
    e_ack_s = (d1a + d2a) / span if span > 0 else 0.0

    om1 = d1_wwst / (d1_wack + d1_wwst) if (d1_wack + d1_wwst) > 0 else 0.0
    om2 = d2_wwst / (d2_wack + d2_wwst) if (d2_wack + d2_wwst) > 0 else 0.0
    qrej = 100.0 * qr / (qa + qr) if (qa + qr) > 0 else 0.0
    p99s = [float(r["q_p99_ms"]) for r in ss if float(r["q_p99_ms"]) > 0]
    q_p99 = statistics.fmean(p99s) if p99s else 0.0

    dts = [float(r["dt_ms"]) for r in ss]
    gcs = [float(r["gc_pause_us"]) for r in ss]
    temps = [float(r["temp_c"]) for r in rows if float(r["temp_c"]) > 0]
    khzs = [int(float(r["cpu_khz"])) for r in rows if float(r["cpu_khz"]) > 0]

    # Unified Qerr = max_{k in E1,E2,Q} |sum(work_k)/sum(quota_k) - 1| (matches Panel B)
    leg_errs = []
    for wk, qk in [("work_E1", "quota_E1"), ("work_E2", "quota_E2"), ("work_Q", "quota_Q")]:
        sw = sum(float(r[wk]) for r in ss)
        sq = sum(float(r[qk]) for r in ss)
        if sq > 0:
            leg_errs.append(abs(sw / sq - 1.0))
    qerr_leg = max(leg_errs) if leg_errs else 0.0
    overrun_eps = 0
    for r in ss:
        wt, w1, w2, wq = float(r["work_T"]), float(r["work_E1"]), float(r["work_E2"]), float(r["work_Q"])
        tot = wt + w1 + w2 + wq
        qt, q1, q2, qq = float(r["quota_T"]), float(r["quota_E1"]), float(r["quota_E2"]), float(r["quota_Q"])
        if tot > (qt + q1 + q2 + qq) * 1.05 and (qt + q1 + q2 + qq) > 0:
            overrun_eps += 1

    c1, c2 = int(float(rl["e1_crt"])), int(float(rl["e2_crt"]))
    a1, a2 = int(float(rl["e1_ack"])), int(float(rl["e2_ack"]))
    rem = int(float(rl["sqlite_rem"]))
    gap = (c1 + c2) - (a1 + a2) - rem
    tot_drops = sum(int(float(r["t_drops"])) for r in rows)

    return {
        "x": x, "s_T": sT, "s_E1": s1, "s_E2": s2, "s_Q": sQ,
        "omega_E1": om1, "omega_E2": om2, "q_rej_pct": qrej, "q_p99_ms": q_p99,
        "sum_E_ack": d1a + d2a, "d_e1_ack": d1a, "d_e2_ack": d2a, "e_ack_s": e_ack_s, "sigma_E_k": sig_e,
        "d_e1_to": d1_to, "d_e2_to": d2_to, "d_to": d1_to + d2_to,
        "d_ttl": d1_ttl + d2_ttl, "sqlite_rem": rem, "wal_bytes": int(float(rl["wal_bytes"])),
        "qerr": qerr_leg,
        "overrun_pct": 100.0 * overrun_eps / len(ss),
        "dt_list": dts, "gc_list": gcs,
        "dt_mean": statistics.fmean(dts), "gc_mean": statistics.fmean(gcs),
        "gap": gap, "t_drops": tot_drops,
        "temp_max": max(temps) if temps else 0.0,
        "khz_min": min(khzs) if khzs else 0, "khz_max": max(khzs) if khzs else 0,
    }


def exact_sign_flip_p(diffs):
    n = len(diffs)
    obs = abs(sum(diffs) / n)
    if obs == 0:
        return 1.0
    cnt = 0
    for mask in range(1 << n):
        s = sum(diffs[i] if ((mask >> i) & 1) else -diffs[i] for i in range(n))
        if abs(s / n) >= obs - 1e-15:
            cnt += 1
    return cnt / (1 << n)


def boot_ci(rels, nboot=20000, alpha=0.05, seed=42):
    rng = random.Random(seed)
    n = len(rels)
    means = sorted(sum(rels[rng.randrange(n)] for _ in range(n)) / n for _ in range(nboot))
    return means[int((alpha / 2.0) * nboot)], means[int((1.0 - alpha / 2.0) * nboot)]


def holm(pvals):
    m = len(pvals)
    idx = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    mx = 0.0
    for rank, i in enumerate(idx):
        v = min(1.0, (m - rank) * pvals[i])
        mx = max(mx, v)
        adj[i] = mx
    return adj


def summarize_campaign(subdir, pols, target, n_blocks, extra_targets=None):
    d = os.path.join(HIL_V2, subdir)
    data = {p: [load_run_v2(os.path.join(d, f"{p}-r{b}.csv")) for b in range(1, n_blocks + 1)] for p in pols}
    arms = {}
    all_gaps, all_dts, all_gcs = [], [], []
    max_temp = 0.0
    khz_set = set()
    tot_drops = 0

    for p in pols:
        vs = data[p]
        dts = [x for v in vs for x in v["dt_list"]]
        gcs = [x for v in vs for x in v["gc_list"]]
        gaps = [v["gap"] for v in vs]
        all_gaps.extend(gaps)
        all_dts.extend(dts)
        all_gcs.extend(gcs)
        max_temp = max(max_temp, max(v["temp_max"] for v in vs))
        for v in vs:
            khz_set.add(v["khz_min"])
            khz_set.add(v["khz_max"])
            tot_drops += v["t_drops"]
        arms[p] = {
            "n": n_blocks,
            "xtilde": round(statistics.fmean(v["x"] for v in vs), 4),
            "xtilde_sd": round(statistics.stdev(v["x"] for v in vs), 4),
            "s_T": round(statistics.fmean(v["s_T"] for v in vs), 3),
            "s_E1": round(statistics.fmean(v["s_E1"] for v in vs), 3),
            "s_E2": round(statistics.fmean(v["s_E2"] for v in vs), 3),
            "s_Q": round(statistics.fmean(v["s_Q"] for v in vs), 3),
            "omega_E1": round(statistics.fmean(v["omega_E1"] for v in vs), 3),
            "omega_E2": round(statistics.fmean(v["omega_E2"] for v in vs), 3),
            "q_rej_pct": round(statistics.fmean(v["q_rej_pct"] for v in vs), 2),
            "q_p99_ms": round(statistics.fmean(v["q_p99_ms"] for v in vs), 1),
            "sum_E_ack": round(statistics.fmean(v["sum_E_ack"] for v in vs), 1),
            "e_ack_s": round(statistics.fmean(v["e_ack_s"] for v in vs), 2),
            "sigma_E_k": round(statistics.fmean(v["sigma_E_k"] for v in vs), 1),
            "sqlite_rem": round(statistics.fmean(v["sqlite_rem"] for v in vs), 1),
            "qerr": round(max(v["qerr"] for v in vs), 3),
            "qerr_mean": round(statistics.fmean(v["qerr"] for v in vs), 3),
            "overrun_pct": round(statistics.fmean(v["overrun_pct"] for v in vs), 1),
            "dt_ms_mean": round(statistics.fmean(dts), 1),
            "dt_ms_p99": round(pct(dts, 0.99), 1),
            "dt_ms_max": round(max(dts), 1),
            "gc_us_mean": round(statistics.fmean(gcs), 1),
            "gc_us_p99": round(pct(gcs, 0.99), 1),
            "gc_us_max": round(max(gcs), 1),
            "to_avg": round(statistics.fmean(v["d_to"] for v in vs), 1),
            "gap_min": min(gaps),
            "gap_med": round(statistics.median(gaps), 1),
            "gap_max": max(gaps),
        }

    def paired_for(tgt):
        others = [p for p in pols if p != tgt]
        rows = []
        for o in others:
            tx = [v["x"] for v in data[tgt]]
            ox = [v["x"] for v in data[o]]
            rels = [100.0 * (t - b) / b for t, b in zip(tx, ox)]
            wins = sum(1 for t, b in zip(tx, ox) if t > b)
            lo, hi = boot_ci(rels, alpha=0.05)
            p_raw = exact_sign_flip_p([t - b for t, b in zip(tx, ox)])
            rows.append((o, 100.0 * (sum(tx) - sum(ox)) / sum(ox), lo, hi, wins, p_raw))
        adjs = holm([r[5] for r in rows])
        out = {}
        for r, ph in zip(rows, adjs):
            out[r[0]] = {
                "rel_pct": round(r[1], 2),
                "ci95": [round(r[2], 2), round(r[3], 2)],
                "wins": f"{r[4]}/{n_blocks}",
                "p_raw": round(r[5], 4),
                "p_holm": round(ph, 4),
            }
        return out

    res = {
        "n_blocks": n_blocks,
        "total_csvs": n_blocks * len(pols),
        "arms": arms,
        f"paired_vs_{target}": paired_for(target),
        "integrity": {
            "ledger_gap_min": min(all_gaps),
            "ledger_gap_median": round(statistics.median(all_gaps), 1),
            "ledger_gap_max": max(all_gaps),
            "t_drops": tot_drops,
            "dt_ms_mean": round(statistics.fmean(all_dts), 1),
            "dt_ms_p99": round(pct(all_dts, 0.99), 1),
            "dt_ms_max": round(max(all_dts), 1),
            "gc_us_mean": round(statistics.fmean(all_gcs), 1),
            "gc_us_p99": round(pct(all_gcs, 0.99), 1),
            "gc_us_max": round(max(all_gcs), 1),
            "temp_max_c": round(max_temp, 1),
            "cpu_khz_set": sorted(khz_set),
        },
    }
    if extra_targets:
        for et in extra_targets:
            res[f"paired_vs_{et}"] = paired_for(et)
    return res, data


def main():
    # 1. HIL-1 (n=10, 11 arms)
    hil1_pols = ["eff_aimd", "b2_qhat", "yield", "b8_th15", "b8_orig", "b7_wc", "b6_static", "b1_fair", "b9_b1", "b2_offered", "lyap_dpp"]
    hil1, hil1_data = summarize_campaign("hil1_head_n10", hil1_pols, "eff_aimd", 10, extra_targets=["yield"])

    # 4 weight vectors for HIL-1 (n=10, 11 arms)
    wsets = {
        "equal_4": [0.25, 0.25, 0.25, 0.25],
        "grouped_3": [1.0 / 3.0, 1.0 / 6.0, 1.0 / 6.0, 1.0 / 3.0],
        "query_heavy": [0.15, 0.175, 0.175, 0.50],
        "egress_heavy": [0.10, 0.35, 0.35, 0.20],
    }
    wsens = {}
    for wname, (aT, a1, a2, aQ) in wsets.items():
        scores = {}
        for p in hil1_pols:
            vs = hil1_data[p]
            sc = aT * statistics.fmean(v["s_T"] for v in vs) + a1 * statistics.fmean(v["s_E1"] for v in vs) + a2 * statistics.fmean(v["s_E2"] for v in vs) + aQ * statistics.fmean(v["s_Q"] for v in vs)
            scores[p] = round(sc, 4)
        wsens[wname] = {"weights": [round(x, 4) for x in (aT, a1, a2, aQ)], "ranked": sorted(scores.items(), key=lambda kv: -kv[1])}
    hil1["weight_sensitivity_4vectors"] = wsens

    # 2. HIL-6 (3xESP32, n=8, 4 arms)
    hil6, _ = summarize_campaign("hil6_esp32_head_n8", ["eff_aimd", "b8_orig", "yield", "b1_fair"], "eff_aimd", 8, extra_targets=["yield"])

    # 3. HIL-7 (C_cpu=2, n=10, 2 arms) + TOST
    hil7, hil7_data = summarize_campaign("hil7_c2_head_n10", ["yield", "fair"], "yield", 10)
    rels7 = [100.0 * (y["x"] - f["x"]) / f["x"] for y, f in zip(hil7_data["yield"], hil7_data["fair"])]
    lo90, hi90 = boot_ci(rels7, alpha=0.10)
    m7 = statistics.fmean(rels7)
    sd7 = statistics.stdev(rels7)
    t_half = 1.8331 * sd7 / math.sqrt(len(rels7))
    clean_rels7 = [100.0 * (y["x"] - f["x"]) / f["x"] for y, f in zip(hil7_data["yield"], hil7_data["fair"]) if y["d_to"] <= 50 and f["d_to"] <= 50]
    lo90_c, hi90_c = boot_ci(clean_rels7, alpha=0.10)
    hil7["tost_1pct"] = {
        "n": 10,
        "mean_rel_pct": round(m7, 3),
        "sd_rel_pct": round(sd7, 3),
        "boot90": [round(lo90, 2), round(hi90, 2)],
        "t90": [round(m7 - t_half, 2), round(m7 + t_half, 2)],
        "pass": bool(-1.0 <= lo90 and hi90 <= 1.0 and -1.0 <= (m7 - t_half) and (m7 + t_half) <= 1.0),
        "excl_r3_spike_n9": {
            "n": len(clean_rels7),
            "mean_rel_pct": round(statistics.fmean(clean_rels7), 3),
            "boot90": [round(lo90_c, 2), round(hi90_c, 2)],
        },
    }

    # 4. HIL-8b (0.80P, q=0.90, n=8, 4 arms)
    hil8b, _ = summarize_campaign("hil8b_q90_head_n8", ["b8_th15", "b8_orig", "eff_aimd", "yield"], "eff_aimd", 8, extra_targets=["yield"])

    # 5. HIL-5 (tc netem w/ B1, n=8, 4 arms)
    hil5, _ = summarize_campaign("hil5_netem_head_n8", ["b8_orig", "eff_aimd", "yield", "b1_fair"], "eff_aimd", 8, extra_targets=["yield"])

    # 5b. HIL-2b (0.50P, q=0.50, n=8, 3 arms) & HIL-4 (Dead E1, n=8, 3 arms) from batchD
    hil2b = None
    if os.path.isdir(os.path.join(HIL_V2, "hil2b_050P_head_n8")):
        hil2b, _ = summarize_campaign("hil2b_050P_head_n8", ["eff_aimd", "yield", "b8_orig"], "eff_aimd", 8, extra_targets=["yield"])
    hil4 = None
    if os.path.isdir(os.path.join(HIL_V2, "hil4_dead_head_n8")):
        hil4, _ = summarize_campaign("hil4_dead_head_n8", ["eff_aimd", "yield", "b8_orig"], "eff_aimd", 8, extra_targets=["yield"])

    # 6. Outage-Recovery (15 min = 900s)
    op = os.path.join(HIL_V2, "outage_recovery", "eff_aimd_outage_15m.csv")
    with open(op) as f:
        orows = list(csv.DictReader(f))
    rl = orows[-1]
    odts = [float(r["dt_ms"]) for r in orows]
    ogcs = [float(r["gc_pause_us"]) for r in orows]
    out_seg = [r for r in orows if float(r["t_s"]) < 300.0]
    rec_seg = [r for r in orows if float(r["t_s"]) >= 300.0]
    def seg_qrej(seg):
        qa = float(seg[-1]["q_ans"]) - float(seg[0]["q_ans"])
        qr = float(seg[-1]["q_rej"]) - float(seg[0]["q_rej"])
        p99s = [float(r["q_p99_ms"]) for r in seg if float(r["q_p99_ms"]) > 0]
        dts_s = [float(r["dt_ms"]) for r in seg]
        return {
            "q_rej_pct": round(100.0 * qr / (qa + qr), 2) if (qa + qr) > 0 else 0.0,
            "q_p99_ms": round(statistics.fmean(p99s), 2) if p99s else 0.0,
            "dt_ms_mean": round(statistics.fmean(dts_s), 1),
            "dt_ms_p99": round(pct(dts_s, 0.99), 1),
            "dt_ms_max": round(max(dts_s), 1),
            "rem_start": int(float(seg[0]["sqlite_rem"])),
            "rem_end": int(float(seg[-1]["sqlite_rem"])),
        }
    tp = os.path.join(HIL_V2, "outage_recovery", "tegrastats-eff_aimd_outage_15m.log")
    temps = []
    if os.path.exists(tp):
        for line in open(tp):
            m = re.search(r"CPU@([0-9.]+)C", line)
            if m:
                temps.append(float(m.group(1)))
    ogap = (int(float(rl["e1_crt"])) + int(float(rl["e2_crt"]))) - (int(float(rl["e1_ack"])) + int(float(rl["e2_ack"]))) - int(float(rl["sqlite_rem"]))
    outage_rec = {
        "duration_s": round(float(rl["t_s"]), 1),
        "epochs": len(orows),
        "ledger_gap": ogap,
        "t_drops": sum(int(float(r["t_drops"])) for r in orows),
        "max_wal_mb": round(max(int(float(r["wal_bytes"])) for r in orows) / 1e6, 2),
        "end_wal_mb": round(int(float(rl["wal_bytes"])) / 1e6, 2),
        "e1_crt": int(float(rl["e1_crt"])),
        "e2_crt": int(float(rl["e2_crt"])),
        "e1_ack": int(float(rl["e1_ack"])),
        "e2_ack": int(float(rl["e2_ack"])),
        "end_sqlite_rem": int(float(rl["sqlite_rem"])),
        "dt_ms_mean": round(statistics.fmean(odts), 1),
        "dt_ms_p50": round(pct(odts, 0.50), 1),
        "dt_ms_p95": round(pct(odts, 0.95), 1),
        "dt_ms_p99": round(pct(odts, 0.99), 1),
        "dt_ms_max": round(max(odts), 1),
        "gc_us_mean": round(statistics.fmean(ogcs), 1),
        "gc_us_p99": round(pct(ogcs, 0.99), 1),
        "gc_us_max": round(max(ogcs), 1),
        "outage_0_300s": seg_qrej(out_seg),
        "recovery_300_900s": seg_qrej(rec_seg),
        "cpu_temp_c": {"min": round(min(temps), 1), "mean": round(statistics.fmean(temps), 1), "max": round(max(temps), 1)} if temps else None,
    }

    # 5c. HIL-1 Fair-Hyperparameter Ablation (b10_aimd, aimd_th15_c2, n=10, seeds 1001..1010)
    hil1_fair_ablation = None
    fair_dir = os.path.join(HIL_V2, "hil1_fair_head_n10")
    if os.path.isdir(fair_dir):
        ref_vs = hil1_data["eff_aimd"]
        fair_arms = {}
        fair_paired = {}
        raw_ps = []
        for pol in ["b10_aimd", "aimd_th15_c2"]:
            vs = [load_run_v2(os.path.join(fair_dir, f"{pol}-r{b}.csv")) for b in range(1, 11)]
            all_dt = [d for v in vs for d in v["dt_list"]]
            all_gc = [g for v in vs for g in v["gc_list"]]
            gaps = [v["gap"] for v in vs]
            fair_arms[pol] = {
                "n": 10,
                "xtilde": round(statistics.fmean(v["x"] for v in vs), 4),
                "s_T": round(statistics.fmean(v["s_T"] for v in vs), 3),
                "s_E1": round(statistics.fmean(v["s_E1"] for v in vs), 3),
                "s_E2": round(statistics.fmean(v["s_E2"] for v in vs), 3),
                "s_Q": round(statistics.fmean(v["s_Q"] for v in vs), 3),
                "omega_E1": round(statistics.fmean(v["omega_E1"] for v in vs), 3),
                "omega_E2": round(statistics.fmean(v["omega_E2"] for v in vs), 3),
                "q_rej_pct": round(statistics.fmean(v["q_rej_pct"] for v in vs), 2),
                "q_p99_ms": round(statistics.fmean(v["q_p99_ms"] for v in vs), 1),
                "sum_E_ack": round(statistics.fmean(v["sum_E_ack"] for v in vs), 1),
                "sqlite_rem": round(statistics.fmean(v["sqlite_rem"] for v in vs), 1),
                "qerr": round(max(v["qerr"] for v in vs), 3),
                "overrun_pct": round(statistics.fmean(v["overrun_pct"] for v in vs), 2),
                "dt_ms_mean": round(statistics.fmean(all_dt), 1),
                "dt_ms_p50": round(pct(all_dt, 0.50), 1),
                "dt_ms_p95": round(pct(all_dt, 0.95), 1),
                "dt_ms_p99": round(pct(all_dt, 0.99), 1),
                "dt_ms_max": round(max(all_dt), 1),
                "dt_gt_1s": sum(1 for d in all_dt if d > 1000.0),
                "dt_epochs": len(all_dt),
                "gc_us_mean": round(statistics.fmean(all_gc), 1),
                "gc_us_p99": round(pct(all_gc, 0.99), 1),
                "gc_us_max": round(max(all_gc), 1),
                "gap_min": min(gaps),
                "gap_median": round(statistics.median(gaps), 1),
                "gap_max": max(gaps),
                "t_drops": sum(v["t_drops"] for v in vs),
                "temp_max_c": round(max(v["temp_max"] for v in vs), 1),
                "wal_max_mb": round(max(v["wal_bytes"] for v in vs) / 1e6, 2),
            }
            diffs = [r["x"] - v["x"] for r, v in zip(ref_vs, vs)]
            rels = [100.0 * (r["x"] - v["x"]) / v["x"] for r, v in zip(ref_vs, vs)]
            ci_lo, ci_hi = boot_ci(rels, alpha=0.05)
            p_raw = exact_sign_flip_p(diffs)
            wins = sum(1 for d in diffs if d > 0)
            fair_paired[pol] = {
                "rel_pct": round(100.0 * (statistics.fmean(r["x"] for r in ref_vs) - statistics.fmean(v["x"] for v in vs)) / statistics.fmean(v["x"] for v in vs), 2),
                "ci95": [round(ci_lo, 2), round(ci_hi, 2)],
                "wins": f"{wins}/10",
                "p_raw": round(p_raw, 4),
            }
            raw_ps.append((pol, p_raw))
        # Holm correction m=2
        raw_ps.sort(key=lambda kv: kv[1])
        m_adj = len(raw_ps)
        running_max = 0.0
        for idx, (pol, pr) in enumerate(raw_ps):
            adj = min(1.0, (m_adj - idx) * pr)
            running_max = max(running_max, adj)
            fair_paired[pol]["p_holm"] = round(running_max, 4)
        hil1_fair_ablation = {
            "total_csvs": 20,
            "reference": "eff_aimd (hil1_head_n10)",
            "arms": fair_arms,
            "paired_vs_eff_aimd": fair_paired,
        }

    # 5d. HIL-1 Async Passive WAL Verification (n=5, D2_ASYNC_WAL_CKPT=1)
    hil1_async_wal = None
    async_dir = os.path.join(HIL_V2, "hil1_async_wal_n5")
    if os.path.isdir(async_dir):
        vs = [load_run_v2(os.path.join(async_dir, f"eff_aimd_async-r{b}.csv")) for b in range(1, 6)]
        all_dt = [d for v in vs for d in v["dt_list"]]
        all_gc = [g for v in vs for g in v["gc_list"]]
        gaps = [v["gap"] for v in vs]
        hil1_async_wal = {
            "total_csvs": 5,
            "n": 5,
            "xtilde": round(statistics.fmean(v["x"] for v in vs), 4),
            "s_E1": round(statistics.fmean(v["s_E1"] for v in vs), 3),
            "s_E2": round(statistics.fmean(v["s_E2"] for v in vs), 3),
            "s_Q": round(statistics.fmean(v["s_Q"] for v in vs), 3),
            "omega_E1": round(statistics.fmean(v["omega_E1"] for v in vs), 3),
            "omega_E2": round(statistics.fmean(v["omega_E2"] for v in vs), 3),
            "q_rej_pct": round(statistics.fmean(v["q_rej_pct"] for v in vs), 2),
            "q_p99_ms": round(statistics.fmean(v["q_p99_ms"] for v in vs), 1),
            "dt_ms_mean": round(statistics.fmean(all_dt), 1),
            "dt_ms_p50": round(pct(all_dt, 0.50), 1),
            "dt_ms_p95": round(pct(all_dt, 0.95), 1),
            "dt_ms_p99": round(pct(all_dt, 0.99), 1),
            "dt_ms_max": round(max(all_dt), 1),
            "dt_gt_1s": sum(1 for d in all_dt if d > 1000.0),
            "dt_epochs": len(all_dt),
            "gc_us_mean": round(statistics.fmean(all_gc), 1),
            "gc_us_p99": round(pct(all_gc, 0.99), 1),
            "gap_min": min(gaps),
            "gap_median": round(statistics.median(gaps), 1),
            "gap_max": max(gaps),
            "t_drops": sum(v["t_drops"] for v in vs),
            "wal_max_mb": round(max(v["wal_bytes"] for v in vs) / 1e6, 2),
            "temp_max_c": round(max(v["temp_max"] for v in vs), 1),
        }

    # Load JSA Simulation Upgrades
    sim1_up = json.load(open(os.path.join(SIM_DIR, "jsa_upgrade_sim1.json")))
    sim4_up = json.load(open(os.path.join(SIM_DIR, "jsa_upgrade_sim4_30cell.json")))
    sim7_up = json.load(open(os.path.join(SIM_DIR, "jsa_upgrade_sim7_sensitivity.json")))

    # Merge into MASTER_NUMBERS.json
    master = json.load(open(MASTER_PATH))
    total_csvs = 227 + (24 if hil2b else 0) + (24 if hil4 else 0) + (20 if hil1_fair_ablation else 0) + (5 if hil1_async_wal else 0)
    master["hil_v2_head"] = {
        "binary": "gatewayingest-jsa-v2 (patched SQLite busy_timeout=5000 + dynamic epochDeadline + eff_aimd c_min=2 + lyapunov_dpp + b10_aimd + optional D2_ASYNC_WAL_CKPT)",
        "total_campaign_csvs": total_csvs,
        "pilot_csvs": 9,
        "hil1": hil1,
        "hil1_fair_ablation": hil1_fair_ablation,
        "hil1_async_wal": hil1_async_wal,
        "hil6": hil6,
        "hil7": hil7,
        "hil8b": hil8b,
        "hil5": hil5,
        "hil2b": hil2b,
        "hil4": hil4,
        "outage_recovery": outage_rec,
    }
    master["sim_jsa_upgrade"] = {
        "sim1_n30": sim1_up,
        "sim4_30cell_n10": {
            "n_seeds": sim4_up["n_seeds"],
            "c_min_eff_aimd": 1,
            "c_min_aimd_th15": 1,
            "cells_eff_aimd_beats_aimd15": sum(1 for c in sim4_up["cells"] if c["EA_vs_AIMD15_pct"] > 0),
            "cells_tied": sum(1 for c in sim4_up["cells"] if abs(c["EA_vs_AIMD15_pct"]) < 1e-9),
            "cells_p_lt_005": sum(1 for c in sim4_up["cells"] if c["p_EA_vs_AIMD15"] < 0.05),
            "cells_eff_aimd_ge_eff": sum(1 for c in sim4_up["cells"] if c["EFF_AIMD"] >= c["EFF"] - 1e-9),
        },
        "sim7_sensitivity_n5": sim7_up,
    }
    with open(MASTER_PATH, "w") as f:
        json.dump(master, f, indent=2)
    print(f"Updated {MASTER_PATH} successfully!\n")

    # Print concise report for LaTeX tables
    print("=== HIL-1 (n=10, 11 arms) FULL METRICS ===")
    for p in hil1_pols:
        a = hil1["arms"][p]
        pr = hil1["paired_vs_eff_aimd"].get(p, {})
        rel = f"{pr['rel_pct']:+.2f}% [{pr['ci95'][0]:+.2f},{pr['ci95'][1]:+.2f}] {pr['wins']} pH={pr['p_holm']:.4f}" if pr else "(reference)"
        print(f"  {p:<11} X={a['xtilde']:.4f} sE={a['s_E1']:.3f}/{a['s_E2']:.3f} sQ={a['s_Q']:.3f} om={a['omega_E1']:.3f}/{a['omega_E2']:.3f} Qrej={a['q_rej_pct']:5.2f}% p99={a['q_p99_ms']:4.1f} sumE={a['sum_E_ack']:6.1f} rem={a['sqlite_rem']:6.1f} Qerr={a['qerr']:.3f}(ov={a['overrun_pct']:.1f}%) dt={a['dt_ms_mean']:.1f}/{a['dt_ms_p99']:.1f}/{a['dt_ms_max']:.1f} gc={a['gc_us_mean']:.0f}/{a['gc_us_p99']:.0f}/{a['gc_us_max']:.0f} | {rel}")

    print("\n=== HIL-1 4-WEIGHT SENSITIVITY TOP-5 ===")
    for wn, wd in wsens.items():
        top5 = ", ".join(f"{k}:{v:.4f}" for k, v in wd["ranked"][:5])
        print(f"  {wn:<13}: {top5}")

    print("\n=== HIL-5 PAIRED VS eff_aimd ===")
    for k, v in hil5["paired_vs_eff_aimd"].items():
        print(f"  eff_aimd vs {k:<10}: {v['rel_pct']:+.2f}% {v['ci95']} {v['wins']} p_raw={v['p_raw']} p_Holm={v['p_holm']}")

    print("\n=== INTEGRITY SUMMARY ===")
    camp_list = [("HIL-1", hil1), ("HIL-6", hil6), ("HIL-7", hil7), ("HIL-8b", hil8b), ("HIL-5", hil5)]
    if hil2b:
        camp_list.append(("HIL-2b", hil2b))
    if hil4:
        camp_list.append(("HIL-4", hil4))
    for cname, cobj in camp_list:
        ig = cobj["integrity"]
        print(f"  {cname:<6}: n_csv={cobj['total_csvs']:3d} gap={ig['ledger_gap_min']}/{ig['ledger_gap_median']}/{ig['ledger_gap_max']} drops={ig['t_drops']} dt={ig['dt_ms_mean']}/{ig['dt_ms_p99']}/{ig['dt_ms_max']}ms gc={ig['gc_us_mean']}/{ig['gc_us_p99']}/{ig['gc_us_max']}us Tmax={ig['temp_max_c']}C khz={ig['cpu_khz_set']}")

    for cname, cobj in [("HIL-2b (0.50P, q=0.50, n=8)", hil2b), ("HIL-4 (Dead E1, n=8)", hil4)]:
        if not cobj:
            continue
        print(f"\n=== {cname} ===")
        for p, a in cobj["arms"].items():
            pr = cobj["paired_vs_eff_aimd"].get(p, {})
            rel = f"{pr['rel_pct']:+.2f}% [{pr['ci95'][0]:+.2f},{pr['ci95'][1]:+.2f}] {pr['wins']} p={pr['p_raw']:.4f}/pH={pr['p_holm']:.4f}" if pr else "(reference)"
            print(f"  {p:<10} X={a['xtilde']:.4f} sE={a['s_E1']:.3f}/{a['s_E2']:.3f} sQ={a['s_Q']:.3f} om={a['omega_E1']:.3f}/{a['omega_E2']:.3f} Qrej={a['q_rej_pct']:5.2f}% p99={a['q_p99_ms']:4.1f} dt={a['dt_ms_mean']:.1f}/{a['dt_ms_p99']:.1f}/{a['dt_ms_max']:.1f} gc={a['gc_us_mean']:.0f} | {rel}")

    if hil1_fair_ablation:
        print(f"\n=== HIL-1 FAIR-HYPERPARAMETER ABLATION (n=10, c_min=2, +2/ep) [total_clean_csvs={total_csvs}] ===")
        for pol, a in hil1_fair_ablation["arms"].items():
            pr = hil1_fair_ablation["paired_vs_eff_aimd"][pol]
            print(f"  {pol:<13} X={a['xtilde']:.4f} sE={a['s_E1']:.3f}/{a['s_E2']:.3f} sQ={a['s_Q']:.3f} om={a['omega_E1']:.3f}/{a['omega_E2']:.3f} Qrej={a['q_rej_pct']:5.2f}% p99={a['q_p99_ms']:4.1f} Qerr={a['qerr']:.3f}(ov={a['overrun_pct']:.1f}%) dt={a['dt_ms_mean']:.1f}/{a['dt_ms_p50']:.1f}/{a['dt_ms_p95']:.1f}/{a['dt_ms_p99']:.1f}/{a['dt_ms_max']:.1f} >1s={a['dt_gt_1s']}/{a['dt_epochs']} gc={a['gc_us_mean']:.0f} gap={a['gap_min']}/{a['gap_median']}/{a['gap_max']} drops={a['t_drops']} Tmax={a['temp_max_c']}C | vs EFF+AIMD: {pr['rel_pct']:+.2f}% [{pr['ci95'][0]:+.2f},{pr['ci95'][1]:+.2f}] {pr['wins']} p={pr['p_raw']:.4f}/pH={pr['p_holm']:.4f}")
    if hil1_async_wal:
        a = hil1_async_wal
        print(f"\n=== HIL-1 ASYNC PASSIVE WAL (D2_ASYNC_WAL_CKPT=1, n=5) ===")
        print(f"  eff_aimd_async X={a['xtilde']:.4f} sE={a['s_E1']:.3f}/{a['s_E2']:.3f} sQ={a['s_Q']:.3f} om={a['omega_E1']:.3f}/{a['omega_E2']:.3f} Qrej={a['q_rej_pct']:5.2f}% p99={a['q_p99_ms']:4.1f} dt={a['dt_ms_mean']:.1f}/{a['dt_ms_p50']:.1f}/{a['dt_ms_p95']:.1f}/{a['dt_ms_p99']:.1f}/{a['dt_ms_max']:.1f} >1s={a['dt_gt_1s']}/{a['dt_epochs']} gc={a['gc_us_mean']:.0f}/{a['gc_us_p99']:.0f} gap={a['gap_min']}/{a['gap_median']}/{a['gap_max']} drops={a['t_drops']} wal_max={a['wal_max_mb']:.2f}MB Tmax={a['temp_max_c']}C")


if __name__ == "__main__":
    main()
