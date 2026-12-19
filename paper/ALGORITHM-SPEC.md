# ALGORITHM-SPEC — realised-yield epoch scheduler

Status: specification of what is implemented (evidence `4fcf644`; the code tracks this
specification, so no HEAD hash is pinned here).
It is written so that a reader, a reviewer or a second implementation can reproduce the
rule without reading Go. No number, threshold or claim is changed by this file.
Code: `CLOUD-3-GATEWAY/src/internal/schedsim/{policy,alloc,sim,model}.go`.

---

## 1. Model

Epochs `t = 0,1,2,...`; horizon `H = 40`. Three optimised classes `c ∈ {T,E,Q}` plus a
command class `C` served from its own reservation.

| symbol | meaning | unit |
|---|---|---|
| `λ_c` | offered rate (samples or bytes or queries per epoch) | item/epoch |
| `u_c` | utility per item (`U_T=1`, `U_E=0.02`/byte, `U_Q=400`/query) | utility/item |
| `a_c` | CPU per completed item (`a_T=c_f/β+c_m`, `a_E=c_E`, `a_Q=c_Q`) | core·s/item |
| `P_opt` | schedulable CPU per epoch (`C·T_epoch − C_cmd`) | core·s/epoch |
| `B`, `b` | uplink bytes per epoch, bytes per T sample | byte/epoch, byte |
| `D_c` | deadline in epochs | epoch |
| `β` | batch size (T) | item |

Objective (equal class weight, normalised by offered utility):

```
X̃ = (1/3) · Σ_c  Y_c / V_c^off
```

with `Y_c` completed on-time utility and `V_c^off` offered utility over the horizon.
`X̃ ∈ [0,1]`. Egress caps T at `ȳ_T = min(λ_T, B/b)`.

Feasible fluid set (Section III.H of the paper):

```
0 ≤ y_c ≤ λ_c ,  y_T ≤ B/b ,  Σ_c a_c y_c ≤ P_opt
```

density `δ_c = 1/(a_c λ_c)`; greedy in decreasing `δ_c` is optimal (Lemma 1).

## 2. Estimator (the only feedback signal)

Cumulative, from counters that already exist in the gateway:

```
V_c^off(t) = Σ_{jobs of class c} utility_offered        (offered denominator)
Y_c(t)     = Σ_{committed | answered | acked} utility    (earned numerator)
W_c(t)     = CPU core·s spent on class c                 (work)
```

Raw realised yield and allocation weight:

```
y_c(t) = Y_c(t) / W_c(t)              [utility per core·s]        if Y_c>0 and W_c>1e-12
w_c(t) = y_c(t) / V_c^off(t)          [1/core·s]
```

Cold start (`Y_c = 0`): the prior `p_c = u_c / a_c` is used in place of `y_c`, so
`w_c = p_c / V_c^off`. A class with `V_c^off = 0` is excluded (weight 0), not given an
arbitrary weight. A class whose gap has closed (`Y_c/V_c^off ≥ 1−1e−9`) is excluded.

Starvation floor and normalisation:

```
w_c ← max(w_c, W_min),  W_min = 0.02
w_c ← w_c / Σ_j w_j
```

Allocation: weighted max-min water filling over the three classes with the T egress cap;
the command class is served first from its reservation (Section IV.A).

### 2.1 Properties and known estimator issues

- **Consistency:** `y_c` is an average return, not a marginal derivative. It is unbiased
  for a stationary conversion rate and biased after a regime change (uplink recovery,
  node-side drops), exactly the failure mode reported in Section VII.E.
- **Units of the floor:** `w_c` has unit `1/core·s`, so `W_min = 0.02` is *not*
  dimensionless. As `V_c^off` grows, every `w_c` shrinks and the floor binds earlier.
  At the registered `rm = 8/n` scaling `V_T^off ≈ 48,000` and `w_T ≈ 1.9` (no binding);
  at fixed per-node rate with `n = 2400` (`rm = 1`), `V_T^off ≈ 1.4e7` and
  `w_T ≈ 0.007 < W_min`, so T is floored. This is a plausible contributor to the
  vanishing yield advantage in the `rm = 1` supplementary run (`GATE10-RESULT.md` §2,
  +0.0052 / −0.0068); it is a hypothesis, not a measured claim.
