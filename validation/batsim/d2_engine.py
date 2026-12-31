"""Exact 1-to-1 Python port of Go schedsim WeightsFromWindowedYieldN & AllocateCPUN.

Verified to < 1e-12 against Go golden_vectors.json by test_parity.py.
"""


def bias_correct_ewma(val, gamma, t):
    """Adam-style initialization bias correction for EWMA initialized at 0."""
    if t <= 0 or gamma <= 0.0 or gamma >= 1.0:
        return val
    denom = 1.0 - (1.0 - gamma) ** t
    if denom <= 1e-15:
        return val
    return val / denom


def update_sla_q_guard(mult, dq_ans, dq_rej, theta=0.02, k_up=4.0, min_up=1.15, b_down=0.96, m_max=8.0):
    """Dimensionless closed-loop SLA query-floor multiplier m_Q(t) in [1.0, m_max]."""
    if mult < 1.0:
        mult = 1.0
    if m_max < 1.0:
        m_max = 1.0
    tot = dq_ans + dq_rej
    if tot <= 0:
        return mult
    eta_q = float(dq_rej) / float(tot)
    if eta_q > theta:
        step = max(min_up, 1.0 + k_up * (eta_q - theta))
        nxt = mult * step
        return m_max if nxt > m_max else nxt
    nxt = mult * b_down
    return 1.0 if nxt < 1.0 else nxt


def weights_from_windowed_yield(offered, earned, work, prior, w_min=0.02, q_index=-1, q_floor=0.0, rel_min=0.0):
    K = len(offered)
    if K == 0:
        return []
    w = [0.0] * K
    active = [False] * K
    for k in range(K):
        if offered[k] <= 1e-12:
            continue
        active[k] = True
        y = prior[k] if k < len(prior) else 0.0
        # D1 fix: only fall back to prior when no work has been measured yet;
        # if work > eps_work and earned == 0 (dead sink from t=0), y = 0 -> floor.
        if k < len(earned) and k < len(work) and work[k] > 1e-12:
            y = earned[k] / work[k]
        val = y / offered[k]
        if rel_min <= 0.0 and val < w_min:
            val = w_min
        w[k] = val
    if 0 <= q_index < K and q_floor > 0.0 and active[q_index] and w[q_index] < q_floor:
        w[q_index] = q_floor
    s = sum(w)
    if s <= 0.0:
        n_act = sum(1 for a in active if a)
        if n_act == 0:
            return [1.0 / K] * K
        return [(1.0 / n_act) if a else 0.0 for a in active]
    w = [x / s for x in w]
    if rel_min > 0.0:
        w = [max(rel_min, w[k]) if active[k] else 0.0 for k in range(K)]
        rs = sum(w)
        if rs > 0.0:
            w = [x / rs for x in w]
    return w


def _weighted_max_min(demand, weights, capacity):
    K = len(demand)
    f = [0.0] * K
    active = [True] * K
    wcopy = [weights[k] if (k < len(weights) and weights[k] > 0.0) else 0.0 for k in range(K)]
    remaining = capacity
    if sum(wcopy) <= 0.0:
        wcopy = [1.0 / K] * K

    for _ in range(K + 1):
        if remaining <= 1e-15:
            for k in range(K):
                if active[k]:
                    f[k] = 0.0
            break
        asum = sum(wcopy[k] for k in range(K) if active[k])
        if asum <= 0.0:
            break
        for k in range(K):
            if active[k]:
                f[k] = wcopy[k] * remaining / asum
        any_frozen = False
        for k in range(K):
            if not active[k]:
                continue
            if demand[k] < f[k] - 1e-15:
                f[k] = max(0.0, demand[k])
                remaining -= f[k]
                active[k] = False
                any_frozen = True
        if not any_frozen:
            break
    return f


def _raise_to_floors(f, floor):
    K = len(f)
    for k in range(K):
        if f[k] >= floor[k]:
            continue
        need = floor[k] - f[k]
        while need > 1e-15:
            donor = -1
            best = 0.0
            for j in range(K):
                if j == k:
                    continue
                s = f[j] - floor[j]
                if s > best + 1e-15:
                    best = s
                    donor = j
            if donor < 0:
                break
            take = min(need, best)
            f[donor] -= take
            f[k] += take
            need -= take


