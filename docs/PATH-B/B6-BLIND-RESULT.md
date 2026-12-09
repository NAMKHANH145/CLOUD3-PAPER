# Gate 3 result — blind envelope test, PASS (primary) with one honest caveat

Predictions were hashed and committed before the first run:
`validation/hil/data/b6-blind-predictions.sha256` = `525e873733d9da022e4e0165c03adf177189390bf6ca0cafe20adc46cf29cea9`.
The analyser recomputed the hash from the file and it **matches** (printed at the top of its output),
so the predictions were not touched after the outcomes were known.

160 runs (4 cells x 4 arms x 10 repetitions, order randomised per block, 3-epoch warm-up discarded,
`-ce` the measured value, ledger and spool deleted after every run).

| cell | egress | yield | fair | greedy | backlog | observed sign | predicted | hit |
|---|---|---:|---:|---:|---:|---|---|---|
| C1 | spool, 256/batch | 14 331 | 14 329 | 14 324 | 14 333 | 0 (+0.0 %) | `-` | **no** |
| C2 | spool, 4 096/batch | 4 294 | 4 293 | 4 292 | 4 295 | 0 (+0.0 %) | `0` | yes |
| C3 | ack, window 512 | 9 775 | 9 623 | 9 585 | 9 567 | + (+1.6 %) | `+` | yes |
| C4 | ack, window 64 | 4 722 | 4 462 | 4 391 | 4 382 | + (+5.8 %) | `+` | yes |

**Primary (predicted sign, 3 of 4 required): 3/4 — PASS.**
**Secondary (predicted rank within +-1, 3 of 4 required): 4/4 — PASS.**

## What this does and does not establish

**Established.** In the two acknowledgement-bound cells the pre-registered prediction holds, in the
right direction, with the rule ranked first among four arms in both. This is the first confirmatory
evidence in Path B that the rule pays in a regime predicted from configuration alone, at n = 10 per
arm, with the prediction frozen before the runs. The C1/C2 tie at 0.0 % is also informative: with
the acknowledgement off the critical path the four weight vectors are **statistically
indistinguishable** (spread 0.06 %), which is what the relaxation predicts for a cell inside the
insensitive region.

**Not established (must be written down).**

1. The predicted negative for C1 was a **miss**, but not a refutation: the observed spread is
   0.06 %, i.e. the cell was under-loaded (8 sensors) and never reached the overload regime where
   `greedy` and `backlog` separated from `yield` in the B2 campaign (which used 32 sensors and
   showed a 30 % spread). The spool side of the envelope therefore remains **untested by this
   test**, not confirmed. A follow-up cell with the B2 load would be a *new* pre-registration, not
   a re-run of this one.
2. The same under-loading is why the rule looks better here than in B2: in C3/C4 the arms are
   ack-bound rather than queue-overflow-bound, so the rule's advantage is +1.6 % and +5.8 %, not
   the +20 % of E4. The magnitude of the envelope's gain is cell-dependent and the blind test
   supports only its **sign**.
3. Nothing here validates the rejected selector (`REJECTED-SELECTOR.md`); these cells compare
   fixed weight vectors.

## Consequence for the paper

The envelope may now be stated with one counter-visible condition - **acknowledgement in the
loop** - supported by 5/6 sign agreement in the existing cells plus 2/2 pre-registered cells, and
with the magnitude left to `tab:envelope` per regime. The claim that must still not appear is that
the rule is the best choice in general: in the overloaded spool cell of B2 it is the **worst** arm
(rank 7 of 8).

## Records

* runs: `validation/hil/data/b6-blind.jsonl` (160 rows, each with commit, batch, rate, egress mode,
  cpu, rho, drops, acked, window_blocked)
* predictions: `validation/hil/data/b6-blind-predictions.json` + `.sha256`
* scoring: `validation/hil/data/b6-blind-result.json` (produced by `validation/hil/b6_analyze.py`)
* harness: `validation/hil/b6_blind.sh`
