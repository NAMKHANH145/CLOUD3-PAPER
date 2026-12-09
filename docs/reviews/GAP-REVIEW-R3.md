# Review round 3 vs the tree — what is fixed, what is open

Review read: `4c40aa4`. Current tree: `657e145` + the E6/E7/grid commits after it. Status of every
major comment from that review against the current files.

| # | Reviewer's point | Status | Where |
|---|---|---|---|
| M1 | Two conflicting primary contributions | **fixed** | Intro now reads "primary contribution is a characterisation" (`§I`); Related-work row is "feasibility diagnostic"; the duplicated "Summary of contributions" after the Conclusion was removed (its 153 words moved nowhere, the list of 41 policies sits in Data Availability). |
| M2 | Proposition 2 false without assumptions | **fixed** | The proposition now carries (A1)–(A4), states "independent of w exactly when the allocation satisfies **both**" and no longer claims unconditional invariance; the fluid-relaxation status is explicit. |
| M3 | Feasibility test is post-hoc, not predictive | **tested (E8) and still exclusion-only** | "predicts" is gone from the result statements; the check is "retrospective", "a diagnostic for exclusion", and does not rank the vectors that pass. A blind/pre-registered predictive test is **not** done (see Open). |
| M4 | One name, three formulas | **fixed in code and text** | `gatewayingest` now uses `schedsim.CanonicalWeights` on per-epoch offered rates (`lamT` delta, `lamE = ingest`, no cost squared); `sched.py` uses online arrival counters and defines `c_q`; `ALGORITHM-SPEC.md` matches. |
| M5 | ρ₀ = 3 unvalidated; "both sides" wording | **mostly fixed** | The threshold is called a-priori with the upper branch unvalidated everywhere; the "both sides of it" sentence is gone; the 131 072-sample E5 cell is labelled exploratory in the calibration notes. |
| M6 | Headline 27 % is synthetic stress | **fixed** | The abstract now says "synthetic stress transform … since no real transform reaches that cost at a usable rate on these boards"; E4 is described as a stand-in acknowledgement service and a ranking transfer. |
| M7 | Statistics not confirmatory | **open (partly)** | E6/E7/grid use randomised order, run-level units and pre-registered warm-up; the older MA/A4 rounds remain n = 6 with session variation. A mixed model over sessions is not run. |
| M8 | Batsim called a validation without error metric | **fixed (wording)** | The Batsim paragraph now states: sanity check, not validation; no uplink cost model, byte-budget egress, sustained-overload sign disagreement, degenerate ρ-crossing family, no calibration metric claimed. |
| M9 | X̃ self-referential | **open** | The correlation r = 0.9997 with delivery shares is reported as construct validity; the multi-objective (Pareto + Q SLO) reporting exists only for the x86 round. |
| M10 | External validity for IoT-J | **partly answered** (`docs/E9-TOPOLOGY.md`): laptop nodes → Jetson gateway → HomeServer Postgres, 100 % of samples persisted up to 64 batch/s, saturation measured at 64–128 batch/s; the backend rejects batches above 1000 samples and does not expose acks to the device | Only the data path is validated on the three ESP32 boards; no field deployment, no semantic/latest firmware, Q not quota-enforced. |
| M11 | Artifact not fresh-clone clean | **mostly fixed** | Stale `validation/simgrid` reference replaced by the removal note; firmware symlink removed; no `.whl` tracked; `ALGORITHM-SPEC` HEAD updated; README status now lists E4/E5/E6/E7/grid/scaling. Still open: backend submodule init in a fresh clone, Zenodo DOI, funding/COI/ORCID. |

## Open items, grouped by what they cost

**Text/documentation (can be done offline):**
- M9 multi-objective reporting for the Jetson regime (add Pareto/Q-late numbers to the headline table).
- M10 honest limits paragraph for IoT-J: no field deployment, no real backend durable commit on the
  second class, Q not quota-enforced.
- Minor: abstract now 267 words; notation table for P/P_opt and a_k/c_k; `72,300 samples/s` label.

**New evidence (needs runs or hardware):**
- M3 blind, pre-registered test: **attempted** (`docs/E8-RESULT.md`); it did not establish
  predictive validity (noisen > band, headroom leg not identifiable), so the retrospective
  wording stays. Larger n + session blocking remains open.
- M7 mixed-model / cluster bootstrap: **bootstrap CIs done** for E4 and E6
  (`validation/hil/m7_stats.py`, e.g. E6 greedy +55.8 % [1 616, 2 244]), rep-1 sensitivity shown
  (E4 yield 3 362 -> 3 601 without rep 1); a formal mixed model is still open.
- M10 real-backend (Postgres) device-class round instead of `acksvc`; semantic/latest firmware.
- Path B only: a workload with CPU scarcity **and** the ack path off the critical path on
  deployment-like payloads, with a real crossing of ρ₀ in both directions.

**Cannot be done from this repository:**
- External approximation-ratio baselines are not compared; the comparison set is the mechanism
  grid on the same configuration (`docs/R1-GRID.md`).

## What the review could not know

The review is at `4c40aa4`; after it the tree gained E6 (CPU-bound seven arms, greedy +55.8 %),
E7 (on-device Jetson negative control), the same-config mechanism grid (backlog +42.9 %,
semantic coalescing −81.5 %), the 100→10 000-node scaling run, and `paper/RESPONSE-TO-REVIEWERS.md`.
Those answer M1/M8/M6/M5 partly and the reviewer's R1 scenario-B question, and they make the
"one more confirmatory experiment" ask smaller: what remains is M3/M7/M9/M10, not a new headline.