def allocate_cpu(w_demand, p_opt, t_epoch, weights, w_urgent=None, starv=None, eps=0.02, s_max=5):
    K = len(w_demand)
    if K == 0:
        return [], False, False

    if sum(w_demand) / t_epoch <= p_opt + 1e-12:
        return [x / t_epoch for x in w_demand], False, False

    demand = [x / t_epoch for x in w_demand]
    f = _weighted_max_min(demand, weights, p_opt)

    floor = [w_urgent[k] / t_epoch for k in range(K)] if (w_urgent and len(w_urgent) == K) else [0.0] * K
    _raise_to_floors(f, floor)
    infeasible = any(f[k] < floor[k] - 1e-9 for k in range(K))

    floor_sum = sum(floor)
    if floor_sum > p_opt + 1e-12:
        scale = p_opt / floor_sum
        return [x * scale for x in floor], True, True

    if starv and len(starv) == K and s_max > 0:
        for k in range(K):
            if starv[k] < s_max:
                continue
            want = eps * p_opt
            if f[k] >= want:
                continue
            need = want - f[k]
            donor = -1
            best = 0.0
            for j in range(K):
                if j == k:
                    continue
                surplus = f[j] - floor[j]
                if surplus > best:
                    best = surplus
                    donor = j
            if donor < 0 or best <= 0.0:
                infeasible = True
                continue
            take = min(need, best)
            f[donor] -= take
            f[k] += take
            if take < need:
                infeasible = True

    return f, infeasible, False


class SinkCircuitBreaker:
    """Per-sink circuit breaker matching Go gatewayingest B7 (equal_cb)."""

    CLOSED = 0
    OPEN = 1
    HALF_OPEN = 2

    def __init__(self, fail_thresh=3, base_open=4.0, max_open=32.0):
        # Times in simulation time units (epochs; 1 epoch = 0.5s -> 2s = 4 epochs)
        self.fail_thresh = max(1, int(fail_thresh))
        self.base_open = float(base_open)
        self.max_open = float(max_open)
        self.state = self.CLOSED
        self.consec_fail = 0
        self.cur_open = float(base_open)
        self.open_until = 0.0
        self.probe_in_flight = False

    def demand_cap(self, now):
        if self.state == self.CLOSED:
            return -1
        if self.state == self.OPEN:
            if now < self.open_until:
                return 0
            self.state = self.HALF_OPEN
            self.probe_in_flight = False
            return 1
        return 0 if self.probe_in_flight else 1

    def on_attempt_sent(self):
        if self.state == self.HALF_OPEN:
            self.probe_in_flight = True

    def on_success(self):
        self.state = self.CLOSED
        self.consec_fail = 0
        self.cur_open = self.base_open
        self.probe_in_flight = False

    def on_failure(self, now):
        if self.state == self.HALF_OPEN:
            self.state = self.OPEN
            self.probe_in_flight = False
            self.open_until = now + self.cur_open
            self.cur_open = min(self.max_open, self.cur_open * 2.0)
            return
        self.consec_fail += 1
        if self.consec_fail >= self.fail_thresh:
            self.state = self.OPEN
            self.consec_fail = 0
            self.probe_in_flight = False
            self.open_until = now + self.cur_open
            self.cur_open = min(self.max_open, self.cur_open * 2.0)


class EEVDFClamp:
    """Standard EEVDF with per-quantum (10ms) lag clamping in [-slice, +slice] (B3)."""

    def __init__(self, K, base_weights=None, q_slice=0.010):
        self.K = K
        self.w = list(base_weights) if base_weights else [1.0 / K] * K
        s = sum(self.w)
        self.w = [x / s for x in self.w]
        self.q_slice = float(q_slice)
        self.lag = [0.0] * K

    def allocate(self, w_demand, p_opt, t_epoch):
        rem_d = [max(0.0, float(x)) for x in w_demand]
        rem_b = p_opt * t_epoch
        alloc = [0.0] * self.K
        for k in range(self.K):
            if rem_d[k] <= 1e-12:
                self.lag[k] = 0.0

        while rem_b > 1e-12:
            active = [k for k in range(self.K) if rem_d[k] > 1e-12]
            if not active:
                break
            wsum = sum(self.w[k] for k in active)
            elig = [k for k in active if self.lag[k] >= -1e-12]
            if not elig:
                mx = max(self.lag[k] for k in active)
                elig = [k for k in active if self.lag[k] >= mx - 1e-12]
            pick = min(elig, key=lambda k: (-self.lag[k] + self.q_slice) / self.w[k])
            q = min(self.q_slice, rem_d[pick], rem_b)
            alloc[pick] += q
            rem_d[pick] -= q
            rem_b -= q
            for k in active:
                self.lag[k] += q * (self.w[k] / wsum) - (q if k == pick else 0.0)
                if self.lag[k] > self.q_slice:
                    self.lag[k] = self.q_slice
                elif self.lag[k] < -self.q_slice:
                    self.lag[k] = -self.q_slice
            if rem_d[pick] <= 1e-12:
                self.lag[pick] = 0.0

        return [x / t_epoch for x in alloc]


