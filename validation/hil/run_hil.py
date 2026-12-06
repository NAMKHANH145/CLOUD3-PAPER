#!/usr/bin/env python3
"""Real-system HIL harness: gateway on the Jetson, broker TLS, backend on the homeserver.

For each policy it restarts `gatewayingest` on the Jetson with that policy, publishes a
fixed trace of v1 telemetry batches from this machine over TLS, then reads the
gateway's per-epoch CSV and prints committed/offered per class.

Nothing here tunes a parameter: the trace and the policy set are fixed in advance.
"""
import argparse
import json
import ssl
import subprocess
import time
import uuid

import paho.mqtt.client as mqtt

JETSON = "root@100.80.1.14"
BROKER = "100.80.1.14"
CA = "/tmp/c3certs/ca.crt"
GW = "gw-test"
SENSOR = "sensor-00"
CA_JETSON = "/home/long/c3-hil/certs/ca.crt"


def ssh(cmd, timeout=60):
    return subprocess.run(["ssh", "-o", "BatchMode=yes", JETSON, cmd],
                          capture_output=True, text=True, timeout=timeout)


def start(policy, duration_s, csv_path, qrate=0, cpupin="", ccpu=4.0, epasses=0):
    ssh(f'pkill -f "/usr/local/bin/gateway" >/dev/null 2>&1; sleep 1; echo ok')
    prefix = f"taskset -c {cpupin} " if cpupin else ""
    cmd = (f'cd /tmp && setsid {prefix}/usr/local/bin/gatewayingest '
           f'-broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 '
           f'-ca {CA_JETSON} -gateway {GW} -policy {policy} -q-rate {qrate} -ccpu {ccpu} -epasses {epasses} '
           f'-duration {duration_s}s -epoch-out {csv_path} '
           f'-db /tmp/gw-{policy}.db -fsync=false > /tmp/gw-{policy}.log 2>&1 < /dev/null &')
    try:
        ssh(cmd, timeout=25)
    except subprocess.TimeoutExpired:
        pass          # a detached daemon keeps the ssh channel open; it is running
    time.sleep(3)
    alive = ssh('ps aux | grep -c "[g]atewayingest"').stdout.strip()
    if alive in ("", "0"):
        raise RuntimeError("gateway failed to start")


def publish(batches, rate, boot, samples, seq_base):
    """Publish the whole trace over ONE persistent TLS connection.

    Spawning mosquitto_pub per batch performs a full TLS handshake every time and
    costs more CPU on the broker than the traffic itself, which made the broker drop
    roughly half of the trace and left the offered load dependent on timing.
    """
    dt = 1.0 / rate
    # the backend rejects overlapping sequence ranges for one (gateway, sensor),
    # so the batch span must not exceed the publishing period
    interval = max(1, int(1e6 * dt / samples))
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.tls_set(ca_certs=CA, tls_version=ssl.PROTOCOL_TLS_CLIENT)
    client.connect(BROKER, 8883)
    client.loop_start()
    topic = f"gateways/{GW}/node/{SENSOR}"
    for i in range(batches):
        payload = json.dumps({
            "protocol_version": 1, "message_id": str(uuid.uuid4()),
            "message_type": "telemetry_batch", "gateway_id": GW,
            "sensor_id": SENSOR, "boot_id": boot,
            "first_sequence": seq_base + i * samples, "sample_count": samples,
            "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "sample_interval_us": interval,
            "samples": [10.0 + (j % 7) for j in range(samples)],
        })
        info = client.publish(topic, payload, qos=1)
        info.wait_for_publish(timeout=10)
        time.sleep(dt)
    client.loop_stop()
    client.disconnect()


def wait_idle(path, timeout=45):
    """Wait until the gateway reports nothing pending or in flight."""
    end = time.time() + timeout
    while time.time() < end:
        head = ssh(f'head -1 {path} 2>/dev/null').stdout.strip().split(",")
        tail = ssh(f'tail -1 {path} 2>/dev/null').stdout.strip().split(",")
        if head and tail and len(head) == len(tail):
            row = dict(zip(head, tail))
            if row.get("pending") == "0" and row.get("inflight") == "0":
                return row
        time.sleep(3)
    return None


def read_csv(path):
    out = ssh(f'tail -n 2 {path} 2>/dev/null').stdout.strip().splitlines()
    if not out:
        return None
    head = ssh(f'head -1 {path}').stdout.strip().split(",")
    last = out[-1].split(",")
    return dict(zip(head, last))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policies", default="fair,yield")
    ap.add_argument("--batches", type=int, default=60)
    ap.add_argument("--rate", type=float, default=2.0)
    ap.add_argument("--samples", type=int, default=4)
    ap.add_argument("--qrate", type=int, default=0)
    ap.add_argument("--cpupin", default="")
    ap.add_argument("--ccpu", type=float, default=4.0)
    ap.add_argument("--epasses", type=int, default=0)
    ap.add_argument("--out", default="validation/hil/results.jsonl")
    a = ap.parse_args()
    rows = []
    for pol in a.policies.split(","):
        csv_path = f"/tmp/epoch-hil-{pol}.csv"
        ssh(f'rm -f {csv_path}')
        boot = str(uuid.uuid4())
        seq_base = (int(time.time()) % 100000) * 10000
        print(f"== {pol}: {a.batches} batches x {a.samples} samples at {a.rate}/s")
        start(pol, int(a.batches / a.rate) + 30, csv_path, a.qrate, a.cpupin, a.ccpu, a.epasses)
        publish(a.batches, a.rate, boot, a.samples, seq_base)
        last = wait_idle(csv_path) or read_csv(csv_path)
        ssh(f'pkill -f "/usr/local/bin/gateway" >/dev/null 2>&1; echo ok')
        if not last:
            print(f"  no epoch csv for {pol}")
            continue
        rec = {"policy": pol, "batches": a.batches, "rate": a.rate,
               "epochs": last.get("epoch"), "t": last.get("t"),
               "committed": last.get("committed"), "pending": last.get("pending"),
               "inflight": last.get("inflight"),
               "offered_T": last.get("offered_T"), "offered_E": last.get("offered_E"),
               "earned_T": last.get("earned_T"), "earned_E": last.get("earned_E"),
               "xtilde_gw": last.get("xtilde_gw"), "samples": a.samples,
               "q_answered": last.get("q_answered"), "q_late": last.get("q_late"),
               "qrate": a.qrate, "cpupin": a.cpupin, "ccpu": a.ccpu, "epasses": a.epasses}
        rows.append(rec)
        print("  " + json.dumps(rec))
    # A run is only usable if every policy saw the same offered load; a
    # difference means the gateway dropped ingest traffic.
    offs = [float(r["offered_T"]) for r in rows if r.get("offered_T")]
    if len(offs) > 1:
        lo, hi = min(offs), max(offs)
        ok = hi > 0 and (hi - lo) / hi < 0.005
        print(f"offered_T spread: {(hi - lo) / hi:.4%} -> {'VALID' if ok else 'INVALID (ingest loss)'}")
        for r in rows:
            r["offered_equal"] = ok
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
