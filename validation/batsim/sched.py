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
import random

import zmq

from d2_engine import (
    EEVDFClamp, SinkCircuitBreaker, WF2QClamp, allocate_cpu,
    allocate_fixed_prio, bias_correct_ewma, update_sla_q_guard,
    weights_from_windowed_yield,
)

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
        # Windowed EWMA state (gamma=0.125, matching Go YieldWindow)
        self.ew_gamma = float(os.environ.get("EWMA_GAMMA", "0.125"))
        self.ew_gamma_q = 0.025
        self.prev_off = {c: 0.0 for c in CLASSES}
        self.prev_ear = {c: 0.0 for c in CLASSES}
        self.prev_wrk = {c: 0.0 for c in CLASSES}
        self.ew_off = {c: 0.0 for c in CLASSES}
        self.ew_ear = {c: 0.0 for c in CLASSES}
        self.ew_wrk = {c: 0.0 for c in CLASSES}
        self.ew_off_q_slow = 0.0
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
        if self.policy == "yield_windowed":
            return self._yield_windowed_weights()
        return self._yield_weights()

    def _update_ewma(self):
        g = self.ew_gamma
        for c in CLASSES:
            do = max(0.0, self.offered[c] - self.prev_off[c])
            de = max(0.0, self.earned[c] - self.prev_ear[c])
            dw = max(0.0, self.work[c] - self.prev_wrk[c])
            self.prev_off[c] = self.offered[c]
            self.prev_ear[c] = self.earned[c]
            self.prev_wrk[c] = self.work[c]
            self.ew_off[c] = (1.0 - g) * self.ew_off[c] + g * do
            self.ew_ear[c] = (1.0 - g) * self.ew_ear[c] + g * de
            self.ew_wrk[c] = (1.0 - g) * self.ew_wrk[c] + g * dw
            if c == "Q":
                self.ew_off_q_slow = (1.0 - self.ew_gamma_q) * self.ew_off_q_slow + self.ew_gamma_q * do

    def _yield_windowed_weights(self):
        self._update_ewma()
        prior = {"T": 1.0 / 1.081e-5, "E": 0.02 / 4e-8, "Q": 400 / 7.9125e-4}
        w = {}
        for c in CLASSES:
            off_r = self.ew_off[c]
            off_tot = self.offered[c]
            if off_r <= 1e-12 or off_tot <= 0:
                w[c] = 0.0
                continue
            gap_closed = (self.committed[c] / off_tot >= 1 - 1e-9) and (self.ew_ear[c] / off_r >= 1 - 1e-9)
            if gap_closed and c != "Q":
                w[c] = 0.0
                continue
            y = prior[c]
            if self.ew_ear[c] > 0 and self.ew_wrk[c] > 1e-12:
                y = self.ew_ear[c] / self.ew_wrk[c]
            val = max(y / off_r, W_MIN)
            if c == "Q" and self.ew_off_q_slow > 1e-12:
                val = max(val, prior["Q"] / self.ew_off_q_slow)
            w[c] = val
        s = sum(w.values())
        return {c: (w[c] / s if s > 0 else 1 / 3) for c in CLASSES}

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
        if self.policy in ("fair", "yield", "yield_windowed", "yield_backlog", "adaptive"):
            w = self.weights()
            tot_slots = int(math.floor(P_OPT / SLOT_CORE))
            if self.policy == "yield_windowed":
                # Weighted max-min water-filling over pending + running demand
                cap = {c: len(self.pending[c]) + self.running_count[c] for c in CLASSES}
                slots = {c: 0 for c in CLASSES}
                rem = tot_slots
                active = [c for c in CLASSES if cap[c] > 0 and w[c] > 0]
                while active and rem > 0:
                    wsum = sum(w[c] for c in active)
                    prog = False
                    next_active = []
                    for c in active:
                        share = int(math.floor(rem * w[c] / wsum)) if wsum > 0 else 0
                        give = min(cap[c] - slots[c], max(1 if rem > 0 and w[c] > 0 else 0, share))
                        if give > 0:
                            slots[c] += give
                            rem -= give
                            prog = True
                        if slots[c] < cap[c]:
                            next_active.append(c)
                    active = next_active
                    if not prog:
                        break
            else:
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


