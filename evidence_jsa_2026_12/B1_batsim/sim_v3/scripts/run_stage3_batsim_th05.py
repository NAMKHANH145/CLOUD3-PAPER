#!/usr/bin/env python3
"""Synchronized Batsim Suite matching Jetson Nano v3 hyperparameters 100%:
  BATSIM_CALIB_Q=1, REL_MIN=0.01, gate=[0.65, 0.75],
  SLA_Q_GUARD=1, SLA_Q_THETA=0.05, MINUP=1.25, KUP=6.0, BDOWN=0.97, MAX=12.0.

Runs:
  [1/3] SIM-1 (n=30, 17 arms) + Channel-aware DPP V-sweep (V in {0.1,1,5,10}, n=10)
  [2/3] SIM-QShift (Q=0.60P, E1=E2=0.20P, q in {0.40, 0.90, 1.00}, n=10)
  [3/3] SIM-4 (30 cells, n=10/cell, 5 arms: esla, bsla, gated_aimd, yield, b8_th15)
"""
import argparse
import concurrent.futures
import json
import os
import random
import statistics
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RUN_PAIR = os.path.join(ROOT, "validation", "batsim", "run_pair.py")
OUT_DIR = os.path.join(ROOT, "results_jsa_2026_12", "sim_v3")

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
        use_port = port + attempt * 5000
        cmd = [sys.executable, RUN_PAIR, "--workload", wl, "--policy", pol,
               "--port", str(use_port), "--seed", str(seed), "--dynamic", "--timeout", "120"]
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


