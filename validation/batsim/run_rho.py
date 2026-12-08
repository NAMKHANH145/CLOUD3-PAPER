#!/usr/bin/env python3
"""Selector crossing sweep in Batsim: four workloads with rho = c_E/c_T around rho0 = 3."""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
WL = ["rho_r15", "rho_r29", "rho_r44", "rho_r88"]
POL = ["adaptive", "yield", "max_weight", "fair"]
out = os.path.join(HERE, "results", "rho-crossing.jsonl")
port = 29800
export = ["LD_LIBRARY_PATH=/usr/local/lib64:/home/namkhanh/opt/simgrid-3.35/lib:/home/namkhanh/opt/zmq/lib:/home/namkhanh/opt/intervalset/lib/x86_64-linux-gnu"]
env = dict(os.environ); env["LD_LIBRARY_PATH"] = export[0].split("=",1)[1]
with open(out, "w") as f:
    for w in WL:
        for p in POL:
            port += 1
            r = subprocess.run([sys.executable, os.path.join(HERE, "run_pair.py"),
                                "--workload", w, "--policy", p, "--port", str(port)],
                               capture_output=True, text=True, timeout=900, env=env)
            line = [l for l in r.stdout.splitlines() if l.startswith("{")]
            if not line:
                print(f"FAIL {w}:{p} rc={r.returncode} {r.stderr[-300:]}", flush=True)
                f.write(json.dumps({"workload": w, "policy": p, "error": True}) + "\n"); continue
            rec = json.loads(line[-1]); rec["workload"] = w
            f.write(json.dumps(rec) + "\n"); f.flush()
            print(f"{w:10s} {p:11s} X={rec['X']:.4f}", flush=True)
print("DONE", flush=True)
