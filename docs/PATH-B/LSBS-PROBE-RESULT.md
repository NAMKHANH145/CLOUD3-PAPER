# Latest-start batch selection simulator probe — result (exploratory)

Implemented as `LatestStartQuota` in
`CLOUD-3-GATEWAY/src/internal/schedsim/chain_policy.go`, with exact chunk
selection through the new compatibility-preserving `Decision.TChunks`
extension in `sim.go`. Compared on homogeneous workloads (negative
controls), heterogeneous rates/deadlines, and ACK-delay variants in
`lsbs_probe_test.go`.

## Results (X_tilde)

| cell | yield | LSBS | EEVDF |
|---|---:|---:|---:|
| homog_cpu_sustained | 0.9898 | 0.9831 | 0.9898 |
| homog_coalesce_sustained | 0.5881 | 0.5818 | 0.5108 |
| het_sustained | 0.9324 | 0.9294 | 0.9324 |
| het_coalesce | 0.5567 | 0.5594 | 0.4817 |
| het_coalesce_ack2 | 0.5343 | 0.4211 | 0.4350 |
| het_coalesce_ack4 | 0.5199 | 0.3965 | 0.4164 |
| het_coalesce_ack8 | 0.3859 | 0.3527 | 0.3677 |
| homog_coalesce_ack2 | 0.4336 | 0.4575 | 0.3867 |
| homog_coalesce_ack4 | 0.3876 | 0.3977 | 0.3716 |
| homog_coalesce_ack8 | 0.3504 | 0.3333 | 0.3408 |

LSBS is essentially tied in homogeneous cells, marginally ahead in two
homogeneous ACK-delay cells, and materially worse in every heterogeneous
ACK-delay cell — the regime it was intended to help. Exact chunk selection
does not create a separation here because the frozen simulator's
per-epoch drain, writer and uplink constraints still dominate item choice,
and feasibility filtering discards work that the ordinary quota path would
have completed after the deadline accounting in `summarize`.

Decision: do not port LSBS to the gateway and do not claim it. Keep the
probe and `TChunks` simulator extension as rejected exploratory evidence.
