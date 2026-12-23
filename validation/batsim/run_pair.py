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
    ap.add_argument("--dynamic", action="store_true", help="enable Batsim dynamic retry jobs")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    wl = os.path.join(HERE, "gen", f"{a.workload}.json")
    plat = os.path.join(HERE, "gen", "platform_d2.xml" if a.workload.startswith(("s1_", "s2_")) else "platform.xml")
    env = dict(os.environ, LD_LIBRARY_PATH=LD, PYTHONPATH=HERE)
    res = f"/tmp/c3res-{a.workload}-{a.policy}-{a.port}.json"

    sched = subprocess.Popen(
        [sys.executable, os.path.join(HERE, "sched.py"), "--workload", wl,
         "--policy", a.policy, "--port", str(a.port), "--out", res, "--seed", str(a.seed)],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(0.5)
    bat_cmd = [BATSIM, "-p", plat, "-w", wl, "-s", f"tcp://localhost:{a.port}",
               "--forward-profiles-on-submission", "-e", f"/tmp/batexp-{a.policy}-{a.port}"]
    if a.dynamic or a.workload.startswith(("s1_", "s2_")):
        bat_cmd += ["--enable-dynamic-jobs", "--enable-profile-reuse"]
    bat = subprocess.run(bat_cmd, env=env, capture_output=True, text=True, timeout=a.timeout)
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
    out_obj = {"workload": a.workload, "policy": a.policy, "X": r["X"], "s": r["s"]}
    for k in ("omega_e", "q_ans", "q_rejected", "q_late_exec", "work_vs_quota", "e_acks", "e_nacks"):
        if k in r:
            out_obj[k] = r[k]
    print(json.dumps(out_obj))
    return 0


if __name__ == "__main__":
    sys.exit(main())
