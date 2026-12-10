# Rolling-horizon MPC simulator probe — result (exploratory, not confirmatory)

Implementation: `CLOUD-3-GATEWAY/src/internal/schedsim/mpc_policy.go`.
The probe searches quota vectors on a coarse simplex (including idle
levels) for horizons 1/3/5, then follows the realised-yield base policy
inside the rollout. Each candidate is rebuilt through the same dispatch
builder as `Quota.Decide`; `ApplyEpoch` still enforces all quotas/caps.

## Outcome

MPC is never better than plain realised-yield and is usually much worse,
especially horizon 1 (it can choose near-zero quotas because the rollout
score mostly rewards immediate terminal completions and only weakly
penalises end-of-horizon ledger). Horizons 3/5 remain below yield on the
contended coalesce/ACK-delay cells (typically 0.33–0.39 vs 0.39–0.59).
In saturated non-coalesce cells it ties yield by falling back to a
yield-equivalent allocation.

## Interpretation boundary

This rejects **this** MPC formulation (short-horizon reward + tiny ledger
penalty + coarse quota grid), not rolling-horizon control in general. A
serious MPC would need a terminal value function for backlog/inflight/Q
and an ACK hazard model estimated online; neither exists in the frozen
simulator. Building that would be a new modelling project, not a quick
policy variant, and would still need a new preregistration before any
hardware claim.

Decision: do not port MPC to the gateway and do not claim it in the
manuscript. Keep the probe code/test as a rejected exploratory result.
