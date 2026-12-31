#!/usr/bin/env python3
"""GATE 1 Separation Tests & Fixed SIM-Het (n=10, calibrated Batsim):
  1. Fixed SIM-Het (E1 retry = 3.0x, E2 = 1.0x, real r_prof in REGISTER_JOB)
  2. Test (a) SIM-CorrLoss: cost/size-correlated loss (breaks E[u*I]=E[u]*qhat)
  3. Test (b) SIM-QShift: off-design Q load shift (Q=0.60P, E1=E2=0.20P vs frozen B6)
"""
import concurrent.futures
import json
import os
import random
import statistics
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RUN_PAIR = os.path.join(ROOT, "validation", "batsim", "run_pair.py")
OUT_PATH = os.path.join(ROOT, "results_jsa_2026_12", "sim_v3", "gate1_separation.json")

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
        raise RuntimeError(f"{tag} {wl} {pol} s{seed} failed: {p.stdout[-300:]} {p.stderr[-300:]}")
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


def run_suite(title, specs, wl_fmt, n_seeds, workers, start_port):
    print(f"\n=== {title} (n={n_seeds}) ===", flush=True)
    jobs = []
    port = start_port
    for name, pol, extra in specs:
        for s in range(1, n_seeds + 1):
            jobs.append((name, wl_fmt.format(s=s), pol, extra, s, port))
            port += 1
    by_tag = {name: [] for name, _, _ in specs}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for tag, s, obj in ex.map(run_one, jobs):
            by_tag[tag].append(obj)
    out = {}
    for name, _, _ in specs:
        d = agg(by_tag[name])
        out[name] = d
        print(f"  {name:15s} X={d['X_mean']:.4f}±{d['X_sd']:.4f} sE={d['sE1']:.3f}/{d['sE2']:.3f} sQ={d['sQ']:.3f} wE={d['wE1']:.3f}/{d['wE2']:.3f} Qrej={d['Qrej_pct']:5.2f}%", flush=True)
    ref = out["eff_aimd"]["X_by_seed"]
    paired = {}
    for name, _, _ in specs:
        if name == "eff_aimd":
            continue
        ox = out[name]["X_by_seed"]
        diffs = [x - y for x, y in zip(ref, ox)]
        rel = (statistics.fmean(ref) - statistics.fmean(ox)) / statistics.fmean(ox) * 100.0
        wins = sum(1 for d in diffs if d > 0)
        p = sign_flip_p(diffs)
        paired[name] = {"rel_pct": round(rel, 2), "wins": f"{wins}/{n_seeds}", "p_raw": round(p, 4)}
        print(f"  EFF+AIMD vs {name:15s}: Rel={rel:+.2f}% Wins={wins}/{n_seeds} p_raw={p:.4f}", flush=True)
    return {"n_seeds": n_seeds, "arms": out, "paired_vs_eff_aimd": paired}, port


def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    workers = 8
    port = 32000
    aimd_c2 = {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}

    # 1. Fixed SIM-Het
    het_env = {"HET_RETRY_MULT_E1": "3.0", "HET_RETRY_MULT_E2": "1.0"}
    het_specs = [
        ("eff_aimd", "eff_aimd", {**aimd_c2, **het_env}),
        ("b10_aimd_online", "b10_aimd", {**aimd_c2, **het_env}),
        ("b10_aimd_nom", "b10_aimd_nom", {**aimd_c2, **het_env}),
        ("gated_aimd", "gated_aimd", {**aimd_c2, **het_env}),
        ("yield", "yield_windowed", het_env),
        ("b1_fair", "equal", het_env),
    ]
    sim_het, port = run_suite("[1/3] Fixed SIM-Het (E1 retry = 3.0x, E2 = 1.0x)", het_specs, "s2_jsa_0.80P_q40_s{s}", 10, workers, port)

    # 2. Cost-correlated loss
    corr_env = {"COST_CORR_LOSS": "1"}
    corr_specs = [
        ("eff_aimd", "eff_aimd", {**aimd_c2, **corr_env}),
        ("b10_aimd_online", "b10_aimd", {**aimd_c2, **corr_env}),
        ("b10_aimd_nom", "b10_aimd_nom", {**aimd_c2, **corr_env}),
        ("gated_aimd", "gated_aimd", {**aimd_c2, **corr_env}),
        ("yield", "yield_windowed", corr_env),
        ("b1_fair", "equal", corr_env),
    ]
    sim_corr, port = run_suite("[2/3] Test (a) SIM-CorrLoss (cost/size-correlated loss)", corr_specs, "s2_jsa_0.80P_q40_s{s}", 10, workers, port)

    # 3. Off-design workload shift (Q = 0.60P, E1 = E2 = 0.20P)
    qshift_specs = [
        ("eff_aimd", "eff_aimd", aimd_c2),
        ("b10_aimd_online", "b10_aimd", aimd_c2),
        ("gated_aimd", "gated_aimd", aimd_c2),
        ("yield", "yield_windowed", {}),
        ("b1_fair", "equal", {}),
    ]
    sim_qshift, port = run_suite("[3/3] Test (b) SIM-QShift (Q=0.60P, E1=E2=0.20P)", qshift_specs, "s2_jsa_qshift2x_q40_s{s}", 10, workers, port)

    with open(OUT_PATH, "w") as f:
        json.dump({
            "sim_het_fixed": sim_het,
            "sim_corrloss": sim_corr,
            "sim_qshift": sim_qshift,
        }, f, indent=2)
    print(f"\nSaved {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
