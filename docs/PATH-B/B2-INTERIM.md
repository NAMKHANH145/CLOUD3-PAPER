# B2 campaign — interim finding, stopped for a design defect

The campaign was stopped after 36 of the planned 160 runs. The reason is a defect in the cell
design, not a property of the selector: the queue-overflow regime makes the arms incomparable.

## What the first five blocks showed (C-LOW, 1 024 samples, per-arm n = 4 to 5)

| arm | commits (mean) | s.d. | rho (run's own) | core | drops |
|---|---:|---:|---:|---:|---:|
| backlog | 32 971 | 1 258 | 1.35 | 0.89 | 1 294 586 |
| max_weight | 29 684 | 1 028 | 1.31 | 0.87 | 1 541 443 |
| greedy | 27 768 | 711 | 1.42 | 0.88 | 1 600 838 |
| yield | 26 884 | 996 | 3.01 | 0.88 | 0 |
| fair | 25 155 | 1 416 | 3.18 | 0.90 | 0 |
| adaptive | 23 674 | 1 087 | 1.31 | 0.89 | 1 543 011 |
| strict_priority | 11 806 | 387 | 3.10 | 0.58 | 0 |
| semantic | 517 | 7 | 0.04 | 0.13 | 111 083 |

## Why these numbers cannot be read as an arm comparison

1. **Drops differ by three orders of magnitude across arms** (0 to 1.6 million samples), because the
   T admission quota interacts with the offered rate differently per arm. `commits` therefore mixes
   "what the policy chose to serve" with "what the environment threw away". The pre-registered
   guard (drops < 1 % of admitted) is violated by five of eight arms, so the cell is invalid.
2. **`rho` is not a cell property.** Read back per run, it ranges from 0.04 (semantic) to 3.18
   (fair) inside the same nominal cell, because `c_T` and `c_E` are measured from what that arm
   actually did. Treating the cell as one point on the rho axis is wrong.

## Design fix required before B2 is re-run (to be pre-registered again)

1. Offer at the **minimum** work-conserving arm capacity so that no arm overflows, while still
   saturating the core; re-calibrate the batch/rate to that.
2. Compare arms **within the same measured rho band**, not within a nominal cell.
3. Record offered, admitted and dropped in every row and make delivery ratio (commits / offered) a
   secondary metric, so an arm cannot win by admitting less.
4. Log `tDrops` per epoch so overflowed runs are detectable without aggregate counters.

None of this touches the selector, the allocator, the counters or `rho0`.

## Gate status

* **B0 PASS** — definitions repaired; headroom leg removed from the operational claim.
* **B1 PASS** — `docs/PATH-B/B1-RESULT.md`: 8 943 msg/s accepted, `rho` 9.99, 96 % of one core,
  spool egress, 8 shards.
* **B2 NOT EVALUATED** — campaign stopped; no selector claim follows from these 36 runs.
* B3, B4 — not started (they are conditional on B2).

Raw records of the stopped campaign are retained deliberately (a record of a failed design, which
the paper's conventions require keeping): `validation/hil/data/b2-crossing.jsonl`.
