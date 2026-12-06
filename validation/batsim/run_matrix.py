#!/usr/bin/env python3
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
WL = ["near_budget", "burst", "outage", "sustained_overload", "uplink_bound"]
POL = ["fair", "yield", "edf", "greedy", "max_weight"]
out = os.path.join(HERE, "results", "batsim-matrix.jsonl")
port = 28600
with open(out, "w") as f:
    for w in WL:
        for p in POL:
            port += 1
            r = subprocess.run([sys.executable, os.path.join(HERE, "run_pair.py"),
                                "--workload", w, "--policy", p, "--port", str(port)],
                               capture_output=True, text=True, timeout=900)
            line = [l for l in r.stdout.splitlines() if l.startswith("{")]
            if not line:
                print(f"FAIL {w}:{p} rc={r.returncode} {r.stderr[-300:]}", flush=True)
                f.write(json.dumps({"workload": w, "policy": p, "error": True}) + "\n")
                continue
            rec = json.loads(line[-1]); rec["workload"] = w
            f.write(json.dumps(rec) + "\n"); f.flush()
            print(f"{w:20s} {p:11s} {rec['X']:.4f}  T={rec['s']['T']:.3f} E={rec['s']['E']:.3f} Q={rec['s']['Q']:.3f}", flush=True)
print("DONE", flush=True)
