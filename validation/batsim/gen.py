#!/usr/bin/env python3
"""Generate a Batsim platform + workload for the CLOUD-3 contract.

One epoch = one time unit. One Batsim resource is SLOT_CORE core-seconds per
epoch, so a job of cost c core-seconds is given a parallel_homogeneous profile
with cpu = c / SLOT_CORE and occupies one resource for that many time units.
"""
import json
import random
import os

SLOT_CORE = 0.001
C_F, C_M, C_EF, C_EM, C_Q = 158.25e-6, 10.81e-6, 200e-6, 40e-9, 5 * 158.25e-6
U_T, U_E, U_Q = 1.0, 0.02, 400.0
D_T, D_E, D_Q = 8, 12, 2

PLATFORM = """<?xml version='1.0'?>
<!DOCTYPE platform SYSTEM "https://simgrid.org/simgrid.dtd">
<platform version="4.1">
  <zone id="gw" routing="Full">
{hosts}
  </zone>
</platform>
"""


def write_platform(path, nhosts):
    hosts = '    <host id="master_host" speed="1f"/>\n' + "\n".join(
        f'    <host id="c{i}" speed="1f"/>' for i in range(nhosts))
    with open(path, "w") as f:
        f.write(PLATFORM.format(hosts=hosts))
    return [f"c{i}" for i in range(nhosts)]


def workloads():
    return {
        "near_budget": dict(rate=150, q_every=12, e_bytes=2 << 20),
        "burst": dict(rate=250, burst_nodes=2, burst_epochs=6, burst_mult=4,
                      q_every=12, e_bytes=2 << 20),
        "outage": dict(rate=200, outage_start=8, outage_epochs=8, outage_frac=0.2,
                       q_every=12, e_bytes=2 << 20),
        "sustained_overload": dict(rate=600, q_every=3, e_bytes=2 << 20),
        "uplink_bound": dict(rate=400, q_every=12, e_bytes=2 << 20, r_up=128 << 10),
        # Measured on hardware: the ESP32-S3 board pushes 4.93 batches/s of 40
        # samples (558 B) through the gateway, ingest costs 1.37 ms/batch and one
        # egress batch costs 2.73 ms (epoch CSV, Jetson, 70 s).
        "hil_measured": dict(rate=5, q_every=0, e_bytes=558, r_up=2 << 20,
                             e_cost_ms=0.21, e_chunk_b=558),
        # Capacity curve: the same measured per-batch costs, offered load scaled
        # up until the device saturates. This is the simulator estimating the
        # limit of the real gateway (the boards cannot push this hard).
        # CPU-bound regime measured on hardware: 150 batch/s, one core, and an
        # E-class transform that really costs 11 ms per batch (-epasses 4000).
        # Coupled workload: one E stage per T job, served from a byte budget of
        # 90 batches/epoch (90 x 15 000 B), which is what a 1-core gateway achieves
        # when one egress batch costs 11 ms.
        "hil_cpu": dict(rate=150, q_every=0, e_bytes=558, r_up=2 << 20,
                        e_cost_ms=11.05, e_chunk_b=558),
        # Pipeline deployment: telemetry and egress are two stages of ONE job, so the
        # right model is a fused job whose cost is c_T + c_E and whose utility is
        # u_T + u_E. There is no independent E class to allocate against.
        "hil_fused": dict(rate=150, q_every=0, e_bytes=0, r_up=2 << 20,
                          e_cost_ms=11.05, e_chunk_b=558, fused_stage=True, d_t=40),
        **{f"hil_x{m}": dict(rate=5 * m, q_every=0, e_bytes=558, r_up=2 << 20,
                             e_cost_ms=0.21, e_chunk_b=558)
           for m in (2, 4, 6, 8, 10, 12, 16, 24, 32, 48, 64)},
        # Selector crossing family (S1): egress cost swept across rho0 = 3 while the
        # ingest cost stays 1.37 ms, so rho = c_E/c_T takes 1.5, 2.9, 4.4 and 8.8.
        # Coupled stage structure (fused) is avoided here: these are independent T/E
        # classes, which is the regime where the selector should choose realised yield.
        **{f"rho_{tag}": dict(rate=120, q_every=12, e_bytes=2 << 20,
                              e_cost_ms=e_ms, e_chunk_b=558, d_e=5)
           for tag, e_ms in (("r15", 2.05), ("r29", 3.97), ("r44", 6.03), ("r88", 12.06))},
    }


