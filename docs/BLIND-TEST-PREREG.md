# Pre-registration — blind feasibility test (round 3, M3/M7)

Written before any run of this session. Nothing below is adjusted after seeing outcomes.

## Question
Does the feasibility diagnostic of `eq:region` (stage balance + headroom, evaluated from the
per-run measured stage rates and costs, without the outcome) predict which weight vectors can
deliver near-ceiling throughput, on a session that did not exist when the rule was written?

## Design
* Harness: the E6 spool configuration — 65 536-sample synthetic batches, gzip 9 + HMAC/AES,
  gateway pinned to one core, acknowledgement off the critical path, 55 s runs.
* Eleven vectors (`-policy`): fair, yield, adaptive, greedy, max_weight, edf, strict_priority,
  backlog, semantic, both, and adaptive with the query load switched off (`-q-rate 0`), which
  changes the T/E/Q split without changing the rule.
* Six repetitions per vector, order randomised within each block of eleven (interleaved),
  pre-registered warm-up discard: the first 3 epochs of every run.
* Primary outcome: committed batches per run (the objective in earlier rounds).
* Secondary (M9): Q on-time fraction, and the (telemetry share, egress share, commits) Pareto
  triple; per-run memory of the same CSVs — no extra runs.

## Prediction rule (computed from the run's own measurements, never from the outcome)
For each run, from the discarded-warm-up epochs:
`f_T = work_T / cores`, `f_E = work_E / cores`, `c_T = 1`, `c_E = t_cost_ms/1000` (per-batch
transform cost), `D = offered_T / cores` (offered demand). Predict
**feasible** iff `f_E/f_T >= c_E/c_T` **and** `f_T >= c_T*D`.

## Pre-registered analysis
1. A run is *near-ceiling* iff its commits are within 7 % of the maximum commits in the session.
2. Confusion matrix at the vector level (majority of six runs): predicted feasible × observed
   near-ceiling. Success criterion for a "predictive" claim: zero false-near-ceiling predictions
   (no vector predicted feasible that lands below the band) and at least 3 true near-ceiling.
   Anything else is reported as exclusion-only, exactly as the paper says now.
3. Effect size reported as median commits per predicted class, Welch t with the run as unit.
4. All six runs reported, including outliers; no run dropped.

## What this cannot show
This is one session on one device class; a single blind session cannot establish generalisation.
It can only test whether the rule transfers to a session it was not derived from.
