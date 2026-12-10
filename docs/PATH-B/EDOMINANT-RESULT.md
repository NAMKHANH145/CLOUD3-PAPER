# E-dominant hardware cell — result (75/75 runs, pre-registered)

Pre-registration: `EDOMINANT-PREREG.md`. Data:
`validation/hil/data/edominant.jsonl` — **provenance warning (2026-12-10):**
this file was overwritten by the aborted v2 attempt (script truncates at
launch). It now holds 14 rows from that abort, not the 75-run record
analysed below. The numbers in this document are the ones computed at run
time from the complete dataset; they cannot be recomputed from the current
JSONL. See `EDOMINANT2-PROVENANCE.md`. Setup: Jetson gateway (measured
`wE` from EWMA egress cost), 4 loadgen sensors × 60 batch/s × 1024 samples,
`-q-rate 400`, window 512, gzip+HMAC egress, real Postgres backend,
DB-delta primary metric, 15 paired blocks × 5 arms.

## Manipulation checks

- Total gateway CPU 0.64–0.84 core by arm (saturated-ish ✓).
- Window-blocked epochs occur in every run (manipulation target was
  <10% of epochs; the credit window still binds intermittently at this
  load — reported, not hidden).
- Pilot runs (unregistered, rate 40 and 60) had shown yield +13–15% vs
  EEVDF; the registered 15-block run reverses that signal (below), so the
  pilots are recorded as exploratory single-run noise.

## Primary outcome (frozen criteria)

| arm | mean DB delta/run |
|---|---:|
| eevdf | 1200.8 |
| wf2q | 1188.5 |
| greedy | 1167.1 |
| fair | 1142.7 |
| **yield** | **1121.9** |

Yield vs best baseline (EEVDF): **−6.6%**, paired 95% CI [−175,+17].
Yield vs WF²Q −5.6% [−177,+44], vs fair −1.8% [−170,+128], vs greedy
−3.9% [−174,+83]. Every interval includes zero; W/L vs EEVDF 7/8.

**Verdict: primary criterion FAILS.** In the E-dominant hardware regime
built to favour the yield signal, realised-yield does not separate from
the fair-queueing family — point estimates favour EEVDF/WF²Q. Together
with the H1 scarce fail, the lag attempt, and the simulator ties, the
weight-rule family does not separate on measured hardware in any cell.
The manuscript states this outcome; no further weight variants are tried.
