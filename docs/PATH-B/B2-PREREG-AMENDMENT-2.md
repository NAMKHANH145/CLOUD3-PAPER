# B2 pre-registration — amendment 2 (cells re-calibrated to zero drops)

Amendment 1 reclassified the 1 024-sample cell and added an exploratory below-threshold cell.
This amendment fixes the two primary cells so that the pre-registered drop guard (drops < 1 % of
admitted) is satisfied *before* the campaign runs, using calibration runs of the free-running
`fair` arm at 256 samples with 8 shards x 4 sensors:

| offered per sensor | admitted | egress | drops | rho |
|---:|---:|---:|---:|---:|
| 100 | 2 617 /s | 1 061 /s | **0** | 7.71 |
| 160 | 4 187 /s | 931 /s | **0** | 9.62 |

## Cells now fixed

| cell | batch | offered per sensor | calibrated basis | role |
|---|---:|---:|---|---|
| C-HIGH | 256 | 100 | zero drops at this rate, `rho` 7.7 to 9.6 | primary above-threshold |
| C-VLOW | 4 096 | 30 | to be confirmed by the drop guard inside the campaign | exploratory below-threshold |
| C-LOW | 1 024 | 120 | already run (at-threshold, `rho` ~3.1) | retained as recorded, n = 5 per arm |

Nothing else changes: same arms, n = 10 per arm per cell, same interleaving, randomisation seed by
rep, 3-epoch warm-up discard, same primary comparisons and success criteria as B2-PREREG.md, and
`rho` is reported per arm because it is measured per arm.

## Drop guard

Any run whose `drops` exceed 1 % of admitted batches is flagged in the record and excluded from
the primary comparison, and the cell is re-run once at 30 % lower offered rate with the change
recorded here.