- **Scale-free alternative (candidate, not implemented):**
  `w_c ← max(w_c, ρ · max_j w_j)` with `ρ = 0.02`. It preserves the intent (protect a
  starved class) without tying the floor to the absolute offered volume. Any adoption
  requires a prereg over the frozen grids; it must not be fitted after seeing Gate 10.

## 3. Decision rule (pseudocode)

```
weights(state):
  for c in {T,E,Q}:
     if V_off[c] <= 0: w[c] = 0; continue
     if Y[c]/V_off[c] >= 1-eps: w[c] = 0; continue        # gap closed
     y = (Y[c] > 0 and W[c] > 1e-12) ? Y[c]/W[c] : prior[c]
     w[c] = max(y / V_off[c], W_min)
  return w / sum(w)

decide(epoch):
  demand[c] = min(backlog[c], λ_c)                      # per class
  q = water_fill(weights, demand, P_opt)                # weighted max-min
  q[T] = min(q[T], egress_cap_samples)                  # only for T
  reserve and serve command class first
  serve each class in prefix-greedy order inside its quota
```

Complexity: `O(1)` per epoch (three classes), `O(|jobs|)` per epoch for the counter
scan that `yieldWeights` performs; water filling is `O(1)`.

## 4. Parameter register (single source of truth)

| parameter | value | unit | provenance | how it is obtained / checked |
|---|---|---:|---|---|
| `c_f` | 158.25 | µs/core·s per batch | measured | Go/SQLite writer benchmark on Jetson, R²=0.9997 |
| `c_m` | 10.81 | µs/sample | measured | same regression |
| writer cap | ≈ 72,300 | samples/s | measured (legacy log) | `s_f=3.491 ms`, `s_m=13.79 µs`; re-verification listed as future work |
| `c_E` fixed / marginal | 200 / 0.04 | µs / µs per byte | **assumed** | code comment says placeholder; swept, not measured |
| `c_Q` | 791.25 | µs/query | registered | `5·c_f`; one query = five batch-commit units |
| `u_T : u_E : u_Q` | 1 : 0.02 : 400 | utility | design choice | sensitivity-tested (Gate 13) |
| `W_min` | 0.02 | 1/core·s | design choice | fixed before measurement, never tuned |
| `H` | 40 | epochs | design choice | Gate 13 varies 20/40/80 |
| `β` | 10..100 | samples | workload | batch policy per baseline |

Rule for the paper and the release: a value may be labelled *measured* only with a run
id; *assumed* values must appear in the sensitivity sweep; *design* values must be
justified as a contract, not an estimate.

## 5. Consistency checks (must all pass on every change)

| id | check | where |
|---|---|---|
| C1 | allocator never exceeds `P_opt` | `TestAllocateNeverExceedsBudget` |
| C2 | allocator is a pure function of state (no hidden state) | `TestAllocateIsPure` |
| C3 | floors are funded only from surplus; infeasible floors are reported | `TestAllocateFloors*`, `TestAllocateReportsInfeasibleWhenFloorsExceedBudget` |
| C4 | nothing counts as complete before ack; ledger shrinks only on ack | `TestNothingCountsAsCompleteBeforeAck`, `TestLedgerShrinksOnlyOnAck` |
| C5 | per-class quota is enforced; command uses only its reservation | `TestQuotaIsEnforcedPerClass`, `TestCommandUsesOnlyItsReservation` |
| C6 | invariants hold for every policy (no negative work, conservation) | `TestInvariantsHoldForEveryPolicy` |
| C7 | simulator and gateway share one decision rule | `TestYieldSharedRuleGate` |
| C8 | ablation names do not collide (yield ≠ fair) | `TestYieldAblationGate` |
| C9 | registered gates still pass at their locked numbers | `TestRegisteredGates`, `TestYieldGate`, `TestYieldScaleGate`, `TestFairCoalesceGate` |
| C10 | determinism for a fixed workload; two policies differ | `TestDeterministicSameSeed`, `TestResultsDifferBetweenPolicies` |

Adding a policy or changing a weight requires C2, C6, C7, C8 to pass and `reproduce.sh`
to stay at the frozen page/overfull/undefined counts.

## 6. Baselines and their parameterisation (all on the same workload)

