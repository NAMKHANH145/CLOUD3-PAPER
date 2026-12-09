# PEER-REVIEW-Q1-2 — external review, round 2 (2026-12-08)

Reviewer read: `paper/CLOUD-3-CPU.tex` (16 pp), `docs/archive/superseded/PROPOSAL.md`, `paper/ALGORITHM-SPEC.md`,
`validation/hil/CALIBRATION.md`, `validation/batsim/RESULT.md`, `docs/archive/reviews/REVIEW-BACKLOG.md`,
`docs/phase-b/`, the gateway sources and the git state.

**Recommendation: Reject in present form; encourage resubmission after substantial new
experiments and reframing.**

Scores: novelty 2/5, significance-if-framed 3/5, technical soundness 2/5, experimental rigour
2/5, reproducibility 2/5, presentation 2.5/5.

Strengths they credit: unusual honesty (negatives kept, three claims withdrawn, degenerate
holdout disclosed), a real testbed, many genuinely measured baselines, Batsim as an independent
implementation, and that round-1 bookkeeping items were largely fixed.

Their position: those fixes were bookkeeping; the scientific core is still unproven.

## Major comments, with my verification

| # | Claim | Status |
|---|---|---|
| M1 | The selector is not validated as an automatic algorithm, and **the same name means three different formulas** in paper, gateway and Batsim | **Formulas unified (S1/E5) and the claim withdrawn.** One definition now holds in paper, gateway, spec and `sched.py`. A real-cost sweep (E5) measures ρ between 0.62 and 1.20 across payload and compression, so the upper branch is unreachable with real work; the abstract now says the switch is a design rule with an unvalidated upper branch. Remaining: nothing further can be claimed without a workload at ρ>3. Original verdict: **true and serious.** Our Eq. uses `λ_k c_k`; the gateway's `adaptive` switches between demand-proportional and realised yield; the Batsim `sched.py` variant uses yield weights × queue. The threshold is never crossed in any measured workload (hardware ρ≈4·10², Batsim workloads independent), `X1` is inconclusive by construction, and §VIII says the rule is enabled by hand. |
| M2 | The 27.3 % headline rests on a synthetic busy-loop; a real gzip transform holds only 20–23 % of a core | **Partly closed (E4).** A second device class with a real gzip-9 egress stage separates the seven arms by 23.2 % (equal weights last, greedy 3 445 vs 2 797 batches, t = 29), so a real transform can make egress the expensive stage; the CPU-bound 27.3 % figure itself remains synthetic and is now labelled as such. Original verdict: **true and admitted** (`CALIBRATION.md` A1 control). The consequence the reviewer draws is fair: on this device a real egress path cannot produce CPU scarcity, so the headline is a stress-model result and must be labelled as such wherever it appears. |
| M3 | The feasibility test is post-hoc; the derivation ignores demand caps, floors, guard, Q share and the serialised epoch body | **Closed as a scope reduction.** The test is now evaluated out of sample on the x86 runs (collected after it was written): it excludes the catastrophic vector (fixed priority, `w_E/w_T` far below `rho d_T/d_E`, measured −66.6 %) but does not rank the feasible ones (equal weights pass by a 1 % margin and still finish last). The paper presents it as a necessary condition, not a predictor. Original verdict: **true.** **True.** The test was written after the eleven arms were measured, the table mixes sessions (spread up to 10 %), and the fluid assumption is violated at the operating point (≈21 % idle). It can be a *diagnostic*, not a pre-registered predictor, until it is tested blind. |
| M4 | Hoeffding over batches is not valid; batches within a run are dependent; the experimental unit is the run | **Closed.** The batch-level bound is gone; the paper now states the run as the unit of analysis with Student-t intervals and demotes the in-run resolution to a descriptive figure. Original verdict: **true.** **True.** Needs run/session-level analysis (interleaved order, cluster bootstrap or mixed effects). The current text uses batch counts as a resolution bound, which is defensible only if relabelled as descriptive. |
| M5 | Batsim is not "validated" in the sense the Abstract uses | **Closed.** Wording changed to "independent simulator" with `schedsim`'s role stated. Original verdict: **true.** **True.** A2 fails (no uplink model), port gaps remain, the fused workload has an artefact, and sustained overload disagrees in sign. Wording must drop "validated". |
| M6 | The manuscript mixes two evidence generations with different workloads, objectives and regimes | **Closed (first pass).** The chronology subsection moved to the released records; a sentence in the threats section points at it. Original verdict: **true.** **True.** First half is the legacy component grid (in-sample for the yield rule, degenerate holdout, Gate 12 at 8/11); second half is the pinned Jetson work. Needs an explicit evidence hierarchy and a much shorter chronology section. |
| M7 | External validity is one device class | **Partly closed (E4).** Two device classes now, with the ranking transferring and reversing as predicted; the threats section says so. Original verdict: **true**; the reviewer asks for a second device at the same saturated condition, or a scope reduction in title/abstract. |
| M8 | X̃ is a self-designed objective with no demonstrated operational meaning | **Closed.** On the x86 runs X̃ tracks the per-class delivery share at r = 0.9997, the Pareto set over (telemetry share, egress share, committed batches) is {realised yield, greedy}, and a query-latency SLO does not discriminate (every arm answers 100 % on time), which is exactly why a scalar is used; the nominal-load row where yield has the lowest objective and 23.3 % late queries is flagged as the counterexample. Original verdict: **true.** **True.** The nominal-load row (yield commits most rows, lowest objective, 23.3 % late queries) is exactly the case that needs a Pareto/SLO argument. |
| M9 | The artefact is not submission-ready | **Closed except the DOI.** `paper/REPRO-MANIFEST.md` now maps every result to its raw record and producer script, a fresh clone rebuilds to 16 pages, and the hygiene items are fixed. Dirty tree, tracked `aux/log/bbl/blg/png`, absolute symlinks for firmware and an uninitialised backend submodule are now cleaned; counts in `paper/README.md` were wrong and are corrected. Still open: `env_check.sh` reads `DATABASE_URL` inline, there is no table-to-raw-file-to-command manifest, and there is no DOI archive. |

