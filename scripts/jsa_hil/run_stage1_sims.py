#!/usr/bin/env python3
"""Stage-1 JSA Upgrade Simulations:
  1. Channel-aware Lyapunov DPP V-sweep (V in {0.1, 1, 5, 10}, n=10)
  2. Calibrated SIM-1 (BATSIM_CALIB_Q=1, REL_MIN=0.01, hysteresis [0.65, 0.75], n=30) + Kendall tau vs HIL-1
  3. Calibrated 30-cell SIM-4 (EFF+AIMD, EFF, Gated B10+AIMD, Gated AIMD, n=10/cell)
  4. SIM-Het: Heterogeneous / asymmetric retry-cost (E1 retry 3x E2, n=10)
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
MASTER_PATH = os.path.join(ROOT, "results_jsa_2026_12", "MASTER_NUMBERS.json")

BASE_ENV = {
    "BATSIM_CALIB_Q": "1",
    "REL_MIN": "0.01",
    "EFF_AIMD_GATE_LOW": "0.65",
    "EFF_AIMD_GATE_HIGH": "0.75",
}


def run_one(job):
    tag, wl, pol, extra_env, seed, port = job
    env = dict(os.environ)
    env.update(BASE_ENV)
    env.update(extra_env)
    cmd = [sys.executable, RUN_PAIR, "--workload", wl, "--policy", pol,
           "--port", str(port), "--seed", str(seed), "--dynamic"]
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=180)
    if p.returncode != 0:
        raise RuntimeError(f"{tag} {wl} {pol} s{seed} failed: {p.stdout[-250:]} {p.stderr[-250:]}")
    for line in reversed(p.stdout.strip().splitlines()):
        if line.startswith("{"):
            return tag, seed, json.loads(line)
    raise RuntimeError(f"No JSON for {tag} {wl} {pol} s{seed}")


def sign_flip_p(diffs, n_draws=10000, rng_seed=42):
    rng = random.Random(rng_seed)
    obs = abs(sum(diffs))
    ge = 0
    for _ in range(n_draws):
        s = sum(d if rng.getrandbits(1) else -d for d in diffs)
        if abs(s) >= obs - 1e-12:
            ge += 1
    return (ge + 1) / (n_draws + 1)


def kendall_tau(xs, ys):
    n = len(xs)
    conc = disc = 0
    for i in range(n):
        for j in range(i + 1, n):
            dx = xs[i] - xs[j]
            dy = ys[i] - ys[j]
            if dx * dy > 0:
                conc += 1
            elif dx * dy < 0:
                disc += 1
    return (conc - disc) / (conc + disc) if (conc + disc) > 0 else 0.0, conc, disc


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
    ap.add_argument("--mode", choices=["fast", "sim4", "all"], default="fast")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--sim4-seeds", type=int, default=10)
    a = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)
    port = 30100

    if a.mode in ("fast", "all"):
        # 1. Channel-aware DPP V-sweep (n=10)
        print("=== [1/3] Channel-aware DPP V-sweep (n=10, calibrated) ===")
        jobs = []
        for V in ("0.1", "1.0", "5.0", "10.0"):
            for s in range(1, 11):
                jobs.append((f"cdpp_V{V}", f"s2_jsa_0.80P_q40_s{s}", "channel_aware_dpp", {"LYAP_V": V}, s, port))
                port += 1
        by_tag = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
            for tag, s, obj in ex.map(run_one, jobs):
                by_tag.setdefault(tag, []).append(obj)
        dpp_res = {}
        best_v = "1.0"
        best_x = -1.0
        for V in ("0.1", "1.0", "5.0", "10.0"):
            tag = f"cdpp_V{V}"
            d = agg(by_tag[tag])
            dpp_res[tag] = d
            print(f"  {tag:10s} X={d['X_mean']:.4f}±{d['X_sd']:.4f} sE={d['sE1']:.3f}/{d['sE2']:.3f} sQ={d['sQ']:.3f} Qrej={d['Qrej_pct']:.2f}%")
            if d["X_mean"] > best_x:
                best_x = d["X_mean"]
                best_v = V
        print(f"  -> Best Channel-aware DPP V = {best_v} (X={best_x:.4f})")
        with open(os.path.join(OUT_DIR, "cdpp_vsweep.json"), "w") as f:
            json.dump({"best_v": best_v, "results": dpp_res}, f, indent=2)

        # 2. Calibrated SIM-1 (n=10 for speed in fast mode, or n=30 in all)
        n_sim1 = 30
        print(f"\n=== [2/3] Calibrated SIM-1 (n={n_sim1}, BATSIM_CALIB_Q=1, REL_MIN=0.01) ===")
        sim1_specs = [
            ("eff_aimd", "eff_aimd", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}),
            ("b10_aimd", "b10_aimd", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}),
            ("gated_aimd", "gated_aimd", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}),
            ("b8_rate", "aimd_rate", {"AIMD_NACK_THRESH": "any-1", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "2"}),
            ("b8_th15", "aimd_rate", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
            ("b8_orig", "aimd_static", {"AIMD_NACK_THRESH": "any-1", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
            ("cdpp_best", "channel_aware_dpp", {"LYAP_V": best_v}),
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
            for s in range(1, n_sim1 + 1):
                jobs.append((name, f"s2_jsa_0.80P_q40_s{s}", pol, extra, s, port))
                port += 1
        by_tag = {name: [] for name, _, _ in sim1_specs}
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
            for tag, s, obj in ex.map(run_one, jobs):
                by_tag[tag].append(obj)
        sim1_out = {}
        for name, _, _ in sim1_specs:
            d = agg(by_tag[name])
            sim1_out[name] = d
            print(f"  {name:12s} X={d['X_mean']:.4f}±{d['X_sd']:.4f} sE={d['sE1']:.3f}/{d['sE2']:.3f} sQ={d['sQ']:.3f} wE={d['wE1']:.3f}/{d['wE2']:.3f} Qrej={d['Qrej_pct']:5.2f}%")

        # Kendall tau vs HIL-1 (shared policies in MASTER_NUMBERS.json)
        master = json.load(open(MASTER_PATH))
        hil1_arms = master["hil_v2_head"]["hil1"]["arms"]
        shared = [k for k in sim1_out if k in hil1_arms]
        sx = [sim1_out[k]["X_mean"] for k in shared]
        hx = [hil1_arms[k]["xtilde"] for k in shared]
        tau, conc, disc = kendall_tau(sx, hx)
        print(f"  -> Kendall tau vs HIL-1 ({len(shared)} shared policies: {shared}): tau={tau:.3f} (conc={conc}, disc={disc})")

        # Paired vs eff_aimd
        ref = sim1_out["eff_aimd"]["X_by_seed"]
        paired = {}
        for k in ("b10_aimd", "gated_aimd", "cdpp_best", "yield", "b8_th15"):
            ox = sim1_out[k]["X_by_seed"]
            diffs = [x - y for x, y in zip(ref, ox)]
            rel = (statistics.fmean(ref) - statistics.fmean(ox)) / statistics.fmean(ox) * 100.0
            wins = sum(1 for d in diffs if d > 0)
            p = sign_flip_p(diffs)
            paired[k] = {"rel_pct": round(rel, 2), "wins": f"{wins}/{n_sim1}", "p_raw": round(p, 4)}
            print(f"  EFF+AIMD vs {k:10s}: Rel={rel:+.2f}% Wins={wins}/{n_sim1} p_raw={p:.4f}")

        with open(os.path.join(OUT_DIR, "sim1_calib_n30.json"), "w") as f:
            json.dump({"n_seeds": n_sim1, "best_cdpp_v": best_v, "arms": sim1_out, "paired_vs_eff_aimd": paired,
                       "kendall_vs_hil1": {"tau": round(tau, 4), "concordant": conc, "discordant": disc, "policies": shared}}, f, indent=2)

        # 3. SIM-Het: Heterogeneous / asymmetric retry cost (E1 retry 3x E2, n=10)
        print("\n=== [3/3] SIM-Het: Asymmetric Retry Cost (E1 retry = 3.0x, E2 = 1.0x, n=10) ===")
        het_specs = [
            ("eff_aimd", "eff_aimd", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2", "HET_RETRY_MULT_E1": "3.0", "HET_RETRY_MULT_E2": "1.0"}),
            ("b10_aimd", "b10_aimd", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2", "HET_RETRY_MULT_E1": "3.0", "HET_RETRY_MULT_E2": "1.0"}),
            ("gated_aimd", "gated_aimd", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2", "HET_RETRY_MULT_E1": "3.0", "HET_RETRY_MULT_E2": "1.0"}),
            ("yield", "yield_windowed", {"HET_RETRY_MULT_E1": "3.0", "HET_RETRY_MULT_E2": "1.0"}),
            ("b1_fair", "equal", {"HET_RETRY_MULT_E1": "3.0", "HET_RETRY_MULT_E2": "1.0"}),
        ]
        jobs = []
        for name, pol, extra in het_specs:
            for s in range(1, 11):
                jobs.append((name, f"s2_jsa_0.80P_q40_s{s}", pol, extra, s, port))
                port += 1
        by_tag = {name: [] for name, _, _ in het_specs}
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
            for tag, s, obj in ex.map(run_one, jobs):
                by_tag[tag].append(obj)
        het_out = {}
        for name, _, _ in het_specs:
            d = agg(by_tag[name])
            het_out[name] = d
            print(f"  {name:12s} X={d['X_mean']:.4f}±{d['X_sd']:.4f} sE={d['sE1']:.3f}/{d['sE2']:.3f} sQ={d['sQ']:.3f} wE={d['wE1']:.3f}/{d['wE2']:.3f} Qrej={d['Qrej_pct']:5.2f}%")
        ref_h = het_out["eff_aimd"]["X_by_seed"]
        het_paired = {}
        for k in ("b10_aimd", "gated_aimd", "yield", "b1_fair"):
            ox = het_out[k]["X_by_seed"]
            diffs = [x - y for x, y in zip(ref_h, ox)]
            rel = (statistics.fmean(ref_h) - statistics.fmean(ox)) / statistics.fmean(ox) * 100.0
            wins = sum(1 for d in diffs if d > 0)
            p = sign_flip_p(diffs)
            het_paired[k] = {"rel_pct": round(rel, 2), "wins": f"{wins}/10", "p_raw": round(p, 4)}
            print(f"  EFF+AIMD vs {k:10s}: Rel={rel:+.2f}% Wins={wins}/10 p_raw={p:.4f}")
        with open(os.path.join(OUT_DIR, "sim_het_n10.json"), "w") as f:
            json.dump({"n_seeds": 10, "e1_retry_mult": 3.0, "e2_retry_mult": 1.0, "arms": het_out, "paired_vs_eff_aimd": het_paired}, f, indent=2)

    if a.mode in ("sim4", "all"):
        ns = a.sim4_seeds
        print(f"\n=== Calibrated 30-cell SIM-4 (n={ns}/cell, hysteresis [0.65, 0.75], fair c_min=2) ===", flush=True)
        loads = ["0.48P", "0.65P", "0.80P", "0.92P", "1.05P"]
        qs = [30, 40, 50, 70, 90, 100]
        s4_specs = [
            ("eff_aimd", "eff_aimd", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}),
            ("b10_aimd", "b10_aimd", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}),
            ("gated_aimd", "gated_aimd", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}),
            ("yield", "yield_windowed", {}),
            ("b8_th15", "aimd_rate", {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}),
        ]
        jobs = []
        for load in loads:
            for q in qs:
                for name, pol, extra in s4_specs:
                    for s in range(1, ns + 1):
                        jobs.append((f"{load}_q{q}|{name}", f"s2_jsa_{load}_q{q}_s{s}", pol, extra, s, port))
                        port += 1
        by_tag = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
            for tag, s, obj in ex.map(run_one, jobs):
                by_tag.setdefault(tag, []).append(obj)
        cells = []
        for load in loads:
            for q in qs:
                ea = agg(by_tag[f"{load}_q{q}|eff_aimd"])
                ef = agg(by_tag[f"{load}_q{q}|yield"])
                ba = agg(by_tag[f"{load}_q{q}|b10_aimd"])
                ga = agg(by_tag[f"{load}_q{q}|gated_aimd"])
                b8 = agg(by_tag[f"{load}_q{q}|b8_th15"])
                de_eff = (ea["X_mean"] - ef["X_mean"]) / ef["X_mean"] * 100.0
                de_ga = (ea["X_mean"] - ga["X_mean"]) / ga["X_mean"] * 100.0
                de_ba = (ea["X_mean"] - ba["X_mean"]) / ba["X_mean"] * 100.0
                de_b8 = (ea["X_mean"] - b8["X_mean"]) / b8["X_mean"] * 100.0
                p_ga = sign_flip_p([x - y for x, y in zip(ea["X_by_seed"], ga["X_by_seed"])])
                p_b8 = sign_flip_p([x - y for x, y in zip(ea["X_by_seed"], b8["X_by_seed"])])
                cells.append({
                    "load": load, "q": q / 100.0,
                    "EFF_AIMD": ea["X_mean"], "EFF_AIMD_Qrej": ea["Qrej_pct"],
                    "EFF": ef["X_mean"], "EFF_Qrej": ef["Qrej_pct"],
                    "B10_AIMD": ba["X_mean"], "B10_AIMD_Qrej": ba["Qrej_pct"],
                    "GATED_AIMD": ga["X_mean"], "GATED_AIMD_Qrej": ga["Qrej_pct"],
                    "B8_TH15": b8["X_mean"], "B8_TH15_Qrej": b8["Qrej_pct"],
                    "EA_vs_EFF_pct": round(de_eff, 2),
                    "EA_vs_B10A_pct": round(de_ba, 2),
                    "EA_vs_GA_pct": round(de_ga, 2),
                    "EA_vs_B8_pct": round(de_b8, 2),
                    "p_EA_vs_GA": round(p_ga, 4),
                    "p_EA_vs_B8": round(p_b8, 4),
                })
                print(f"  {load} q={q/100:.2f}: EA={ea['X_mean']:.4f}(Qrej={ea['Qrej_pct']:4.1f}%) EFF={ef['X_mean']:.4f} B10A={ba['X_mean']:.4f} GA={ga['X_mean']:.4f} B8={b8['X_mean']:.4f} | vsEFF={de_eff:+.2f}% vsGA={de_ga:+.2f}% vsB8={de_b8:+.2f}%", flush=True)
        out_name = f"sim4_calib_30cell_n{ns}.json" if ns != 10 else "sim4_calib_30cell.json"
        with open(os.path.join(OUT_DIR, out_name), "w") as f:
            json.dump({"n_seeds": ns, "gate_low": 0.65, "gate_high": 0.75, "c_min": 2, "cells": cells}, f, indent=2)


if __name__ == "__main__":
    main()