def sign_flip_p(diffs, n_draws=10000, rng_seed=42):
    rng = random.Random(rng_seed)
    obs = abs(sum(diffs))
    ge = 0
    for _ in range(n_draws):
        s = sum(d if rng.getrandbits(1) else -d for d in diffs)
        if abs(s) >= obs - 1e-12:
            ge += 1
    return (ge + 1) / (n_draws + 1)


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
        "wE1": round(statistics.fmean(o["omega_e"]["E1"] for o in objs), 3),
        "wE2": round(statistics.fmean(o["omega_e"]["E2"] for o in objs), 3),
        "Qrej_pct": round(statistics.fmean(qrejs), 2),
        "X_by_seed": [round(x, 6) for x in xs],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)
    port = 40000

    # [1/3] SIM-1 (n=30, 17 arms) + cdpp V-sweep (n=10)
    print("=== [1/3] Synchronized SIM-1 (n=30, theta=0.05) + cdpp V-sweep (n=10) ===", flush=True)
    sim1_specs = [
        ("esla", "eff_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("bsla", "b10_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("gated_aimd", "gated_aimd", AIMD_C2),
        ("b8_rate", "aimd_rate", {"AIMD_NACK_THRESH": "any-1", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "2"}),
        ("b8_th15", "aimd_rate", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
        ("b8_orig", "aimd_static", {"AIMD_NACK_THRESH": "any-1", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
        ("cdpp_v1", "channel_aware_dpp", {"LYAP_V": "1.0"}),
        ("yield", "yield_windowed", {}),
        ("b2_qhat", "b2_qhat", {}),
        ("b7_wc", "equal_cb", {}),
        ("b6_static", "static_tuned", {}),
        ("b5_prio", "fixed_prio", {}),
        ("b3_eevdf", "eevdf_clamp", {}),
        ("b4_wf2q", "wf2q_clamp", {}),
        ("b1_fair", "equal", {}),
        ("b2_offered", "offered_rate", {}),
        ("lyap_dpp", "lyapunov_dpp", {"LYAP_V": "1.0"}),
    ]
    jobs = []
    for name, pol, extra in sim1_specs:
        for s in range(1, 31):
            jobs.append((name, f"s2_jsa_0.80P_q40_s{s}", pol, extra, s, port))
            port += 1
    for V in ("0.1", "5.0", "10.0"):
        for s in range(1, 11):
            jobs.append((f"cdpp_V{V}", f"s2_jsa_0.80P_q40_s{s}", "channel_aware_dpp", {"LYAP_V": V}, s, port))
            port += 1
    by_tag = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        for tag, s, obj in ex.map(run_one, jobs):
            by_tag.setdefault(tag, []).append(obj)
    sim1_out = {}
    for name, _, _ in sim1_specs:
        d = agg(by_tag[name])
        sim1_out[name] = d
        print(f"  {name:12s} X={d['X_mean']:.4f}±{d['X_sd']:.4f} sE={d['sE1']:.3f}/{d['sE2']:.3f} sQ={d['sQ']:.3f} Qrej={d['Qrej_pct']:5.2f}%", flush=True)
    cdpp_vsweep = {"V1.0": agg(by_tag["cdpp_v1"][:10])}
    for V in ("0.1", "5.0", "10.0"):
        cdpp_vsweep[f"V{V}"] = agg(by_tag[f"cdpp_V{V}"])
    with open(os.path.join(OUT_DIR, "th05_sim1_n30.json"), "w") as f:
        json.dump({"theta_q": 0.05, "gain": "G3", "n_seeds": 30, "arms": sim1_out, "cdpp_vsweep_n10": cdpp_vsweep}, f, indent=2)

    # [2/3] SIM-QShift (n=10)
    print("\n=== [2/3] Synchronized SIM-QShift (q in {0.40, 0.90, 1.00}, n=10, theta=0.05) ===", flush=True)
    qs_specs = [
        ("esla", "eff_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("bsla", "b10_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("gated_aimd", "gated_aimd", AIMD_C2),
        ("yield", "yield_windowed", {}),
        ("b1_fair", "equal", {}),
    ]
    jobs = []
    for q in (40, 90, 100):
        for name, pol, extra in qs_specs:
            for s in range(1, 11):
                jobs.append((f"q{q}|{name}", f"s2_jsa_qshift2x_q{q}_s{s}", pol, extra, s, port))
                port += 1
    by_tag = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        for tag, s, obj in ex.map(run_one, jobs):
            by_tag.setdefault(tag, []).append(obj)
    qs_out = {}
    for q in (40, 90, 100):
        key = f"qshift_q{q}"
        qs_out[key] = {name: agg(by_tag[f"q{q}|{name}"]) for name, _, _ in qs_specs}
        ea, ga, ef = qs_out[key]["esla"], qs_out[key]["gated_aimd"], qs_out[key]["yield"]
        print(f"  {key:11s}: ESLA={ea['X_mean']:.4f}(Qrej={ea['Qrej_pct']:4.1f}%) GA={ga['X_mean']:.4f}(Qrej={ga['Qrej_pct']:4.1f}%) EFF={ef['X_mean']:.4f}(Qrej={ef['Qrej_pct']:4.1f}%)", flush=True)
    with open(os.path.join(OUT_DIR, "th05_qshift_n10.json"), "w") as f:
        json.dump({"theta_q": 0.05, "gain": "G3", "n_seeds": 10, "results": qs_out}, f, indent=2)

    # [3/3] SIM-4 (30 cells, n=10/cell, 5 arms = 1500 runs)
    print("\n=== [3/3] Synchronized 30-cell SIM-4 (n=10/cell, theta=0.05) ===", flush=True)
    loads = ["0.48P", "0.65P", "0.80P", "0.92P", "1.05P"]
    qs = [30, 40, 50, 70, 90, 100]
    s4_specs = [
        ("esla", "eff_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("bsla", "b10_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("gated_aimd", "gated_aimd", AIMD_C2),
        ("yield", "yield_windowed", {}),
        ("b8_th15", "aimd_rate", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
    ]
    jobs = []
    for load in loads:
        for q in qs:
            for name, pol, extra in s4_specs:
                for s in range(1, 11):
                    jobs.append((f"{load}_q{q}|{name}", f"s2_jsa_{load}_q{q}_s{s}", pol, extra, s, port))
                    port += 1
    by_tag = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        for tag, s, obj in ex.map(run_one, jobs):
            by_tag.setdefault(tag, []).append(obj)
    cells = []
    for load in loads:
        for q in qs:
            ea = agg(by_tag[f"{load}_q{q}|esla"])
            ba = agg(by_tag[f"{load}_q{q}|bsla"])
            ga = agg(by_tag[f"{load}_q{q}|gated_aimd"])
            ef = agg(by_tag[f"{load}_q{q}|yield"])
            b8 = agg(by_tag[f"{load}_q{q}|b8_th15"])
            de_eff = (ea["X_mean"] - ef["X_mean"]) / ef["X_mean"] * 100.0
            de_ba = (ea["X_mean"] - ba["X_mean"]) / ba["X_mean"] * 100.0
            de_ga = (ea["X_mean"] - ga["X_mean"]) / ga["X_mean"] * 100.0
            de_b8 = (ea["X_mean"] - b8["X_mean"]) / b8["X_mean"] * 100.0
            p_eff = sign_flip_p([x - y for x, y in zip(ea["X_by_seed"], ef["X_by_seed"])])
            p_ga = sign_flip_p([x - y for x, y in zip(ea["X_by_seed"], ga["X_by_seed"])])
            p_b8 = sign_flip_p([x - y for x, y in zip(ea["X_by_seed"], b8["X_by_seed"])])
            cells.append({
                "regime": load, "load": load, "q": q / 100.0,
                "ESLA": ea["X_mean"], "ESLA_Qrej": ea["Qrej_pct"],
                "BSLA": ba["X_mean"], "BSLA_Qrej": ba["Qrej_pct"],
                "GA": ga["X_mean"], "GA_Qrej": ga["Qrej_pct"],
                "EFF": ef["X_mean"], "EFF_Qrej": ef["Qrej_pct"],
                "B8": b8["X_mean"], "B8_Qrej": b8["Qrej_pct"],
                "vsEFF_pct": round(de_eff, 2), "p_ESLA_vs_EFF": round(p_eff, 4),
                "vsBSLA_pct": round(de_ba, 2),
                "vsGA_pct": round(de_ga, 2), "p_ESLA_vs_GA": round(p_ga, 4),
                "vsB8_pct": round(de_b8, 2), "p_ESLA_vs_B8": round(p_b8, 4),
            })
            print(f"  {load} q={q/100:.2f}: ESLA={ea['X_mean']:.4f}(Qrej={ea['Qrej_pct']:4.1f}%) GA={ga['X_mean']:.4f}(Qrej={ga['Qrej_pct']:4.1f}%) B8={b8['X_mean']:.4f} | vsEFF={de_eff:+.2f}% vsGA={de_ga:+.2f}% vsB8={de_b8:+.2f}%", flush=True)
    with open(os.path.join(OUT_DIR, "th05_sim4_30cell_n10.json"), "w") as f:
        json.dump({"theta_q": 0.05, "gain": "G3", "n_seeds": 10, "cells": cells}, f, indent=2)
    print("\n=== SYNCHRONIZED BATSIM theta=0.05 SUITE COMPLETE ===", flush=True)


if __name__ == "__main__":
    main()
