#!/usr/bin/env python3
"""5 seeds x 6 policies x 5 workloads with arrival jitter; writes mean/SD per cell."""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WL = ["near_budget", "burst", "outage", "sustained_overload", "uplink_bound"]
POL = ["fair", "yield", "adaptive", "edf", "greedy", "max_weight"]
SEEDS = [1, 2, 3, 4, 5]
out = os.path.join(HERE, "results", "seeds-matrix.jsonl")
port = 33000
with open(out, "w") as f:
    for seed in SEEDS:
        env = dict(os.environ, C3_SEED=str(seed))
        subprocess.run([sys.executable, os.path.join(HERE, "gen.py")], env=env,
                       capture_output=True)
        for w in WL:
            for p in POL:
                port += 1
                r = subprocess.run([sys.executable, os.path.join(HERE, "run_pair.py"),
                                    "--workload", w, "--policy", p, "--port", str(port)],
                                   capture_output=True, text=True, timeout=900)
                line = [l for l in r.stdout.splitlines() if l.startswith("{")]
                if not line:
                    print(f"FAIL seed={seed} {w}:{p}", flush=True)
                    continue
                rec = json.loads(line[-1]); rec.update(seed=seed, workload=w)
                f.write(json.dumps(rec) + "\n"); f.flush()
                print(f"seed={seed} {w:20s} {p:12s} {rec['X']:.4f}", flush=True)
print("DONE", flush=True)
