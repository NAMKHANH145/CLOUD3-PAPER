# PEER-REVIEW-Q1-1 — external review, round 1 (2026-12-08)

Reviewer: independent agent running the review protocol (the prompt file was removed after
this record was written; it is kept here for provenance) against
`paper/CLOUD-3-CPU.tex` (16 pages). Verdict: **Reject** for IEEE IoT-J as submitted
(Reject & Resubmit, or Major Revision only if transferred to IEEE Access).

Recorded here in full because the work items are tracked in `docs/archive/reviews/REVIEW-BACKLOG.md`
§"From reviewer round 1". The `V` column is my verification against the repository.

## 1. Verdict and the three reasons given

1. **Structural break.** The Abstract, §I, §III-I, the second half of §VI-D and §VIII
   advertise regime-aware weight selection (`ρ = c_E/c_T`) and Batsim/SimGrid, while
   §IV–§VI-C, Tables V–XI and Figures 2–13 are still the older realised-yield +
   semantic-coalescing manuscript built on `schedsim`; there is no Batsim table in the
   `.tex`, and the switching threshold `ρ > 3` is never defined in it.
2. **Thin core contribution.** The rule is effectively a static `if ρ > 3` between two
   known baselines (`backlogWeights`, `WeightsFromYield`); the authors themselves record
   that automatic switching detectors failed (Gate 15) and write "in practice the rule is
   enabled by hand"; and the ρ sweep (`c_E ∈ [3, 50] ms`, i.e. ρ ≈ 21–350) never crosses
   ρ = 3.
3. **Internal contradictions.** The `.tex` says hardware comparisons use `n ≥ 8` while the
   runs use n = 6 (A3/A4), n = 3 (E2, rawmech) and n = 2 (three-class); Figure 8's caption
   points at `Table~\ref{tab:costs}`, which holds model constants, not A4 results; and
   `c_E = 11.0 ms, ρ ≈ 80` (the `-epasses 4000` acknowledgement-limited configuration) is
   attributed to the CPU-saturated `-epasses 20000` runs.

**Verification (V):** all three hold. `grep` finds exactly one "Batsim" (Abstract), no
`ρ > 3` anywhere in the `.tex`, `n\ge8` at line 463, `c_E=11.0 ms` at line 1452 and
`ρ≈80` at lines 35, 455, 1099, and the Figure-8 caption cross-reference at line 1166.

## 2. Core contribution, as the reviewer sees it

- Independent-class mode: realised yield is used, yet in the three-class hardware block
  yield is **last** (0.691/0.735 against fair 0.743/0.751 and greedy 0.888/0.843), and in
  the 24-cell `schedsim` baselines table realised yield gains `+0.0000` over fair
  coalescing. [V: confirmed, `CALIBRATION.md` §A3 three-class block and the baselines
  table.]
- Coupled mode: `max_weight` 32 327 against `adaptive` 31 220 (−3.4 %, t = 1.09).
  [V: confirmed, `a4-cpu-bound.jsonl`.]
- Automatic switching (Gate 15, corner guard, depth-two portfolio) failed, so the rule is
  hand-enabled. [V: confirmed, §VIII.]

**Theorem 2 critique.** At its current statement it is a work-conservation consequence of a
two-stage pipeline on one CPU, and its `w_T c_T = w_E c_E` condition is both inaccurate
under the capped water-filling allocation and contradicted by the ten-minute degradation.
Proposed restatement (their words, condensed): downgrade to a *Proposition* on a
**pipeline stability region**, throughput bounded by `min(f_T/c_T, f_E/c_E)`, invariance
only inside `f_E/f_T ≥ ρ`, and outside it a throughput loss growing with the deviation
`w_T/w_E − 1/ρ`. [V: the physics is right and the ten-minute data supports it; this is a
genuine improvement over the current statement and is adopted as backlog item R3.]

**Missing baselines named by the reviewer:** differential backpressure / drift-plus-penalty
(`Q_T − Q_E`), OS proportional sharing (`cgroup v2 cpu.weight`), Whittle index (already
acknowledged as missing). [V: B3 exists but is absent from the `.tex`; backpressure is
absent entirely.]

## 3. Suggested repositioning (112 words) and restructure

Their proposed contribution statement:

> We characterize the operating envelope of epoch-based CPU scheduling on
> resource-constrained IoT gateways running telemetry ingest (T), durable egress (E), and
> queries (Q). First, we prove a fluid-limit stability boundary showing that when E is a
> downstream stage of T with cost ratio ρ = c_E/c_T, throughput is weight-invariant only
> inside the stage-balanced region (f_E/f_T ≥ ρ); outside it, equal-weight fair sharing
> starves the expensive stage and loses up to 27.3 % throughput. Second, we evaluate a
> zero-tuning weight selector that switches from realised-yield weights (for independent
> classes) to backlog-density weights (for ρ > ρ₀), and show across a validated
> Batsim/SimGrid model and a Jetson/ESP32 testbed exactly when weight selection helps and
> when external ack/uplink bottlenecks nullify it.

Restructure they ask for:

