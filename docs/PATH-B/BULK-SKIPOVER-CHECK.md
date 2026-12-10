# Bulk-service and skip-over proposals — feasibility check (2026-12-10)

Two further mechanisms proposed in the latest external review were checked
against measured costs before any implementation. Both are rejected on
evidence, recorded here so they are not retried.

## Proposal 1: bulk service for egress (merge K batches per serve)

Premise: the fixed 121 µs component of c_E dominates at 40-sample batches,
so merging K batches amortises setup cost. Measured on the current
gateway (gzip-9 + HMAC/AES, Jetson, window 2048): CPU per egress batch is
8.2 ms at 40 samples, 11.0 ms at 256, 16.0 ms at 1024, 12.3 ms at 4096 —
the fixed component is ~8 ms, not 121 µs, and it sits in the deliberate
crypto branch (`cmd/gatewayingest/main.go` sign path), not in publish.
Merging would also break per-message ACK identity: the backend dedups and
ACKs by message_id, and the gateway ledger deletes per batch, so a merged
super-batch cannot be accounted without redesigning both sides. The
available saving is the publish/setup residue (~1–2%), far below run
noise. **Rejected: premise wrong by two orders of magnitude on the
transform cost, and the accounting cost of merging exceeds the saving.**

## Proposal 2: skip-over for deadline-infeasible queries

Premise: at nominal load 23.3% of queries go late while burning CPU. The
current gateway already gates Q on `alloc.F[2]` budget *before* executing
(over-budget ticks count late without running), and the deadline check
happens after a sub-millisecond SQLite count measured at ~1–3 ms — there
is no expensive doomed work to skip. Late counts in recent cells
(11–337 depending on arm/config) are budget-allocation outcomes, which
skip-over does not change: a query that cannot run within budget is
already not run. **Rejected: mechanism already subsumed by the budget
gate; no additional CPU is recoverable.**

## Consequence

The weight-rule family, admission, bulk service and skip-over have all
been tried or checked against measured costs. What remains is the
accounting-correct realised-yield scheduler whose hardware effect is
statistically indistinguishable from EEVDF/WF²Q/fair in the regimes
measured. The manuscript states exactly that.
