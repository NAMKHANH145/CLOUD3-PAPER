# E8 — pre-registered blind feasibility test: result

Protocol: `docs/BLIND-TEST-PREREG.md` (written before the run). Data:
`validation/hil/data/e8-blind.jsonl` (66 runs, 11 vectors × 6 interleaved randomised reps,
E6 spool configuration). Analysis script: `validation/hil/e8_analyze.py`.

## Session outcome (commits per run, 55 s)

| vector | mean | s.d. | Q late |
|---|---:|---:|---:|
| adaptive with Q load off | 1 972 | 414 | 0.0 % |
| greedy | 1 553 | 458 | 4.7 % |
| max-weight | 1 409 | 545 | 3.0 % |
| backlog | 1 397 | 546 | 3.5 % |
| adaptive | 1 355 | 378 | 4.8 % |
| equal weights | 1 211 | 342 | 2.9 % |
| EDF | 1 187 | 537 | 1.8 % |
| realised yield | 1 105 | 299 | 4.3 % |
| fixed priority | 486 | 351 | 0.2 % |
| semantic coalescing | 242 | 20 | 0.6 % |
| both (coalescing + backlog) | 236 | 18 | 0.5 % |

## What the pre-registered analysis says

**The blind test does not establish predictive validity, and the paper's current wording is
what the evidence supports.** Under the pre-registered operationalisation (rule evaluated from
each run's measured weights and stage rates; *near-ceiling* = within 7 % of the session maximum)
the session maximum is 2 406 commits — a single-run extreme — and no vector's mean lands inside
the 7 % band (best: 1 972). The session is far noisier than the derivation assumes (s.d. 300–550
on a mean of ~1 300), so the band criterion cannot separate vectors at six runs per arm.

Two honest sub-findings:
1. The *headroom* leg of the rule is not identifiable from the recorded quantities: depending on
   whether the demand `D` is taken as offered batches per second or as core-seconds per epoch,
   the leg is either trivially satisfied or trivially violated for every vector. That is the
   reviewer's M2 point restated as a measurement problem, and it is why the paper calls the test
   a diagnostic, not a predictor.
2. The only stable effects are exclusion effects: the coalescing vectors lose ~80 % and fixed
   priority ~60 %, independently of any prediction. Everything that keeps all data passes.

## Consequence for the manuscript
No change of claim is needed — the abstract, §V and §VIII already say the check is retrospective
and diagnostic and does not rank. This test adds a documented attempt to promote it to a
predictor and a documented failure of that attempt. It is recorded here rather than in the paper
because a null result on one session at n = 6 is not a result about the rule.

## Open (Path B)
A predictive claim would need: larger n, session blocking, a primary comparison fixed before the
run, and a demand definition that is measured rather than chosen post hoc.
