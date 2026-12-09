# Gate 1 — envelope audit over the runs that already exist

Script: `validation/hil/envelope_audit.py`. Raw output: `validation/hil/data/envelope-audit.json`.
Every number below is computed from recorded counters; nothing is re-simulated and no run was
re-executed to obtain it.

Definitions used are the B0-repaired ones (see `docs/PATH-B/B0-B1.md`): `c_T = work_T / admitted`,
`c_E = work_E / egress_batches`, cumulative work taken from the last epoch, `rho = c_E / c_T`.
The two envelope legs are evaluated on the **allocated shares after caps and floors** (`f_T`,
`f_E`, `f_Q` from the epoch CSV), not on the raw weights:

```
balance  = (w_E / w_T) / (lambda_T / lambda_E)        satisfied when >= 1
headroom = f_T - c_T * lambda_T                        satisfied when >= 0
```

## A. Real allocation, spool cell B2/C-HIGH (n = 10 per arm, medians)

| arm | `f_T` | `f_E` | balance | share of epochs balance >= 1 | headroom | `served_T` | `served_E` | rho |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `adaptive` | 0.027 | 0.665 | 16.26 | 1.00 | -0.070 | 0.278 | 1.00 | 3.78 |
| `backlog` | 0.034 | 0.890 | 13.55 | 1.00 | -0.073 | 0.315 | 1.00 | 4.41 |
| `greedy` | 0.027 | 0.774 | 29.62 | 1.00 | -0.060 | 0.320 | 1.00 | 4.40 |
| `max_weight` | 0.029 | 0.811 | 20.51 | 1.00 | -0.065 | 0.309 | 1.00 | 4.27 |
| `fair` | 0.061 | 0.832 | 0.49 | 0.00 | -0.061 | 0.497 | 1.00 | 6.61 |
| `yield` | 0.064 | 0.860 | 0.51 | 0.00 | -0.072 | 0.456 | 1.00 | 5.89 |
| `strict_priority` | 0.061 | 0.296 | 0.08 | 0.00 | -0.016 | 0.794 | 1.00 | 9.57 |
| `semantic` | 0.324 | 0.021 | 0.23 | 0.00 | -0.475 | 0.397 | 1.00 | 0.06 |

Spool cell B2/C-VLOW (n = 10, rho ~ 1.2): every work-conserving arm sits at `f_T` 0.183 to 0.192,
`f_E` 0.493 to 0.503, balance 1.0 to 17.6, headroom -0.020 to -0.029, and all six deliver exactly
19 168 batches, so the cell has no discriminating power at all.

### What the legs read on the deployed allocator

1. **The balance leg is satisfied by exactly the arms that deliver the least to the T class.**
   `greedy` (29.6), `max_weight` (20.5), `adaptive` (16.3) and `backlog` (13.6) satisfy it in 100 %
   of epochs while serving 0.28 to 0.32 of T's demand; `yield` (0.51) and `fair` (0.49) violate it
   in every epoch and serve 0.46 to 0.50. On the real allocation the leg is **anti-correlated**
   with the quantity it exists to protect. It is not merely unidentified - evaluated on what the
   allocator actually did, it selects against the class it is meant to defend.
2. **The headroom leg never holds** (all medians negative, -0.016 to -0.475). B0 already showed the
   margin sits inside run-to-run noise; the audit confirms it is negative, not marginal, once the
   allocation instead of the requested weight is used. It must leave the claim.
3. Therefore neither leg, as measured, can carry a theorem about the deployed system.

## B. Does the envelope predict where the rule pays? (yield vs equal split)

| cell | ack in loop | core | rho | yield vs `fair` | yield's rank among arms |
|---|---|---:|---:|---:|---:|
| E4 real gzip | yes | 0.60 | - | **+21.7 %** | 6 / 7 |
| A4 CPU-bound (synthetic) | yes | 0.79 | - | **+8.1 %** | 2 / 7 |
| E6 spool CPU-bound | no | 0.68 | - | -1.5 % | 4 / 7 |
| B2 C-HIGH spool | no | 0.66 | 6.5 | +3.0 % | 7 / 8 |
| B2 C-VLOW spool | no | 0.71 | 1.2 | -0.0 % | 4 / 8 |
| B2-ACK w512 | yes | 0.66 | - | +3.2 % | 3 / 4 |
| B2-ACK w64 | yes | 0.36 | - | **+8.1 %** | 1 / 4 |

Three candidate conditions, scored on the sign of `yield - fair` (the envelope's own claim):

| envelope condition | signs correct |
|---|---|
| **as stated in the paper** (ack in loop **and** core 80-86 %) | **1 / 6** |
| acknowledgement in the loop only | **5 / 6** |
| core >= 0.80 only | 1 / 6 |

The paper's condition fails almost everywhere because the rule pays at core 0.60, 0.66, 0.79 and
even 0.36 - every single cell where the acknowledgement is in the loop - and the one cell it misses
(C-HIGH spool, +3.0 %) is a cell where the acknowledgement is *not* in the loop. **CPU saturation is
not the discriminating variable. Whether the acknowledgement sits in the loop is.**

## C. The uncomfortable half of the result

The rule beats equal split in the ack-in-loop cells, but it is **rarely the best arm**: rank 6/7 in
E4, 3/4 in w512, 2/7 in A4; it is best only in the hardest cell (w64, core 0.36, window binding
hard). In the spool cells it is last (C-HIGH, 7/8) or mid-field, and `greedy`/`backlog` dominate.

So the audit supports two statements and not a third:

* **Supported:** "the realised-yield rule beats equal split when acknowledgements are in the loop",
  5 of 6 cells, and the sign is stable.
* **Supported:** "when egress is spooled and the acknowledgement is off the critical path, the rule
  does not pay and density order wins" - consistent with the paper's own `tab:envelope` row.
* **Not supported:** anything implying the rule is the best choice in its winning regime, or that a
  CPU-saturation threshold governs where it pays.

## Gate 1 verdict

**PASS for a re-specified envelope; FAIL for the envelope as written.** The measured map is
consistent (5/6 sign agreement under one counter-visible condition), so a blind test is
justifiable - but the condition must be restated as *acknowledgement in the loop*, and the balance
and headroom legs must be dropped from any claim about the deployed system.
