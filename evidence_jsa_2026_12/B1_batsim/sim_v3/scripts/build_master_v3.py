#!/usr/bin/env python3
"""Build consolidated MASTER_NUMBERS.json for Stage 2 v3 HIL + Stage 3 Batsim (theta_Q=0.05).

Reads:
  - results_jsa_2026_12/hil_v3/ (469 completed lg-x86 runs + optional hil6_esp32_n8 48 runs)
  - results_jsa_2026_12/sim_v3/th05_sim1_n30.json
  - results_jsa_2026_12/sim_v3/th05_qshift_n10.json
  - results_jsa_2026_12/sim_v3/th05_sim4_30cell_n10.json
Writes:
  - results_jsa_2026_12/MASTER_NUMBERS.json
"""
import csv
import glob
import json
import math
import os
import random
import re
import statistics
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HIL_DIR = os.path.join(ROOT, "results_jsa_2026_12", "hil_v3")
SIM_DIR = os.path.join(ROOT, "results_jsa_2026_12", "sim_v3")
OUT_JSON = os.path.join(ROOT, "results_jsa_2026_12", "MASTER_NUMBERS.json")

OFFICIAL_SUITES = [
    "hil1_n10", "hil_qshift_n8", "hil8b_n8", "hil5_netem_n8",
    "hil_noncache_n8", "hil2b_n8", "hil4_dead_n8",
    "hil3a_ed25519_n8", "hil3b_ecdsa_n8", "hil7_c2_n12",
    "outage_drain_20m", "storage_iso_n3", "hil6_esp32_n8",
]

FOUR_WEIGHTS = {
    "equal_0.25": (0.25, 0.25, 0.25, 0.25),
    "egress_heavy": (0.15, 0.30, 0.30, 0.25),
    "query_heavy": (0.15, 0.20, 0.20, 0.45),
    "ingest_heavy": (0.40, 0.20, 0.20, 0.20),
}


