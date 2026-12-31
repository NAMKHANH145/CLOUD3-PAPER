#!/usr/bin/env python3
"""Re-run ONLY the 75 SIM-7 (cycle + T_epoch 250/1000ms) runs with exact 0.80P d_frac:
  T=0.03, E1=0.375, E2=0.375, Q=0.40, horizon=240s, e_ttl=15s.
Updates cycle_s and t_epoch_ms[250/1000] in results_jsa_2026_12/sim_v3/th05_sim7_n5.json.
"""
import concurrent.futures
import json
import os
import random
import statistics
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "validation", "batsim"))
import gen as bgen

RUN_PAIR = os.path.join(ROOT, "validation", "batsim", "run_pair.py")
GEN_DIR = os.path.join(ROOT, "validation", "batsim", "gen")
SIM7_PATH = os.path.join(ROOT, "results_jsa_2026_12", "sim_v3", "th05_sim7_n5.json")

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
AIMD_B8_15 = {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}
D_FRAC_80 = {"T": 0.03, "E1": 0.375, "E2": 0.375, "Q": 0.40}


def regen_workloads():
    for cyc_s in (30, 60, 120):
        period = int(round(cyc_s / 0.50))
        degraded = period // 2
        for s in range(1, 6):
            path = os.path.join(GEN_DIR, f"s2_jsa_sim7_cyc{cyc_s}_s{s}.json")
            spec = {
                "classes": ["T", "E1", "E2", "Q"],
                "p_opt": 0.90,
                "t_epoch": 0.50,
                "horizon": 480,
                "d_frac": D_FRAC_80,
                "q_deg": 0.40,
                "period": period,
                "degraded": degraded,
                "chunk_cost": 0.015,
                "e_ttl_ep": 30.0,
            }
            bgen._write_d2_workload(path, spec, s, random.Random(60000 + cyc_s * 10 + s))
    for ep_ms in (250, 1000):
        t_ep = ep_ms / 1000.0
        horizon = int(round(240.0 / t_ep))
        period = int(round(120.0 / t_ep))
        degraded = period // 2
        for s in range(1, 6):
            path = os.path.join(GEN_DIR, f"s2_jsa_sim7_ep{ep_ms}_s{s}.json")
            spec = {
                "classes": ["T", "E1", "E2", "Q"],
                "p_opt": 0.90,
                "t_epoch": t_ep,
                "horizon": horizon,
                "d_frac": D_FRAC_80,
                "q_deg": 0.40,
                "period": period,
                "degraded": degraded,
                "chunk_cost": min(0.015, t_ep / 20.0),
                "e_ttl_ep": 15.0 / t_ep,
            }
            bgen._write_d2_workload(path, spec, s, random.Random(70000 + ep_ms + s))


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
    regen_workloads()
    port = 51000
    jobs = []
    pols = [
        ("esla", "eff_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("yield", "yield_windowed", {}),
        ("b8_th15", "aimd_rate", AIMD_B8_15),
    ]
    for cyc in (30, 60, 120):
        for name, pol, extra in pols:
            for s in range(1, 6):
                jobs.append((f"s7c|{cyc}|{name}", f"s2_jsa_sim7_cyc{cyc}_s{s}", pol, extra, s, port))
                port += 1
    for ep_ms in (250, 1000):
        for name, pol, extra in pols:
            for s in range(1, 6):
                jobs.append((f"s7e|{ep_ms}|{name}", f"s2_jsa_sim7_ep{ep_ms}_s{s}", pol, extra, s, port))
                port += 1

    print(f"Running {len(jobs)} exact 0.80P SIM-7 runs (12 workers)...", flush=True)
    by_tag = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for i, (tag, s, obj) in enumerate(ex.map(run_one, jobs), 1):
            by_tag.setdefault(tag, []).append((s, obj))
            if i % 25 == 0 or i == len(jobs):
                print(f"  progress {i}/{len(jobs)}", flush=True)

    def sobjs(tag):
        return [o for _, o in sorted(by_tag[tag], key=lambda x: x[0])]

    sim7 = json.load(open(SIM7_PATH))
    sim7["cycle_s"] = {str(c): {nm: agg(sobjs(f"s7c|{c}|{nm}")) for nm in ("esla", "yield", "b8_th15")}
                       for c in (30, 60, 120)}
    for ep_ms in (250, 1000):
        sim7["t_epoch_ms"][str(ep_ms)] = {nm: agg(sobjs(f"s7e|{ep_ms}|{nm}"))
                                          for nm in ("esla", "yield", "b8_th15")}
    with open(SIM7_PATH, "w") as f:
        json.dump(sim7, f, indent=2)

    print("cycle ESLA :", [sim7["cycle_s"][str(c)]["esla"]["X_mean"] for c in (30, 60, 120)])
    print("cycle EFF  :", [sim7["cycle_s"][str(c)]["yield"]["X_mean"] for c in (30, 60, 120)])
    print("cycle AIMD :", [sim7["cycle_s"][str(c)]["b8_th15"]["X_mean"] for c in (30, 60, 120)])
    print("ep ESLA    :", [sim7["t_epoch_ms"][str(e)]["esla"]["X_mean"] for e in (250, 500, 1000)])
    print("ep EFF     :", [sim7["t_epoch_ms"][str(e)]["yield"]["X_mean"] for e in (250, 500, 1000)])
    print("ep AIMD    :", [sim7["t_epoch_ms"][str(e)]["b8_th15"]["X_mean"] for e in (250, 500, 1000)])


if __name__ == "__main__":
    main()
