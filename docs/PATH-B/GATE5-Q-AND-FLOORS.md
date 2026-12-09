# Gate 5 audit — Q quota and the deadline floors in the deployed binary

> **Superseding note (2026-12-10):** the floors half of this audit describes the
> pre-fix binary. The current gateway wires urgent-demand/starvation inputs
> (with a `-floors` toggle and CSV observability columns); A/B and starvation
> cells measured no benefit at the loads run, so no floors claim is made.
> The Q half stands with one scoping correction from the system re-review:
> the Q budget only bites under `-wc`; in most recorded cells Q ran at the
> registered rate regardless of allocation.

Read from the shipped code, not from the proposal text. Two questions were asked: is the Q class
actually quota-enforced, and are the deadline floors and starvation insurance actually wired in the
binary the experiments ran?

## 1. Q is quota-enforced, but it is a registered load, not node traffic

`cmd/gatewayingest/main.go`:

* the allocator returns `alloc.F[2]` for Q and the epoch budget is
  `budget += qShare - reserveQ` (lines 860-880), so Q is served at most at its computed share and
  its unused share is released to egress;
* a query that misses its registered deadline is counted separately (`qAnswered`, `qLate`, with
  `-q-deadline`, default 200 ms), so "late" is measured rather than assumed.

So the quota is real. What is *not* real is the traffic: Q is generated inside the gateway by the
harness at `-q-rate` and registered with a deadline. Node hardware never issues queries in these
papers' experiments. The manuscript must therefore say "a registered query load of R queries/s with
a 200 ms deadline", never "query traffic from the nodes". Section VII of the paper already contains
the sentence "It is NOT node hardware traffic; the runbook says so", which is the right wording; the
abstract and `tab:envelope` must not contradict it.

## 2. The deadline floors and the starvation insurance are NOT wired in the binary

`schedsim.AllocInput` has two fields that carry them:

```go
WUrgent [3]float64 // core·s per epoch that will certainly miss if not served now
Starv   [3]int     // consecutive epochs with zero service
```

The simulator fills both (`internal/schedsim/policy.go:623`). The deployed gateway does not:

```go
in := schedsim.AllocInput{
    W: [3]float64{wT, wE, wQ}, POpt: P, TEpoch: (*epoch).Seconds(),
    Weights: weights,
    Eps:     0.02, SMax: 5,
}
```

`WUrgent` and `Starv` are left at their zero values, so in the binary that produced every hardware
number in the paper:

* the deadline floor step never fires (zero urgent demand), and
* the starvation insurance never fires (no class ever has a non-zero starvation streak).

Two consequences, both of which must be stated rather than hidden:

1. Any sentence claiming "deadline floors + starvation insurance" as a property *of the measured
   system* is false. They are properties of the simulator model only.
2. The measured comparison is between weight vectors **without** the floors, which is a cleaner
   comparison in one sense (no floor confound) and a different algorithm in another (a strictly
   weaker feasibility guard than the proposal describes).

## What has to happen (after the blind test finishes, so the running binary is not replaced)

1. Wire them for real: classify a batch as urgent when its class deadline is within one epoch of
   expiry, and count consecutive zero-service epochs per class. Both are O(1) in the epoch loop and
   need no new state beyond two small arrays.
2. Re-run one cell with floors active and one without, and report the difference. If the floors do
   not change the ordering, the paper may keep the claim and cite the measurement; if they do, every
   hardware number must be regenerated.
3. Until step 2 is done, the paper states the floors as a model feature that is inactive in the
   deployed build.

## Status

* Q quota: **PASS** (enforced), with a labelling requirement (registered load, not node traffic).
* Deadline floors / starvation insurance: **FAIL** in the deployed binary - claimed but not wired.
