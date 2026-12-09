# Q1 baselines — Amendment 2 (informative gate workloads)

The Amendment-1 grid is non-informative for a structural reason recorded in
`Q1-BASELINES-RESULT.md`: in `cmd/schedsim` defaults the E/Q demands are
tiny next to T, so weighted max-min hands T the remainder under almost any
weights and yield ties fair/WF²Q/EEVDF exactly. The informative regimes are
the eval gate workloads, where class demands are comparable and peak demand
is ~1.5× `P_opt`. This amendment is written before the q1-mode run; policy
code is unchanged.

## Frozen setup

- Runner: `cmd/eval -mode q1` (new mode, subset policies below).
- Workloads: `cpuContended(seed)` (4 workloads, CCpu 0.03) +
  `coalesceWorkloads(seed)` (the calibrated coalescing grid), names kept.
- Seeds: 7, 8, 9 (three `-seed` invocations; seed 7 is the gates' seed).
- Policies: `fair_queue`, `quota_yield`, `quota_dpp`, `quota_wf2q`,
  `quota_eevdf`, `whittle_queue`, `max_weight` — the frozen q1 set, all
  quota variants with `NoLease/NoFloors` as before.
- Metrics/analysis unchanged: primary `X_tilde`; paired delta
  yield−baseline per (workload, seed); mean/min/max and W/T/L per baseline
  over all cells, plus per-workload breakdown. No tuning afterwards.

## Interpretation rule (frozen)

- Separation from a baseline requires mean delta > 0 with wins in a majority
  of cells; ties and losses are reported per baseline, not averaged away.
- A tie with WF²Q/EEVDF on these workloads is reported as "not separated",
  regardless of wins against DPP/Whittle/MaxWeight.
