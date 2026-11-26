# Review Round 1 — IEEE journal manuscript

Target: IEEE-format journal, tier Q1/Q2 (IEEE Access / IEEE Sensors Journal tier).
Manuscript: 14 pages, 12 figures, 19 tables, 28 references, 227-word abstract.
Status before review: evidence frozen; formatting restricted to \textbf and plain text; no file names in manuscript body.

## Reviewer 1 — Journal Fit
Recommendation: Major Revision.

The manuscript fits an applications-oriented IEEE journal better than a systems top conference. Its strength is the measured operating envelope and the preservation of negative gates, not a novel scheduling theorem. Novelty is currently under-stated: the abstract leads with two mechanisms but does not clearly say that the contribution is a *diagnostic envelope* with a threshold-free realised-yield rule, nor that the semantic mechanism is kept only as an ablation. The introduction should state this positioning within the first paragraph.

Journal fit improves if the paper explicitly targets a readership interested in edge gateways and measurement-driven systems, not in pure scheduling theory. The conclusion currently repeats numbers instead of stating the reusable lesson. Add a short paragraph on transferability of the envelope to other fixed-capacity gateways.

## Reviewer 2 — Methodology
Recommendation: Major Revision.

Strengths: pre-registered gates, cluster bootstrap over nine cells, jittered workload instances, explicit negative evidence, independent backend row counts.

Issues:
1. Out-of-sample paired gain over semantic-only is 0.0171 with interval 0.0020 to 0.0322; the sign test is 8 of 16 positive. The paper must keep describing this as an average effect, not dominance.
2. Gate 10 has 12 of 16 degenerate instances because per-node rate rounded to zero. The disclosure is good, but the post-hoc subset must never be used as a strict criterion.
3. The hardware mechanism sweep fails M1 and M3. The paper correctly reports this, but the explanation that the demand-proportional approximation leads on the gateway objective must appear earlier, not only in the results discussion.
4. Statistical claims rely partly on a single deterministic seed per configuration; the manuscript should explicitly say that the 36-instance grid and jitter ensemble estimate different variation sources and must not be merged.

## Reviewer 3 — Domain Expertise
Recommendation: Major Revision.

Related work is the weakest section. It names surveys and systems but does not synthesise a comparison along the axes that matter here: unit of scheduling, weight source, semantics contract, and bottleneck awareness. Table positions the work, but the prose around it is thin. With only 28 references, several 2024 to 2026 works on edge resource allocation, freshness-aware scheduling, and IoT gateway measurement are missing. Expand to about 40 references, favouring credible 2024 onward sources, and cite them in the introduction, related work, and design rationale.

The mathematical foundation needs a clearer statement of why dividing by offered utility makes the rule scale-adaptive, and why the cold-start prior is not an arbitrary constant. The implementation section should give the counter accounting table and epoch walkthrough more prominence.

## Reviewer 4 — Cross-disciplinary Perspective
Recommendation: Minor Revision.

The operating envelope is the transferable idea. It connects CPU scheduling, storage backpressure, and uplink limits. The paper should make this connection explicit: a backlog deficit is only actionable if the bottleneck is CPU and the samples are still recoverable. The discussion already says this, but it should appear in the introduction and in the design rationale as well. Practical impact is limited by three boards and synthetic queries; this is disclosed. The data-availability statement is honest, including voided sweeps and gates without artifacts.

## Devil's Advocate — Strongest Counter-Argument
Recommendation: Major Revision.

The strongest counter-argument is that the semantic mechanism is intuitive and the backlog mechanism is unstable: out-of-sample gain is small, hardware criterion M1 fails, and the approximation beats realised yield on the gateway objective. A reviewer could conclude that the paper reports a negative result dressed as two contributions. The defence is not to inflate numbers but to reframe: the contribution is knowing *when* the rule applies, supported by a measured envelope and negative evidence. The paper must avoid saying both mechanisms "win". It must also avoid presenting the combined in-sample 20.20 points as the headline result. The envelope, not the largest gain, is the claim.

Critical issues:
- C1: related work too thin and under-cited.
- C2: section weighting does not match the intended 20 percent introduction and related work, 20 percent mathematical foundation, 40 percent implementation, 20 percent evaluation, with a short conclusion.
- C3: figures and tables are generated from data but not styled consistently for an IEEE journal; tables need clearer captions and compact layout.

## Editorial Decision
Major Revision. Accept requires: expand and verify citations to about 40; rebalance sections; strengthen related work and mathematical foundation; improve figure and table presentation; reach 15 pages; retain all negative evidence.

## Revision Roadmap
1. Citation compliance: add 12 verified 2024 onward references via DOI checks; insert into introduction, related work, design rationale, and evaluation; keep only verified sources.
2. Structure: allocate roughly 3 pages to introduction and related work, 3 pages to mathematical foundation, 6 pages to implementation and design rationale, 3 pages to evaluation and results, and a short conclusion and data statement.
3. Writing: rewrite related work as synthesis, not annotation; sharpen the envelope claim; keep formatting to \textbf and plain text; do not mention file names.
4. Visualization: redraw figures with consistent publication style, readable fonts at final size, colourblind-safe palette, and no chart junk; compact tables with clear captions.
5. Verification: compile to 15 pages with zero errors; confirm no undefined citations; confirm no `\emph`, `\texttt`, `\verb`, or file names; copy into repository and push.