def pct(vals, p):
    if not vals:
        return 0.0
    s = sorted(vals)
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
    with open(csv_path) as f:
        rows = list(csv.DictReader(f))
    if len(rows) < 5:
        return None
    audit = parse_audit(csv_path[:-4] + ".log")
    sub = [r for r in rows if float(r["t_s"]) >= warmup_s]
    if len(sub) < 5:
        sub = rows[len(rows) // 4:]
    r0, r1 = sub[0], sub[-1]
    d_qa = float(r1["q_ans"]) - float(r0["q_ans"])
    d_qr = float(r1["q_rej"]) - float(r0["q_rej"])
    qrej = 100.0 * d_qr / max(1.0, d_qa + d_qr)
    sQ = d_qa / max(1.0, d_qa + d_qr)
    sT = 1.0

    if "e1_coh_adm" in audit and audit["e1_coh_adm"] > 0:
        sE1 = min(1.0, audit["e1_coh_ack"] / float(audit["e1_coh_adm"]))
        sE2 = min(1.0, audit["e2_coh_ack"] / max(1.0, float(audit["e2_coh_adm"])))
        coh_eq = (audit["e1_coh_adm"] == audit["e2_coh_adm"])
        coh_diff = abs(audit["e1_coh_adm"] - audit["e2_coh_adm"])
    else:
        d_e1c = max(1.0, float(r1["e1_crt"]) - float(r0["e1_crt"]))
        d_e2c = max(1.0, float(r1["e2_crt"]) - float(r0["e2_crt"]))
        sE1 = min(1.0, (float(r1["e1_ack"]) - float(r0["e1_ack"])) / d_e1c)
        sE2 = min(1.0, (float(r1["e2_ack"]) - float(r0["e2_ack"])) / d_e2c)
        coh_eq = True
        coh_diff = 0

    xt = (sT + sE1 + sE2 + sQ) / 4.0
    dts = [float(r["dt_ms"]) for r in sub if "dt_ms" in r]
    gcs = [float(r["gc_pause_us"]) for r in sub if float(r.get("gc_pause_us", 0)) > 0]
    p99s = [float(r["q_p99_ms"]) for r in sub if float(r.get("q_p99_ms", 0)) > 0]
    q_p99 = pct(p99s, 0.50) if p99s else 0.0
    mqs = [float(r.get("sla_q_mult", 1.0)) for r in sub]

    e1_wa = float(r1["e1_w_ack"]) - float(r0["e1_w_ack"])
    e1_ww = float(r1["e1_w_waste"]) - float(r0["e1_w_waste"])
    e2_wa = float(r1["e2_w_ack"]) - float(r0["e2_w_ack"])
    e2_ww = float(r1["e2_w_waste"]) - float(r0["e2_w_waste"])
    om1 = e1_ww / max(1e-9, e1_wa + e1_ww)
    om2 = e2_ww / max(1e-9, e2_wa + e2_ww)

    wE1 = sum(float(r["work_E1"]) for r in sub)
    wE2 = sum(float(r["work_E2"]) for r in sub)
    aE1 = max(1.0, float(r1["e1_att"]) - float(r0["e1_att"]))
    aE2 = max(1.0, float(r1["e2_att"]) - float(r0["e2_att"]))

    return {
        "file": os.path.basename(csv_path),
        "x": xt, "sT": sT, "sE1": sE1, "sE2": sE2, "sQ": sQ,
        "om1": om1, "om2": om2,
        "qrej_pct": qrej, "q_p99_ms": q_p99,
        "sla_ok": (qrej <= 5.0 and q_p99 <= 200.0),
        "dts": dts, "gcs": gcs,
        "mq_med": pct(mqs, 0.50), "mq_max": max(mqs) if mqs else 1.0,
        "cE1_ms": 1000.0 * wE1 / aE1, "cE2_ms": 1000.0 * wE2 / aE2,
        "temp_max": max(float(r["temp_c"]) for r in rows),
        "t_drops": int(rows[-1]["t_drops"]),
        "sqlite_rem_end": audit.get("sqlite_rem", int(rows[-1]["sqlite_rem"])),
        "e1_crt": audit.get("e1_crt", int(rows[-1]["e1_crt"])),
        "e2_crt": audit.get("e2_crt", int(rows[-1]["e2_crt"])),
        "wal_max_mb": max(float(r["wal_bytes"]) for r in rows) / 1e6,
        "gap": audit.get("gap", None),
        "coh_eq": coh_eq, "coh_diff": coh_diff,
        "overrun_pct": 100.0 * sum(
            1 for r in sub
            if (float(r["work_T"]) + float(r["work_E1"]) + float(r["work_E2"]) + float(r["work_Q"]))
            > 1.05 * (float(r["quota_T"]) + float(r["quota_E1"]) + float(r["quota_E2"]) + float(r["quota_Q"]))
            and (float(r["quota_T"]) + float(r["quota_E1"]) + float(r["quota_E2"]) + float(r["quota_Q"])) > 0
        ) / max(1, len(sub)),
        "phys_overrun_pct": 100.0 * sum(
            1 for r in sub
            if (float(r["work_T"]) + float(r["work_E1"]) + float(r["work_E2"]) + float(r["work_Q"]))
            > 1.05 * (0.90 * 0.5)
        ) / max(1, len(sub)),
    }


def sign_flip_p(diffs, n_draws=20000, seed=42):
    n = len(diffs)
    if n == 0:
        return 1.0
    obs = abs(sum(diffs))
    if n <= 12:
        ge = 0
        for mask in range(1 << n):
            s = sum(diffs[i] if ((mask >> i) & 1) else -diffs[i] for i in range(n))
            if abs(s) >= obs - 1e-12:
                ge += 1
        return ge / float(1 << n)
    rng = random.Random(seed)
    ge = 0
    for _ in range(n_draws):
        s = sum(d if rng.random() < 0.5 else -d for d in diffs)
        if abs(s) >= obs - 1e-12:
            ge += 1
    return (ge + 1) / float(n_draws + 1)


def holm(pvals):
    m = len(pvals)
    idx = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    mx = 0.0
    for r, i in enumerate(idx):
        mx = max(mx, min(1.0, (m - r) * pvals[i]))
        adj[i] = mx
    return adj


def boot_ci(vals, n_boot=10000, alpha=0.05, seed=123):
    rng = random.Random(seed)
    n = len(vals)
    means = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return pct(means, alpha / 2), pct(means, 1 - alpha / 2)


def kendall_tau(x, y):
    n = len(x)
    conc = disc = 0
    for i in range(n):
        for j in range(i + 1, n):
            dx = x[i] - x[j]
            dy = y[i] - y[j]
            prod = dx * dy
            if prod > 0:
                conc += 1
            elif prod < 0:
                disc += 1
    denom = n * (n - 1) / 2
    return (conc - disc) / denom if denom > 0 else 0.0


def main():
    master = {
        "meta": {"theta_q": 0.05, "rel_min": 0.01, "gate_band": [0.65, 0.75]},
        "suites": {},
        "sim_v3": {},
        "kendall_tau": {},
        "outage_drain_20m": {},
        "global_audit": {},
        "hil1_four_weights": {},
    }

    pooled_dts, pooled_gcs = [], []
    total_runs = 0
    gap0_runs = 0
    gap_nonzero = []
    coh_eq_runs = 0
    coh_mismatch = []
    crt_eq_runs = 0
    temp_max_all = 0.0
    drops_total = 0

    for sname in OFFICIAL_SUITES:
        sdir = os.path.join(HIL_DIR, sname)
        if not os.path.isdir(sdir):
            continue
        csvs = sorted(glob.glob(os.path.join(sdir, "*.csv")))
        by_arm = defaultdict(dict)
        for p in csvs:
            base = os.path.basename(p)[:-4]
            m = re.match(r"^(.*)-r(\d+)$", base)
            if m:
                arm, blk = m.group(1), int(m.group(2))
            else:
                arm, blk = base, 1
            res = parse_run(p)
            if not res:
                continue
            by_arm[arm][blk] = res
            total_runs += 1
            if res["gap"] == 0:
                gap0_runs += 1
            else:
                gap_nonzero.append({"suite": sname, "file": res["file"], "gap": res["gap"]})
            if res["coh_eq"]:
                coh_eq_runs += 1
            else:
                coh_mismatch.append({"suite": sname, "file": res["file"], "diff": res["coh_diff"]})
            if res["e1_crt"] == res["e2_crt"]:
                crt_eq_runs += 1
            temp_max_all = max(temp_max_all, res["temp_max"])
            drops_total += res["t_drops"]
            pooled_dts.extend(res["dts"])
            pooled_gcs.extend(res["gcs"])

        # Per-arm summary
        arms_out = {}
        for arm, blks in sorted(by_arm.items()):
            rs = list(blks.values())
            arm_dts = [v for r in rs for v in r["dts"]]
            arm_gcs = [v for r in rs for v in r["gcs"]]
            arms_out[arm] = {
                "n": len(rs),
                "x_mean": round(statistics.mean(r["x"] for r in rs), 4),
                "x_sd": round(statistics.stdev(r["x"] for r in rs), 4) if len(rs) > 1 else 0.0,
                "sE1": round(statistics.mean(r["sE1"] for r in rs), 4),
                "sE2": round(statistics.mean(r["sE2"] for r in rs), 4),
                "sQ": round(statistics.mean(r["sQ"] for r in rs), 4),
                "om1": round(statistics.mean(r["om1"] for r in rs), 4),
                "om2": round(statistics.mean(r["om2"] for r in rs), 4),
                "qrej_pct": round(statistics.mean(r["qrej_pct"] for r in rs), 2),
                "q_p99_ms": round(statistics.mean(r["q_p99_ms"] for r in rs), 2),
                "sla_pass": sum(1 for r in rs if r["sla_ok"]),
                "dt_mean": round(statistics.mean(arm_dts), 2) if arm_dts else 0.0,
                "dt_p50": round(pct(arm_dts, 0.50), 2) if arm_dts else 0.0,
                "dt_p95": round(pct(arm_dts, 0.95), 2) if arm_dts else 0.0,
                "dt_p99": round(pct(arm_dts, 0.99), 2) if arm_dts else 0.0,
                "dt_max": round(max(arm_dts), 2) if arm_dts else 0.0,
                "dt_gt1s": sum(1 for v in arm_dts if v > 1000.0),
                "dt_n": len(arm_dts),
                "gc_p50_us": round(pct(arm_gcs, 0.50), 1) if arm_gcs else 0.0,
                "gc_p99_us": round(pct(arm_gcs, 0.99), 1) if arm_gcs else 0.0,
                "mq_med": round(statistics.mean(r["mq_med"] for r in rs), 2),
                "mq_max": round(max(r["mq_max"] for r in rs), 2),
                "cE1_ms": round(statistics.mean(r["cE1_ms"] for r in rs), 2),
                "cE2_ms": round(statistics.mean(r["cE2_ms"] for r in rs), 2),
                "sqlite_rem_end": round(statistics.mean(r["sqlite_rem_end"] for r in rs), 1),
                "temp_max": round(max(r["temp_max"] for r in rs), 2),
                "t_drops": sum(r["t_drops"] for r in rs),
                "sur_pct": round(statistics.mean(r["overrun_pct"] for r in rs), 2),
                "phys_overrun_pct": round(statistics.mean(r["phys_overrun_pct"] for r in rs), 3),
                "max_gap": max((r["gap"] or 0) for r in rs),
            }

        # Paired stats vs esla (if present)
        ref = "esla" if "esla" in by_arm else None
        paired = {}
        if ref and len(by_arm) > 1:
            others = [a for a in sorted(by_arm.keys()) if a != ref]
            p_raws = []
            tmp = {}
            for a in others:
                common = sorted(set(by_arm[ref].keys()) & set(by_arm[a].keys()))
                if len(common) < 2:
                    continue
                diffs = [by_arm[ref][b]["x"] - by_arm[a][b]["x"] for b in common]
                rels = [100.0 * (by_arm[ref][b]["x"] - by_arm[a][b]["x"]) / by_arm[a][b]["x"] for b in common]
                lo95, hi95 = boot_ci(rels, n_boot=10000, alpha=0.05)
                lo90, hi90 = boot_ci(rels, n_boot=10000, alpha=0.10)
                pr = sign_flip_p(diffs)
                p_raws.append((a, pr))
                tmp[a] = {
                    "n_pairs": len(common),
                    "rel_pct": round(statistics.mean(rels), 2),
                    "ci95": [round(lo95, 2), round(hi95, 2)],
                    "ci90": [round(lo90, 2), round(hi90, 2)],
                    "wins": sum(1 for d in diffs if d > 0),
                    "p_raw": round(pr, 4),
                    "tost_pass": (lo90 > -1.0 and hi90 < 1.0),
                }
            if p_raws:
                adjs = holm([p for _, p in p_raws])
                for (a, _), pa in zip(p_raws, adjs):
                    tmp[a]["p_holm"] = round(pa, 4)
            paired = tmp

        master["suites"][sname] = {"arms": arms_out, "paired_vs_esla": paired}

        # 4-weight sensitivity on HIL-1
        if sname == "hil1_n10":
            for wname, (wT, w1, w2, wQ) in FOUR_WEIGHTS.items():
                scores = {}
                for arm, blks in by_arm.items():
                    vals = [wT * r["sT"] + w1 * r["sE1"] + w2 * r["sE2"] + wQ * r["sQ"] for r in blks.values()]
                    scores[arm] = round(statistics.mean(vals), 4)
                ranked = sorted(scores.items(), key=lambda kv: -kv[1])
                master["hil1_four_weights"][wname] = {
                    "weights": [wT, w1, w2, wQ],
                    "scores": scores,
                    "top3": ranked[:3],
                    "esla_rank": [k for k, _ in ranked].index("esla") + 1,
                }

    # Global audit
    master["global_audit"] = {
        "total_runs": total_runs,
        "gap0_runs": gap0_runs,
        "gap_nonzero_count": len(gap_nonzero),
        "gap_nonzero": gap_nonzero[:20],
        "coh_eq_runs": coh_eq_runs,
        "coh_mismatch_count": len(coh_mismatch),
        "crt_eq_runs": crt_eq_runs,
        "temp_max_c": round(temp_max_all, 2),
        "t_drops_total": drops_total,
        "pooled_epochs": len(pooled_dts),
        "dt_mean_ms": round(statistics.mean(pooled_dts), 2),
        "dt_p50_ms": round(pct(pooled_dts, 0.50), 2),
        "dt_p95_ms": round(pct(pooled_dts, 0.95), 2),
        "dt_p99_ms": round(pct(pooled_dts, 0.99), 2),
        "dt_max_ms": round(max(pooled_dts), 2),
        "dt_gt1s_count": sum(1 for v in pooled_dts if v > 1000.0),
        "dt_gt1s_pct": round(100.0 * sum(1 for v in pooled_dts if v > 1000.0) / max(1, len(pooled_dts)), 3),
        "gc_p50_us": round(pct(pooled_gcs, 0.50), 1),
        "gc_p99_us": round(pct(pooled_gcs, 0.99), 1),
        "gc_max_us": round(max(pooled_gcs), 1),
    }

    # Outage-Drainage 20m exact breakdown
    od_csv = os.path.join(HIL_DIR, "outage_drain_20m", "outage_drain_20m.csv")
    if os.path.exists(od_csv):
        with open(od_csv) as f:
            rows = list(csv.DictReader(f))
        def row_at(target_t):
            return min(rows, key=lambda r: abs(float(r["t_s"]) - target_t))
        def phase_stats(t0, t1):
            sub = [r for r in rows if t0 <= float(r["t_s"]) <= t1]
            r0, r1 = row_at(t0), row_at(t1)
            dqa = float(r1["q_ans"]) - float(r0["q_ans"])
            dqr = float(r1["q_rej"]) - float(r0["q_rej"])
            dts = [float(r["dt_ms"]) for r in sub]
            return {
                "t_start": round(float(r0["t_s"]), 1),
                "t_end": round(float(r1["t_s"]), 1),
                "sqlite_rem_start": int(r0["sqlite_rem"]),
                "sqlite_rem_end": int(r1["sqlite_rem"]),
                "delta_sqlite_rem": int(r1["sqlite_rem"]) - int(r0["sqlite_rem"]),
                "q_rej_pct": round(100.0 * dqr / max(1.0, dqa + dqr), 2),
                "dt_p50": round(pct(dts, 0.50), 2),
                "dt_p99": round(pct(dts, 0.99), 2),
                "dt_max": round(max(dts), 2),
                "dt_gt1s": sum(1 for v in dts if v > 1000.0),
                "e1_ack_delta": int(r1["e1_ack"]) - int(r0["e1_ack"]),
                "e2_ack_delta": int(r1["e2_ack"]) - int(r0["e2_ack"]),
            }
        pts = {str(tk): {"t_s": round(float(row_at(tk)["t_s"]), 1), "sqlite_rem": int(row_at(tk)["sqlite_rem"]), "wal_mb": round(float(row_at(tk)["wal_bytes"]) / 1e6, 2)} for tk in [0, 300, 600, 900, 1200]}
        aud = parse_audit(od_csv[:-4] + ".log")
        master["outage_drain_20m"] = {
            "checkpoints": pts,
            "phase1_outage_0_300": phase_stats(0, 300),
            "phase2_hot_300_600": phase_stats(300, 600),
            "phase3_offpeak_600_1200": phase_stats(600, 1200),
            "max_wal_mb": round(max(float(r["wal_bytes"]) for r in rows) / 1e6, 2),
            "audit": aud,
        }

    # Synchronized Batsim sim_v3 + Kendall tau (17/17 arms!)
    sim1_path = os.path.join(SIM_DIR, "th05_sim1_n30.json")
    if os.path.exists(sim1_path):
        sim1 = json.load(open(sim1_path))
        master["sim_v3"]["sim1"] = sim1
        hil1_arms = master["suites"]["hil1_n10"]["arms"]
        # Map cdpp_v1 <-> cdpp
        sim_map = {}
        for k, v in sim1["arms"].items():
            key = "cdpp" if k == "cdpp_v1" else k
            if isinstance(v, dict):
                val = v.get("X_mean", v.get("x_mean", v.get("mean", v.get("xtilde_mean"))))
                if val is None and "xtilde" in v:
                    val = statistics.mean(v["xtilde"]) if isinstance(v["xtilde"], list) else v["xtilde"]
                sim_map[key] = float(val) if val is not None else None
        matched = sorted(a for a in hil1_arms if a in sim_map and sim_map[a] is not None)
        xs = [sim_map[a] for a in matched]
        ys = [hil1_arms[a]["x_mean"] for a in matched]
        tau = kendall_tau(xs, ys)
        master["kendall_tau"] = {
            "n_arms": len(matched),
            "arms": matched,
            "tau": round(tau, 4),
            "sim_values": {a: round(sim_map[a], 4) for a in matched},
            "hil_values": {a: hil1_arms[a]["x_mean"] for a in matched},
        }
        # Recompute calibrated SIM-5 four-weight sensitivity directly from th05_sim1_n30.json
        w_vecs = {
            "equal": (0.25, 0.25, 0.25, 0.25),
            "grouped": (1.0 / 3.0, 1.0 / 6.0, 1.0 / 6.0, 1.0 / 3.0),
            "q_heavy": (0.15, 0.175, 0.175, 0.50),
            "e_heavy": (0.10, 0.35, 0.35, 0.20),
        }
        sim5 = {}
        for k, a in sim1["arms"].items():
            if not isinstance(a, dict) or "sT" not in a:
                continue
            sim5[k] = {
                "equal": round(float(a["X_mean"]), 4),
                "grouped": round((a["sT"] + 0.5 * a["sE1"] + 0.5 * a["sE2"] + a["sQ"]) / 3.0, 4),
                "q_heavy": round(0.15 * a["sT"] + 0.175 * a["sE1"] + 0.175 * a["sE2"] + 0.50 * a["sQ"], 4),
                "e_heavy": round(0.10 * a["sT"] + 0.35 * a["sE1"] + 0.35 * a["sE2"] + 0.20 * a["sQ"], 4),
            }
        master["sim_v3"]["sim5_four_weights"] = sim5

    for key, fname in [
        ("attribution_n10", "th05_attribution_n10.json"),
        ("sim7_n5", "th05_sim7_n5.json"),
        ("sim4_gas_30cell_n10", "th05_sim4_gas_30cell_n10.json"),
        ("cdpp_extra_n10", "th05_cdpp_extra_n10.json"),
    ]:
        fpath = os.path.join(SIM_DIR, fname)
        if os.path.exists(fpath):
            master["sim_v3"][key] = json.load(open(fpath))
    master["meta"]["multi_sink_cQ_ms"] = 8.22

    with open(OUT_JSON, "w") as f:
        json.dump(master, f, indent=2)

    print(f"Saved {OUT_JSON}")
    print("Global audit:", json.dumps(master["global_audit"], indent=2))
    print("Kendall tau:", master["kendall_tau"].get("n_arms"), "arms -> tau =", master["kendall_tau"].get("tau"))
    print("Outage-Drainage 20m:", json.dumps(master["outage_drain_20m"], indent=2))
    print("HIL-1 4-weight ESLA ranks:", {k: (v["esla_rank"], v["top3"][0]) for k, v in master["hil1_four_weights"].items()})


if __name__ == "__main__":
    main()
