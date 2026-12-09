# Gate 3 pre-registration — blind envelope test

The prediction rule below is written from *configuration only* (whether acknowledgements are in the
loop, and the batch size), never from a measured outcome of the cells being tested. The predictions
are hashed and committed before the first run; the outcomes are computed afterwards from the run
records and compared to the hash.

Provenance of the rule: Gate 1 (`B5-ENVELOPE-AUDIT.md`) found the sign of `yield - fair` follows
"acknowledgement in the loop" in 5 of 6 existing cells, and the calibration table in `B0-B1.md`
gives `rho` as a function of batch size. Both are prior information; neither is a result of the
cells below.

## Cells (fixed, all on the same x86 host, one core pinned, gzip-9 + HMAC/AES)

| cell | egress | batch | offered per sensor | other |
|---|---|---:|---:|---|
| C1 | spool | 256 | 100 | no credit window |
| C2 | spool | 4 096 | 30 | no credit window |
| C3 | ack in loop | 256 | 120 | `-inflight-max 512`, acksvc QoS 0, 8 workers |
| C4 | ack in loop | 256 | 40 | `-inflight-max 64`, acksvc QoS 1, 4 workers |

Arms: `yield`, `fair`, `greedy`, `backlog`. n = 10 runs per arm per cell, order randomised within
each block (seed fixed below), 3-epoch warm-up discarded, `-ce` set to the measured value of that
cell, ledger and spool deleted after every run.

## Hashed predictions

Rule, applied mechanically: *acknowledgement in the loop* -> `+`; spool with batch <= 1 024 -> `-`;
spool with batch >= 4 096 -> `0`; band for `0` is |delta| <= 1 % of `fair`.

| cell | predicted sign of `yield - fair` | predicted rank of `yield` (of 4) |
|---|---|---|
| C1 | `-` | 3 |
| C2 | `0` | 2 |
| C3 | `+` | 2 |
| C4 | `+` | 1 |

Secondary, also hashed: `yield` is predicted **never** to be the best arm in a spool cell (C1, C2),
because density order (`greedy`) or `backlog` dominates there.

## Success criteria (fixed)

1. **Primary:** the predicted sign is correct in at least **3 of 4 cells**.
2. **Secondary:** the predicted rank is within ±1 of the observed rank in at least 3 of 4 cells.
3. **Falsifier:** if the primary criterion fails, the envelope is *not* predictive and Path B ends
   as a characterisation (Path A), with no claim that the rule is validated.

## Statistics

Per cell: mean of 10 runs, bootstrap block CI over run order (block = one randomised block of four
arms), Holm correction across the four cells. Neutral band |delta| <= 1 % as above. All runs
reported; no exclusions, and any run that produces no CSV is reported as missing.

## What is explicitly not done

No parameter is changed after the first outcome is seen; no cell is added afterwards except with the
label *exploratory*; `-epasses` is not used; `rho0` is not touched (and the selector is not part of
this test at all, having been rejected in `REJECTED-SELECTOR.md`).
