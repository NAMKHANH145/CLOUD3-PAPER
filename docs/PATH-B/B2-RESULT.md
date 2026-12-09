# B2 final result (n = 10 per arm per cell) — FAIL, claim withheld

Campaign completed: 197 run records in `validation/hil/data/b2-crossing.jsonl`, of which 80 are
cell C-HIGH and 80 are cell C-VLOW (the 37 C-LOW records are the stopped first campaign and are
reported separately in B2-INTERIM.md). Every run carries commit id, flags, `-ce`, shard/sensor map,
batch, rate, warm-up discard, drops and CPU core.

## Cell C-HIGH — above threshold (256 samples, `rho` 3.8 to 9.5)

| arm | commits | drops (batches) | delivery ratio | rho | core |
|---|---:|---:|---:|---:|---:|
| `backlog` | 34 345 | 3 072 | 0.918 | 4.30 | 0.65 |
| `yield` | **32 828** | **0** | **1.000** | 6.17 | 0.67 |
| `fair` | 31 870 | **0** | **1.000** | 6.53 | 0.65 |
| `max_weight` | 31 564 | 4 003 | 0.887 | 4.22 | 0.63 |
| `greedy` | 29 956 | 4 267 | 0.875 | 4.28 | 0.61 |
| `adaptive` (selector) | 25 670 | 3 980 | 0.866 | 3.78 | 0.63 |
| `strict_priority` | 11 636 | 0 | 1.000 | 9.53 | 0.28 |
| `semantic` | 659 | 4 205 | 0.135 | 0.06 | 0.15 |

## Cell C-VLOW — below threshold (4 096 samples, `rho` ~1.2)

All six work-conserving arms commit **exactly 19 168 batches, s.d. 0** (delivery ratio 1.000,
drops 0, core 0.68-0.71): `fair`, `max_weight`, `adaptive`, `backlog`, `yield`, `greedy`.
`strict_priority` reaches 12 569 and `semantic` 604.

## Verdict against the pre-registered criteria

* Criterion (2), above threshold: **FAIL.** `adaptive` is 22 % below `yield`, 25 % below `backlog`,
  and its delivery ratio (0.866) is the worst of the work-conserving arms. The registered
  requirement was within 5 % of the better branch.
* Criterion (1), at threshold: **FAIL** on the C-LOW records already reported (adaptive 23 674
  against the best branch's 26 884 at n = 5).
* The post-hoc delivery-ratio comparison agrees with the commits comparison; the failure is not an
  artefact of the metric choice.
* **The selector claim is therefore withheld.** No paper claim, no abstract sentence, and no reply
  to reviewers may state that the selector was validated.

## Two findings that are worth keeping

1. **Below threshold the choice does not matter, and the data say so exactly.** Six different weight
   vectors produce bit-identical output because the run is offered-bound, not policy-bound. That is
   a positive result for the operating-envelope thesis: it bounds *where* scheduling can matter.
2. **Above threshold the penalty for the wrong branch is real and measurable** (up to 3x between
   `strict_priority` and `backlog`), so the question "which branch" is a genuine question — the
   answer on this testbed is simply not the one the selector picks: protecting egress by starving
   ingest destroys data and buys no commits, because with a spool the egress quota is already the
   binding constraint at core 0.65.

## Why the backlog branch cannot be rescued by tuning here

Measured per-batch costs in these cells: ingest 0.09 ms, egress 0.37 ms. When the queue bound is
reached, an arm that gives telemetry a smaller share simply drops samples (0.9 to 1.0 M samples per
run, 8 to 14 % of offered) and its commits do not improve. No value of `rho0`, no re-weighting and
no threshold change alters that arithmetic; the branch can only pay where lost ingest is lost
*throughput*, which requires a bounded credit window on outstanding acknowledgements. The gateway
has none (`inflight` is an unbounded map and no admission rule reads its length), so acknowledgement
round-trip time cannot throttle anything.

## Next mechanism (not a re-tune, a new admission rule, and hence a new pre-registration)

`-inflight-max N`: cap outstanding unacknowledged batches, refuse E grants beyond the window, and
let the resulting pending backlog drive the selector. Only with that cap does the classical backlog
argument become testable. It is a firmware change to the admission rule, so it needs its own
pre-registration, its own cells, and it must be reported separately from B2.
