#!/usr/bin/env python3
"""Calibration sweep: measure c_T and c_E per (rate, payload) cell with repetitions.

Runs the gateway pinned to one core and a load generator on the device, then reads the
epoch CSV aggregates. Must NOT run while another measurement is in flight (it would
perturb both the timing and the power figure).

    python3 validation/hil/calibrate.py --reps 5 --out validation/hil/calibration.jsonl
"""
import argparse
import json
import subprocess
import time

JETSON = "root@100.80.1.14"
CELLS = [(20, 40), (50, 40), (80, 40), (120, 40), (150, 40),
         (20, 256), (50, 256), (80, 256), (120, 256), (150, 256)]


def sh(cmd, timeout=400):
    return subprocess.run(["ssh", "-o", "BatchMode=yes", JETSON, cmd],
                          capture_output=True, text=True, timeout=timeout)


def run_cell(rate, samples, dur=20):
    csvp, db = f"/tmp/cal-{rate}-{samples}.csv", f"/tmp/cal-{rate}-{samples}.db"
    sh(f'killall gatewayingest 2>/dev/null; sleep 1; rm -f {csvp} {db}*')
    sh(f'setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 '
       f'-broker-out ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt '
       f'-gateway gw-test -policy fair -q-rate 0 -duration {dur+20}s '
       f'-epoch-out {csvp} -db {db} -fsync=false > /dev/null 2>&1 < /dev/null &')
    time.sleep(3)
    intv = max(1, int(1e6 / (rate * samples)))
    out = sh(f'/usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 '
             f'-ca /home/long/c3-hil/certs/ca.crt -gateway gw-test -sensor sensor-00 '
             f'-rate {rate} -samples {samples} -interval-us {intv} -duration {dur}s')
    time.sleep(20)
    agg = sh(f'python3 -c "'
             f'import csv;r=list(csv.DictReader(open(\'{csvp}\')));'
             f'eb=sum(int(x[\'egress_batches\']) for x in r);'
             f'ec=sum(float(x[\'egress_cpuMeasured\']) for x in r);'
             f'print(eb,ec,float(r[-1][\'t_cost_ms\']))"')
    sh("killall gatewayingest 2>/dev/null; true")
    try:
        eb, ec, tc = agg.stdout.split()
        return {"rate": rate, "samples": samples,
                "c_e_ms": 1000 * float(ec) / max(1, int(eb)),
                "c_t_ms": float(tc), "egress_n": int(eb),
                "sent": out.stdout.strip()}
    except Exception:
        return {"rate": rate, "samples": samples, "error": agg.stdout[-200:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--out", default="validation/hil/calibration.jsonl")
    a = ap.parse_args()
    rows = []
    for rate, samples in CELLS:
        for rep in range(a.reps):
            rec = run_cell(rate, samples)
            rec["rep"] = rep
            rows.append(rec)
            print(json.dumps(rec), flush=True)
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
