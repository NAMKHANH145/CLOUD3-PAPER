# Chain mechanism simulator probe — result (exploratory, not confirmatory)

Implemented in `CLOUD-3-GATEWAY/src/internal/schedsim/chain_policy.go` and
compared in `chain_probe_test.go` on the frozen gate shapes (cpu + coalesce,
plus sustained ACK-delay variants). ESP32 hardware was not used.

## Ack-clocked admission

- Threshold 1 downstream epoch: catastrophic on coalesce workloads
  (X_tilde 0.34–0.58 vs yield 0.59–0.68; node drops tens of thousands),
  because synthetic egress bytes alone keep the ledger above threshold.
- Threshold 8 epochs: still worse than plain yield on every coalesce cell
  (e.g. coalesce_sustained 0.3975 vs 0.5881) and neutral elsewhere.

Conclusion: gating T by downstream occupied bytes is harmful in this
model. The simulator's T deferral/lease already protects node buffers;
an additional downstream gate starves ingest without freeing useful CPU.

## Chain-priority ordering inside E

Identical X_tilde and completed counts to plain yield in every cell.
Reordering quota-feasible enqueue requests by deadline/age does not change
the simulator outcome because ApplyEpoch then transmits FIFO by segment
arrival and deadlines are not binding in these cells. No hardware port.

## Bulk egress probe

Identical outcomes in the simulator. The frozen simulator charges egress
CPU as bytes*cem with no per-service setup term, so merging requests
cannot change work in this model; a hardware setup cost would have to be
modelled and measured first. The earlier hardware cost check found the
dominant fixed cost is deliberate crypto (~8 ms/batch), not publish setup,
so merging cannot recover it. Not ported.

## Decision

None of the three mechanism candidates separates from realised-yield in
simulation. They are retained only as rejected probes in code/tests and
are not claimed in the manuscript. The submitted scheduler remains the
terminal-ACK realised-yield rule (+ measured wE/Q-budget instrumentation).
