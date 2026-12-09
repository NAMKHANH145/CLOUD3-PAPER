# H1 hardware baseline confrontation — result (56/56 runs)

Pre-registration: `H1-HARDWARE-PREREG.md` (written before runs). Data:
`validation/hil/data/h1-boards.jsonl` (DB-delta per run, bracketed
`processed_messages` counts for `gw-test`). Setup: 3 real ESP32 boards →
Jetson broker → Jetson gateway (1 core, real gzip+HMAC) → HomeServer paper
backend. Arms: yield, fair, backlog (demand-proportional), greedy, dpp,
wf2q, eevdf — same binary, weight rule only. First pass dropped
yield/backlog/dpp reps 2–4 through a rotation bug in the runner script;
the 12 missing runs were rerun and are flagged in the JSONL.

## Scarce cell (window 64) — primary criterion FAILS

| arm | mean DB delta/run |
|---|---:|
| eevdf | 342.8 |
| wf2q | 340.8 |
| **yield** | **338.0** |
| fair | 335.8 |
| backlog | 326.8 |
| dpp | 325.0 |
| greedy | 319.8 |

Yield vs best baseline (EEVDF): **−1.4%** (preregistered pass needed ≥+5%
with paired 95% CI lower bound > 0). Yield−fair +0.7% (CI [−12,+17]),
yield−EEVDF CI [−29,+20], yield−WF²Q CI [−22,+17] — every paired CI
includes zero. **Not separated on hardware in the scarce cell.**

## ACK-bound cell (window 512) — non-inferiority holds

Yield 345.0 vs best baseline fair 342.5 (**+0.7%**, within the preregistered
2% non-inferiority bound and above fair in mean). Only yield−DPP excludes
zero (+11.1%, CI [+15,+54], 4/4 reps). All other CIs include zero.

## Verdict against the frozen criteria

- Scarce (primary): **FAIL** — yield does not beat the best baseline by
  ≥5% with CI > 0; point estimates favour EEVDF/WF²Q.
- ACK-bound: **PASS** on its (weaker) criteria.
- Per the pre-registration's interpretation rule, the IoT-J novelty claim
  is withdrawn to the simulation regime: on hardware, realised-yield ties
  the fair-queueing family (fair/WF²Q/EEVDF) within noise in both cells.
  The manuscript states this outcome; no further baseline tuning follows.
