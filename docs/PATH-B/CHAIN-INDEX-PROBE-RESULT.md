# Chain-index simulator probe — result (exploratory, not confirmatory)

Implemented in `CLOUD-3-GATEWAY/src/internal/schedsim/chain_index.go` and
compared in `chain_index_probe_test.go` against realised-yield, the older
ack-clock probe, chain ordering alone, EEVDF/WF²Q adaptations and fair.

## Negatives

- `chain_index_yield` (downstream gate + E ordering + Q skip) is never
  better than plain realised-yield in this simulator. On coalesce cells it
  falls from 0.5881–0.6833 to 0.3404–0.5796, with node drops rising from
  0–16,956 to 5,338–86,772 depending on cell/threshold.
- Removing E ordering (`GateOrdering`) does not change the harmful result,
  so the damage is the admission gate, not ordering.
- Chain ordering alone is exactly identical to plain yield in every cell.
- Raising the downstream-pressure threshold from 1 to 8 egress epochs does
  not repair the coalesce losses; threshold 1 is worse.

## Interpretation

The simulator's E stream adds bytes independently of T (PendingE), so a
downstream gate reacts to synthetic egress volume as if it were caused by
new telemetry admissions. Throttling T then drops node samples while the
synthetic E backlog remains, which is why the mechanism loses. This is a
model boundary, not evidence for an ACK-clocked gateway policy. The MPC /
latest-start / QCP proposals were not implemented as confirmatory policies:
LSBS needs heterogeneous batch sizes/deadlines absent from the frozen
gate shapes, QCP needs a sub-epoch preemption model absent from
`ApplyEpoch`, and a rolling-horizon search over the current deterministic
simulator would risk fitting the simulator rather than the hardware.
Bulk service likewise has no setup-cost term in `ApplyEpoch` to optimize.

Decision: do not port chain-index, ack-clock, chain-order or bulk probes
to the gateway or claim them in the manuscript. They remain rejected
exploratory probes in code/tests.
