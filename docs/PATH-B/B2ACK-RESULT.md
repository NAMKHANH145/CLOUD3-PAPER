# B2-ACK result — separation exists, the selector again loses to `yield`

Cell as registered in B2ACK-PREREG-AMENDMENT-1: 4 shards x 2 sensors, 256-sample batches, 120
batches/s per sensor, `-inflight-max 512`, ack QoS 0 with 8 workers, gzip-9 + HMAC/AES, no spool,
`-ce 0.0004`, 3-epoch warm-up discarded. Pilot sample size n = 3 per arm.

| arm | n | commits | s.d. | acked | `window_blocked` | pending (end) | CPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| `yield` | 2 | **8 755** | 217 | 2 519 | 14.0 | 6 597 | 0.73 |
| `backlog` | 3 | 8 238 | 1 021 | 3 944 | 14.0 | 6 077 | 0.56 |
| `fair` | 3 | 7 683 | 875 | 2 929 | 14.7 | 7 669 | 0.69 |
| `adaptive` | 3 | 7 432 | 341 | 3 778 | 18.3 | 5 602 | 0.57 |

One `yield` run produced no CSV (harness race at start-up) and is reported as a missing run, not
as an exclusion; n = 2 for that arm.

## Criteria

1. **ACK-bound and core-loaded.** Half met: the credit window binds in every run
   (`window_blocked` 14 to 18) and backlogs build (pending 5 600 to 7 700), but CPU is 0.56 to 0.73,
   so only two of four arms fall inside the pre-registered 0.60-0.95 band. Criterion 1 is
   **not met as written**.
2. **Separation.** Range 7 432 to 8 755 = 16.6 % of the median, above the 10 % threshold, so the
   configuration does discriminate.
3. **Selector within 5 % of its better branch.** **Not met:** `adaptive` (7 432) is 15.1 % below
   `yield` (8 755) and 9.8 % below `backlog` (8 238).

## What is now established across three configurations

| configuration | binding constraint | winner | `adaptive` shortfall | source |
|---|---|---|---|---|
| spool egress, no window | egress quota, core 0.65 | `yield` 32 828 | **-22 %** | B2-RESULT.md |
| window 64, ack QoS 1, 40/s | ack RTT, core 0.36 | `yield` 4 169 | **-17 %** | this file, pilot 1 |
| window 512, ack QoS 0, 120/s | window + core, CPU 0.56-0.73 | `yield` 8 755 | **-15 %** | this file |

The sign and rough size of the selector's deficit are stable across a spool cell and two
acknowledgement-bound cells, with independent randomisation. This is no longer a one-cell
artefact: on this gateway, **the branch the selector switches to above `rho0 = 3` is the worse
branch**, and the branch it switches away from (`yield`) is the better one.

## Interpretation, stated plainly

The selection rule assumes that egress-side scarcity is the thing to protect. Every cell measured
here says the opposite: admitting telemetry generously and letting the weighted allocator trade
inside the epoch beats reserving egress, because reserving egress starves the queue that feeds it
and, when a window exists, leaves credits idle (pending 6 000+ while `inflight` sits below its
cap in several epochs).

## Consequence for the paper

Path B's third obligation (scale the rule with `J`, reorder by Pareto rank) is **not met** and its
precondition is now falsified, not merely unproven: there is no measured regime on this testbed in
which the backlog branch wins. The operating-envelope contribution survives and is strengthened -
the envelope's upper edge is real, but it is not where the paper's selector claims to sit.
