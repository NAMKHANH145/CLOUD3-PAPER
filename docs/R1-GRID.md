# Same-config mechanism grid (reviewer R1-3)

CPU-bound spool harness, 65 536-sample batches, gzip 9 + HMAC/AES over the batch, gateway
pinned to one core (81-86 %), acknowledgement off the critical path, 55 s runs, randomised order,
10 runs per arm (8 for the two mechanisms added later). Same traces, configurations and
measurement as E6 (`validation/hil/data/e6-spool-cpubound.jsonl`,
`validation/hil/data/e6b-mechanisms.jsonl`).

| mechanism | n | commits | Δ vs equal | t |
|---|---:|---:|---:|---:|
| greedy (LPT order) | 10 | 1 952 | +55.8 % | 3.4 |
| backlog (demand-proportional weights) | 8 | 1 792 | +42.9 % | 3.5 |
| max-weight backlog | 10 | 1 662 | +32.6 % | 2.0 |
| equal weights | 10 | 1 253 | — | — |
| realised yield | 10 | 1 235 | −1.5 % | −0.1 |
| regime-aware selector | 10 | 1 185 | −5.4 % | −0.3 |
| earliest deadline | 10 | 1 031 | −17.7 % | −1.1 |
| fixed priority (priority-drop family) | 10 | 511 | −59.2 % | −4.7 |
| semantic coalescing (drop/back-pressure style) | 8 | 232 | −81.5 % | −7.8 |

Reading: the backlog-weighted and LPT families hold the top; every mechanism that discards data
(coalescing, fixed priority) collapses because the delivered count is the objective. The
regime-aware selector is within noise of equal weights in this corner — its benefit lives in the
acknowledgement-limited regime (MA), not here.

**Not run: HLC.** Reproducing the published 1.42/1.50/1.76 requires the traffic-simulator
contract (C, G) and the authors' simulator, which were not provided and are not in the
repository; the comparison cannot be run honestly, so it is reported as unavailable rather than
approximated. The scaling curves asked for alongside it are in
`validation/hil/data/scale-nodes.jsonl`: throughput holds at 79-81 batch/s from 100 to 10 000
logical nodes, i.e. the platform's capacity is stable across three orders of magnitude while the
per-node rate falls by construction.
