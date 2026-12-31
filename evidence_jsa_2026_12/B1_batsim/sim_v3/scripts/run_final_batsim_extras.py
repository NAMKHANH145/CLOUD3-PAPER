#!/usr/bin/env python3
"""Final 4 synchronized local Batsim sweeps (BATSIM_CALIB_Q=1, theta_Q=0.05):
  (a) SIM-QShift BSLA at q in {0.90, 1.00} (n=10 seeds = 20 runs)
  (b) SIM-4 Gated-AIMD-SLA (30 cells, n=10/cell = 300 runs)
  (c) SIM-7 SLA guard & hysteresis band sensitivity (n=5 seeds = 45 runs)
  (d) Channel-aware DPP V=50 & C-DPP+AIMD V=1 on SIM-1 (n=10 seeds = 20 runs)
Total: 385 runs, 12 workers, raw checkpoint saved before post-processing.
"""
import concurrent.futures
import json
import os
import statistics
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RUN_PAIR = os.path.join(ROOT, "validation", "batsim", "run_pair.py")
SIM_DIR = os.path.join(ROOT, "results_jsa_2026_12", "sim_v3")

BASE_ENV = {
    "BATSIM_CALIB_Q": "1",
    "REL_MIN": "0.01",
    "EFF_AIMD_GATE_LOW": "0.65",
    "EFF_AIMD_GATE_HIGH": "0.75",
}
SLA_G3_TH05 = {
    "SLA_Q_GUARD": "1",
    "SLA_Q_THETA": "0.05",
    "SLA_Q_MINUP": "1.25",
    "SLA_Q_KUP": "6.0",
    "SLA_Q_BDOWN": "0.97",
    "SLA_Q_MAX": "12.0",
}
AIMD_C2 = {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}


def run_one(job):
    tag, wl, pol, extra_env, seed, port = job
    env = dict(os.environ)
    env.update(BASE_ENV)
    env.update(extra_env)
    last_err = None
    for attempt in range(2):
        cmd = [sys.executable, RUN_PAIR, "--workload", wl, "--policy", pol,
               "--port", str(port + attempt * 5000), "--seed", str(seed), "--dynamic", "--timeout", "120"]
        try:
            p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=150)
            if p.returncode == 0:
                for line in reversed(p.stdout.strip().splitlines()):
                    if line.startswith("{"):
                        return tag, seed, json.loads(line)
            last_err = f"rc={p.returncode} {p.stderr[-200:]}"
        except subprocess.TimeoutExpired as e:
            last_err = str(e)
    raise RuntimeError(f"{tag} {wl} {pol} s{seed} failed: {last_err}")


def agg(objs):
    xs = [o["X"] for o in objs]
    qrejs = [100.0 * o["q_rejected"] / max(1, o["q_ans"] + o["q_rejected"]) for o in objs]
    return {
        "X_mean": round(statistics.fmean(xs), 4),
        "X_sd": round(statistics.stdev(xs), 4) if len(xs) > 1 else 0.0,
        "sT": round(statistics.fmean(o["s"]["T"] for o in objs), 3),
        "sE1": round(statistics.fmean(o["s"]["E1"] for o in objs), 3),
        "sE2": round(statistics.fmean(o["s"]["E2"] for o in objs), 3),
        "sQ": round(statistics.fmean(o["s"]["Q"] for o in objs), 3),
        "Qrej_pct": round(statistics.fmean(qrejs), 2),
        "X_by_seed": [round(x, 6) for x in xs],
        "Qrej_by_seed": [round(q, 3) for q in qrejs],
    }


