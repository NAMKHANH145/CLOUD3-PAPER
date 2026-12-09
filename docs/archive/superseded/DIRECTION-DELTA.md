# Direction delta: old proposal vs the current manuscript

The old (Vietnamese) proposal was titled *Backlog-Aware CPU Scheduling with an Operating Envelope
for Resource-Constrained IoT Gateways* and ordered its contributions as: (1) a self-adjusting CPU
scheduler driven by realised utility, (2) an operating envelope saying when to enable it. The
current manuscript orders them the other way and demotes the scheduler. This file records the
mapping so the change is deliberate and auditable.

## Resolved today (delta #1: competing framings)

Every place that still ranked the scheduler first has been rewritten so that one framing holds:
**the paper is a characterisation of when a weight vector can change delivered utility; the
mechanism is an instance of a feasible rule, not a validated algorithm.**

| location | before | now |
|---|---|---|
| Introduction, research questions | "First, does class-aware allocation beat a fair baseline" | "For which offered load can a per-epoch weight vector change delivered utility at all?" — mechanism follows as a consequence |
| Introduction, contribution sentence | (already characterisation) | unchanged, now consistent with the questions above |
| Conclusion | interleaved: characterisation, then 20.20 / 16.94 / 7.58 as gains | one block: the region and its diagnostic; one block: the rule as a design rule with the regime-dependent evidence; the three numbers explicitly labelled as answering different questions and not additive |
| Related-work scope table | "realised yield — latest" | "feasibility diagnostic" |
| Cover letter | (already "stability-region result, not a winning rule") | unchanged |

The numbers themselves did not move: 20.20 (calibration grid), 1.71 (out-of-sample against the
strongest baseline), 27 % / 56 % (regime-dependent hardware rounds).

## Not changed (delta #2: semantic coalescing)

The semantic mechanism stays demoted. It passed on 8 of 11 registered traces (not the registered
9), its incremental contribution on top of realised yield is close to zero at scale, and on
hardware coalescing history streams is data loss (−17 % to −70 % of committed samples). Keeping it
as a secondary claim would require a firmware that emits a versioned latest stream, which does not
exist yet.

## Left optional (delta #3: validating the selector)

To restore the old ordering honestly, three pieces of evidence would be needed and none exists:
a real-work crossing of $\rho_0$ (measured $\rho$ is 0.62–1.20), an online detector that passes a
pre-registered gate (the registered classifier matched 3/11 traces, 2/32 configurations, 7/16
scale cases; the blind session in `docs/E8-RESULT.md` failed as well), and a latest-stream
firmware. Until then the selector stays a design rule and the envelope stays descriptive.
