# Floors starvation + full-load spool cells — result

Pre-registration: `FLOORS-SPOOL-CELLS-PREREG.md` (written before both runs).
Data: `validation/hil/data/spool-full.jsonl`,
`validation/hil/data/starvation-ab.jsonl`.

## Cell F — full-load spool (32 sensors, batch 4096, rate 30/s, spool)

Prediction was: greedy beats yield by ≥10% mean commits; yield vs fair
within ±10%. **Prediction refuted.** Admitted load identical in every run
(17,248 batches); commits vary wildly run-to-run (shared laptop CPU:
32 loadgens + gzip/HMAC gateway):

| arm | commits by rep | mean |
|---|---|---:|
| yield | 9387, 11353, 4237 | 8326 |
| fair | 2460, 11010, 12518 | 8663 |
| greedy | 7455, 8418, 9257 | 8377 |
| backlog | 11912, 5503, 5876 | 7764 |

Greedy−yield = +0.6% (needed ≥10%); yield−fair = −3.9% (inside ±10%).
At this harness the run-to-run variance (CV ≈ 35%) swamps any arm effect:
the spool commits metric under shared-CPU loadgen contention cannot
resolve the ordering. The B2 spool separation (32,828 vs 25,670) was
measured under its own registered harness; this cell neither confirms
nor refutes it, and the envelope's spool side remains exactly what B2
measured — no new claim is made from this cell.

**Correction discovered during the Q1 system review (fixed in source):**
in spool mode the gateway incremented `committed` but never `earned[T/E]`,
so the snapshot fed to the realised-yield weights stayed at earned = 0 and
the spool `yield` arm actually ran prior-density weights throughout
(B2, B6 spool cells, E6 and this cell). ACK-mode cells are unaffected
(earned increments in the ACK handler). The spool `yield` numbers in
those records must be read as prior-density results.

**Fixed-binary spool rerun** (`SPOOL-RERUN-PREREG.md`, Jetson gateway,
32 loadgen sensors, n=10/arm): manipulation check passes (yield arm
earned_T > 0 in 10/10 runs). Means: backlog 1654, yield 1598, fair 1498,
greedy 1456 commits; every paired CI includes zero (yield−greedy +142,
95% CI [−496,+780]). The registered prediction (greedy ≥ yield +10% with
CI > 0) is again not supported — and not refuted in yield's favour either:
at this harness the arms are indistinguishable, so the spool side of the
envelope remains exactly what B2 measured under its own harness.

## Cell S — floors starvation (Jetson, ACK in loop, batch 4096, 120/s)

Prediction was: `floors_on` reduces the maximum run of zero-`f_E` epochs
without losing >10% egress. **Not supported.** n=3 per arm, alternating:

| arm | max zero-f_E run by rep | egress batches mean |
|---|---|---:|
| floors_off (pre-floors arm64, md5 `1a9d1dc6…`) | 4, 4, 4 | 627 |
| floors_on (current arm64, md5 `8d5b2174…`) | 5, 4, 4 | 681 |

E service never lapses beyond 4 epochs even with floors off, so the
starvation insurance (trigger at 5) essentially never fires in this cell;
the cell as configured does not create the starvation it was meant to
measure. Egress is +8% on for floors_on, inside run-to-run noise at n=3.
First off-arm attempt failed on a harness error (x86 binary on arm64,
recorded in the JSONL) and was rerun with a correctly built pre-floors
arm64 binary from commit `b046368`. Conclusion unchanged from the C4 A/B:
no floors benefit is demonstrated; floors stay in the binary (wired,
unit-tested allocator) but the paper must not claim a measured benefit.
