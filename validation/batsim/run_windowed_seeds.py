#!/usr/bin/env python3
"""Run Batsim yield_windowed across seeds 0..5 x 5 workloads."""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WL = ["near_budget", "burst", "outage", "sustained_overload", "uplink_bound"]
SEEDS = [0, 1, 2, 3, 4, 5]
out = os.path.join(HERE, "results", "windowed-seeds.jsonl")
port = 34200
with open(out, "w") as f:
    for seed in SEEDS:
        env = dict(os.environ, C3_SEED=str(seed))
        subprocess.run([sys.executable, os.path.join(HERE, "gen.py")], env=env,
                       capture_output=True, check=True)
        for w in WL:
            port += 1
            r = subprocess.run([sys.executable, os.path.join(HERE, "run_pair.py"),
                                "--workload", w, "--policy", "yield_windowed", "--port", str(port)],
                               capture_output=True, text=True, timeout=300)
            lines = [l for l in r.stdout.splitlines() if l.startswith("{")]
            if not lines:
                print(f"FAIL seed={seed} {w}", r.stderr[-300:], flush=True)
                continue
            rec = json.loads(lines[-1])
            rec.update(seed=seed, workload=w)
            f.write(json.dumps(rec) + "\n")
            f.flush()
            print(f"seed={seed} {w:20s} yield_windowed {rec['X']:.4f}", flush=True)
print("DONE", flush=True)
