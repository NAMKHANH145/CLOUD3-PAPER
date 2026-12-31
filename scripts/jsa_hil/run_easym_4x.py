#!/usr/bin/env python3
"""True 4:1 asymmetric-cost saturated SIM-EAsym benchmark (local only, theta_Q=0.05, BATSIM_CALIB_Q=1).

Design (physically exact dual-sink replication):
  - Same batch arrival rate to both sinks (n_E1 == n_E2 per epoch):
      d_T = 0.05P, d_Q = 0.35P, d_E1 = 0.40P (> residual/2 = 0.30P), d_E2 = 1.60P (4x cost)
  - Per-attempt CPU cost asymmetry: c_E1 = 0.010 s, c_E2 = 0.040 s => delta_E1 = 4 * delta_E2.
  - Compares ESLA, BSLA, Gated-AIMD-SLA, Gated-AIMD, EFF at q in {0.40, 0.90, 1.00}, n=10 seeds.
Updates easym & easym_paired_vs_esla in results_jsa_2026_12/sim_v3/th05_attribution_n10.json.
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
GEN_DIR = os.path.join(ROOT, "validation", "batsim", "gen")
ATTR_PATH = os.path.join(ROOT, "results_jsa_2026_12", "sim_v3", "th05_attribution_n10.json")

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


def write_easym4x_workload(path, q_deg, seed):
    rng = random.Random(80000 + int(round(q_deg * 100)) * 100 + seed)
    p_opt = 0.90
    t_epoch = 0.50
    horizon = 480
    cap_ep = p_opt * t_epoch  # 0.45 core·s/epoch

    c_t, c_q, c_e1, c_e2 = 0.015, 0.015, 0.010, 0.040
    profiles = {
        "d2p_TQ": {"type": "parallel_homogeneous", "cpu": c_t / t_epoch, "com": 0.0},
        "d2p_E1": {"type": "parallel_homogeneous", "cpu": c_e1 / t_epoch, "com": 0.0},
        "d2p_E2": {"type": "parallel_homogeneous", "cpu": c_e2 / t_epoch, "com": 0.0},
    }
    prior_map = {
        "T": 1.0 / 1.081e-5,
        "E1": 0.02 / 4e-8,
        "E2": 0.02 / 4e-8,
        "Q": 400.0 / 7.9125e-4,
    }
    deadlines = {"T": 6.0, "E1": 30.0, "E2": 30.0, "Q": 2.0}

    jobs, meta = [], {}
    jid = 0
    for t in range(horizon):
        # T: 0.05P, Q: 0.35P
        for cls, frac, cost, prof in [("T", 0.05, c_t, "d2p_TQ"), ("Q", 0.35, c_q, "d2p_TQ")]:
            n_ch = max(1, int(round(frac * cap_ep / cost * rng.uniform(0.92, 1.08))))
            for _ in range(n_ch):
                job_id = f"{cls}-{jid}"
                jobs.append({"id": job_id, "subtime": float(t), "walltime": 1e9, "res": 1, "profile": prof})
                meta[job_id] = {"class": cls, "deadline": float(t) + deadlines[cls],
                                "cost": cost, "utility": 100.0, "bytes": 0, "profile": prof}
                jid += 1
        # Identical batch arrival rate to E1 and E2: d_E1 = 0.40P (0.010s each), d_E2 = 1.60P (0.040s each)
        n_e = max(1, int(round(0.40 * cap_ep / c_e1 * rng.uniform(0.92, 1.08))))
        for _ in range(n_e):
            for cls, cost, prof in [("E1", c_e1, "d2p_E1"), ("E2", c_e2, "d2p_E2")]:
                job_id = f"{cls}-{jid}"
                jobs.append({"id": job_id, "subtime": float(t), "walltime": 1e9, "res": 1, "profile": prof})
                meta[job_id] = {"class": cls, "deadline": float(t) + deadlines[cls],
                                "cost": cost, "utility": 100.0, "bytes": 4096, "profile": prof}
                jid += 1

    fault_schedule = {
        "E1": {"period": 240, "degraded": 120, "offset": 0, "q": q_deg, "tau_ack": 0.0},
        "E2": {"period": 240, "degraded": 120, "offset": 120, "q": q_deg, "tau_ack": 0.0},
    }
    with open(path, "w") as f:
        json.dump({"nb_res": 64, "jobs": jobs, "profiles": profiles}, f)
    with open(path.replace(".json", ".meta.json"), "w") as f:
        json.dump({
            "d2_mode": True,
            "classes": ["T", "E1", "E2", "Q"],
            "p_opt": p_opt,
            "t_epoch": t_epoch,
            "horizon": horizon,
            "prior": prior_map,
            "w_min": 0.02,
            "c_q": c_q,
            "seed": seed,
            "fault_schedule": fault_schedule,
            "jobs": meta,
        }, f)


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
        "Qrej_pct": round(statistics.fmean(qrejs), 2),
        "X_by_seed": [round(x, 6) for x in xs],
        "Qrej_by_seed": [round(q, 3) for q in qrejs],
    }


def main():
    os.makedirs(GEN_DIR, exist_ok=True)
    for q in (40, 90, 100):
        for s in range(1, 11):
            write_easym4x_workload(os.path.join(GEN_DIR, f"s2_jsa_easym4x_q{q}_s{s}.json"), q / 100.0, s)

    specs = [
        ("esla", "eff_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("bsla", "b10_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("gated_aimd_sla", "gated_aimd_sla", {**AIMD_C2, **SLA_G3_TH05}),
        ("gated_aimd", "gated_aimd", AIMD_C2),
        ("yield", "yield_windowed", {}),
    ]
    jobs = []
    port = 52000
    for q in (40, 90, 100):
        for nm, pol, extra in specs:
            for s in range(1, 11):
                jobs.append((f"q{q}|{nm}", f"s2_jsa_easym4x_q{q}_s{s}", pol, extra, s, port))
                port += 1

    print(f"Running {len(jobs)} 4:1 asymmetric-cost SIM-EAsym runs (12 workers)...", flush=True)
    by_tag = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for i, (tag, s, obj) in enumerate(ex.map(run_one, jobs), 1):
            by_tag.setdefault(tag, []).append((s, obj))
            if i % 30 == 0 or i == len(jobs):
                print(f"  progress {i}/{len(jobs)}", flush=True)

    def sobjs(tag):
        return [o for _, o in sorted(by_tag[tag], key=lambda x: x[0])]

    easym_out, easym_paired = {}, {}
    for q in (40, 90, 100):
        qk = f"q{q}"
        easym_out[qk] = {nm: agg(sobjs(f"{qk}|{nm}")) for nm, _, _ in specs}
        es_x = easym_out[qk]["esla"]["X_by_seed"]
        easym_paired[qk] = {}
        for opp in ("gated_aimd_sla", "gated_aimd", "bsla", "yield"):
            op_x = easym_out[qk][opp]["X_by_seed"]
            diffs = [a - b for a, b in zip(es_x, op_x)]
            rel = 100.0 * (statistics.fmean(es_x) - statistics.fmean(op_x)) / statistics.fmean(op_x)
            easym_paired[qk][opp] = {
                "rel_pct": round(rel, 2),
                "wins": sum(1 for d in diffs if d > 1e-9),
                "p_raw": round(sign_flip_p(diffs), 4),
            }

    attr = json.load(open(ATTR_PATH))
    attr["easym_spec"] = {
        "d_T": 0.05, "d_Q": 0.35, "d_E1": 0.40, "d_E2": 1.60,
        "c_E1_s": 0.010, "c_E2_s": 0.040, "cost_ratio": 4.0, "p_opt": 0.90,
    }
    attr["easym"] = easym_out
    attr["easym_paired_vs_esla"] = easym_paired
    with open(ATTR_PATH, "w") as f:
        json.dump(attr, f, indent=2)

    print("\n=== SIM-EAsym 4:1 Cost Asymmetry (d_E1=0.40P, d_E2=1.60P, c_E2=4*c_E1) ===")
    for q in ("q40", "q90", "q100"):
        print(f"  {q}:")
        for nm, _, _ in specs:
            d = easym_out[q][nm]
            print(f"    {nm:15s} X={d['X_mean']:.4f}±{d['X_sd']:.4f} sE={d['sE1']:.3f}/{d['sE2']:.3f} sQ={d['sQ']:.3f} Qrej={d['Qrej_pct']}%")
        print(f"    ESLA vs GAS : {easym_paired[q]['gated_aimd_sla']}")
        print(f"    ESLA vs GA  : {easym_paired[q]['gated_aimd']}")
        print(f"    ESLA vs BSLA: {easym_paired[q]['bsla']}")


if __name__ == "__main__":
    main()