| baseline | weight / order | parameters | artifact |
|---|---|---|---|
| fair queue | fixed utility-density weights | `W_min` floor on | `ci36/*` |
| fair coalesce | fair queue + LATEST supersession | same | `ci36/*`, `gate12-*.csv` |
| EDF | earliest deadline first | none | gate12, baseline grid |
| FIFO | arrival order | none | gate12, baseline grid |
| fixed priority | class order T>E>Q | none | gate12, baseline grid |
| greedy density | `u/a` per candidate, no quota | none (missing `1/λ`) | gate12, baseline grid |
| max-weight | `u·q/a` per candidate | queue length per class | `MAXWEIGHT-CELLS.csv` |
| cap 50 % | realised yield + `T ≤ 0.5 P_opt` | 0.5 | `CAP50` |
| qmatch | realised yield + `T ≤ min(λ_T,B/b)` | `k∈{1,1.5,2}` | `MATCH-RESULT.md` |
| Whittle queue | exact index, finite-state relaxation | `q≤8`, batch 4/1, `θ=1/D` | `WHITTLE-CELLS.csv` |

Every baseline is paired on `(trace, configuration)`; no baseline is run on a different
grid or seed. The 24-cell and 11-trace grids are reported separately.

Provenance: the adaptations implement the published definitions at epoch granularity,
sharing this simulator's allocator and dispatch so only the weight signal varies. EEVDF
follows the kernel definition (lag, eligibility, virtual deadline; Linux kernel
documentation `docs.kernel.org/scheduler/sched-eevdf`, EEVDF since kernel 6.6, Zijlstra
proposal 2023; original publication 1995). WF^2Q follows Bennett--Zhang virtual
start/finish-tag eligibility. DPP follows the drift-plus-penalty score (per-class virtual
queue = remaining offered utility, scored by prior density). Whittle is the finite-state
relaxation of Section 2's index problem, not an optimal index policy. These are
adaptations for controlled comparison, not kernel or network-simulator ports.

## 7. Candidate algorithm improvements (none applied)

Ordered by evidence value per effort. Each needs a prereg before any run.

1. **Scale-free starved-class floor** (`ρ·max_j w_j` instead of `0.02`).
   Hypothesis: at fixed per-node rate and large `n` the absolute floor binds for T and the
   rule loses its allocation signal. Acceptance: Gate 10 holdout unchanged or better
   (±0.002), `rm = 1` at 2400/3200 not worse, no regression on ci36. Stop rule: any
   negative on the registered grids closes the branch.
2. **Windowed marginal yield** (`EWMA` over `k` epochs) instead of the cumulative mean.
   Hypothesis: faster reaction after uplink recovery; risk is noise and a new tuned
   window. Acceptance: the three uplink-bound traces improve without losing Gate 10.
   Stop rule: window value may not be chosen after seeing results (preregister the set).
3. **Explicit egress pacing** merged into the deployed rule (qmatch failed alone).
   Hypothesis: the failure was the fixed cap, not the pacing idea. Acceptance: no worse
   than the deployed rule on ci36 and Gate 12; qmatch alone stays a negative result.
4. **Cost accounting from measured `c_E`** (see Section 8). This is measurement, not
   algorithm; it changes the prior and the cap, so it must be re-registered.

## 8. Estimation plan for the two unmeasured parameters

- **Egress cost `c_E`, `c_EF`.** Probe: fixed payload P ∈ {1,8,64} MiB, 30 repetitions,
  measure gateway-thread CPU delta by `/proc/<pid>/stat` over the write, subtract the
  idle baseline; regress CPU against bytes to separate fixed and marginal terms.
  Acceptance: R² ≥ 0.98, CI half-width ≤ 10 % of the marginal term; otherwise keep the
  value labelled assumed.
- **Writer throughput.** Re-run the pre-existing Go/SQLite benchmark on the current
  kernel and record the regression; the legacy 72,300 samples/s figure must be
  re-verified or removed from the measured column.
- **Query cost.** 1000 queries at fixed size; take the median; compare with `5·c_f`.
  Acceptance: within ±15 %, otherwise register the measured value.

## 9. What this specification does not claim

- No finite-sample optimality; Theorem 1 is a fluid limit.
- No optimality of `W_min`, `u_c` or `H`; they are contracts.
- No hardware policy A/B on the board for the CPU-bound corner: the board never reaches it
  (E7, `validation/hil/CALIBRATION.md`); the seven-arm CPU-bound comparison runs on the x86
  device class (E6) and the board validates the data path and the acknowledgement-limited regime.

