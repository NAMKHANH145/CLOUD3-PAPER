# B2 pre-registration — amendment 1

Written while the campaign was in progress and after the first three C-LOW runs, before any
C-HIGH run existed. Nothing in the primary comparisons below changes; what changes is which cell
carries the "below threshold" side.

## What was predicted and what the counters said

B2-PREREG.md predicted `rho ~ 1.3` for C-LOW (1 024-sample batches) based on the single-broker
calibration in docs/PATH-B/B0-B1.md. With sharded ingest the measured `c_T` is much smaller than
in that calibration (0.12 ms against 0.28 ms per batch), so the first C-LOW runs read back
`rho = 3.07` on the free-running cell, i.e. *at* the threshold rather than below it. The run's own
counters are the authority: the prediction was wrong, and it is corrected here rather than tuned
afterwards.

## Amendments

1. C-LOW (1 024 samples) is retained exactly as registered and is reclassified as an
   **at-threshold** cell: `rho` within about 10 % of `rho0 = 3`. Its comparison (1) is reported
   with that label.
2. A new cell **C-VLOW (4 096 samples, 60 batches/s per sensor)** is added for the below-threshold
   side. Because it was added after outcomes were seen, it is labelled **exploratory** in every
   table, exactly as the brief requires. Its purpose is descriptive: does the selector behave as
   the yield branch when `rho` is clearly below 3.
3. C-HIGH (256 samples) is unchanged and remains the primary above-threshold cell.

## Success criteria, restated for the actual cells

* **Above threshold (C-HIGH, primary):** `adaptive` not worse than `backlog` by more than 5 %, and
  better than `yield` and `fair` by at least 10 % when the branches separate by at least 15 %.
* **At threshold (C-LOW, primary, new label):** `adaptive` not worse than the better of
  `yield`/`backlog` by more than 5 %. No separation is expected there, so a tie is the predicted
  outcome.
* **Below threshold (C-VLOW, exploratory):** reported, not used for any success claim.

All other design elements (arms, n = 10, interleaving, warm-up discard, run-level bootstrap,
Holm correction, step-change runs) are unchanged.
