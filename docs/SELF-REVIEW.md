# Adversarial self-review (last pass before submission)

Read the 18-page PDF as a hostile reviewer, checked every number against the frozen records, and
fixed what was fixable. This file records what was changed and what was deliberately left.

## Defects found and fixed

| # | Defect | Where | Fix |
|---|---|---|---|
| 1 | The text said "the **four** vectors that satisfy both parts" while Table IV marked **six** as feasible — an internal contradiction a reviewer would catch in one pass | §III-K | "Six of the eleven vectors satisfy both parts. Four of them land inside a band of about 7 % … the other two pass but sit 2 to 10 % lower, which is why the test excludes and does not rank." |
| 2 | Abstract and conclusion claimed the feasible vectors land "within 7 % of the ceiling"; the feasible set actually spans 11 % (greedy passes at 31.2 against a 34.7 ceiling) | Abstract, Conclusion | now states 11 %, with "four of them within 7 %" |
| 3 | The t-interval for the second device class was quoted as 3.1–4.0 while the adaptive arm's t is 2.4 | §VII-B | "t = 2.4 to 3.9" (yield 3.1, adaptive 2.4, max-weight 3.9) |
| 4 | Related-work Table I labelled this work "feasibility diagnostic", contradicting the paper's new operating-envelope claim | Table I | "operating envelope" |
| 5 | Figure 14 caption called the weight-independent region a "stability region", a second name for the same object | Fig. 14 | "weight-independent region" |
| 6 | A results paragraph said the contribution is "the stability region and the family", the pre-refocus wording | §VII-B | "the operating envelope and the family" |

## Checked and consistent

* Every cross-reference is a `\ref`/`\eqref`; no hardcoded section or table numbers.
* Numbers re-derived from the JSONL records match the tables: E4 yield +21.7 / adaptive +20.2 /
  greedy +23.2 / fixed priority −66.6; E6 greedy +55.8, max-weight +32.6, selector −5.4, fixed
  priority −59.2; coalescing −81.5. Abstract and conclusion quote the same rounded values.
* The envelope table states both sides of the boundary and each row traces to a recorded round
  (`tab:cpu_bound`, `tab:hwcpu`, `tab:envelope`).
* 40/40 references cited; 10 figures; 21 tables; 0 overfull; 0 undefined.

## Deliberately left as is

* "The earlier formulation … was wrong and is corrected here" — the self-correction is part of the
  record; removing it would hide that the earlier ratio-only claim was unsound.
* The negative results (gate fifteen failure, blind session, board negative control) stay in the
  main text rather than an appendix: a reviewer who looks for them must find them stated, not
  buried.
* HLC-style external baselines are not quoted at all (no contract, no numbers).

## Residual risks a reviewer may still raise

1. The CPU-bound evidence is on the second (x86) device class; the board run is a negative control.
2. The envelope is descriptive; the detector and the blind session both failed.
3. The 27 % headline is a synthetic transform, labelled as such in the same sentence.
4. Funding/COI/ORCID and the Zenodo DOI are the authors' to supply.