## Regime selector (canonical definition, 2026-12-08) — REJECTED VARIANT

> Superseded: the ρ>3 switch below was measured and rejected (B2/B2-ACK;
> spool comparator was prior-density due to the spool earned bug). It is
> retained only as the historical definition. Current accounting is
> terminal-ACK credit for both T and E (the earlier Way-1A insert credit
> was reverted after review F1). See `docs/PATH-B/EVIDENCE.md`.

One selector is used in the paper, in `gatewayingest`, in `schedsim` and in
`validation/batsim/sched.py`; any other variant is a bug.

```
rho = c_E_hat / c_T_hat                 # both measured, EWMA
w = yield_weights(y_k / V_k_off)        if rho <= 3
w = demand_weights(lambda_k * c_k)      if rho >  3
```

- `3` is a fixed constant declared before the hardware rounds; it is not fitted, and no
  measured workload reaches it (see `validation/hil/CALIBRATION.md` E5 and S1).
- `yield_weights` is the realised-yield rule of Section 3.
- `demand_weights` is `w_k = lambda_k c_k / sum_j lambda_j c_j`, where `lambda_k` is the
  measured arrival rate of class k over the epoch and `c_k` its measured per-unit cost.
- Neither branch touches the allocator, the admission path, the deadline floors or the
  starvation guard.

Single implementation: `CLOUD-3-GATEWAY/src/internal/schedsim/selector.go`
(`CanonicalWeights`, with a unit test in `selector_test.go`). The gateway calls it, and
`validation/batsim/sched.py` implements the same arithmetic with causal, online arrival
counters. `lambda_T` is the accepted-batch delta of the epoch that just ended, `lambda_E` is the
*offered* egress rate (one batch per accepted telemetry batch, so a starved stage cannot lower
its own weight), and `lambda_Q` is the query generator rate; `c_T`, `c_E` are the EWMAs that feed
the cost model.

Note on `schedsim`'s `RegimeSelect`: that flag implements an older backlog-fraction rule with
three regimes. It is retained for the historical gate runs and is **not** the canonical
selector; nothing in the paper reports it as such.


---

## 10. Revised windowed estimator and thread-isolated accounting (Q1 revision)

To eliminate the $1/t$ cumulative decay and nominal-load query starvation identified in review:

- **Windowed EWMA rates (`YieldWindow`, $\gamma = 0.125$, 8-epoch horizon):**
  Per-epoch deltas $(\Delta V_k^{\rm off}, \Delta E_k, \Delta W_k)$ are smoothed via EWMA
  $\dot{X}_k(t) = (1 - \gamma)\dot{X}_k(t-1) + \gamma \Delta X_k(t)$ (`WeightsFromWindowedYield`
  / `windowedWeights`, simulator policy `quota_yieldwq`, gateway `-policy yield`). The
  historical cumulative estimator remains selectable via `-policy yield_legacy` for ablation.
- **Query density floor:** Before normalisation, the query class weight is bounded below by
  $w_Q^{\rm fl} = p_Q / \dot{V}_Q^{\rm off}$ (using the per-query prior density $p_Q = u_Q/c_Q$)
  when $\dot{V}_Q^{\rm off} > 0$, preventing hard-zeroing under nominal load without queue thresholds.
- **Thread-isolated CPU accounting:** In `cmd/gatewayingest`, per-class CPU work is measured on
  OS-locked threads (`runtime.LockOSThread()` + `CLOCK_THREAD_CPUTIME_ID`, clock ID 3) for ingest
  (`T`), egress (`E`), and queries (`Q`), with epoch-level `epoch_work_{T,E,Q}` and
  `quota_{T,E,Q}` logged for quota-fidelity auditing.
- **Physical-signal hysteresis switch (`validation/hil/fsm_switch.py`):** Offline replay over
  gateway-observable signals (`U_cpu = sum(epoch_work_k)/sum(quota_k)`, 8-epoch credit-window
  blocked fraction, and spool flag) with `U_hi = 0.85`, `U_lo = 0.50`, enter dwell 2 epochs,
  leave dwell 4 epochs.
