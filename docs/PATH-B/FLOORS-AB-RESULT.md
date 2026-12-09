# Floors A/B on the real gateway (C4 config, n=6 per arm)

Harness: `validation/hil/floors_ab.sh`; data:
`validation/hil/data/floors-ab.jsonl`. Arms alternate order per rep.
`floors_off` = pre-floors binary `/tmp/gw-x86` (`WUrgent`/`Starv` = 0);
`floors_on` = current source `/tmp/gw-floors` (deadline floors +
starvation insurance wired, commit `0ffd1fd` lineage). Policy `yield`,
ACK in loop (acksvc QoS1 ×4), batch 256, rate 40/s, credit window 64 —
the B6 C4 configuration.

| rep | floors_off commits | floors_on commits |
|---|---:|---:|
| 1 | 4809 | 3762 |
| 2 | 232 (collapsed run, see below) | 4315 |
| 3 | 4136 | 4548 |
| 4 | 4344 | 4319 |
| 5 | 4554 | 4228 |
| 6 | 4049 | 4290 |

Means: on = 4244 (n=6, range 3762–4548); off = 3687 including the collapsed
rep 2, 4378 excluding it (n=5). Paired by rep: on wins reps 2, 3, 6; off
wins reps 1, 5 (rep 4 is a 25-sample tie).

## Honest conclusion

- **Inconclusive on throughput.** Excluding the collapsed run the two
  binaries differ by ~3% in committed batches — inside run-to-run noise at
  n=6. There is no evidence floors hurt throughput in this cell, and none
  that they help it.
- Rep 2 `floors_off` admitted only 232 samples total (log ends
  `committed=232 pending=0 inflight=0`): the run never received the load
  (startup/broker race), so it is a harness failure, not an allocation
  outcome. It is kept in the record; the excluding-collapse mean is a
  sensitivity, not a deletion.
- This cell does not measure what floors are for: no per-class starvation
  or deadline-miss outcome was recorded. A floors claim needs a cell where
  a class actually starves without insurance (longer horizon, skewed
  demand) plus those outcomes — that remains future work.
- Paper wording allowed: "deadline floors and starvation insurance are
  wired in the current gateway binary; an A/B run in the ACK cell is
  inconclusive on throughput (n=6) and no floors benefit is claimed yet."
