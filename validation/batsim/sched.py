#!/usr/bin/env python3
"""Batsim decision process: epoch quota scheduler for the CLOUD-3 contract.

Batsim owns submissions, execution and completions. This process owns allocation
and egress accounting: once per time unit it computes class weights with the
paper's realised-yield rule (or equal weights for the fair baseline), admits jobs
inside the resulting quotas, and releases bytes through a per-epoch egress budget.

Policies: fair, yield, edf, greedy, max_weight.
"""
import argparse
import json
import math
import os

import zmq

SLOT_CORE = 0.001      # core-seconds per resource per epoch
W_MIN = 0.02
P_OPT = 0.024          # core-seconds per epoch
CLASSES = ("T", "E", "Q")


class Scheduler:
    def __init__(self, workload_path, policy):
        meta = json.load(open(workload_path.replace(".json", ".meta.json")))
        self.jobs = meta["jobs"]
        self.r_up = meta.get("r_up", 2 << 20)
        self.policy = policy
        self.pending = {c: [] for c in CLASSES}
        self.running = {}            # job_id -> (class, deadline, host)
        self.running_count = {c: 0 for c in CLASSES}
        self.full = {}               # meta id -> protocol job id
        self.host_id = {}            # resource name -> protocol id
        self.offered = {c: 0.0 for c in CLASSES}
        self.earned = {c: 0.0 for c in CLASSES}
        self.work = {c: 0.0 for c in CLASSES}
        self.committed = {c: 0.0 for c in CLASSES}
        self.late = {c: 0 for c in CLASSES}
        self.egress = []             # completed jobs waiting for bytes
        self.egress_left = 0.0
        self.free = []
        self.horizon = max(j["deadline"] for j in self.jobs.values())
        # Stage-coupled workloads: an E job exists only once its T partner has been
        # admitted and completed, so E utility cannot be earned independently.
        self.e_of = {}
        self.pair_of = {}
        for jid, j in self.jobs.items():
            if "pair" in j:
                self.pair_of[jid] = j["pair"]
                self.e_of[j["pair"]] = jid
        self.held = set()   # paired E jobs submitted but not yet eligible
        # A held E job gets its deadline when its T partner completes; the deadline
        # in the meta file is relative to submission and is meaningless while held.
        self.d_e = float(meta.get("d_e", 5))
        # Online arrival counters for the canonical selector branch
        # (w_k ~ lambda_k c_k). They are incremented as jobs are submitted, so the
        # selector never sees future arrivals.
        self.arrivals = {c: 0 for c in CLASSES}
        # Query cost per job, used by the same branch. Taken from the workload if it
        # declares one, otherwise the measured query cost.
        q_costs = [j["cost"] for j in self.jobs.values() if j["class"] == "Q"]
        self.c_q = (sum(q_costs) / len(q_costs)) if q_costs else 1e-4

    # --- weights -----------------------------------------------------------
    def weights(self):
        if self.policy == "fair":
            return {c: 1.0 / 3 for c in CLASSES}
        if self.policy == "adaptive":
            # Same switch as the gateway: if the egress stage costs more than 3x the
            # ingest stage the two classes are stages of one job, so weight by
            # backlog; otherwise the classes are independent and realised yield
            # applies. Estimator and allocator are untouched.
            cT = sum(j["cost"] for j in self.jobs.values() if j["class"] == "T") / max(1, sum(1 for j in self.jobs.values() if j["class"] == "T"))
            cE = sum(j["cost"] for j in self.jobs.values() if j["class"] == "E") / max(1, sum(1 for j in self.jobs.values() if j["class"] == "E"))
            if cT > 0 and cE/cT > 3:
                # Canonical backlog branch (paper Eq. 4): w_k ~ lambda_k c_k, where
                # lambda_k is the arrival rate of class k. This must match
                # gatewayingest and ALGORITHM-SPEC.md exactly.
                lam = {c: float(self.arrivals[c]) for c in CLASSES}
                # lambda_E is the *offered* egress rate: one egress batch per accepted
                # telemetry batch (the same convention as the gateway), so a starved
                # egress stage cannot lower its own weight.
                lam["E"] = lam["T"]
                cost = {"T": cT, "E": cE, "Q": self.c_q}
                w = {c: lam[c] * cost[c] for c in CLASSES}
                tot = sum(w.values())
                if tot > 0:
                    return {c: w[c] / tot for c in CLASSES}
            return self._yield_weights()
        if self.policy == "yield_backlog":
            # Same estimator, one extra factor: the pending backlog of the class.
            # beta = 1 is the arm under test; the plain rule is beta = 0 (policy
            # "yield"), so the original algorithm is unchanged.
            base = self._yield_weights()
            q = {c: len(self.pending[c]) + (1 if self.running_count[c] else 0) for c in CLASSES}
            tot = sum(base[c] * q[c] for c in CLASSES)
            if tot <= 0:
                return base
            return {c: base[c] * q[c] / tot for c in CLASSES}
        return self._yield_weights()

    def _yield_weights(self):
        w = {}
        for c in CLASSES:
            off = self.offered[c]
            if off <= 0 or self.committed[c] / off >= 1 - 1e-9:
                w[c] = 0.0
                continue
            prior = {"T": 1.0 / 1.081e-5, "E": 0.02 / 4e-8, "Q": 400 / 7.9125e-4}[c]
            y = prior
            if self.earned[c] > 0 and self.work[c] > 1e-12:
                y = self.earned[c] / self.work[c]
            w[c] = max(y / off, W_MIN)
        s = sum(w.values())
        return {c: (w[c] / s if s > 0 else 1 / 3) for c in CLASSES}

    def start(self, now, c, jid, events):
        host = self.free.pop(0)
        self.running[jid] = (c, self.jobs[jid]["deadline"], host)
        self.running_count[c] += 1
        self.work[c] += self.jobs[jid]["cost"]
        events.append({"timestamp": now, "type": "EXECUTE_JOB",
                       "data": {"job_id": self.full[jid],
                                "alloc": str(self.host_id[host])}})

    # --- epoch -------------------------------------------------------------
    def tick(self, now):
        events = []
        # 1. egress budget and service
        self.egress_left += self.r_up
        keep = []
        for jid in self.egress:
            j = self.jobs[jid]
            if j["bytes"] <= self.egress_left:
                self.egress_left -= j["bytes"]
                if now <= j["deadline"]:
                    self.committed[j["class"]] += j["utility"]
                    self.earned[j["class"]] += j["utility"]
                else:
                    self.late[j["class"]] += 1
            else:
                keep.append(jid)
        self.egress = keep

        # 2. pending jobs past their deadline are rejected
        for c in CLASSES:
            keep = []
            for jid in self.pending[c]:
                if self.jobs[jid]["deadline"] < now:
                    events.append({"timestamp": now, "type": "REJECT_JOB",
                                   "data": {"job_id": self.full[jid]}})
                    self.late[c] += 1
                    if c == "T" and jid in self.e_of:
                        eid = self.e_of[jid]
                        if eid in self.held:
                            self.held.discard(eid)
                            events.append({"timestamp": now, "type": "REJECT_JOB",
                                           "data": {"job_id": self.full[eid]}})
                else:
                    keep.append(jid)
            self.pending[c] = keep

        # 3. admission
        if self.policy in ("fair", "yield", "yield_backlog", "adaptive"):
            w = self.weights()
            slots = {c: int(math.floor(P_OPT * w[c] / SLOT_CORE)) for c in CLASSES}
            for c in CLASSES:
                slots[c] = max(0, slots[c] - self.running_count[c])
            for c in CLASSES:
                while slots[c] > 0 and self.pending[c] and self.free:
                    jid = self.pending[c].pop(0)
                    self.start(now, c, jid, events)
                    slots[c] -= 1
        else:
            qlen = {c: len(self.pending[c]) for c in CLASSES}
            cands = [(c, j) for c in CLASSES for j in self.pending[c]]
            if self.policy == "edf":
                cands.sort(key=lambda cj: (self.jobs[cj[1]]["deadline"], cj[1]))
            elif self.policy == "greedy":
                cands.sort(key=lambda cj: -(self.jobs[cj[1]]["utility"] /
                                            self.jobs[cj[1]]["cost"]))
            else:
                cands.sort(key=lambda cj: -(self.jobs[cj[1]]["utility"] * qlen[cj[0]] /
                                            self.jobs[cj[1]]["cost"]))
            taken = set()
            for c, jid in cands:
                if not self.free:
                    break
                self.start(now, c, jid, events)
                taken.add(jid)
            for c in CLASSES:
                self.pending[c] = [j for j in self.pending[c] if j not in taken]

        # 4. keep the simulation alive only while there is work
        busy = (any(self.pending[c] for c in CLASSES) or bool(self.running)
                or (bool(self.egress) and now < self.horizon))
        if busy or now < self.horizon:
            events.append({"timestamp": now, "type": "CALL_ME_LATER",
                           "data": {"timestamp": math.floor(now) + 1}})
        return events

    def on_submitted(self, now, data):
        full = data["job_id"]
        jid = full.split("!")[-1]
        if jid not in self.jobs:
            return []
        self.full[jid] = full
        j = self.jobs[jid]
        # Causal arrival counter for the canonical selector: only jobs that have been
        # submitted so far are visible, never the whole workload.
        self.arrivals[j["class"]] += 1
        if jid in self.pair_of:
            # E stage of a T job: it is never executed as a host-occupying job.
            # Batsim is told the job is terminal, and the egress stage is served by
            # the per-epoch byte budget, exactly as the gateway does it.
            self.held.add(jid)
            return [{"timestamp": now, "type": "REJECT_JOB",
                     "data": {"job_id": full}}]
        self.offered[j["class"]] += j["utility"]
        self.pending[j["class"]].append(jid)
        return []

    def on_completed(self, now, data):
        jid = data["job_id"].split("!")[-1]
        if jid not in self.running:
            return []
        c, _deadline, host = self.running.pop(jid)
        self.running_count[c] -= 1
        self.free.append(host)
        self.egress.append(jid)
        # Promote the paired E job: it becomes offerable only now.
        if jid in self.e_of:
            eid = self.e_of[jid]
            if eid in self.held:
                self.held.discard(eid)
                self.promoted = getattr(self, "promoted", 0) + 1
                self.jobs[eid]["deadline"] = now + self.d_e
                self.offered["E"] += self.jobs[eid]["utility"]
                self.egress.append(eid)
        return []

    def result(self):
        def r(c):
            return self.committed[c] / self.offered[c] if self.offered[c] else 0.0
        return {c: r(c) for c in CLASSES}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workload", required=True)
    ap.add_argument("--policy", default="yield")
    ap.add_argument("--port", type=int, default=28000)
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    ctx = zmq.Context()
    sock = ctx.socket(zmq.REP)
    sock.bind(f"tcp://*:{a.port}")
    s = Scheduler(a.workload, a.policy)
    while True:
        msg = json.loads(sock.recv())
        events = []
        for ev in msg.get("events", []):
            t, d = ev["type"], ev.get("data", {})
            if t == "SIMULATION_BEGINS":
                cr = d.get("compute_resources") or []
                if cr and isinstance(cr[0], dict):
                    s.free = [x["name"] for x in cr]
                    s.host_id = {x["name"]: x["id"] for x in cr}
                else:
                    s.free = list(d.get("resources", []))
                    s.host_id = {h: int(h) for h in s.free if str(h).isdigit()}
                events += s.tick(ev["timestamp"])
            elif t == "JOB_SUBMITTED":
                events += s.on_submitted(ev["timestamp"], d)
            elif t == "JOB_COMPLETED":
                events += s.on_completed(ev["timestamp"], d)
            elif t == "REQUESTED_CALL":
                events += s.tick(ev["timestamp"])
        payload = json.dumps({"now": msg["now"], "events": events}).encode()
        if os.environ.get("DEBUG"):
            print(f"now={msg['now']:.1f} out={[e['type'] for e in events]}", flush=True)
        sock.send(payload)
        if any(e["type"] == "SIMULATION_ENDS" for e in msg.get("events", [])):
            break
    res = s.result()
    print("DIAG held=%d offeredE=%.1f committedE=%.1f promoted=%d" % (
        len(s.held), s.offered["E"], s.committed["E"], getattr(s, "promoted", 0)))
    out = a.out or "/tmp/batsim_result.json"
    json.dump({"policy": a.policy, "s": res,
               "X": sum(res.values()) / 3.0, "late": s.late}, open(out, "w"))
    print(json.dumps({"policy": a.policy, "X": sum(res.values()) / 3.0, "s": res}))


if __name__ == "__main__":
    main()
