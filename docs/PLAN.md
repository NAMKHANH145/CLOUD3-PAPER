# PLAN — remaining work to reach IEEE IoT-J (Q1)

Rewritten 2026-12-07 after the manuscript was restructured around regime-aware weight
selection. Supersedes the earlier PLAN. Paper now: `paper/CLOUD-3-CPU.tex`, **16 pages,
0 overfull, 0 undefined**, built by `paper/reproduce.sh` from frozen evidence `4fcf644`.

---

## 1. What the paper now claims (and what backs it)

| Claim | Evidence | Status |
|---|---|---|
| Regime-aware weight selection is the contribution | §I, §III, §VI | written |
| Pipeline boundary: X~ invariant to weights when E is a stage of T (Theorem 2) | fluid argument + fused-job simulator + hardware | written |
| 5 weight rules within 3 % on a pipeline device; strict priority 38 % worse | pinned Jetson, n=1–3 per arm | written, needs n |
| Independent-class separation: 0.888/0.843 vs 0.743/0.751 vs 0.691/0.735 | 2 repetitions each | written, needs n |
| Adaptive beats greedy: 81 600 (n=10) vs 80 900 (n=9), Welch t=2.76, p~0.02 | HIL | written |
| 1.392 mJ per delivered sample, throughput stable to 3.3 % over 1 h | 1 h pinned run | written |
| Simulator: +0.279 (near_budget), +0.237 (outage), 5 seeds with jitter | Batsim 4.2.1 | written (frozen tables) |

## 2. Q1 review of this version

| Criterion | Verdict | What is missing |
|---|---|---|
| Novelty | **adequate** | the boundary theorem plus the measured switch is a defensible contribution; keep it in the abstract and cover letter |
| Depth | **adequate** | theorem, estimator, allocator, two independent implementations |
| Rigour | **weak** | 5 of 6 hardware arms have n=2–3; no CI for them |
| Statistics | **partly** | only the adaptive-vs-greedy comparison has a test |
| Reproducibility | **good** | scripts, env check, frozen evidence, 1 h data archived |
| Cost model | **contradiction** | Table of constants still says `c_E` is *assumed* (200 us) while §VI reports 11.0 ms and 0.21 ms measured |
| Energy | **partial** | one arm measured (adaptive); the other five are not in the paper |
| Figures | **stale risk** | Fig. 8 (hardware) predates the new paragraph; must be regenerated or explicitly described as the earlier round |
| Deployment baseline | **missing** | no cgroup CPU-share arm |
| Scale | **weak** | one device, one hour |

**Verdict: close, not submittable.** The two blocking items are (a) the `c_E`
contradiction between the constants table and §VI, and (b) rigour: five arms with n=2-3
while the text compares them.

---

## 3. Remaining tasks

### A. Device work (about 1 h 55 min of Jetson time)

**A1. Energy sweep, 6 arms** — running now (`validation/hil/energy_sweep.sh`).
- fair done (~524 power samples), yield in progress, then greedy, edf, max_weight,
  strict_priority. ETA ~60 min.
- Acceptance: >= 500 power samples per arm; J/sample per arm written to
  `validation/hil/CALIBRATION.md` and inserted as a column in the hardware table.

**A2. Calibration sweep (T3)** — 35 min device + 30 min desk.
- `python3 validation/hil/calibrate.py --reps 5` (10 rate/payload cells x 5).
- Fit `c_E = a + b/payload + c*concurrency`, `c_T(payload)`; residuals; the ±10 %
  validity window for a constant `a_c`.
- Acceptance: fitted values with CI in the constants table, replacing "assumed".

**A3. Repetitions to n >= 10 (T4)** — 50 min device.
- fair, yield, edf, max_weight, strict_priority x 10 at the pinned configuration
  (adaptive 10 and greedy 9 already exist).
- Acceptance: mean ± CI95 per arm; paired bootstrap adaptive vs each arm.

### B. Desk work that needs no device (can run in parallel)

**B1. Fix the `c_E` contradiction (blocking)** — 1 h.
- Constants table: report the measured 0.21 ms at load and the simulated constant used
  for the frozen tables, with one sentence explaining that the simulation uses the
  frozen value so the published tables stay reproducible.
- Acceptance: no "assumed" value appears next to a measured one without an explanation.

**B2. Regenerate or relabel Fig. 8** — 1 h.
- Either rebuild `f8-hil.pdf` from the new HIL table, or state in the caption that it
  shows the earlier three-board round and point to the new table for the pinned rounds.
- Acceptance: no figure contradicts a number in the text.

**B3. cgroup CPU-share baseline (B7)** — 2 h desk + 30 min device.
- Run the gateway under a cgroup v2 `cpu.weight` equal share and compare delivered
  samples to the scheduler.
- Acceptance: one extra row in the hardware table with the same n as the others.

**B4. Energy table for 6 arms** — 30 min after A1.
- Insert J/sample per arm; state the power measurement path (tegrastats `POM_5V_IN`,
  because `INA3221` has no hwmon node on this image).

**B5. Re-freeze evidence + tag** — 30 min.
- Confirm `paper/reproduce.sh` still reproduces every table after the allocator revert;
  tag `evidence-v2`; update STATS-LOCK if any file changed.
- Acceptance: every number in the paper traceable to a tag.

### C. Manuscript polish (about 1 day)

**C1. Statistics in the text** — report n, mean, CI95 and the test for every hardware
comparison; keep the simulator dispersion labelled as trace dispersion.

**C2. Threats to validity** — add: one device, 1 h horizon, synthetic query load,
firmware UUID reuse and the gateway's id rewriting, and the model boundary.

**C3. Abstract and cover-letter alignment** — the abstract must lead with the boundary
result and the measured switch, not with realised yield.

### D. Packaging (about 4 h)

**D1. Reproducibility package** — tag `q1-submission`; archive `validation/`, recipes,
firmware configs; a fresh machine must rebuild the paper and the Batsim matrix from
`README.md`.

**D2. Submission pack** — cover letter (novelty vs cgroup shares, strict-priority EDF,
MaxWeight; disclose the negative results), data-availability statement, hardware
description (Jetson Nano, JetPack 4.x, 3 ESP32 boards, mosquitto, Postgres), target
IEEE IoT-J with IEEE Access as fallback.

---

## 4. Order, dependencies, time

```
A1 (running, ~60 min) -> A2 (~35 min) -> A3 (~50 min)      device
B1, B2, B5 anytime                                        desk
B4 after A1;  B3 after A3
C  after A2/A3 numbers exist                              ~1 day
D  last                                                  ~4 h
```

Device time left: ~2 h 25 min. Desk time left: ~2 days.

## 5. Risks and fallbacks

| Risk | Fallback |
|---|---|
| energy sweep drifts or fails for an arm | report the arms that completed; state the gap |
| calibration residuals poor | keep the constant with an explicit measured range (0.21-2.73 ms) |
| an arm cannot reach n=10 | report n and CI95 per arm, never pool |
| Fig. 8 cannot be regenerated | relabel the caption and add the new table |
| reviewer asks for a second device | future work; the model and both towers are device-agnostic |

## 6. Definition of done

1. 16 pages, 0 overfull, 0 undefined, every number traceable to a tagged commit.
2. No "assumed" constant stands where a measurement exists.
3. Every hardware comparison carries n, CI95 and a test.
4. Energy per arm measured and tabulated.
5. Boundary theorem and the measured switch are the headline contribution in abstract,
   introduction and conclusion.
6. Repo tagged `q1-submission` with the reproducibility package.