1. Move §V (design rationale), §VI-E–G (detailed gate analysis, raw hardware rounds, raw
   traces, historical context) and the raw tables `tab:rawmech`, `tab:rawtrace` to an
   appendix/artifact.
2. Write into the body: the explicit `ρ > ρ₀` selector and `backlogWeights` in §IV; a
   §VI-A with the Batsim 5×5 matrix and the 5-seed jitter study; a §VI-D with A4, A5, the
   ρ sweep, E2 (x86) and B3 (cgroup) tables, plus a figure built directly from the JSONL.
3. Drop or rewrite the Batsim sentence in the Abstract if the body does not carry Batsim.

## 4. Claim–evidence audit (their findings, with V)

| Claim in the `.tex` | Verdict | V |
|---|---|---|
| "measured in a validated simulator (Batsim on SimGrid)" | overclaim: no Batsim table in the body | true |
| "chooses the weight vector from a measured ratio" | the `ρ > 3` rule is nowhere defined | true |
| "hardware comparisons use n ≥ 8" | actual n = 6 / 3 / 2 | true |
| "at ρ ≈ 80 … spread 27.3 %, adaptive within 3.5 % (t = 1.09), equal weights −27.3 % (t = 13.25)" | numbers match A4, but the ρ/c_E label belongs to the ack-limited runs | true |
| "realised yield recovers only 8 % of the 27 %" | readable as 8 % of a percentage (it is 8 points) | true (wording) |
| energy 3.97 / 4.23 / 4.91 mJ | matches A5, but the raw `/tmp/pw5-*` is not in the repository | true |
| "two earlier claims … withdrawn" | a third (adaptive > greedy, p ≈ 0.022) is also withdrawn and is omitted | true |
| Figure 8 caption → `tab:costs` | that table holds constants, not A4 | true |
| "writer throughput 72 300 samples/s … measured" | `ALGORITHM-SPEC.md` calls it a legacy log needing re-verification | true |
| three-class block "arms separate" | n = 2, and yield is last | true |
| cgroup 50/50 null (t = 0.32) | measured, in `CALIBRATION.md`, absent from the `.tex` | true |

## 5. Statistics points

- **CI95 uses z = 1.96 with n = 2–6.** Correct factor is `t_{0.975,n−1}`: 2.571 at n = 6,
  12.71 at n = 2. Their example: adaptive CI95 should be ±2 346, not ±1 789, i.e. the
  reported intervals are ~31 % too narrow at n = 6. [V: true; every CI in
  `CALIBRATION.md` and in the `.tex` was computed with 1.96.]
- Welch and Holm values in A4 reproduce exactly (df 7.24–9.99; Holm leaves edf, yield and
  fair significant). [V: confirmed.]
- The exploratory status of the CPU-saturated configuration is declared, but promoting
  27.3 % to the Abstract while the pre-registered round gave 7.7 % still reads as a
  post-hoc pivot.
- Cross-mode comparisons (1.392 vs 3.97 mJ; 4.9 % on x86) mix bottleneck, run length and
  offered load and should only be compared *within* a mode.

## 6. Five experiments the reviewer asks for

1. **ρ-threshold validation**: sweep `c_E ∈ {0.2, 0.4, 0.8, 1.5, 3, 12}` ms (ρ ≈ 1.4–85)
   with adaptive / max_weight / yield / fair, n = 6 per cell (~90 min); criterion:
   adaptive tracks yield below ρ = 3 and backlog weighting above it, with t-based CI95.
2. **Three independent classes with adequate n**: same Q = 40 /s, 200 ms deadline, four
   arms, n = 6 (~30 min), Welch + Holm.
3. **Adaptive inside the Batsim 5×5 matrix** plus the `hil_fused` workload, 5 seeds
   (~10 min of desktop time); one canonical table in §VI.
4. **Differential backpressure** (`Q_T − Q_E`) under the A4 configuration, n = 6, compared
   with max_weight and adaptive.
5. **Asymmetric cgroup shares** (75/25, 90/10) with adaptive vs fair, n = 6 (~25 min).

## 7. Editor questions (kept for the cover-letter revision)

1. Where is `ρ > 3` defined, and why does the sweep never cross it?
2. Why does the Abstract claim Batsim when the body reports only `schedsim`?
3. What is the real egress cost and ρ in the `-epasses 20000` configuration?
4. Why is the 72 300 samples/s figure still labelled measured, and why does §III-I say
   n ≥ 8?
5. Given Gate 15 failed and the rule is hand-enabled, what makes it more than a manual
   switch between two baselines?

Associate-editor line they propose: honest negative results and solid Jetson/ESP32
measurements, but the draft is stitched together; unify around Batsim + HIL, define and
sweep the threshold, and cross-check the synthetic egress cost.

## 8. My reading of the review

Fair and actionable. Two of its three top reasons are **presentation and bookkeeping
defects** (the Batsim table, the undefined threshold, the n and c_E labels, the caption
cross-reference), not failures of the measurement programme; the third (the selector is a
switch between known baselines) is a genuine scope question that the repositioning in §3
answers. The CI95 point is a real statistical error and must be fixed everywhere, not only
in the paper.
