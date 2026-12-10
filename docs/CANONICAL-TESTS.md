# Canonical tests — what must rerun, what must not, and why

The paper asks two questions: **(Q1)** does the scheduler improve service?
**(Q2)** when does it pay, tie, or lose (the operating envelope)? Every
recorded test maps to one of them. "Rerun everything" is neither possible
(pre-registered/frozen records would be destroyed) nor necessary (a backend
trim cannot change simulator-owned or spool/stand-in outcomes). The matrix
below is the whole suite; anything not listed here is harness or history.

| Test | Q | Environment | Verdict |
|---|---|---|---|
| 36-instance calibration grid `+0,2020` | Q1 | schedsim (frozen `4fcf644`) | **Keep frozen.** In-sample by construction; rerunning adds nothing |
| Holdout scale grid `+0,0171`, strict fail | Q1 | schedsim holdout | **Keep frozen.** Pre-registered; strict failure is part of the claim |
| 11 real traces (semantic 11/11, backlog 8/11) | Q1/Q2 | schedsim on ESP32 traces | **Keep.** Trace inputs unchanged |
| Batsim matrix (5×5, directional) | Q1/Q2 | Batsim/SimGrid | **Keep.** Independent simulator; backend trim cannot affect it |
| Board mechanism rounds `+0,1027` scarce / nominal fail | Q1/Q2 | Jetson + ESP32, acksvc/spool | **Keep.** Gateway-side mechanism; backend not in the loop |
| E4 x86 real gzip `+21,7%` | Q2 | x86 + acksvc stand-in | **Keep.** Ranking transfer measured; stand-in ACK is the condition under test |
| E5 rho sweep, E6 spool, E7 Jetson negative control | Q2 | hardware / spool | **Keep.** Envelope boundaries; spool has no backend |
| E8 blind feasibility (fail) | Q2 | hardware | **Keep as negative.** Superseded as a test by B6, still true as a record |
| B1/B2/B2-ACK (selector −22%/−15%) | Q2 | spool + ACK pilot | **Keep with caveat.** Selector rejection stands (also vs backlog); pre-fix spool `yield` arms ran prior-density weights (earned bug, fixed) — spool yield numbers must be relabelled |
| B6 blind envelope (sign 3/4, rank 4/4) | Q2 | hardware, acksvc + spool | **Keep scored.** Predictions hashed before runs; rerunning voids it |
| Q1 baselines on gate workloads (seeds 7–9) | Q1 | schedsim `eval -mode q1` | **Reproduced on current HEAD** — identical deltas; CSVs in `validation/q1-gate/` |
| E9 topology (persist vs rate, old backend) | Q1/Q2 | laptop → Jetson → old full backend | **Rerun on paper stack** — the only backend-dependent claim; numbers move to `PATH-B/PAPER-STACK-RESULT.md` |
| Floors A/B (ACK cell, n=6) | Q1 | Jetson gateway old vs new binary | **Bounded inconclusive.** Benefit needs a starvation-regime cell (new design) |
| Paper-stack flow (1030/1030, 4096-sample) | Q1/Q2 | laptop → Jetson → HomeServer paper backend | **Done** (smoke/deployment record) |

## Rerun policy going forward

- Simulator and stand-in results are rerun only when the *gateway policy
  code* changes; then the q1 gate mode (above) is the regression suite.
- Backend-dependent claims are rerun when the *backend* changes — currently
  only the E9 sweep above.
- Pre-registered sessions (B6, E8) are never rerun under the same name; a
  follow-up is a new pre-registration (e.g. B2-load spool cell).
- Frozen Phase A (`4fcf644`) is never rerun; its `measurements/` archive was
  trimmed from the worktree to figure/trace inputs only (full archive in Git
  history at `4fcf644`),
  new results live in `docs/PATH-B/` records with their own commits.
