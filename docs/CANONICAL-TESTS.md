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
| E9 topology (persist vs rate, old backend) | Q1/Q2 | laptop → Jetson → old full backend | **Done on paper stack** — rerun at 40/120/240 batch/s persisted 100% of egressed batches (`PATH-B/EVIDENCE.md` §8) |
| Floors A/B (ACK cell, n=6) | Q1 | Jetson gateway old vs new binary | **Bounded inconclusive.** Benefit needs a starvation-regime cell (new design) |
| Paper-stack flow (1030/1030, 4096-sample) | Q1/Q2 | laptop → Jetson → HomeServer paper backend | **Done** (smoke/deployment record) |
| R1–R4 separation/efficiency/spool/shift cells | Q1/Q2 | Jetson / all-local → `cloud3-paper` (`iot_paper`) | **Done** (`PATH-B/EVIDENCE.md` §12–§16; all CIs vs EEVDF/WF²Q/fair include 0) |
| `hwlike` simulator fidelity preset + §15.3 jitter | Q1/Q2 | schedsim `-mode hwlike` (seeds 7–9) | **Done** (`12/12` exact tie, $\tilde X=0.6569$, matching hardware null; `Noise` defaults to 0) |

## Rerun policy going forward

- Simulator and stand-in results are rerun only when the *gateway policy
  code* changes; then the q1 gate mode (above) is the regression suite.
- Backend-dependent claims are rerun when the *backend* changes — currently
  only the E9 sweep above.
- Pre-registered sessions (B6, E8) are never rerun under the same name; a
  follow-up is a new pre-registration (e.g. B2-load spool cell).
- Frozen Phase A (`4fcf644`) is never rerun; its `measurements/` archive was
  trimmed from the worktree to figure/trace inputs only (full archive in Git
  history at `4fcf644`); new results live in `docs/PATH-B/EVIDENCE.md`.


## Appendix — superseded records (merged gist; originals in Git history)

### E8 blind feasibility (round 3, fail — superseded as a test by B6)

Pre-registered before runs: E6 spool config, 11 policy vectors × 6 interleaved
randomised reps, 55 s runs, prediction rule computed per run from measured
weights/rates (balance + headroom legs), near-ceiling = within 7% of session
max. Data: `validation/hil/data/e8-blind.jsonl` (66 runs).

Result: **predictive validity not established.** Session max 2,406 commits
(single-run extreme); no vector's mean inside the 7% band (best `adaptive`
Q-off 1,972; realised yield 1,105). Headroom leg not identifiable from recorded
quantities (trivially satisfied or violated depending on demand definition).
Only stable effects are exclusion effects: coalescing vectors −80%, fixed
priority −60%. Recorded as a documented failed attempt to promote the
diagnostic to a predictor.

### E9 topology on the old full backend (superseded by paper-stack sweep)

Laptop loadgen (4 sensors × 256 samples) → Jetson broker/gateway (1 core) →
old HomeServer backend: persist ratio 1.000 at 8 and 16 batch/s/sensor
(203,776 / 408,576 samples), 0.405 at 32/s (331,520 of 818,176); saturation
64–128 batch/s. Two old-stack facts: silent rejection above the then-default
1000-sample validator cap, and `acked=0` (ACK path not subscribed). Both are
fixed on the trimmed paper stack — see `PATH-B/EVIDENCE.md` §8 for the rerun.
Data: `validation/hil/data/e9-topology.jsonl`.

### R1 mechanism grid (CPU-bound spool, reviewer R1-3)

65,536-sample batches, gzip9+HMAC/AES, 1 core (81–86%), spool, 55 s runs,
randomised order, n=10/arm (8 for later mechanisms); data
`validation/hil/data/e6-spool-cpubound.jsonl` + `e6b-mechanisms.jsonl`.

| mechanism | n | commits | Δ vs equal | t |
|---|---:|---:|---:|---:|
| greedy (LPT order) | 10 | 1,952 | +55.8% | 3.4 |
| backlog (demand-proportional) | 8 | 1,792 | +42.9% | 3.5 |
| max-weight backlog | 10 | 1,662 | +32.6% | 2.0 |
| equal weights | 10 | 1,253 | — | — |
| realised yield | 10 | 1,235 | −1.5% | −0.1 |
| regime-aware selector | 10 | 1,185 | −5.4% | −0.3 |
| earliest deadline | 10 | 1,031 | −17.7% | −1.1 |
| fixed priority | 10 | 511 | −59.2% | −4.7 |
| semantic coalescing | 8 | 232 | −81.5% | −7.8 |
