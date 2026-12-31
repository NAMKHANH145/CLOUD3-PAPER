#!/usr/bin/env python3
"""Tier-1 submission-lock local Batsim sweeps (BATSIM_CALIB_Q=1, theta_Q=0.05):
  (1) Channel-aware DPP (V=1.0) with BOTH hysteresis-gated AIMD and SLA guard m_Q(t)
      on SIM-1 (n=10 seeds = 10 runs).
  (2) SIM-7 sensitivity over m_up^min in {1.10, 1.25, 1.50} at 0.80P, q=0.40 (n=5 seeds = 10 new runs).
Total: 20 runs, 12 workers.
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
    port = 57000
    jobs = []

    # (1) C-DPP V=1.0 + hysteresis-gated AIMD + SLA guard (n=10)
    for s in range(1, 11):
        jobs.append(("cdpp|V1_aimd_sla", f"s2_jsa_0.80P_q40_s{s}", "cdpp_aimd",
                     {"LYAP_V": "1.0", **AIMD_C2, **SLA_G3_TH05}, s, port))
        port += 1

    # (2) SIM-7 m_up^min in {1.10, 1.50} (n=5)
    for mu in ("1.10", "1.50"):
        for s in range(1, 6):
            jobs.append((f"s7mup|{mu}", f"s2_jsa_0.80P_q40_s{s}", "eff_aimd",
                         {**AIMD_C2, **SLA_G3_TH05, "SLA_Q_MINUP": mu}, s, port))
            port += 1

    print(f"Launching {len(jobs)} Tier-1 Batsim runs (12 workers)...", flush=True)
    by_tag = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for i, (tag, s, obj) in enumerate(ex.map(run_one, jobs), 1):
            by_tag.setdefault(tag, []).append((s, obj))
            print(f"  done {i}/{len(jobs)}: {tag} s{s}", flush=True)

    def sobjs(tag):
        return [o for _, o in sorted(by_tag[tag], key=lambda x: x[0])]

    # Merge into th05_cdpp_extra_n10.json
    cdpp_path = os.path.join(SIM_DIR, "th05_cdpp_extra_n10.json")
    cdpp = json.load(open(cdpp_path))
    cdpp["V1.0_aimd_sla"] = agg(sobjs("cdpp|V1_aimd_sla"))
    with open(cdpp_path, "w") as f:
        json.dump(cdpp, f, indent=2)

    # Merge into th05_sim7_n5.json
    sim7_path = os.path.join(SIM_DIR, "th05_sim7_n5.json")
    sim7 = json.load(open(sim7_path))
    sim7["sla_m_up_min"] = {
        "1.10": agg(sobjs("s7mup|1.10")),
        "1.25": sim7["gamma"]["0.125"]["esla"],
        "1.50": agg(sobjs("s7mup|1.50")),
    }
    with open(sim7_path, "w") as f:
        json.dump(sim7, f, indent=2)

    v = cdpp["V1.0_aimd_sla"]
    print(f"\n=== (1) C-DPP V=1.0 (AIMD, SLA) ===\n  X={v['X_mean']:.4f}±{v['X_sd']:.4f} sE={v['sE1']:.3f}/{v['sE2']:.3f} sQ={v['sQ']:.3f} Qrej={v['Qrej_pct']:.2f}%")
    print("\n=== (2) SIM-7 m_up^min {1.10, 1.25, 1.50} ===")
    for k in ("1.10", "1.25", "1.50"):
        m = sim7["sla_m_up_min"][k]
        print(f"  m_up^min={k}: X={m['X_mean']:.4f} Qrej={m['Qrej_pct']:.2f}%")


if __name__ == "__main__":
    main()
