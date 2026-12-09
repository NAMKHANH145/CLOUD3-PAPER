# Q1 baselines confrontation — pre-registration (written before any run)

Purpose: answer the Q1 novelty objection — does realised-yield beat strong,
textbook scheduling families on identical traces, or is it just equal-weights
with a new name? This file freezes the policy definitions, scenarios and
analysis rules **before** the confrontation is run. No parameter may be
tuned after seeing results; losses are reported as-is.

## Policies (all in `internal/schedsim`, same `Run`, same allocator demand caps)

| Name | Policy | Rule (epoch adaptation, stated honestly) |
|---|---|---|
| `fair_queue` | existing | Weighted max-min, density shares, no floors/lease |
| `quota_yield` | existing | Proposed: realised yield `earned/work / offered`, prior cold-start, `ε` floor |
| `quota_dpp` | new | Drift-plus-penalty adaptation: virtual queue = remaining offered utility `V_k − E_k`; score `Z_k · r_k` with prior density `r_k = u_k/c_k` (no realised-yield feedback) |
| `quota_wf2q` | new | WF²Q adaptation: shares = density; virtual finish `F_k = TotalWork_k / share_k`; class eligible when its start tag ≤ system virtual time (min finish among backlogged); ineligible classes keep only the `ε`-floor weight |
| `quota_eevdf` | new | EEVDF adaptation: lag `= share_k·W_tot − TotalWork_k`; eligible classes (lag ≥ 0) weighted by `share_k·(1 + lag_k/W_tot)`, others floor only |
| `whittle_queue` | existing (`whittle.go`) | Finite-state Whittle index per class queue |
| `max_weight` | existing | Greedy by utility × queued work / cost (backpressure family) |

All `quota_*` variants share the same `Quota` Decide path (demand, admission,
C reservation) and differ only in the weight function, isolating the weight
rule. DPP/WF²Q/EEVDF are epoch-level adaptations for 3 aggregated classes,
not packet-level textbook implementations; that limitation is part of the
record, not a tuning knob.

## Scenarios (cmd/schedsim, DefaultConfig unless overridden)

- `S0 default`: nodes 4, rate 250/node, cpu 4
- `S1 scarce`: cpu 0.25 (POpt ≈ 0.10 core)
- `S2 overload`: nodes 50, rate 1000/node, cpu 4
- Seeds 1–5 for every scenario; horizon 40 epochs.

## Metrics and analysis (frozen)

- Primary: `X_tilde`. Secondary: completed jobs, node dropped samples.
- Paired per (scenario, seed): `delta = X_tilde(quota_yield) − X_tilde(baseline)`.
  Report mean, min, max and win/tie/loss counts per baseline per scenario.
- No seed picking, no scenario dropping, no parameter tuning after the run.
  If realised-yield loses to any Q1 baseline in a scenario, the paper text
  must say so in that scenario's terms.

## Execution order

1. Implement weight functions + names + tests (no result runs).
2. Wait until the B6 blind session has finished (do not load the machine, do
   not touch B6 files while it runs).
3. Build, unit-test, then run the frozen grid and analyse as above.
