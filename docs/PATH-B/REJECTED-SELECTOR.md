# Rejected variant — the `rho > 3` selector

Status: **rejected**. Kept in the record so it is never re-proposed as a result, and so the paper
and any reply to reviewers state plainly that it was tried and failed.

## What it was

A rule that switched the weight vector at a fixed threshold `rho0 = 3`: below it, the realised-yield
weights (the paper's rule); at or above it, the backlog weights, on the argument that once egress
cost per batch dominates ingest cost the egress side must be protected.

Implementation: `-policy adaptive` in `cmd/gatewayingest`, weights recomputed per epoch from
measured yields, switch on the measured `rho`.

## What it measured, in three independent configurations

| configuration | binding constraint | best arm | `adaptive` | shortfall | source |
|---|---|---|---:|---:|---:|
| spool egress, no credit window | egress quota, core 0.65 | `yield` 32 828 | 25 670 | **-22 %** | `B2-RESULT.md` |
| credit window 64, ack QoS 1 | ack round trip, core 0.36 | `yield` 4 169 | 3 473 | **-17 %** | `B2ACK-RESULT.md` |
| credit window 512, ack QoS 0 | window + core, CPU 0.56-0.73 | `yield` 8 755 | 7 432 | **-15 %** | `B2ACK-RESULT.md` |

In all three the sign is the same and the magnitude is far outside the run-to-run spread (s.d. about
1 % of the mean). The selector also drops 0.9 to 1.0 M samples per spool run while the arms it
abandons drop none.

## Why it failed (measured mechanism, not opinion)

With a spool, or with a credit window that is not yet exhausted, the telemetry quota is not the
scarce resource: ingest costs 0.09 ms per batch against 0.37 ms for egress, so reserving egress by
starving ingest frees CPU that the egress quota cannot use. The result is lost data with no gain in
committed batches. The branch the selector switches to is the worse branch on this gateway.

## What must not happen next

* no retuning of `rho0` (3 was pre-registered and stays);
* no redefinition of `rho` or of the headroom leg after seeing these numbers;
* no rescue by switching the metric (the post-hoc delivery ratio in `B2-PREREG-AMENDMENT-3.md` gives
  the same ordering);
* no rescue by `-epasses`, which is excluded from confirmatory runs.

## What replaced it

Nothing, in the algorithm. The envelope is re-specified with the condition that survives the audit
(**acknowledgement in the loop**, 5/6 sign agreement) and the rule is presented as one feasible
instance of density ordering rather than as a validated scheduler. See
`B5-ENVELOPE-AUDIT.md` and `PROPOSAL-ENVELOPE-PROPOSITION.md`.

## Consequences already applied to the claims

* No sentence in the paper, abstract or cover letter may state that the selector was validated.
* `tab:envelope` may keep the selector only as a measured row with its negative result.
* Any future submission that revives a switching rule needs a new pre-registration and cannot cite
  this one.