## Minor comments

1. Abstract too long and number-dense — accepted, rewrite needed.
2. "Validated simulator" — change to "independent re-implementation".
3. "Matches the best arm" — add "statistically indistinguishable in this synthetic saturated regime".
4. `w_Q` normalisation — **fixed**; the backlog vector is now normalised over all three classes.
5. Notation `P`/`P_opt`, `c_k`/`a_k`, `d_k` — pending.
6. 72 300 samples/s labelled calibrated — **fixed**; now "legacy log".
7. Figure 14(b) caption implied a declared-only sweep — **fixed**; axis and caption now say declared and real moved together.
8. Related work does not confront drift-plus-penalty/Whittle/WF2Q/cgroup-EEVDF directly; some venues weak; DOI verification claim overstated — partly **fixed** (README claim made accurate); the confrontation is pending.
9. "Complete Policy Suite" placed after the Conclusion — pending.
10. Cover letter stale on cgroup — **fixed**.
11. Title should reflect what the evidence supports — **fixed**: now "Weight-Vector Feasibility and the Scheduling Ceiling on Resource-Constrained IoT Gateways".

## What this means for the paper

The reviewer is right on the science, and the fixes above are cosmetic relative to M1–M4. Two
honest paths:

**Path A — measurement/characterisation (IEEE Access, realistic).** Keep the framing we now
have, but (i) unify the selector formula across paper, gateway and Batsim and drop it as a
headline claim, (ii) relabel the 27.3 % as a synthetic stress result in the abstract, (iii)
re-do the statistics at run level with interleaved order and cluster bootstrap, (iv) cut the
chronology to a supplement, (v) add SLO/Pareto material for X̃. No new hardware. Estimated
1.5–2 weeks of desk work.

**Path B — IoT-J as a scheduling paper.** Everything in Path A plus: (i) a second device class
(Raspberry Pi 5 or x86 mini-PC) driven to CPU saturation with a *real* egress path, (ii) a
ρ-crossing experiment on both sides of ρ0 with switching accuracy, latency and false-alarm
metrics, (iii) pre-registered feasibility predictions evaluated blind on the new device, so the
test is no longer post-hoc. Estimated 4–6 weeks including analysis and a full rewrite.

Both paths require the same three immediate jobs, which are the cheapest high-impact work:
1. one selector definition, implemented identically in `schedsim`, `gatewayingest` and
   `sched.py`, with the formula printed in the paper;
2. the word "validated" removed and the synthetic-cost caveat moved into the abstract;
3. statistics re-expressed at run level.