class D2Scheduler:
    """Direction-2 K-class (K=3 S1 / K=4 S2) Batsim scheduler with exact Go
    d2_engine parity, per-epoch CPU budget gating, and dynamic REGISTER_JOB retries.
    """

    def __init__(self, workload_path, policy, seed=0):
        meta = json.load(open(workload_path.replace(".json", ".meta.json")))
        self.meta = meta
        self.classes = list(meta.get("classes", ["T", "E1", "E2", "Q"]))
        self.K = len(self.classes)
        self.q_idx = self.classes.index("Q") if "Q" in self.classes else -1
        self.e_classes = [c for c in self.classes if c.startswith("E")]
        self.jobs = dict(meta["jobs"])
        self.t_epoch = float(meta.get("t_epoch", 0.5))
        self.p_opt = float(meta.get("p_opt", 0.90))
        self.prior = [float(meta["prior"][c]) for c in self.classes]
        self.w_min = float(meta.get("w_min", W_MIN))
        self.rel_min = float(os.environ.get("REL_MIN", "0.0"))
        self.calib_q = os.environ.get("BATSIM_CALIB_Q", "0") == "1"
        if self.calib_q:
            # Calibrate prior densities directly from actual Batsim job util/cost
            # to eliminate the 75.8x w_Q^fl inflation that hid Q_rej on hardware.
            by_c = {c: [] for c in self.classes}
            for j in self.jobs.values():
                cc = j.get("class")
                if cc in by_c and j.get("cost", 0.0) > 1e-12:
                    by_c[cc].append(float(j["utility"]) / float(j["cost"]))
            self.prior = [
                (sum(by_c[c]) / len(by_c[c])) if by_c[c] else self.prior[i]
                for i, c in enumerate(self.classes)
            ]
        self.lyap_v = float(os.environ.get("LYAP_V", "1.0"))
        self.sla_q_guard = os.environ.get("SLA_Q_GUARD", "0") == "1"
        self.sla_q_theta = float(os.environ.get("SLA_Q_THETA", "0.02"))
        self.sla_q_kup = float(os.environ.get("SLA_Q_KUP", "4.0"))
        self.sla_q_minup = float(os.environ.get("SLA_Q_MINUP", "1.15"))
        self.sla_q_bdown = float(os.environ.get("SLA_Q_BDOWN", "0.96"))
        self.sla_q_max = float(os.environ.get("SLA_Q_MAX", "8.0"))
        self.sla_q_mult = 1.0
        self.prev_q_ans_sla = 0
        self.prev_q_rej_sla = 0
        self.cost_corr_loss = os.environ.get("COST_CORR_LOSS", "0") == "1"
        self.gate_low = float(os.environ.get("EFF_AIMD_GATE_LOW", os.environ.get("EFF_AIMD_GATE", "0.65")))
        self.gate_high = float(os.environ.get("EFF_AIMD_GATE_HIGH", os.environ.get("EFF_AIMD_GATE", "0.75")))
        self.gate_active = {c: False for c in self.e_classes}
        self.fault_schedule = meta.get("fault_schedule", {})
        self.warmup_epochs = int(meta.get("warmup_epochs", 0))
        self.horizon = float(meta.get("horizon", 240))
        self.policy = policy
        self.rng = random.Random(int(meta.get("seed", seed)) + 1337)

        self.pending = {c: [] for c in self.classes}
        self.running = {}
        self.running_count = {c: 0 for c in self.classes}
        self.full = {}
        self.host_id = {}
        self.free = []
        self.wl_prefix = None

        self.offered = {c: 0.0 for c in self.classes}
        self.earned = {c: 0.0 for c in self.classes}
        self.attempted = {c: 0.0 for c in self.classes}
        self.work = {c: 0.0 for c in self.classes}
        self.quota_total = {c: 0.0 for c in self.classes}
        self.work_acked = {c: 0.0 for c in self.e_classes}
        self.work_wasted = {c: 0.0 for c in self.e_classes}
        self.e_attempts = {c: 0 for c in self.e_classes}
        self.e_acks = {c: 0 for c in self.e_classes}
        self.e_nacks = {c: 0 for c in self.e_classes}

        self.ew_gamma = float(os.environ.get("EWMA_GAMMA", "0.125"))
        self.ew_gamma_q = 0.025
        self.ew_epoch_t = 0
        self.ewma_bias_correct = bool(os.environ.get("EWMA_BIAS_CORRECT", "1") != "0")
        self.ew_qhat = {c: 1.0 for c in self.e_classes}
        self.prev_e_acks = {c: 0 for c in self.e_classes}
        self.prev_e_nacks = {c: 0 for c in self.e_classes}
        self.prev_off = {c: 0.0 for c in self.classes}
        self.prev_ear = {c: 0.0 for c in self.classes}
        self.prev_att = {c: 0.0 for c in self.classes}
        self.prev_wrk = {c: 0.0 for c in self.classes}
        self.ew_off = {c: 0.0 for c in self.classes}
        self.ew_ear = {c: 0.0 for c in self.classes}
        self.ew_att = {c: 0.0 for c in self.classes}
        self.ew_wrk = {c: 0.0 for c in self.classes}
        self.ew_off_q_slow = 0.0
        self.q_cost = float(meta.get("c_q", 5e-3))

        self.q_ans = 0
        self.q_rej = 0
        self.q_late_exec = 0
        self.lyap_zq = 1.0
        self.prev_q_ans_lyap = 0
        self.prev_q_rej_lyap = 0
        self.late = {c: 0 for c in self.classes}
        self.pending_acks = []  # list of (ack_time, class, utility, cost)
        self.breakers = {c: SinkCircuitBreaker(fail_thresh=3, base_open=4.0, max_open=32.0)
                         for c in self.e_classes}
        self.aimd_cap = {c: 16 for c in self.e_classes}
        self.aimd_max_cap = 16
        self.aimd_nack_thresh = os.environ.get("AIMD_NACK_THRESH", "any-1")
        self.aimd_min_cap = max(1, int(os.environ.get("AIMD_MIN_CAP", "1")))
        self.aimd_inc_step = max(1, int(os.environ.get("AIMD_INC_STEP", "1")))
        self.aimd_ep_acks = {c: 0 for c in self.e_classes}
        self.aimd_ep_nacks = {c: 0 for c in self.e_classes}
        # Static tuned weights (B6): optimal symmetric simplex weights from fluid model
        if self.K == 4:
            self.static_w = [0.10, 0.25, 0.25, 0.40]
        else:
            self.static_w = [0.35, 0.20, 0.45]
        self.eevdf = EEVDFClamp(self.K, base_weights=self.static_w, q_slice=0.010)
        self.wf2q = WF2QClamp(self.K, base_weights=self.static_w, q_slice=0.010)
        self.retry_seq = 0
        self.reg_finished = False

    def _q_and_tau(self, cls, now):
        fs = self.fault_schedule.get(cls)
        if not fs:
            return 1.0, 0.0
        period = float(fs.get("period", 240))
        degraded = float(fs.get("degraded", 120))
        offset = float(fs.get("offset", 0))
        tau = float(fs.get("tau_ack", 0.0))
        pos = (now + offset) % period if period > 0 else 0.0
        if pos < degraded:
            return float(fs.get("q", 1.0)), tau
        return 1.0, tau

    def _update_ewma(self):
        self.ew_epoch_t += 1
        g = self.ew_gamma
        for c in self.classes:
            do = max(0.0, self.offered[c] - self.prev_off[c])
            de = max(0.0, self.earned[c] - self.prev_ear[c])
            da = max(0.0, self.attempted[c] - self.prev_att[c])
            dw = max(0.0, self.work[c] - self.prev_wrk[c])
            self.prev_off[c] = self.offered[c]
            self.prev_ear[c] = self.earned[c]
            self.prev_att[c] = self.attempted[c]
            self.prev_wrk[c] = self.work[c]
            self.ew_off[c] = (1.0 - g) * self.ew_off[c] + g * do
            self.ew_ear[c] = (1.0 - g) * self.ew_ear[c] + g * de
            self.ew_att[c] = (1.0 - g) * self.ew_att[c] + g * da
            self.ew_wrk[c] = (1.0 - g) * self.ew_wrk[c] + g * dw
            if c in self.e_classes:
                da = max(0, self.e_acks[c] - self.prev_e_acks[c])
                dn = max(0, self.e_nacks[c] - self.prev_e_nacks[c])
                self.prev_e_acks[c] = self.e_acks[c]
                self.prev_e_nacks[c] = self.e_nacks[c]
                tot = da + dn
                if tot > 0:
                    q_inst = da / float(tot)
                    self.ew_qhat[c] = (1.0 - g) * self.ew_qhat[c] + g * q_inst
            if c == "Q":
                self.ew_off_q_slow = (1.0 - self.ew_gamma_q) * self.ew_off_q_slow + self.ew_gamma_q * do

    def _weights_old_d1_bug(self, offered, earned, work):
        """Pre-fix Alg. 1 (kept solely for SIM-2 dead-from-start comparison)."""
        K = len(offered)
        w = [0.0] * K
        for k in range(K):
            if offered[k] <= 1e-12:
                continue
            y = self.prior[k]
            if earned[k] > 0.0 and work[k] > 1e-12:
                y = earned[k] / work[k]
            w[k] = max(self.w_min, y / offered[k])
        s = sum(w)
        return [x / s for x in w] if s > 0 else [1.0 / K] * K

    def _weights(self):
        self._update_ewma()
        t = self.ew_epoch_t
        if self.ewma_bias_correct and t >= 1:
            off_v = [bias_correct_ewma(self.ew_off[c], self.ew_gamma, t) for c in self.classes]
            ear_v = [bias_correct_ewma(self.ew_ear[c], self.ew_gamma, t) for c in self.classes]
            att_v = [bias_correct_ewma(self.ew_att[c], self.ew_gamma, t) for c in self.classes]
            wrk_v = [bias_correct_ewma(self.ew_wrk[c], self.ew_gamma, t) for c in self.classes]
            q_slow = bias_correct_ewma(self.ew_off_q_slow, self.ew_gamma_q, t)
        else:
            off_v = [self.ew_off[c] for c in self.classes]
            ear_v = [self.ew_ear[c] for c in self.classes]
            att_v = [self.ew_att[c] for c in self.classes]
            wrk_v = [self.ew_wrk[c] for c in self.classes]
            q_slow = self.ew_off_q_slow
        q_floor = 0.0
        if self.q_idx >= 0 and q_slow > 1e-12:
            q_floor = self.prior[self.q_idx] / q_slow
        if self.sla_q_guard:
            dq_ans_s = self.q_ans - self.prev_q_ans_sla
            dq_rej_s = self.q_rej - self.prev_q_rej_sla
            self.prev_q_ans_sla = self.q_ans
            self.prev_q_rej_sla = self.q_rej
            self.sla_q_mult = update_sla_q_guard(
                self.sla_q_mult, dq_ans_s, dq_rej_s,
                theta=self.sla_q_theta, k_up=self.sla_q_kup,
                min_up=self.sla_q_minup, b_down=self.sla_q_bdown,
                m_max=self.sla_q_max,
            )
            q_floor *= self.sla_q_mult
        if self.policy in ("yield_windowed", "eff_aimd"):
            return weights_from_windowed_yield(
                offered=off_v, earned=ear_v, work=wrk_v,
                prior=self.prior, w_min=self.w_min, q_index=self.q_idx, q_floor=q_floor,
                rel_min=self.rel_min,
            )
        if self.policy in ("lyapunov_dpp", "channel_aware_dpp", "cdpp_aimd"):
            dq_ans = self.q_ans - self.prev_q_ans_lyap
            dq_rej = self.q_rej - self.prev_q_rej_lyap
            self.prev_q_ans_lyap = self.q_ans
            self.prev_q_rej_lyap = self.q_rej
            self.lyap_zq = max(0.0, self.lyap_zq + dq_rej - 0.02 * (dq_ans + dq_rej))
            raw_w = [0.0] * self.K
            lyap_v = self.lyap_v
            ep_cap = max(1e-6, self.p_opt * self.t_epoch)
            for i, c in enumerate(self.classes):
                if off_v[i] <= 1e-12:
                    continue
                rate_i = (att_v[i] / wrk_v[i]) if wrk_v[i] > 1e-12 else self.prior[i]
                if self.policy in ("channel_aware_dpp", "cdpp_aimd") and c in self.e_classes:
                    rate_i *= max(0.01, self.ew_qhat[c])
                if c == "Q":
                    arr_q = max(1.0, len(self.pending[c]) + dq_ans + dq_rej)
                    q_norm = min(4.0, self.lyap_zq / arr_q)
                    q_base = max(q_floor, rate_i / off_v[i])
                    raw_w[i] = max(self.w_min if self.rel_min <= 0.0 else 0.0, (lyap_v + q_norm) * q_base)
                else:
                    pend_w = sum(self.jobs[j]["cost"] for j in self.pending[c])
                    q_norm = min(4.0, pend_w / ep_cap)
                    raw_w[i] = max(self.w_min if self.rel_min <= 0.0 else 0.0, (lyap_v + q_norm) * rate_i / off_v[i])
            sw = sum(raw_w)
            if sw <= 0:
                return [1.0 / self.K] * self.K
            out_w = [x / sw for x in raw_w]
            if self.rel_min > 0.0:
                out_w = [max(self.rel_min, out_w[i]) if off_v[i] > 1e-12 else 0.0 for i in range(self.K)]
                rs = sum(out_w)
                if rs > 0:
                    out_w = [x / rs for x in out_w]
            return out_w
        if self.policy == "yield_old":
            return self._weights_old_d1_bug(off_v, ear_v, wrk_v)
        if self.policy == "offered_rate":
            return weights_from_windowed_yield(
                offered=off_v, earned=att_v, work=wrk_v,
                prior=self.prior, w_min=self.w_min, q_index=self.q_idx, q_floor=q_floor,
                rel_min=self.rel_min,
            )
        if self.policy in ("b2_qhat", "b10_aimd"):
            adj_att = list(att_v)
            for i, c in enumerate(self.classes):
                if c in self.e_classes:
                    adj_att[i] = att_v[i] * max(0.01, self.ew_qhat[c])
            return weights_from_windowed_yield(
                offered=off_v, earned=adj_att, work=wrk_v,
                prior=self.prior, w_min=self.w_min, q_index=self.q_idx, q_floor=q_floor,
                rel_min=self.rel_min,
            )
        if self.policy == "b10_aimd_nom":
            adj_att = list(att_v)
            nom_wrk = list(wrk_v)
            for i, c in enumerate(self.classes):
                if c in self.e_classes:
                    adj_att[i] = att_v[i] * max(0.01, self.ew_qhat[c])
                    if att_v[i] > 1e-12 and self.prior[i] > 1e-12:
                        nom_wrk[i] = att_v[i] / self.prior[i]
            return weights_from_windowed_yield(
                offered=off_v, earned=adj_att, work=nom_wrk,
                prior=self.prior, w_min=self.w_min, q_index=self.q_idx, q_floor=q_floor,
                rel_min=self.rel_min,
            )
        if self.policy == "gated_aimd_sla":
            ws = list(self.static_w)
            if self.sla_q_guard and self.q_idx >= 0:
                ws[self.q_idx] *= self.sla_q_mult
                s = sum(ws)
                if s > 0:
                    ws = [x / s for x in ws]
            return ws
        if self.policy in ("static_tuned", "aimd_static", "aimd_rate", "gated_aimd", "exp_backoff_b6"):
            return list(self.static_w)
        return [1.0 / self.K] * self.K

    def start(self, now, c, jid, events):
        host = self.free.pop(0)
        j = self.jobs[jid]
        self.running[jid] = (c, j["deadline"], host)
        self.running_count[c] += 1
        self.work[c] += j["cost"]
        self.attempted[c] += j["utility"]
        if c in self.e_classes:
            self.e_attempts[c] += 1
            self.breakers[c].on_attempt_sent()
        events.append({"timestamp": now, "type": "EXECUTE_JOB",
                       "data": {"job_id": self.full[jid],
                                "alloc": str(self.host_id[host])}})

    def tick(self, now):
        events = []
        # 1. Deliver matured terminal ACKs
        keep_acks = []
        for ack_t, c, util, cost in self.pending_acks:
            if ack_t <= now + 1e-9:
                self.earned[c] += util
                self.work_acked[c] += cost
                self.e_acks[c] += 1
                self.aimd_ep_acks[c] += 1
                self.breakers[c].on_success()
            else:
                keep_acks.append((ack_t, c, util, cost))
        self.pending_acks = keep_acks

        # 2. Reject expired pending jobs (Q rejected before running counts as q_rej)
        for c in self.classes:
            keep = []
            for jid in self.pending[c]:
                if self.jobs[jid]["deadline"] < now:
                    events.append({"timestamp": now, "type": "REJECT_JOB",
                                   "data": {"job_id": self.full[jid]}})
                    self.late[c] += 1
                    if c == "Q":
                        self.q_rej += 1
                else:
                    keep.append(jid)
            self.pending[c] = keep

        # 3. Compute weights & continuous water-filling CPU budgets (core·s/epoch)
        if self.policy in ("aimd_equal", "aimd_static", "aimd_rate", "eff_aimd", "b10_aimd", "b10_aimd_nom", "gated_aimd", "gated_aimd_sla", "cdpp_aimd"):
            for c in self.e_classes:
                nacks = self.aimd_ep_nacks[c]
                acks = self.aimd_ep_acks[c]
                thresh_s = self.aimd_nack_thresh
                if self.policy in ("eff_aimd", "b10_aimd", "b10_aimd_nom", "gated_aimd", "gated_aimd_sla", "cdpp_aimd") and (not thresh_s or thresh_s == "any-1"):
                    thresh_s = "0.15"
                if self.policy in ("aimd_rate", "eff_aimd", "b10_aimd", "b10_aimd_nom", "gated_aimd", "gated_aimd_sla", "cdpp_aimd") and thresh_s != "any-1":
                    th = float(thresh_s)
                    tot = acks + nacks
                    trig = (tot > 0) and (nacks / float(tot) >= th)
                    min_c = self.aimd_min_cap
                    inc = self.aimd_inc_step
                else:
                    trig = nacks > 0
                    min_c = self.aimd_min_cap if self.policy in ("aimd_rate", "eff_aimd", "b10_aimd", "b10_aimd_nom", "gated_aimd", "gated_aimd_sla", "cdpp_aimd") else 1
                    inc = self.aimd_inc_step if self.policy in ("aimd_rate", "eff_aimd", "b10_aimd", "b10_aimd_nom", "gated_aimd", "gated_aimd_sla", "cdpp_aimd") else 1
                if trig:
                    self.aimd_cap[c] = max(min_c, self.aimd_cap[c] // 2)
                elif acks > 0:
                    self.aimd_cap[c] = min(self.aimd_max_cap, self.aimd_cap[c] + inc)
                self.aimd_ep_acks[c] = 0
                self.aimd_ep_nacks[c] = 0
        w = self._weights()
        cb_caps = {}
        w_demand = []
        ready_lists = {}
        raw_work_by_c = {}
        raw_work_total = 0.0
        for c in self.classes:
            if self.policy in ("retry_backoff", "exp_backoff_b1", "exp_backoff_b6") and c in self.e_classes:
                ready = [j for j in self.pending[c] if self.jobs[j].get("ready_at", 0.0) <= now + 1e-9]
            else:
                ready = self.pending[c]
            ready_lists[c] = ready
            cw = sum(self.jobs[j]["cost"] for j in ready)
            raw_work_by_c[c] = cw
            raw_work_total += cw
        for c in self.classes:
            cap = -1
            if self.policy == "equal_cb" and c in self.e_classes:
                cap = self.breakers[c].demand_cap(now)
            elif self.policy in ("aimd_equal", "aimd_static", "aimd_rate") and c in self.e_classes:
                cap = self.aimd_cap[c]
            elif self.policy in ("eff_aimd", "b10_aimd", "b10_aimd_nom", "gated_aimd", "gated_aimd_sla", "cdpp_aimd") and c in self.e_classes:
                other_work = raw_work_total - raw_work_by_c[c]
                cap_ep = self.p_opt * self.t_epoch
                if not self.gate_active[c] and other_work >= self.gate_high * cap_ep:
                    self.gate_active[c] = True
                elif self.gate_active[c] and other_work < self.gate_low * cap_ep:
                    self.gate_active[c] = False
                    self.aimd_cap[c] = self.aimd_max_cap
                if self.gate_active[c]:
                    if self.aimd_cap[c] < self.aimd_max_cap:
                        cap = self.aimd_cap[c]
                else:
                    self.aimd_cap[c] = self.aimd_max_cap
            cb_caps[c] = cap
            ready = ready_lists[c]
            if cap == 0:
                w_demand.append(0.0)
            elif cap > 0:
                w_demand.append(sum(self.jobs[j]["cost"] for j in ready[:cap]))
            else:
                w_demand.append(sum(self.jobs[j]["cost"] for j in ready))

        if self.policy == "eevdf_clamp":
            f_vec = self.eevdf.allocate(w_demand, self.p_opt, self.t_epoch)
        elif self.policy == "wf2q_clamp":
            f_vec = self.wf2q.allocate(w_demand, self.p_opt, self.t_epoch)
        elif self.policy == "fixed_prio":
            f_vec = allocate_fixed_prio(w_demand, self.p_opt, self.t_epoch, self.classes, q_reserve=0.45)
        else:
            f_vec, _, _ = allocate_cpu(w_demand, self.p_opt, self.t_epoch, w)
        budgets = {c: f_vec[i] * self.t_epoch for i, c in enumerate(self.classes)}
        for c in self.classes:
            self.quota_total[c] += budgets[c]

        # 4. Admit jobs strictly within each class's epoch CPU budget B[c] (Q first)
        admit_order = (["Q"] if "Q" in self.classes else []) + [c for c in self.classes if c != "Q"]
        for c in admit_order:
            rem_b = budgets[c]
            cap = cb_caps[c]
            admitted = 0
            while ready_lists[c] and self.free:
                if cap >= 0 and admitted >= cap:
                    break
                nxt = ready_lists[c][0]
                cost = self.jobs[nxt]["cost"]
                if cost > rem_b + 1e-12:
                    break
                ready_lists[c].pop(0)
                if ready_lists[c] is not self.pending[c]:
                    self.pending[c].remove(nxt)
                rem_b -= cost
                admitted += 1
                self.start(now, c, nxt, events)
            # Match Jetson Nano's per-epoch Q admission gate when BATSIM_CALIB_Q=1:
            # unserved Q queries exceeding B_Q are rejected immediately instead of
            # accumulating multi-epoch FIFO head-of-line blocking.
            if self.calib_q and c == "Q" and self.pending["Q"]:
                for jid in list(self.pending["Q"]):
                    events.append({"timestamp": now, "type": "REJECT_JOB",
                                   "data": {"job_id": self.full[jid]}})
                    self.late["Q"] += 1
                    self.q_rej += 1
                self.pending["Q"] = []

        # 5. Schedule next tick or finish dynamic registration cleanly
        busy = any(self.pending[c] for c in self.classes) or bool(self.running) or bool(self.pending_acks)
        if busy or now < self.horizon:
            events.append({"timestamp": now, "type": "CALL_ME_LATER",
                           "data": {"timestamp": math.floor(now) + 1}})
        elif not self.reg_finished:
            self.reg_finished = True
            events.append({"timestamp": now, "type": "NOTIFY",
                           "data": {"type": "registration_finished"}})
        return events

    def on_submitted(self, now, data):
        full = data["job_id"]
        if self.wl_prefix is None and "!" in full:
            self.wl_prefix = full.split("!")[0]
        jid = full.split("!")[-1]
        if jid not in self.jobs:
            return []
        self.full[jid] = full
        j = self.jobs[jid]
        if not j.get("is_retry", False):
            if self.cost_corr_loss and j["class"] in self.e_classes:
                if self.rng.random() < 0.70:
                    j["is_large"] = False
                    j["utility"] *= 0.4
                else:
                    j["is_large"] = True
                    j["utility"] *= 2.4
            self.offered[j["class"]] += j["utility"]
        self.pending[j["class"]].append(jid)
        return []

    def on_completed(self, now, data):
        jid = data["job_id"].split("!")[-1]
        if jid not in self.running:
            return []
        c, deadline, host = self.running.pop(jid)
        self.running_count[c] -= 1
        self.free.append(host)
        j = self.jobs[jid]
        events = []
        if c == "T":
            # Decoupled WAL commit credit
            if now <= deadline:
                self.earned[c] += j["utility"]
            else:
                self.late[c] += 1
        elif c == "Q":
            if now <= deadline:
                self.earned[c] += j["utility"]
                self.q_ans += 1
            else:
                self.late[c] += 1
                self.q_late_exec += 1
        elif c in self.e_classes:
            q_prob, tau_ack = self._q_and_tau(c, now)
            if self.cost_corr_loss and q_prob < 1.0:
                if j.get("is_large", False):
                    q_eff = max(0.05, 0.20 * q_prob)
                else:
                    q_eff = min(0.95, 2.0 * q_prob)
            else:
                q_eff = q_prob
            if self.rng.random() < q_eff:
                if tau_ack <= 0:
                    self.earned[c] += j["utility"]
                    self.work_acked[c] += j["cost"]
                    self.e_acks[c] += 1
                    self.aimd_ep_acks[c] += 1
                    self.breakers[c].on_success()
                else:
                    self.pending_acks.append((now + tau_ack, c, j["utility"], j["cost"]))
            else:
                self.work_wasted[c] += j["cost"]
                self.e_nacks[c] += 1
                self.aimd_ep_nacks[c] += 1
                self.breakers[c].on_failure(now)
                # Inject a genuine CPU-consuming retry job via Batsim REGISTER_JOB
                if now + 1.0 < self.horizon and not self.reg_finished:
                    self.retry_seq += 1
                    rjid = f"r{c}-{self.retry_seq}"
                    wl = self.wl_prefix or "w0"
                    full_rjid = f"{wl}!{rjid}"
                    attempts = int(j.get("attempts", 0)) + 1
                    het_mult = float(os.environ.get(f"HET_RETRY_MULT_{c}", "1.0"))
                    r_cost = j["cost"] * (het_mult if het_mult > 0 else 1.0) if attempts == 1 else j["cost"]
                    # Cap retry profile cost cleanly so Batsim profile reuse stays valid
                    if het_mult != 1.0:
                        r_prof = f"d2het_{c}_{r_cost:.6f}"
                        if r_prof not in self.meta.get("_dyn_profs", set()):
                            self.meta.setdefault("_dyn_profs", set()).add(r_prof)
                            events.append({
                                "timestamp": now, "type": "REGISTER_PROFILE",
                                "data": {"workload_name": wl, "profile_name": r_prof,
                                         "profile": {"type": "parallel_homogeneous", "cpu": max(1e-4, r_cost / self.t_epoch), "com": 0.0}},
                            })
                    else:
                        r_prof = j["profile"]
                    ready_at = now
                    if self.policy in ("retry_backoff", "exp_backoff_b1", "exp_backoff_b6"):
                        # 0.5s = 1 epoch, max 8s = 16 epochs, jitter U[0.5, 1.5]
                        base_ep = min(16.0, 1.0 * (2.0 ** (attempts - 1)))
                        ready_at = now + base_ep * (0.5 + self.rng.random())
                    self.jobs[rjid] = {
                        "class": c, "deadline": j["deadline"], "cost": r_cost,
                        "utility": j["utility"], "bytes": j.get("bytes", 0),
                        "profile": r_prof, "is_retry": True,
                        "attempts": attempts, "ready_at": ready_at,
                        "is_large": j.get("is_large", False),
                    }
                    self.full[rjid] = full_rjid
                    self.pending[c].append(rjid)
                    events.append({
                        "timestamp": now,
                        "type": "REGISTER_JOB",
                        "data": {
                            "job_id": full_rjid,
                            "job": {
                                "id": full_rjid,
                                "subtime": now,
                                "walltime": 1e9,
                                "res": 1,
                                "profile": r_prof,
                            },
                        },
                    })
        return events

    def result(self):
        return {c: (min(1.0, self.earned[c] / self.offered[c]) if self.offered[c] > 0 else 0.0)
                for c in self.classes}

    def extra_metrics(self):
        omega = {}
        for c in self.e_classes:
            tot = self.work_acked[c] + self.work_wasted[c]
            omega[c] = (self.work_wasted[c] / tot) if tot > 0 else 0.0
        wq = {c: (self.work[c] / self.quota_total[c] if self.quota_total[c] > 0 else 0.0)
              for c in self.classes}
        return {
            "omega_e": omega,
            "q_ans": self.q_ans,
            "q_rejected": self.q_rej,
            "q_late_exec": self.q_late_exec,
            "work_vs_quota": wq,
            "e_acks": self.e_acks,
            "e_nacks": self.e_nacks,
        }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workload", required=True)
    ap.add_argument("--policy", default="yield")
    ap.add_argument("--port", type=int, default=28000)
    ap.add_argument("--out", default="")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    ctx = zmq.Context()
    sock = ctx.socket(zmq.REP)
    sock.bind(f"tcp://*:{a.port}")
    meta_peek = json.load(open(a.workload.replace(".json", ".meta.json")))
    if meta_peek.get("d2_mode"):
        s = D2Scheduler(a.workload, a.policy, seed=a.seed)
    else:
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
    out = a.out or "/tmp/batsim_result.json"
    if isinstance(s, D2Scheduler):
        x_val = sum(res.values()) / float(s.K)
        rec = {"policy": a.policy, "s": res, "X": x_val, "late": s.late}
        rec.update(s.extra_metrics())
        json.dump(rec, open(out, "w"))
        print(json.dumps(rec))
    else:
        print("DIAG held=%d offeredE=%.1f committedE=%.1f promoted=%d" % (
            len(s.held), s.offered["E"], s.committed["E"], getattr(s, "promoted", 0)))
        json.dump({"policy": a.policy, "s": res,
                   "X": sum(res.values()) / 3.0, "late": s.late}, open(out, "w"))
        print(json.dumps({"policy": a.policy, "X": sum(res.values()) / 3.0, "s": res}))


if __name__ == "__main__":
    main()
