#!/usr/bin/env python3
"""Run one Batsim simulation with the epoch scheduler and report X-tilde."""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BATSIM = os.environ.get("BATSIM_BIN", os.path.join(HERE, "bin", "batsim"))
LD = ":".join([
    "/usr/local/lib64",
    "/home/namkhanh/opt/simgrid-3.35/lib",
    "/home/namkhanh/opt/zmq/lib",
    "/home/namkhanh/opt/intervalset/lib/x86_64-linux-gnu",
])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workload", required=True)
    ap.add_argument("--policy", required=True)
    ap.add_argument("--port", type=int, default=28000)
    ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()

    wl = os.path.join(HERE, "gen", f"{a.workload}.json")
    plat = os.path.join(HERE, "gen", "platform.xml")
    env = dict(os.environ, LD_LIBRARY_PATH=LD, PYTHONPATH=HERE)
    res = f"/tmp/c3res-{a.workload}-{a.policy}.json"

    sched = subprocess.Popen(
        [sys.executable, os.path.join(HERE, "sched.py"), "--workload", wl,
         "--policy", a.policy, "--port", str(a.port), "--out", res],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(1.0)
    bat = subprocess.run(
        [BATSIM, "-p", plat, "-w", wl, "-s", f"tcp://localhost:{a.port}",
         "--forward-profiles-on-submission", "-e", f"/tmp/batexp-{a.policy}"],
        env=env, capture_output=True, text=True, timeout=a.timeout)
    try:
        sched.wait(timeout=20)
    except subprocess.TimeoutExpired:
        sched.kill()
    if bat.returncode != 0:
        print("BATSIM FAILED", bat.returncode)
        print(bat.stderr[-800:])
        return 1
    if not os.path.exists(res):
        print("NO RESULT; sched stderr:")
        print(sched.stderr.read()[-800:])
        return 1
    r = json.load(open(res))
    print(json.dumps({"workload": a.workload, "policy": a.policy,
                      "X": r["X"], "s": r["s"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
