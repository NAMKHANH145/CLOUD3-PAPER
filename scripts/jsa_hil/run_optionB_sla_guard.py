#!/usr/bin/env python3
"""Option B: Closed-Loop SLA Query Guard m_Q(t) verification on calibrated Batsim.
  1. Quick Gain Check (n=5) on 0.80P, q in {0.40, 0.90, 1.00} for G1, G2, G3.
  2. Test (a) (n=10): 0.80P q={0.40,0.90,1.00}, 0.92P/1.05P q={0.90,1.00}.
  3. Test (b) (n=10): SIM-QShift (Q=0.60P, E1=E2=0.20P) q={0.40,0.90,1.00}.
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
OUT_PATH = os.path.join(OUT_DIR, "optionB_sla_guard.json")

BASE_ENV = {
    "BATSIM_CALIB_Q": "1",
    "REL_MIN": "0.01",
    "EFF_AIMD_GATE_LOW": "0.65",
    "EFF_AIMD_GATE_HIGH": "0.75",
}

GAINS = {
    "G1": {"SLA_Q_GUARD": "1", "SLA_Q_THETA": "0.02", "SLA_Q_MINUP": "1.15", "SLA_Q_KUP": "4.0", "SLA_Q_BDOWN": "0.96", "SLA_Q_MAX": "8.0"},
    "G2": {"SLA_Q_GUARD": "1", "SLA_Q_THETA": "0.02", "SLA_Q_MINUP": "1.10", "SLA_Q_KUP": "3.0", "SLA_Q_BDOWN": "0.98", "SLA_Q_MAX": "8.0"},
    "G3": {"SLA_Q_GUARD": "1", "SLA_Q_THETA": "0.02", "SLA_Q_MINUP": "1.25", "SLA_Q_KUP": "6.0", "SLA_Q_BDOWN": "0.97", "SLA_Q_MAX": "12.0"},
}


def run_one(job):
    tag, wl, pol, extra_env, seed, port = job
    env = dict(os.environ)
    env.update(BASE_ENV)
    env.update(extra_env)
    last_err = None
    for attempt in range(2):
        use_port = port + (attempt * 5000)
        cmd = [sys.executable, RUN_PAIR, "--workload", wl, "--policy", pol,
               "--port", str(use_port), "--seed", str(seed), "--dynamic", "--timeout", "120"]
        try:
            p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=150)
            if p.returncode == 0:
                for line in reversed(p.stdout.strip().splitlines()):
                    if line.startswith("{"):
                        return tag, seed, json.loads(line)
            last_err = f"rc={p.returncode} {p.stdout[-200:]} {p.stderr[-200:]}"
        except subprocess.TimeoutExpired as e:
            last_err = str(e)
    raise RuntimeError(f"{tag} {wl} {pol} s{seed} failed after 2 tries: {last_err}")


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
        "sE1": round(statistics.fmean(o["s"]["E1"] for o in objs), 3),
        "sE2": round(statistics.fmean(o["s"]["E2"] for o in objs), 3),
        "sQ": round(statistics.fmean(o["s"]["Q"] for o in objs), 3),
        "Qrej_pct": round(statistics.fmean(qrejs), 2),
        "X_by_seed": [round(x, 6) for x in xs],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["ab", "sim4"], default="ab")
    ap.add_argument("--gain", choices=["G1", "G2", "G3"], default="")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)
    aimd_c2 = {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}
    port = 34000

    if a.mode == "ab":
        # 1. Quick gain check (n=5) on 0.80P, q={40, 90, 100}
        print("=== [1/3] Quick Gain Check (n=5) on 0.80P q={0.40, 0.90, 1.00} ===", flush=True)
        jobs = []
        for gname, genv in GAINS.items():
            for q in (40, 90, 100):
                for s in range(1, 6):
                    jobs.append((f"{gname}|q{q}", f"s2_jsa_0.80P_q{q}_s{s}", "eff_aimd", {**aimd_c2, **genv}, s, port))
                    port += 1
        by_tag = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
            for tag, s, obj in ex.map(run_one, jobs):
                by_tag.setdefault(tag, []).append(obj)
        gain_summary = {}
        best_g, best_score = "G1", -1e9
        for gname in ("G1", "G2", "G3"):
            gain_summary[gname] = {}
            xs, qrs = [], []
            for q in (40, 90, 100):
                d = agg(by_tag[f"{gname}|q{q}"])
                gain_summary[gname][f"q{q}"] = d
                xs.append(d["X_mean"])
                qrs.append(d["Qrej_pct"])
                print(f"  {gname} q={q/100:.2f}: X={d['X_mean']:.4f}±{d['X_sd']:.4f} sQ={d['sQ']:.3f} Qrej={d['Qrej_pct']:5.2f}%", flush=True)
            score = statistics.fmean(xs) - 0.001 * statistics.fmean(qrs)
            print(f"  -> {gname} avgX={statistics.fmean(xs):.4f} avgQrej={statistics.fmean(qrs):.2f}% score={score:.5f}", flush=True)
            if score > best_score:
                best_score = score
                best_g = gname
        print(f"  => SELECTED GAIN: {best_g} ({GAINS[best_g]})", flush=True)
        sla_env = GAINS[best_g]

        # 2. Test (a) (n=10)
        print(f"\n=== [2/3] Test (a): Main & Light-Loss / High-Load Points (n=10, gain={best_g}) ===", flush=True)
        pts_a = [("0.80P", 40), ("0.80P", 90), ("0.80P", 100), ("0.92P", 90), ("0.92P", 100), ("1.05P", 90), ("1.05P", 100)]
        specs_a = [
            ("eff_sla_aimd", "eff_aimd", {**aimd_c2, **sla_env}),
            ("b10_sla_aimd", "b10_aimd", {**aimd_c2, **sla_env}),
            ("gated_aimd", "gated_aimd", aimd_c2),
            ("b8_th15", "aimd_rate", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
            ("yield", "yield_windowed", {}),
        ]
        jobs = []
        for load, q in pts_a:
            for name, pol, extra in specs_a:
                for s in range(1, 11):
                    jobs.append((f"{load}_q{q}|{name}", f"s2_jsa_{load}_q{q}_s{s}", pol, extra, s, port))
                    port += 1
        by_tag = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
            for tag, s, obj in ex.map(run_one, jobs):
                by_tag.setdefault(tag, []).append(obj)
        res_a = {}
        for load, q in pts_a:
            key = f"{load}_q{q}"
            res_a[key] = {}
            for name, _, _ in specs_a:
                res_a[key][name] = agg(by_tag[f"{key}|{name}"])
            ea = res_a[key]["eff_sla_aimd"]
            ba = res_a[key]["b10_sla_aimd"]
            ga = res_a[key]["gated_aimd"]
            b8 = res_a[key]["b8_th15"]
            ef = res_a[key]["yield"]
            d_ga = (ea["X_mean"] - ga["X_mean"]) / ga["X_mean"] * 100.0
            d_b8 = (ea["X_mean"] - b8["X_mean"]) / b8["X_mean"] * 100.0
            d_ef = (ea["X_mean"] - ef["X_mean"]) / ef["X_mean"] * 100.0
            p_ga = sign_flip_p([x - y for x, y in zip(ea["X_by_seed"], ga["X_by_seed"])])
            print(f"  {key:10s}: ESLA={ea['X_mean']:.4f}(Qrej={ea['Qrej_pct']:4.1f}%) BSLA={ba['X_mean']:.4f} GA={ga['X_mean']:.4f}(Qrej={ga['Qrej_pct']:4.1f}%) B8={b8['X_mean']:.4f} EFF={ef['X_mean']:.4f} | vsGA={d_ga:+.2f}%(p={p_ga:.4f}) vsB8={d_b8:+.2f}% vsEFF={d_ef:+.2f}%", flush=True)

        # 3. Test (b) SIM-QShift (n=10)
        print(f"\n=== [3/3] Test (b): SIM-QShift (Q=0.60P, E1=E2=0.20P, n=10, gain={best_g}) ===", flush=True)
        specs_b = [
            ("eff_sla_aimd", "eff_aimd", {**aimd_c2, **sla_env}),
            ("b10_sla_aimd", "b10_aimd", {**aimd_c2, **sla_env}),
            ("gated_aimd", "gated_aimd", aimd_c2),
            ("yield", "yield_windowed", {}),
        ]
        jobs = []
        for q in (40, 90, 100):
            for name, pol, extra in specs_b:
                for s in range(1, 11):
                    jobs.append((f"q{q}|{name}", f"s2_jsa_qshift2x_q{q}_s{s}", pol, extra, s, port))
                    port += 1
        by_tag = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
            for tag, s, obj in ex.map(run_one, jobs):
                by_tag.setdefault(tag, []).append(obj)
        res_b = {}
        for q in (40, 90, 100):
            key = f"qshift_q{q}"
            res_b[key] = {}
            for name, _, _ in specs_b:
                res_b[key][name] = agg(by_tag[f"q{q}|{name}"])
            ea = res_b[key]["eff_sla_aimd"]
            ba = res_b[key]["b10_sla_aimd"]
            ga = res_b[key]["gated_aimd"]
            ef = res_b[key]["yield"]
            d_ga = (ea["X_mean"] - ga["X_mean"]) / ga["X_mean"] * 100.0
            p_ga = sign_flip_p([x - y for x, y in zip(ea["X_by_seed"], ga["X_by_seed"])])
            wins_ga = sum(1 for x, y in zip(ea["X_by_seed"], ga["X_by_seed"]) if x > y)
            print(f"  {key:11s}: ESLA={ea['X_mean']:.4f}(sQ={ea['sQ']:.3f},Qrej={ea['Qrej_pct']:4.1f}%) BSLA={ba['X_mean']:.4f} GA={ga['X_mean']:.4f}(sQ={ga['sQ']:.3f},Qrej={ga['Qrej_pct']:4.1f}%) EFF={ef['X_mean']:.4f}(Qrej={ef['Qrej_pct']:4.1f}%) | vsGA={d_ga:+.2f}%({wins_ga}/10,p={p_ga:.4f})", flush=True)

        with open(OUT_PATH, "w") as f:
            json.dump({"selected_gain": best_g, "gain_env": sla_env, "gain_check": gain_summary, "test_a": res_a, "test_b_qshift": res_b}, f, indent=2)
        print(f"\nSaved {OUT_PATH}", flush=True)

    else:
        gname = a.gain or "G1"
        sla_env = GAINS[gname]
        print(f"\n=== Calibrated 30-cell SIM-4 with SLA Query Guard ({gname}, n=5/cell) ===", flush=True)
        loads = ["0.48P", "0.65P", "0.80P", "0.92P", "1.05P"]
        qs = [30, 40, 50, 70, 90, 100]
        specs = [
            ("eff_sla_aimd", "eff_aimd", {**aimd_c2, **sla_env}),
            ("b10_sla_aimd", "b10_aimd", {**aimd_c2, **sla_env}),
            ("gated_aimd", "gated_aimd", aimd_c2),
            ("yield", "yield_windowed", {}),
            ("b8_th15", "aimd_rate", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
        ]
        jobs = []
        for load in loads:
            for q in qs:
                for name, pol, extra in specs:
                    for s in range(1, 6):
                        jobs.append((f"{load}_q{q}|{name}", f"s2_jsa_{load}_q{q}_s{s}", pol, extra, s, port))
                        port += 1
        by_tag = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
            for tag, s, obj in ex.map(run_one, jobs):
                by_tag.setdefault(tag, []).append(obj)
        cells = []
        for load in loads:
            for q in qs:
                ea = agg(by_tag[f"{load}_q{q}|eff_sla_aimd"])
                ba = agg(by_tag[f"{load}_q{q}|b10_sla_aimd"])
                ga = agg(by_tag[f"{load}_q{q}|gated_aimd"])
                ef = agg(by_tag[f"{load}_q{q}|yield"])
                b8 = agg(by_tag[f"{load}_q{q}|b8_th15"])
                de_eff = (ea["X_mean"] - ef["X_mean"]) / ef["X_mean"] * 100.0
                de_ba = (ea["X_mean"] - ba["X_mean"]) / ba["X_mean"] * 100.0
                de_ga = (ea["X_mean"] - ga["X_mean"]) / ga["X_mean"] * 100.0
                de_b8 = (ea["X_mean"] - b8["X_mean"]) / b8["X_mean"] * 100.0
                cells.append({
                    "load": load, "q": q / 100.0,
                    "ESLA": ea["X_mean"], "ESLA_Qrej": ea["Qrej_pct"],
                    "BSLA": ba["X_mean"], "BSLA_Qrej": ba["Qrej_pct"],
                    "GA": ga["X_mean"], "GA_Qrej": ga["Qrej_pct"],
                    "EFF": ef["X_mean"], "EFF_Qrej": ef["Qrej_pct"],
                    "B8": b8["X_mean"], "B8_Qrej": b8["Qrej_pct"],
                    "vsEFF_pct": round(de_eff, 2),
                    "vsBSLA_pct": round(de_ba, 2),
                    "vsGA_pct": round(de_ga, 2),
                    "vsB8_pct": round(de_b8, 2),
                })
                print(f"  {load} q={q/100:.2f}: ESLA={ea['X_mean']:.4f}(Qrej={ea['Qrej_pct']:4.1f}%) BSLA={ba['X_mean']:.4f} GA={ga['X_mean']:.4f}(Qrej={ga['Qrej_pct']:4.1f}%) EFF={ef['X_mean']:.4f} B8={b8['X_mean']:.4f} | vsEFF={de_eff:+.2f}% vsGA={de_ga:+.2f}% vsB8={de_b8:+.2f}%", flush=True)
        out_p = os.path.join(OUT_DIR, "sim4_calib_sla_30cell_n5.json")
        with open(out_p, "w") as f:
            json.dump({"n_seeds": 5, "gain": gname, "gain_env": sla_env, "cells": cells}, f, indent=2)
        print(f"\nSaved {out_p}", flush=True)


if __name__ == "__main__":
    main()
