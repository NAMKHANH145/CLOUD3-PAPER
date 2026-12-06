# FINITE-SAMPLE-BOUND — certified finite-horizon resource bound (05/12/2026)

Status: exploratory supplement note. It does **not** change any locked claim and
it is **not** a finite-sample optimality theorem for the scheduler. It records a
bound that is valid for every policy on a finite horizon, plus the numerical check
that the measured curves stay below it.

## 1. Proposition

Fix one finite instance and measurement window of `H` epochs. Let `Y_T`, `Y_E`,
`Y_Q` be the completed on-time **utility** counted by the objective, and `O_T`,
`O_E`, `O_Q` the corresponding offered utility (the realised denominators used by
`X`). Then

```
X_H = (1/3) (Y_T/O_T + Y_E/O_E + Y_Q/O_Q) <= B_H,
```

where `B_H` is the optimum of the linear program

```
max (1/3) (V_T/O_T + V_E/O_E + V_Q/O_Q)
s.t.  (c_T/u_T) V_T + (c_E/u_E) V_E + (c_Q/u_Q) V_Q <= P_H
      (b_T/u_T) V_T + (b_E/u_E) V_E                <= R_H
      0 <= V_c <= O_c,                              c in {T,E,Q}.
```

Here `V_c` is completed utility, `u_T = UTelemetry`, `u_E = UHistory` (per byte),
`u_Q = UQuery`, `c_T = CM`, `c_E = CEM`, `c_Q = QueryCost` are **lower bounds** on
the CPU core-seconds per completed unit, `b_T = BSample`, `b_E = 1` are the egress
bytes per unit, and
`P_H = POpt * TEpoch * (H + D)` and `R_H = RUp * TEpoch * (H + D)` are upper
bounds on the CPU core-seconds and uplink bytes available through the drain
window (`POpt` is the schedulable core budget, `TEpoch` the epoch length).

## 2. Proof

Every completed T sample consumes at least `CM` core-seconds: the batch cost is
`CF + beta CM`, and dropping `CF` only lowers the bound. Every completed E byte
consumes at least `CEM` core-seconds for the same reason, and every query consumes
`QueryCost`. Dividing by the per-unit utilities converts the realised completed
utility `Y` into units, so the CPU constraint holds for `Y`.

Every completed T sample and every completed E byte consumes at least one uplink
byte, so the egress constraint holds after the same conversion. Completions cannot
exceed offered utility. Deadlines only remove completions. Coalescing can reduce
`O_c`; using the realised `O_c` (the same denominator as `X`) keeps the inequality
in the conservative direction. Therefore `Y` is feasible for the LP, and the LP
optimum is an upper bound. QED.

Two limitations are explicit. First, the bound relaxes deadlines, batch fixed
costs, and the exact coalescing accounting, so it can be loose. Second, it is a
**finite-horizon resource bound**, not a rate of convergence of `X_H` to the fluid
optimum; the latter still needs a separate argument.

## 3. Numerical check on the synthetic coupled model

`paper/bound_synth.py`, `H=300`, `C=4`, `lambda=(2,1,1)`, `u=(1.2,1,1)`, `b=1`,
5 seeds. The LP was solved with SciPy HiGHS. Run with `python3 bound_synth.py`. `gap = bound - measured`; positive
means the measured curve is below the certified bound.

| U | D | bound | fair | yield | gap(fair) | gap(yield) |
|---:|---:|---:|---:|---:|---:|---:|
| 0.50 | 4 | 0.8333 | 0.6661 | 0.6036 | +0.1672 | +0.2297 |
| 0.50 | 8 | 0.8333 | 0.6723 | 0.6412 | +0.1611 | +0.1921 |
| 0.50 | 16 | 0.8333 | 0.6818 | 0.6627 | +0.1515 | +0.1706 |
| 0.75 | 4 | 0.9167 | 0.7093 | 0.6113 | +0.2074 | +0.3053 |
| 0.75 | 8 | 0.9167 | 0.7053 | 0.6592 | +0.2113 | +0.2574 |
| 0.75 | 16 | 0.9167 | 0.7172 | 0.6976 | +0.1995 | +0.2191 |
| 1.00 | 4 | 1.0000 | 0.9073 | 0.7769 | +0.0927 | +0.2231 |
| 1.00 | 8 | 1.0000 | 0.9160 | 0.8771 | +0.0840 | +0.1229 |
| 1.00 | 16 | 1.0000 | 0.9239 | 0.9394 | +0.0761 | +0.0606 |
| 1.25 | 4 | 1.0000 | 0.9149 | 0.9183 | +0.0851 | +0.0817 |
| 1.25 | 8 | 1.0000 | 0.9248 | 0.9583 | +0.0752 | +0.0417 |
| 1.25 | 16 | 1.0000 | 0.9277 | 0.9704 | +0.0723 | +0.0296 |
| 1.50 | 4 | 1.0000 | 0.9162 | 0.9227 | +0.0838 | +0.0773 |
| 1.50 | 8 | 1.0000 | 0.9257 | 0.9587 | +0.0743 | +0.0413 |
| 1.50 | 16 | 1.0000 | 0.9287 | 0.9706 | +0.0713 | +0.0294 |
| 2.00 | 4 | 1.0000 | 0.9166 | 0.9227 | +0.0834 | +0.0773 |
| 2.00 | 8 | 1.0000 | 0.9260 | 0.9587 | +0.0740 | +0.0413 |
| 2.00 | 16 | 1.0000 | 0.9289 | 0.9706 | +0.0711 | +0.0294 |

All 18 cells satisfy `measured <= bound`; the minimum gap is +0.0294. The bound
is dominated by the egress constraint at low `U`, and by the trivial `X<=1` cap at
high `U`; it is therefore a validity check, not a tight envelope.

## 4. What this does not establish

- It does not prove that `X_H` converges to the fluid LP optimum at rate `1/H`.
- It does not cover deadline-induced loss beyond relaxing the deadline.
- It does not give a finite-sample bound for the switching rule or for the
  theorem's density order; those remain open.

## 5. Files

- Proof and numbers: this file; reproduction script: `bound_synth.py`.
- Whittle relaxation experiment:
  `CLOUD-3-GATEWAY/measurements/gate11-ablation-20261127/WHITTLE-RESULT.md`.
- No paper table or claim was changed by this note.
