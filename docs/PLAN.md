# PLAN — everything left to reach IEEE IoT-J (Q1)

Overwrites the previous PLAN.md (2026-12-07). Paper state: `paper/CLOUD-3-CPU.tex`,
16 pages, 0 overfull, 0 undefined, frozen evidence `4fcf644`.

---

## 1. Where the work actually stands

### Evidence that exists and is committed

| Item | Value | Where |
|---|---|---|
| SIM matrix (Batsim 4.2.1 / SimGrid 3.35), 5 workloads x 6 policies | near_budget yield 0.6693 vs fair 0.3897; outage 0.6020 vs 0.3647 | `validation/batsim/results/batsim-matrix.jsonl` |
| SIM dispersion (5 seeds, +/-10 % jitter) | SD < 0.001 except sustained (+/-0.011) and uplink (+/-0.038) | `validation/batsim/results/seeds-matrix.jsonl`, table in `RESULT.md` |
| HIL pinned, 3 independent classes (Q 40/s) | adaptive 81 600 (n=10) vs greedy 80 900 (n=9), Welch t=2.76, p~0.022; fair 76 380; yield 77 780; strict priority 50 693 (-38 %) | `validation/hil/ADAPTIVE.md` |
| HIL pipeline regime | all weight arms 0.0750, fair 0.0167 before the quota fix; hardware: all arms within 3 % | `validation/hil/CALIBRATION.md` |
| 1 h stability run | 1.392 mJ per delivered sample at 2.326 W; throughput +3.3 % first->last quarter; 154 605 batches | `validation/hil/CALIBRATION.md` |
| Measured costs | c_E 2.73 ms idle, 0.210 ms at 120/s, 0.259 ms at 150/s; c_T 1.37 / 0.110 / 0.444 ms | same file |
| Real boards | 3 x ~5 batch/s (esp32s3, esp32d, esp32cam), 558 B payload, 40 samples | broker `/tmp`, sensor table |

### Known defects, open

| ID | Defect | Impact |
|---|---|---|
| B1 | `t_drops` counter is wrong (1.3e9 in 1 h) | no drop rate can be reported |
| B2 | energy measured for 1 arm only (sweep 1/6 done) | energy column incomplete |
| B3 | calibration has 3 points, no fit, no CI | constant-cost assumption unvalidated |
| B4 | repetitions: n=10/9 for adaptive/greedy, 2-3 for the rest | weak CIs for the others |
| B5 | paper still frames realised yield as the contribution | contribution mismatch after the HIL result |
| B6 | no finite-sample statement in the theory | "fluid limit only" objection |
| B7 | no cgroup CPU-share baseline | reviewer will ask for the deployment default |

---

## 2. Q1 review of the current manuscript

| Criterion (IEEE IoT-J) | Status | Note |
|---|---|---|
| Novelty | **borderline** | the rule is a per-epoch water-fill on realised yield; the new part is the regime switch and the pipeline boundary, which the text does not yet claim |
| Technical depth | **ok** | formal estimator, allocator with deadline floors, infeasibility handling, two independent implementations |
| Rigour of evaluation | **weak** | SIM is one tower but has dispersion; HIL n=2-3 for four arms; no significance for those |
| Reproducibility | **good** | Batsim recipe, frozen evidence, `reproduce.sh`, env check |
| Significance / impact | **ok** | gateway CPU scheduling for IoT edge is a real problem; the negative results are valuable |
| Writing / structure | **ok** | 16 pages, no overfull; needs one new subsection (boundary) and rewording of the contribution |
| Statistical validity | **weak** | only the headline comparison has a test |
| Energy / cost analysis | **missing** | one number (1.392 mJ) not yet in the paper |

**Verdict: not acceptable yet.** Two blocking items: (B5) the contribution statement no
longer matches the evidence, and (B3) the cost model is assumed rather than measured.
Everything else is grind.

---

## 3. Work plan (ordered, with acceptance criteria)

### Phase 1 — device work (~2 h 30 min of device time)

**T1. Fix the drop counter (B1)** — 20 min, no device
- `cmd/gatewayingest`: count one drop per batch discarded from the bounded queue;
  never count a promotion retry. Add a unit-style test in the harness output path.
- Acceptance: a 5 min run at 150 batch/s reports drops between 0 and the number of
  arrivals, and drops == arrivals - admitted within 1 %.

**T2. Energy sweep, 6 arms (B2)** — 72 min device
- `validation/hil/energy_sweep.sh` (restart-safe: skips arms with >= 500 power samples).
- Acceptance: J/sample per arm with >= 500 one-second power samples; committed table in
  `validation/hil/CALIBRATION.md`.

