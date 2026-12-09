# B2-ACK pre-registration — acknowledgement on the critical path (new mechanism, new gate)

B2 failed because with a spool the ingest quota is never the scarce resource: starving it destroys
data and buys no commits (docs/PATH-B/B2-RESULT.md). The mechanism that makes ingest scarce is a
**credit window** on outstanding unacknowledged batches, which this gateway did not have. It now
does: `-inflight-max N` refuses further egress grants once N batches are in flight, so an
unresponsive or slow backend applies backpressure through `pending`, which is the quantity the
weighted allocator is supposed to trade against.

This document fixes the design before the first comparison run. It is a **new gate**, reported
separately from B2; no B2 number is reused.

## Mechanism under test (one change, no tuning)

`-inflight-max 64`, spool disabled (`-spool` empty), acknowledgement via `cmd/acksvc` on QoS 1 with
4 publisher workers (a local stand-in for the backend; the real Postgres backend is used later in
B4 and is labelled separately). Verified in a pilot: `acked` 204, `inflight` held at exactly 64,
`window_blocked` 30 epochs out of 34, `pending` 232, drops 0.

## Cell (fixed)

* 4 TLS brokers (ports 8883-8886), 2 sensors each, 256-sample batches, gzip-9 + HMAC/AES,
  gateway pinned to one core, `-ce 0.0004`, 3-epoch warm-up discarded.
* Offered rate fixed at 40 batches/s per sensor (8 sensors), which is the rate at which the pilot
  showed the window binding and the core loaded.

## Arms (fixed)

`adaptive`, `yield`, `backlog`, `fair`. The controls that discard data by design (`semantic`) and
that starve classes outright (`strict_priority`) are excluded here because with an ACK-bound
pipeline the interesting comparison is between the two branches and the two policy arms.

## Design

n = 3 runs per arm, interleaved, order randomised per block, seeds fixed. This is a **pilot sample
size**: its purpose is to decide whether the ACK-bound configuration produces policy separation at
all. If it does not, the campaign is not scaled up and the negative result is recorded.

## Pre-registered criteria (pilot)

1. The cell must be ACK-bound and core-loaded: median `window_blocked` > 0 and gateway CPU between
   0.60 and 0.95 of one core in at least 3 of 4 arms.
2. Separation: the range between the best and worst of the four arms must exceed 10 % of the median
   for the comparison to be meaningful. If the range is under 10 %, the configuration does not
   discriminate and B2-ACK is recorded as **inconclusive by construction**, not as a selector win.
3. Conditional on separation, `adaptive` must be within 5 % of the better of its two branches.

## What will not happen

No `rho0` change, no re-weighting, no per-arm rate change, no `-epasses`, no dropping of runs. The
`-ce` value stays the measured one; the ledger and spool are deleted after every run.