def main():
    port = 55000
    jobs = []

    # (a) SIM-QShift BSLA at q=0.90, 1.00 (n=10)
    for q in (90, 100):
        for s in range(1, 11):
            jobs.append((f"qs|q{q}|bsla", f"s2_jsa_qshift2x_q{q}_s{s}",
                         "b10_aimd", {**AIMD_C2, **SLA_G3_TH05}, s, port))
            port += 1

    # (b) SIM-4 Gated-AIMD-SLA (30 cells, n=10/cell)
    loads = ["0.48P", "0.65P", "0.80P", "0.92P", "1.05P"]
    qs = [100, 90, 70, 50, 40, 30]
    for ld in loads:
        for q in qs:
            for s in range(1, 11):
                jobs.append((f"s4|{ld}|q{q}", f"s2_jsa_{ld}_q{q}_s{s}",
                             "gated_aimd_sla", {**AIMD_C2, **SLA_G3_TH05}, s, port))
                port += 1

    # (c) SIM-7 SLA guard & hysteresis band sensitivity (n=5)
    for k_up in ("3.0", "12.0"):
        for s in range(1, 6):
            jobs.append((f"s7kup|{k_up}", f"s2_jsa_0.80P_q40_s{s}", "eff_aimd",
                         {**AIMD_C2, **SLA_G3_TH05, "SLA_Q_KUP": k_up}, s, port))
            port += 1
    for bd in ("0.95", "0.99"):
        for s in range(1, 6):
            jobs.append((f"s7bd|{bd}", f"s2_jsa_0.80P_q40_s{s}", "eff_aimd",
                         {**AIMD_C2, **SLA_G3_TH05, "SLA_Q_BDOWN": bd}, s, port))
            port += 1
    for mx in ("6.0", "24.0"):
        for s in range(1, 6):
            jobs.append((f"s7mx|{mx}", f"s2_jsa_0.80P_q40_s{s}", "eff_aimd",
                         {**AIMD_C2, **SLA_G3_TH05, "SLA_Q_MAX": mx}, s, port))
            port += 1
    for lo, hi in [("0.60", "0.70"), ("0.65", "0.75"), ("0.70", "0.80")]:
        for s in range(1, 6):
            jobs.append((f"s7band|{lo}-{hi}", f"s2_jsa_0.65P_q40_s{s}", "eff_aimd",
                         {**AIMD_C2, **SLA_G3_TH05, "EFF_AIMD_GATE_LOW": lo, "EFF_AIMD_GATE_HIGH": hi}, s, port))
            port += 1

    # (d) Channel-aware DPP V=50 & C-DPP+AIMD V=1 on SIM-1 (n=10)
    for s in range(1, 11):
        jobs.append(("cdpp|V50", f"s2_jsa_0.80P_q40_s{s}", "channel_aware_dpp", {"LYAP_V": "50.0"}, s, port))
        port += 1
    for s in range(1, 11):
        jobs.append(("cdpp|V1_aimd", f"s2_jsa_0.80P_q40_s{s}", "cdpp_aimd",
                     {"LYAP_V": "1.0", **AIMD_C2}, s, port))
        port += 1

    print(f"Launching {len(jobs)} final Batsim extra runs (12 workers)...", flush=True)
    by_tag = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for i, (tag, s, obj) in enumerate(ex.map(run_one, jobs), 1):
            by_tag.setdefault(tag, []).append((s, obj))
            if i % 50 == 0 or i == len(jobs):
                print(f"  progress {i}/{len(jobs)}", flush=True)

    with open(os.path.join(SIM_DIR, "th05_final_extras_raw.json"), "w") as f:
        json.dump(by_tag, f)

    def sobjs(tag):
        return [o for _, o in sorted(by_tag[tag], key=lambda x: x[0])]

    # (a) Merge BSLA q=0.90, 1.00 into th05_attribution_n10.json
    attr_path = os.path.join(SIM_DIR, "th05_attribution_n10.json")
    attr = json.load(open(attr_path))
    for q in (90, 100):
        attr["qshift"][f"q{q}"]["bsla"] = agg(sobjs(f"qs|q{q}|bsla"))
    with open(attr_path, "w") as f:
        json.dump(attr, f, indent=2)

    # (b) Save SIM-4 Gated-AIMD-SLA 30-cell summary
    cells = {}
    per_load = {}
    all_x, all_q = [], []
    sla_ok = 0
    for ld in loads:
        lx, lq = [], []
        for q in qs:
            d = agg(sobjs(f"s4|{ld}|q{q}"))
            cells[f"{ld}_q{q}"] = d
            lx.append(d["X_mean"])
            lq.append(d["Qrej_pct"])
            all_x.append(d["X_mean"])
            all_q.append(d["Qrej_pct"])
            if d["Qrej_pct"] <= 5.0:
                sla_ok += 1
        per_load[ld] = {"X_mean": round(statistics.fmean(lx), 4), "max_Qrej_pct": round(max(lq), 2)}
    sim4_gas = {
        "theta_q": 0.05, "n_seeds": 10, "policy": "gated_aimd_sla",
        "per_load": per_load,
        "mean_30cell": round(statistics.fmean(all_x), 4),
        "max_Qrej_pct": round(max(all_q), 2),
        "sla_pass_cells": sla_ok,
        "cells": cells,
    }
    with open(os.path.join(SIM_DIR, "th05_sim4_gas_30cell_n10.json"), "w") as f:
        json.dump(sim4_gas, f, indent=2)

    # (c) Merge SLA guard & hysteresis band sensitivity into th05_sim7_n5.json
    sim7_path = os.path.join(SIM_DIR, "th05_sim7_n5.json")
    sim7 = json.load(open(sim7_path))
    sim7["sla_k_up"] = {"3.0": agg(sobjs("s7kup|3.0")), "6.0": sim7["gamma"]["0.125"]["esla"], "12.0": agg(sobjs("s7kup|12.0"))}
    sim7["sla_b_down"] = {"0.95": agg(sobjs("s7bd|0.95")), "0.97": sim7["gamma"]["0.125"]["esla"], "0.99": agg(sobjs("s7bd|0.99"))}
    sim7["sla_m_max"] = {"6.0": agg(sobjs("s7mx|6.0")), "12.0": sim7["gamma"]["0.125"]["esla"], "24.0": agg(sobjs("s7mx|24.0"))}
    sim7["hysteresis_band_065P"] = {b: agg(sobjs(f"s7band|{b}")) for b in ("0.60-0.70", "0.65-0.75", "0.70-0.80")}
    with open(sim7_path, "w") as f:
        json.dump(sim7, f, indent=2)

    # (d) Save C-DPP extra points
    cdpp_extra = {
        "V50.0": agg(sobjs("cdpp|V50")),
        "V1.0_aimd": agg(sobjs("cdpp|V1_aimd")),
    }
    with open(os.path.join(SIM_DIR, "th05_cdpp_extra_n10.json"), "w") as f:
        json.dump(cdpp_extra, f, indent=2)

    print("\n=== (a) SIM-QShift BSLA ===")
    for q in ("q90", "q100"):
        b = attr["qshift"][q]["bsla"]
        print(f"  {q}: X={b['X_mean']:.4f}±{b['X_sd']:.4f} sE={b['sE1']:.3f}/{b['sE2']:.3f} sQ={b['sQ']:.3f} Qrej={b['Qrej_pct']}%")
    print("\n=== (b) SIM-4 Gated-AIMD-SLA (30 cells) ===")
    print("  per_load:", per_load)
    print(f"  overall mean={sim4_gas['mean_30cell']:.4f} max_Qrej={sim4_gas['max_Qrej_pct']}% SLA={sla_ok}/30")
    print("\n=== (c) SIM-7 SLA guard & hysteresis band ===")
    print("  k_up  {3,6,12} :", [sim7["sla_k_up"][k]["X_mean"] for k in ("3.0", "6.0", "12.0")])
    print("  b_dn  {.95,.97,.99}:", [sim7["sla_b_down"][k]["X_mean"] for k in ("0.95", "0.97", "0.99")])
    print("  M_max {6,12,24}:", [sim7["sla_m_max"][k]["X_mean"] for k in ("6.0", "12.0", "24.0")])
    print("  band  0.65P    :", {k: (v["X_mean"], v["Qrej_pct"]) for k, v in sim7["hysteresis_band_065P"].items()})
    print("\n=== (d) C-DPP Extra (SIM-1, n=10) ===")
    print("  V=50.0   :", cdpp_extra["V50.0"]["X_mean"], cdpp_extra["V50.0"]["Qrej_pct"])
    print("  V=1+AIMD :", cdpp_extra["V1.0_aimd"]["X_mean"], cdpp_extra["V1.0_aimd"]["Qrej_pct"])


if __name__ == "__main__":
    main()