**T3. Close the calibration (B3)** — 35 min device + 30 min desk
- `validation/hil/calibrate.py --reps 5` (10 cells x 5).
- Fit `c_E = a + b/payload + c*concurrency` and `c_T(payload)`; report residuals.
- Acceptance: 50 measurements, fitted values with CI, and an explicit +/-10 % validity
  window for the constant-cost assumption; `calibration.jsonl` committed.

**T4. Repetitions to n >= 10 for the remaining arms (B4)** — 50 min device
- fair, yield, edf, max_weight, strict_priority x 10 runs at the pinned configuration.
- Acceptance: mean +/- CI95 per arm and a paired bootstrap of adaptive vs each arm.

### Phase 2 — desk work that can run in parallel

**T5. cgroup CPU-share baseline (B7)** — 2 h desk + 30 min device
- Run the gateway under a cgroup v2 `cpu.weight` equal-share slice and under our
  scheduler; report delivered samples.
- Acceptance: one extra row in the hardware table, with the same n as the others.

**T6. Finite-sample statement (B6)** — 3 h desk
- Hoeffding: for n delivered samples, |X~_hat - X~| <= sqrt(ln(2/delta) / (2n)) in the
  normalised utility units; state the sample size needed for a +/-0.01 bound.
- Acceptance: a lemma plus one paragraph, no new experiments.

**T7. Re-freeze the evidence** — 30 min desk
- Re-run `cmd/eval` grids from the current code (which matches the frozen tables after
  the allocator revert), tag `evidence-v2`, update STATS-LOCK.
- Acceptance: `paper/reproduce.sh` -> 16 pages and every table number traceable to the tag.

### Phase 3 — manuscript (2 days desk)

**T8. Contribution statement (B5)**
- Replace "realised yield is the mechanism" with "regime-aware weight selection:
  realised yield where classes are independent, backlog weighting where they are stages
  of one job".
- Acceptance: abstract, contributions list and conclusion agree with the HIL table.

**T9. New subsection: the pipeline boundary**
- Fused-job model, ceiling `1/(c_T + c_E)`, the hardware proof that strict priority is
  38 % worse and that no weight rule changes pipeline throughput.
- Acceptance: <= 1 column, cites the measured numbers only.

**T10. Cost model and energy**
- Replace the assumed `c_E = 0.5 ms` with the fitted value plus the sensitivity band
  (T3); add the energy paragraph from T2 (J/sample per arm).
- Acceptance: no number in the paper without a script behind it.

**T11. Statistics in the paper**
- Report n, mean, CI95 and p for the HIL comparisons; report SD for every SIM cell.
- Acceptance: the reviewer can recompute every test from the CSV in the repo.

**T12. Threats to validity, rewritten**
- Model boundary, one device, synthetic Q, 1 h horizon, firmware UUID bug and how the
  gateway compensates.

### Phase 4 — packaging and submission (4 h)

**T13. Reproducibility package**
- Tag `q1-submission`; archive `validation/`; a fresh machine must rebuild the paper and
  the Batsim matrix from `README.md` alone.

**T14. Submission pack**
- Cover letter: novelty vs cgroup shares, strict-priority EDF, MaxWeight; the boundary
  result as the main contribution; negative results disclosed.
- Data availability statement with the tag; hardware description (Jetson Nano, JetPack
  4.x, 3 ESP32 boards, mosquitto, Postgres).
- Target IEEE IoT-J; fallback IEEE Access.

---

## 4. Order and time budget

```
Phase 1 (device) : T1 -> T2 -> T3 -> T4          device 2h35, desk 1h
Phase 2 (desk)   : T5, T6, T7 interleaved         desk ~5h30
Phase 3 (paper)  : T8..T12                        desk ~2 days
Phase 4          : T13, T14                       desk ~4h
```

Device time is the binding resource: never leave the Jetson idle between T2, T3, T4.

## 5. Risks and fallbacks

| Risk | Fallback |
|---|---|
| energy sweep fails or drifts > 5 % | paper reports the single 1 h number and states the per-arm energy is future work |
| calibration fit has poor residuals | keep the constant with an explicit validity window taken from the 3 measured points |
| some arm cannot reach n=10 | report n and CI95 per arm; do not pool |
| the pipeline boundary is contested | it is an analytic ceiling plus a measured 38 % loss, not a claim about all deployments |
| reviewer asks for a second device | state it as future work; the model and both towers are device-agnostic |

## 6. Definition of done (Q1 submission)

1. `paper/CLOUD-3-CPU.tex` builds to 16 pages, 0 overfull, 0 undefined.
2. Every table and figure number is regenerated by a script from a tagged commit.
3. The contribution sentence matches the HIL result (regime-aware weighting).
4. Cost model fitted and cited; energy per arm measured.
5. Statistics: CI95 and a test for every comparison the text makes.
6. Repo tag `q1-submission` pushed with the reproducibility package.
