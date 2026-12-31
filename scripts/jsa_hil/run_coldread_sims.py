#!/usr/bin/env python3
"""Post-cold-read synchronized Batsim simulations (local only, theta_Q=0.05, BATSIM_CALIB_Q=1).

Runs:
  (a) Attribution SIM-QShift (n=10, q in {0.40,0.90,1.00}): gated_aimd_sla
      (combined with existing th05_qshift_n10.json for esla/bsla/gated_aimd/yield/b1_fair).
  (b) Attribution SIM-EAsym (n=10, q in {0.40,0.90,1.00}):
      d_T=0.05P, d_Q=0.35P, d_E1=0.15P, d_E2=0.45P (3:1 sink demand asymmetry)
      for esla, bsla, gated_aimd_sla, gated_aimd, yield, b1_fair.
  (c) Synchronized SIM-7 (n=5, calibrated v3):
      - gamma in {0.0625, 0.125, 0.25} at 0.80P, q=0.40
      - fault cycle in {30, 60, 120} s at 0.80P, q=0.40
      - T_epoch in {250, 500, 1000} ms at 0.80P, q=0.40
      - pre-hysteresis single threshold tau_gate in {0.55, 0.65, 0.75} at 0.65P, q=0.40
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
AIMD_B8_15 = {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}


def ensure_workloads():
    os.makedirs(GEN_DIR, exist_ok=True)
    # (b) SIM-EAsym: d_T=0.05P, d_Q=0.35P, d_E1=0.15P, d_E2=0.45P (sum=1.00P, 3:1 sink asymmetry)
    for q in (40, 90, 100):
        for s in range(1, 11):
            name = f"s2_jsa_easym_q{q}_s{s}"
            path = os.path.join(GEN_DIR, f"{name}.json")
            if not os.path.exists(path):
                spec = {
                    "classes": ["T", "E1", "E2", "Q"],
                    "p_opt": 0.90,
                    "t_epoch": 0.50,
                    "horizon": 600,
                    "d_frac": {"T": 0.05, "E1": 0.15, "E2": 0.45, "Q": 0.35},
                    "q_deg": q / 100.0,
                    "period": 120,
                    "degraded": 60,
                    "chunk_cost": 0.015,
                    "e_ttl_ep": 40.0,
                }
                bgen._write_d2_workload(path, spec, s, random.Random(30000 + q * 100 + s))
    # (c) SIM-7 cycle & T_epoch workloads (0.80P, q=0.40, matching gen.py 0.80P fractions)
    d_frac_80 = {"T": 0.05, "E1": 0.25, "E2": 0.25, "Q": 0.25}
    for cyc_s in (30, 60, 120):
        ep_per_cyc = int(round(cyc_s / 0.50))
        for s in range(1, 6):
            name = f"s2_jsa_sim7_cyc{cyc_s}_s{s}"
            path = os.path.join(GEN_DIR, f"{name}.json")
            if not os.path.exists(path):
                spec = {
                    "classes": ["T", "E1", "E2", "Q"],
                    "p_opt": 0.90,
                    "t_epoch": 0.50,
                    "horizon": 600,
                    "d_frac": d_frac_80,
                    "q_deg": 0.40,
                    "period": ep_per_cyc * 2,
                    "degraded": ep_per_cyc,
                    "chunk_cost": 0.015,
                    "e_ttl_ep": 40.0,
                }
                bgen._write_d2_workload(path, spec, s, random.Random(40000 + cyc_s * 10 + s))
    for ep_ms in (250, 1000):
        t_ep = ep_ms / 1000.0
        horizon = int(round(300.0 / t_ep))
        deg_ep = int(round(60.0 / t_ep))
        ttl_ep = 20.0 / t_ep
        for s in range(1, 6):
            name = f"s2_jsa_sim7_ep{ep_ms}_s{s}"
            path = os.path.join(GEN_DIR, f"{name}.json")
            if not os.path.exists(path):
                spec = {
                    "classes": ["T", "E1", "E2", "Q"],
                    "p_opt": 0.90,
                    "t_epoch": t_ep,
                    "horizon": horizon,
                    "d_frac": d_frac_80,
                    "q_deg": 0.40,
                    "period": deg_ep * 2,
                    "degraded": deg_ep,
                    "chunk_cost": min(0.015, t_ep / 20.0),
                    "e_ttl_ep": ttl_ep,
                }
                bgen._write_d2_workload(path, spec, s, random.Random(50000 + ep_ms + s))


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
        "Qrej_pct": round(statistics.fmean(qrejs), 2),
        "X_by_seed": [round(x, 6) for x in xs],
        "Qrej_by_seed": [round(q, 3) for q in qrejs],
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    ensure_workloads()
    port = 46000
    jobs = []

    # (a) SIM-QShift gated_aimd_sla
    for q in (40, 90, 100):
        for s in range(1, 11):
            jobs.append((f"qs|q{q}|gated_aimd_sla", f"s2_jsa_qshift2x_q{q}_s{s}",
                         "gated_aimd_sla", {**AIMD_C2, **SLA_G3_TH05}, s, port))
            port += 1

    # (b) SIM-EAsym (6 arms x 3 q x 10 seeds)
    easym_specs = [
        ("esla", "eff_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("bsla", "b10_aimd", {**AIMD_C2, **SLA_G3_TH05}),
        ("gated_aimd_sla", "gated_aimd_sla", {**AIMD_C2, **SLA_G3_TH05}),
        ("gated_aimd", "gated_aimd", AIMD_C2),
        ("yield", "yield_windowed", {}),
        ("b1_fair", "equal", {}),
    ]
    for q in (40, 90, 100):
        for name, pol, extra in easym_specs:
            for s in range(1, 11):
                jobs.append((f"ea|q{q}|{name}", f"s2_jsa_easym_q{q}_s{s}", pol, extra, s, port))
                port += 1

    # (c) SIM-7 calibrated v3 (n=5)
    for g in ("0.0625", "0.125", "0.25"):
        for name, pol, extra in [
            ("esla", "eff_aimd", {**AIMD_C2, **SLA_G3_TH05, "EWMA_GAMMA": g}),
            ("yield", "yield_windowed", {"EWMA_GAMMA": g}),
        ]:
            for s in range(1, 6):
                jobs.append((f"s7g|{g}|{name}", f"s2_jsa_0.80P_q40_s{s}", pol, extra, s, port))
                port += 1

    for cyc in (30, 60, 120):
        for name, pol, extra in [
            ("esla", "eff_aimd", {**AIMD_C2, **SLA_G3_TH05}),
            ("yield", "yield_windowed", {}),
            ("b8_th15", "aimd_rate", AIMD_B8_15),
        ]:
            for s in range(1, 6):
                jobs.append((f"s7c|{cyc}|{name}", f"s2_jsa_sim7_cyc{cyc}_s{s}", pol, extra, s, port))
                port += 1

    for ep_ms in (250, 500, 1000):
        for name, pol, extra in [
            ("esla", "eff_aimd", {**AIMD_C2, **SLA_G3_TH05}),
            ("yield", "yield_windowed", {}),
            ("b8_th15", "aimd_rate", AIMD_B8_15),
        ]:
            for s in range(1, 6):
                wl = f"s2_jsa_0.80P_q40_s{s}" if ep_ms == 500 else f"s2_jsa_sim7_ep{ep_ms}_s{s}"
                jobs.append((f"s7e|{ep_ms}|{name}", wl, pol, extra, s, port))
                port += 1

    for tau in ("0.55", "0.65", "0.75"):
        for s in range(1, 6):
            jobs.append((f"s7t|{tau}|esla", f"s2_jsa_0.65P_q40_s{s}", "eff_aimd",
                         {**AIMD_C2, **SLA_G3_TH05, "EFF_AIMD_GATE_LOW": tau, "EFF_AIMD_GATE_HIGH": tau},
                         s, port))
            port += 1
    for s in range(1, 6):
        jobs.append((f"s7t|base|yield", f"s2_jsa_0.65P_q40_s{s}", "yield_windowed", {}, s, port))
        port += 1

    n_workers = min(12, max(6, (os.cpu_count() or 6)))
    print(f"Launching {len(jobs)} calibrated Batsim runs ({n_workers} workers)...", flush=True)
    by_tag = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=n_workers) as ex:
        for i, (tag, s, obj) in enumerate(ex.map(run_one, jobs), 1):
            by_tag.setdefault(tag, []).append((s, obj))
            if i % 50 == 0 or i == len(jobs):
                print(f"  progress {i}/{len(jobs)}", flush=True)

    # Save raw results immediately before any post-processing
    raw_path = os.path.join(OUT_DIR, "th05_coldread_raw.json")
    with open(raw_path, "w") as f:
        json.dump(by_tag, f)

    def sorted_objs(tag):
        return [o for _, o in sorted(by_tag[tag], key=lambda x: x[0])]

    # Assemble attribution JSON
    qshift_prev = json.load(open(os.path.join(OUT_DIR, "th05_qshift_n10.json")))
    qshift_out = {}
    for q in (40, 90, 100):
        qk = f"q{q}"
        qshift_out[qk] = dict(qshift_prev["results"][f"qshift_{qk}"])
        qshift_out[qk]["gated_aimd_sla"] = agg(sorted_objs(f"qs|{qk}|gated_aimd_sla"))

    easym_out = {}
    easym_paired = {}
    for q in (40, 90, 100):
        qk = f"q{q}"
        easym_out[qk] = {}
        for name, _, _ in easym_specs:
            easym_out[qk][name] = agg(sorted_objs(f"ea|{qk}|{name}"))
        es_x = easym_out[qk]["esla"]["X_by_seed"]
        easym_paired[qk] = {}
        for opp in ("gated_aimd_sla", "gated_aimd", "bsla", "yield", "b1_fair"):
            op_x = easym_out[qk][opp]["X_by_seed"]
            diffs = [a - b for a, b in zip(es_x, op_x)]
            rel = 100.0 * (statistics.fmean(es_x) - statistics.fmean(op_x)) / statistics.fmean(op_x)
            easym_paired[qk][opp] = {
                "rel_pct": round(rel, 2),
                "wins": sum(1 for d in diffs if d > 1e-9),
                "p_raw": round(sign_flip_p(diffs), 4),
            }

    attr_path = os.path.join(OUT_DIR, "th05_attribution_n10.json")
    with open(attr_path, "w") as f:
        json.dump({
            "theta_q": 0.05,
            "n_seeds": 10,
            "qshift": qshift_out,
            "easym_spec": {"d_T": 0.05, "d_E1": 0.15, "d_E2": 0.45, "d_Q": 0.35, "p_opt": 0.90},
            "easym": easym_out,
            "easym_paired_vs_esla": easym_paired,
        }, f, indent=2)

    # Assemble SIM-7 JSON
    sim7_out = {
        "theta_q": 0.05,
        "n_seeds": 5,
        "gamma": {g: {nm: agg(sorted_objs(f"s7g|{g}|{nm}")) for nm in ("esla", "yield")}
                  for g in ("0.0625", "0.125", "0.25")},
        "cycle_s": {str(c): {nm: agg(sorted_objs(f"s7c|{c}|{nm}")) for nm in ("esla", "yield", "b8_th15")}
                    for c in (30, 60, 120)},
        "t_epoch_ms": {str(e): {nm: agg(sorted_objs(f"s7e|{e}|{nm}")) for nm in ("esla", "yield", "b8_th15")}
                       for e in (250, 500, 1000)},
        "tau_gate_065P": {
            **{t: agg(sorted_objs(f"s7t|{t}|esla")) for t in ("0.55", "0.65", "0.75")},
            "yield": agg(sorted_objs("s7t|base|yield")),
        },
    }
    sim7_path = os.path.join(OUT_DIR, "th05_sim7_n5.json")
    with open(sim7_path, "w") as f:
        json.dump(sim7_out, f, indent=2)

    print("\n=== SIM-QShift gated_aimd_sla vs ESLA ===")
    for q in ("q40", "q90", "q100"):
        es = qshift_out[q]["esla"]
        gs = qshift_out[q]["gated_aimd_sla"]
        ga = qshift_out[q]["gated_aimd"]
        print(f"  {q}: ESLA X={es['X_mean']:.4f} Qrej={es['Qrej_pct']}% | GAS X={gs['X_mean']:.4f} Qrej={gs['Qrej_pct']}% | GA X={ga['X_mean']:.4f} Qrej={ga['Qrej_pct']}%")

    print("\n=== SIM-EAsym (d_E1=0.15P, d_E2=0.45P, d_Q=0.35P) ===")
    for q in ("q40", "q90", "q100"):
        print(f"  {q}:")
        for nm, _, _ in easym_specs:
            d = easym_out[q][nm]
            print(f"    {nm:15s} X={d['X_mean']:.4f}±{d['X_sd']:.4f} sE={d['sE1']:.3f}/{d['sE2']:.3f} sQ={d['sQ']:.3f} Qrej={d['Qrej_pct']}%")
        print(f"    paired vs GAS: {easym_paired[q]['gated_aimd_sla']}")
        print(f"    paired vs GA : {easym_paired[q]['gated_aimd']}")

    print("\n=== SIM-7 calibrated v3 (n=5) ===")
    print("  gamma ESLA :", [sim7_out["gamma"][g]["esla"]["X_mean"] for g in ("0.0625", "0.125", "0.25")])
    print("  gamma EFF  :", [sim7_out["gamma"][g]["yield"]["X_mean"] for g in ("0.0625", "0.125", "0.25")])
    print("  cycle ESLA :", [sim7_out["cycle_s"][str(c)]["esla"]["X_mean"] for c in (30, 60, 120)])
    print("  cycle EFF  :", [sim7_out["cycle_s"][str(c)]["yield"]["X_mean"] for c in (30, 60, 120)])
    print("  cycle AIMD :", [sim7_out["cycle_s"][str(c)]["b8_th15"]["X_mean"] for c in (30, 60, 120)])
    print("  ep ESLA    :", [sim7_out["t_epoch_ms"][str(e)]["esla"]["X_mean"] for e in (250, 500, 1000)])
    print("  ep EFF     :", [sim7_out["t_epoch_ms"][str(e)]["yield"]["X_mean"] for e in (250, 500, 1000)])
    print("  ep AIMD    :", [sim7_out["t_epoch_ms"][str(e)]["b8_th15"]["X_mean"] for e in (250, 500, 1000)])
    print("  tau ESLA   :", [sim7_out["tau_gate_065P"][t]["X_mean"] for t in ("0.55", "0.65", "0.75")],
          "EFF:", sim7_out["tau_gate_065P"]["yield"]["X_mean"])
    print(f"Saved {attr_path} and {sim7_path}")


if __name__ == "__main__":
    main()