class WF2QClamp:
    """Standard WF2Q+ with virtual-time idle reset and lag clamping (B4)."""

    def __init__(self, K, base_weights=None, q_slice=0.010):
        self.K = K
        self.w = list(base_weights) if base_weights else [1.0 / K] * K
        s = sum(self.w)
        self.w = [x / s for x in self.w]
        self.q_slice = float(q_slice)
        self.V = 0.0
        self.S = [0.0] * K
        self.F = [self.q_slice / self.w[k] for k in range(K)]
        self.was_active = [False] * K

    def allocate(self, w_demand, p_opt, t_epoch):
        rem_d = [max(0.0, float(x)) for x in w_demand]
        rem_b = p_opt * t_epoch
        alloc = [0.0] * self.K
        for k in range(self.K):
            if rem_d[k] > 1e-12 and not self.was_active[k]:
                self.S[k] = self.V
                self.F[k] = self.S[k] + self.q_slice / self.w[k]
                self.was_active[k] = True
            elif rem_d[k] <= 1e-12:
                self.was_active[k] = False

        while rem_b > 1e-12:
            active = [k for k in range(self.K) if rem_d[k] > 1e-12]
            if not active:
                break
            min_s = min(self.S[k] for k in active)
            if min_s > self.V:
                self.V = min_s
            elig = [k for k in active if self.S[k] <= self.V + 1e-12]
            if not elig:
                elig = [min(active, key=lambda k: self.S[k])]
            pick = min(elig, key=lambda k: self.F[k])
            q = min(self.q_slice, rem_d[pick], rem_b)
            alloc[pick] += q
            rem_d[pick] -= q
            rem_b -= q
            wsum = sum(self.w[k] for k in active)
            self.V += q / wsum
            self.S[pick] = self.F[pick]
            max_drift = self.q_slice / self.w[pick]
            if self.S[pick] < self.V - max_drift:
                self.S[pick] = self.V - max_drift
            elif self.S[pick] > self.V + max_drift:
                self.S[pick] = self.V + max_drift
            self.F[pick] = self.S[pick] + self.q_slice / self.w[pick]
            if rem_d[pick] <= 1e-12:
                self.was_active[pick] = False

        return [x / t_epoch for x in alloc]


def allocate_fixed_prio(w_demand, p_opt, t_epoch, classes, q_reserve=0.45):
    """Fixed priority Q > T > E with Q-reservation (B5, work-conserving)."""
    K = len(classes)
    rem_d = [max(0.0, float(x)) for x in w_demand]
    rem_b = p_opt * t_epoch
    alloc = [0.0] * K
    q_idx = classes.index("Q") if "Q" in classes else -1
    t_idx = classes.index("T") if "T" in classes else -1
    e_idxs = [i for i, c in enumerate(classes) if c.startswith("E")]

    if q_idx >= 0:
        take = min(rem_d[q_idx], q_reserve * p_opt * t_epoch, rem_b)
        alloc[q_idx] += take
        rem_d[q_idx] -= take
        rem_b -= take
    if t_idx >= 0 and rem_b > 1e-12:
        take = min(rem_d[t_idx], rem_b)
        alloc[t_idx] += take
        rem_d[t_idx] -= take
        rem_b -= take
    if e_idxs and rem_b > 1e-12:
        e_dem = [rem_d[i] for i in e_idxs]
        e_f = _weighted_max_min([x / t_epoch for x in e_dem], [1.0 / len(e_idxs)] * len(e_idxs), rem_b / t_epoch)
        for j, i in enumerate(e_idxs):
            take = min(rem_d[i], e_f[j] * t_epoch)
            alloc[i] += take
            rem_d[i] -= take
            rem_b -= take
    if q_idx >= 0 and rem_b > 1e-12 and rem_d[q_idx] > 1e-12:
        take = min(rem_d[q_idx], rem_b)
        alloc[q_idx] += take
        rem_d[q_idx] -= take
        rem_b -= take
    return [x / t_epoch for x in alloc]
