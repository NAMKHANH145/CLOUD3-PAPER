#!/usr/bin/env python3
"""SIM-7: Hyperparameter Sensitivity Sweep (gamma, fault period) at 0.80P, q=0.40 (n=5 seeds)."""
import concurrent.futures
import json
import os
import random
import statistics
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BAT_DIR = os.path.join(ROOT, "validation", "batsim")
SIM_DIR = os.path.join(ROOT, "results_jsa_2026_12", "sim")
sys.path.insert(0, BAT_DIR)
sys.path.insert(0, SIM_DIR)
import gen
import run_phase2_sim as r2

WORKERS = max(4, min(8, os.cpu_count() or 4))


def ensure_custom_wl(wl_name, period_ep, seed, t_epoch=0.5, horizon=480, e_ttl_ep=30.0):
    wl_path = os.path.join(BAT_DIR, "gen", f"{wl_name}.json")
    if os.path.exists(wl_path) and os.path.exists(wl_path.replace(".json", ".meta.json")):
        return
    spec = dict(
        d2_mode=True, classes=["T", "E1", "E2", "Q"],
        p_opt=0.90, t_epoch=t_epoch, horizon=horizon,
        d_frac={"T": 0.03, "E1": 0.375, "E2": 0.375, "Q": 0.40},
        chunk_cost=0.015, q_deg=0.40, period=period_ep, degraded=period_ep // 2, e_ttl_ep=e_ttl_ep,
    )
    gen._write_d2_workload(wl_path, spec, seed, random.Random(seed))


def main():
    port = 56000
    def next_port():
        nonlocal port
        port += 1
        return port

    seeds = [1, 2, 3, 4, 5]
    jobs = []

    # 1. EWMA gamma sweep at default 60s degraded / 120s period
    for g in (0.0625, 0.125, 0.25):
        for s in seeds:
            wl = f"s2_jsa_0.80P_q40_s{s}"
            r2.ensure_workload(wl, 0.03, 0.375, 0.40, 0.40, s)
            jobs.append((wl, "yield_windowed", s, next_port(), {"EWMA_GAMMA": str(g)}, f"gamma={g}|EFF"))
            jobs.append((wl, "eff_aimd", s, next_port(), {"EWMA_GAMMA": str(g), "AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}, f"gamma={g}|EFF+AIMD"))

    # 2. Fault period sweep (30s, 60s, 120s full cycle -> 15s, 30s, 60s degraded phase)
    for per_s, per_ep in ((30, 60), (60, 120), (120, 240)):
        for s in seeds:
            wl = f"s2_sens_per{per_s}s_s{s}"
            ensure_custom_wl(wl, per_ep, s)
            jobs.append((wl, "yield_windowed", s, next_port(), {}, f"period={per_s}s|EFF"))
            jobs.append((wl, "eff_aimd", s, next_port(), {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}, f"period={per_s}s|EFF+AIMD"))
            jobs.append((wl, "aimd_rate", s, next_port(), {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}, f"period={per_s}s|AIMD15"))

    # 3. Epoch duration sweep (T_epoch = 250ms, 500ms, 1000ms over fixed 240s horizon, 120s fault period, 15s TTL)
    for ep_ms, t_ep in ((250, 0.25), (500, 0.50), (1000, 1.00)):
        hz = int(round(240.0 / t_ep))
        per_ep = int(round(120.0 / t_ep))
        ttl_ep = 15.0 / t_ep
        for s in seeds:
            wl = f"s2_sens_ep{ep_ms}ms_s{s}"
            ensure_custom_wl(wl, per_ep, s, t_epoch=t_ep, horizon=hz, e_ttl_ep=ttl_ep)
            jobs.append((wl, "yield_windowed", s, next_port(), {}, f"epoch={ep_ms}ms|EFF"))
            jobs.append((wl, "eff_aimd", s, next_port(), {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "2", "AIMD_INC_STEP": "2"}, f"epoch={ep_ms}ms|EFF+AIMD"))
            jobs.append((wl, "aimd_rate", s, next_port(), {"AIMD_NACK_THRESH": "0.15", "AIMD_MIN_CAP": "1", "AIMD_INC_STEP": "1"}, f"epoch={ep_ms}ms|AIMD15"))

    res = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for tag, s, rec in ex.map(r2.run_one_bat, jobs):
            res.setdefault(tag, []).append(rec["X"])

    out = {}
    print("=== [SIM-7] Hyperparameter & Fault-Period Sensitivity (n=5 seeds) ===", flush=True)
    for tag in sorted(res):
        m = statistics.mean(res[tag])
        sd = statistics.stdev(res[tag])
        out[tag] = {"mean": m, "sd": sd}
        print(f"  {tag:24s}: {m:.4f} +/- {sd:.4f}", flush=True)
    json.dump(out, open(os.path.join(SIM_DIR, "jsa_upgrade_sim7_sensitivity.json"), "w"), indent=2)
    print("=== SIM-7 COMPLETE ===", flush=True)


if __name__ == "__main__":
    main()
