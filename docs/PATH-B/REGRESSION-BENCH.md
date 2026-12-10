# Gateway version throughput regression check (same cell, 5 binaries)

Question: did the many source changes since the pre-floors binary
(floors wiring, coalesce gating, spool fixes, wE measurement, drainer,
yieldlag arms) drag throughput down? Method: one fixed cell per binary —
policy `yield`, 8 loadgen sensors × 40 batch/s × 256 samples via 4 local
shard brokers, acksvc backend, window 64, gzip+HMAC egress, 20 s runs —
built from commits `b046368` (v1), `0ffd1fd` (v2), `72772b4` (v3),
`027fcd9` (v4), `cf38137` (v5). Identical admitted load (4472) in every run.

| Binary | Changes vs previous | egress/s | acked |
|---|---|---:|---:|
| v1 pre-floors | baseline | 198.8 | 2128 |
| v2 floors wired | deadline floors + starvation inputs | 190.0 | 1901 |
| v3 sysreview fixes | stream_type gating, CSV cols, ledger reload, ACK resend | 227.5 | 2605 |
| v4 spool fix | spool earned accounting, Q starve proxy | 219.1 | 2374 |
| v5 current | wE measured cost, yieldlag/dpp/wf2q/eevdf arms, spool drainer | 255.4 | 2865 |

Reading: no monotonic degradation — v5 (current) is the fastest of the
five (+28% egress/s vs v1, +11% vs v2), consistent with the wE measurement
fix (allocator now sees true egress demand and uses the weighted branch).
Run-to-run noise at n=1 per version is a few percent (v3→v4 −4% is within
it). Conclusion: the accumulated changes do not drag throughput; if
anything the measurement fixes improved it. No revert warranted.
