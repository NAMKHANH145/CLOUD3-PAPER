# B2 interim result — the selector loses to `yield` in the above-threshold cell

Campaign still running; this is the first 4 of 10 pre-registered repetitions per arm in cell
C-HIGH (256-sample batches, 8 shards x 4 sensors, 100 batches/s per sensor, gzip-9 + HMAC/AES,
spool egress, gateway pinned to one core, 3-epoch warm-up discarded).

| arm | n | commits | s.d. | rho (measured) | core | drops (samples) |
|---|---:|---:|---:|---:|---:|---:|
| `backlog` | 4 | 34 182 | 149 | 3.91 | 0.65 | 796 118 |
| `yield` | 4 | 32 200 | 357 | 6.39 | 0.69 | **0** |
| `fair` | 4 | 31 274 | 345 | 6.13 | 0.66 | **0** |
| `max_weight` | 4 | 31 042 | 268 | 4.06 | 0.65 | 1 044 229 |
| `greedy` | 4 | 29 134 | 266 | 4.29 | 0.63 | 1 121 194 |
| `adaptive` | 4 | 25 125 | 303 | 3.85 | 0.64 | 1 032 026 |
| `strict_priority` | 4 | 11 506 | 365 | 9.39 | 0.28 | 0 |
| `semantic` | 4 | 666 | 23 | 0.05 | 0.15 | 1 058 260 |

Standard deviations are about 1 % of the means, so the ordering is not noise.

## The pre-registered criterion is not met

B2-PREREG.md criterion (2) required `adaptive` to be within 5 % of `backlog` and at least 10 %
better than `yield`/`fair` when those branches separate by at least 15 %. The measured separation
is 28 % (34 182 against 26 884 at the same rate) and `adaptive` is 22 % *below* `yield` and 26 %
below `backlog`. On the post-hoc delivery ratio it also loses: `yield` and `fair` commit 32 200 and
31 274 batches while dropping nothing, against 25 125 and 1.03 M dropped samples for `adaptive`.

## Mechanism (measured, not inferred)

`rho` in this cell is 3.9 to 6.4, so the selector is in its backlog branch, and it protects egress
at the expense of ingest. But with a spool egress the ingest side is *not* the scarce resource:
per-batch ingest costs 0.09 ms against 0.37 ms for egress, so starving the T quota frees CPU that
the egress path cannot use (the E quota is already the binding constraint at core 0.65). The
consequence is the one visible in the drop column: starving T destroys data and buys no commits.

`yield` is the arm that gets both: no drops and the second-highest commit count.

## What this means for Path B

1. The claim "above `rho0 = 3` the backlog vector is the one that pays" is **not supported on this
   testbed** in the spool (acknowledgement-off-critical-path) configuration.
2. The selector's switching logic may still be correct as a *decision rule* ("under backlog pressure
   prefer egress"), but the objective it is switching to is the wrong one for this topology: the
   thing that actually costs is egress, and everyone already prioritises it.
3. Therefore B2 does **not** pass, and per the brief the selector claim is not made. B3 and B4 are
   conditional on B2 and are not started.

## What would have to be true for the claim to be testable

The regime where backlog weighting should pay is one where the **T quota is genuinely binding for
useful work** - i.e. acknowledgement on the critical path (each batch must be ingested *and*
acknowledged before the next is accepted), so that lost ingest is lost throughput rather than lost
data. That is exactly the configuration the earlier B1 work could not reach on this testbed, and it
is where the E9/Topology-2 path (real backend acknowledgements, spool disabled) becomes necessary
rather than optional.

## Status

* B0 PASS, B1 PASS, **B2 FAIL (interim, n = 4/10)**.
* The full n = 10 campaign was allowed to continue so the failure is recorded at the pre-registered
  sample size; no parameter was changed after these numbers were seen.
