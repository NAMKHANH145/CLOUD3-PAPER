# B2 pre-registration — confirmatory crossing

Written and committed before the first confirmatory run. No parameter below may change after any
confirmatory outcome is seen; any cell added later is labelled exploratory in the results.

## Question

Does the deployed selector (`adaptive`, canonical: realised-yield vector below `rho0 = 3`, backlog
vector above) track the better branch on both sides of the threshold, under real work with the CPU
saturated and the acknowledgement off the critical path?

## Cells (fixed)

Both cells use the sharded ingest of `validation/hil/b1_sharded.sh` (8 brokers, 4 sensors each),
256 or 1 024-sample batches, gzip-9 + HMAC/AES, spool egress, gateway pinned to one core, `-ce`
set to the value measured in that cell, 3-epoch warm-up discarded.

| cell | batch | offered per sensor | expected rho | expected side |
|---|---:|---:|---:|---|
| C-LOW  | 1 024 | 120 | ~1.3 | below threshold: yield branch |
| C-HIGH | 256   | 280 | ~3.5 to 10 | above threshold: backlog branch |

Offered rates are calibrated to ~1.0x capacity so that drops stay near zero; if a cell's drops
exceed 1 % of admitted batches the run is flagged and the cell is re-run once at a lower rate,
with the change recorded.

## Arms (fixed)

`adaptive` (selector), `yield`, `backlog`, `fair`, `greedy`, `max_weight`, `strict_priority`,
`semantic` (a drop/backpressure-style mechanism, data-loss mechanism, included as a negative
control).

## Design

* n = 10 runs per arm per cell, order randomised within each block of eight (interleaved),
  seeds fixed in the script, warm-up discard pre-registered (first 3 epochs).
* Primary metric: committed spool batches per run; secondary: Q on-time fraction, drops,
  `rho` read back from the run, and the phase breakdown.

## Pre-registered comparisons and success criteria

1. **C-LOW:** `adaptive` must not lose to `yield` by more than 5 % (95 % CI on the difference,
   bootstrap over runs).
2. **C-HIGH:** `adaptive` must not lose to `backlog` by more than 5 %, and must beat `yield` and
   `fair` by at least 10 % when those two branches are separated by at least 15 % in that cell.
3. Switching: with the branch separation measured in these cells, the selector's chosen vector
   (recorded per epoch as `w_T/w_E`) must match the correct branch in ≥95 % of post-warm-up epochs
   and mismatch in <5 %.
4. Any arm that discards data (`semantic`) is expected to lose; it is a control, not a competitor.

## Step-change runs (fixed)

Two runs per cell, alternating the payload/batch mid-run to move `rho` across 3 in each direction.
Reported: epochs to switch, and throughput overshoot/undershoot relative to the steady-state mean
of the destination cell.

## Analysis

Run-level bootstrap CIs on differences (block = run order), Holm correction across the four primary
comparisons, and every run reported including outliers. Q is synthetic background load in this
campaign and is reported as such; no X̃ claim is made from these rows.

## What would falsify the selector claim

Failure of (1) or (2), or switching accuracy below 95 %, or a false-switch rate above 5 %.