def write_workload(path, name, nodes=8, horizon=None, seed=0, rng=None):
    rng = rng or random.Random(seed)
    spec = workloads()[name]
    jobs, profiles, meta = [], {}, {}
    jid = 0

    ecost = float(spec.get("e_cost_ms", 0.36)) * 1e-3

    created = []

    def add(cls, sub, deadline, cost, utility, nbytes=0):
        nonlocal jid
        key = f"p{cost:.9f}"
        profiles[key] = {"type": "parallel_homogeneous",
                         "cpu": cost / SLOT_CORE, "com": 0.0}
        job_id = f"{cls}-{jid}"
        jobs.append({"id": job_id, "subtime": float(sub),
                     "walltime": 1e9, "res": 1, "profile": key})
        meta[job_id] = {"class": cls, "deadline": sub + deadline,
                        "cost": cost, "utility": utility, "bytes": nbytes}
        created.append(job_id)
        jid += 1
        return meta[job_id]["x"] if False else job_id

    horizon = horizon or spec.get("horizon", 40)
    paired = bool(spec.get("stage_coupled"))
    d_e = float(spec.get("d_e", D_E))
    pending_pairs = []

    for t in range(horizon):
        burst = t < spec.get("burst_epochs", 0)
        for i in range(nodes):
            n = spec["rate"]
            if seed:
                n = max(1, int(round(n * rng.uniform(0.9, 1.1))))
            if burst and i < spec.get("burst_nodes", 0):
                n *= spec["burst_mult"]
            if spec.get("fused_stage"):
                bytes_ = n * 100
                add("T", t, float(spec.get("d_t", D_T)), C_F + n * C_M + ecost + bytes_ * C_EM,
                    n * U_T + bytes_ * U_E, bytes_)
                continue
            tid = add("T", t, D_T, C_F + n * C_M, n * U_T, n * 100)
            if paired:
                pending_pairs.append((tid, t, n * 100))
        if paired:
            for tid, ts, nb in pending_pairs:
                eid = add("E", ts, d_e, ecost + nb * C_EM, nb * U_E, nb)
                meta[eid]["pair"] = tid
            pending_pairs = []
        left = 0 if (paired or spec.get("fused_stage")) else spec["e_bytes"]
        while left > 0:
            chunk = min(left, int(spec.get("e_chunk_b", 64 << 10)))
            left -= chunk
            add("E", t, D_E, ecost + chunk * C_EM, chunk * U_E, chunk)
        if spec.get("q_every") and t % spec["q_every"] == 0:
            add("Q", t, D_Q, C_Q, U_Q)

    data = {"nb_res": 24, "jobs": jobs, "profiles": profiles}
    with open(path, "w") as f:
        json.dump(data, f)
    meta_out = {"r_up": spec.get("r_up", 2 << 20), "jobs": meta}
    with open(path.replace(".json", ".meta.json"), "w") as f:
        json.dump(meta_out, f)
    return path


if __name__ == "__main__":
    _seed = int(__import__("os").environ.get("C3_SEED", "0"))
    import sys
    out = os.path.dirname(os.path.abspath(__file__)) + "/gen"
    os.makedirs(out, exist_ok=True)
    write_platform(f"{out}/platform.xml", 24)
    for n in workloads():
        write_workload(f"{out}/{n}.json", n, seed=_seed, rng=random.Random(_seed * 7919 + hash(n) % 1000))
        print("wrote", n)
