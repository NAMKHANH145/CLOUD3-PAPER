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
| ~~5 weight rules within 3 %; strict priority 38 % worse~~ | **withdrawn at n=6** (spread 7.7 %) | withdrawn |
| Independent-class separation: 0.888/0.843 vs 0.743/0.751 vs 0.691/0.735 | 2 repetitions each | written, needs n |
| ~~Adaptive beats greedy (t=2.76, p~0.02)~~ | **withdrawn at n=6** (117 687 vs 118 867) | withdrawn |
| 1.392 mJ per delivered sample (ack-limited), throughput stable to 3.3 % over 1 h | 1 h pinned run | written |
| CPU-saturated: 27.3 % spread, adaptive within 3.5 % of the best, 3.97 mJ/sample | A4, A5 (n=6) | written |
| Crossover with the declared egress cost (fair wins at 3 ms, backlog from 12 ms) | rho sweep | written |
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

## 3bis. External validity: is one pinned core enough?

The pinned single-core configuration is the right **control** for the mechanism claim:
it makes the device CPU-bound at a load our traffic can actually drive, and it removes
core-placement noise. It is **not** enough on its own for a Q1 external-validity claim,
for three concrete reasons a reviewer will raise:

1. **One core removes parallel placement.** With four cores the classes can run
   concurrently and the weights act on placement, not only on time-sharing. The rule may
   behave differently there, and we do not know in which direction.
2. **One device (Jetson Nano, aarch64).** Nothing shows the constants or the ranking
   transfer to another CPU class.
3. **One gateway.** Multi-tenant contention is where a scheduler is supposed to matter,
   and it is untested.

The hardware to answer all three is already here (Jetson has four cores; this laptop is
an x86 host that can run the same binary), so they become tasks rather than wishes.

**E1. Core-scaling sweep** — 45 min device.
Pin to 1, 2 and 4 cores with `-ccpu` matched to the pin and the offered load scaled
(150 / 300 / 600 batch/s), three arms (adaptive, greedy, fair) x 3 runs.
- Acceptance: the ranking (adaptive >= greedy >= fair) holds at all three core counts;
  if it does not, the crossover is reported as a boundary.

**E2. Cross-device check** — 30 min desk, no Jetson.
Run the same gateway binary (amd64 build) on this laptop against the same broker and
backend, with the pinned configuration and the same trace.
- Acceptance: same ranking, and J/sample reported for both CPU classes; any difference
  is discussed as a device effect, not hidden.

**E3. Two-gateway contention** — 30 min device.
Second gateway instance on the Jetson with its own id and ledger, sharing the broker and
the backend, each with its own load generator.
- Acceptance: both loops commit, the backend keeps them separate, and the per-gateway
  X~ is unchanged relative to the single-gateway run; if it is not, that is reported.

**E4. Overnight stability (optional)** — 4 h, unattended.
Same pinned run for four hours to test drift beyond the one-hour result.
- Acceptance: throughput drift < 5 % between the first and last hour.

Detailed plan, pre-registered expectations and the risk register: **`docs/archive/superseded/PLAN-E.md`.**

These four tasks convert "one core, one device" from a weakness into a measured
statement: the mechanism is shown at 1, 2 and 4 cores, on two CPU classes, and with two
gateways, and the paper reports where the ranking breaks if it does.

---

## 4. Order, dependencies, time

```
A1 (running, ~30 min left) -> A2 (~35 min) -> A3 (~50 min) -> E1 (~45 min) -> E3 (~30 min)   device
B1, B2, B5, E2 anytime (no device)                                                                desk
B4 after A1;  B3 after A3
C  after A2/A3/E1 numbers exist                                                               ~1 day
D  last                                                                                       ~4 h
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
7. The ranking is shown at 1, 2 and 4 cores, on two CPU classes, and with two gateways,
   or the crossover is reported as a boundary result.


---

## 7. Status (2026-12-08)

Closed since the plan was written:

| task | outcome |
|---|---|
| A1 energy, 6 arms | power 2.18-2.25 W (2.9 %), energy follows throughput; 10 min runs separate the arms |
| A2 calibration, 50 runs | `c_E = 121us + 0.2us*samples + 3.55ms/rate` (R2 0.65); constant valid only to +-50 % |
| A3 repetitions, n=6 | **withdrew three claims** (3 % spread, -38 % fixed priority, adaptive>greedy p~0.02) |
| A4 CPU-saturated comparison | spread 27.3 %; equal weights lose 27 % (t=13.3); adaptive within 3.5 % of the best |
| A5 energy under saturation | 3.97 (adaptive) / 4.23 (max-weight) / 4.91 (fair) mJ per sample |
| E1 core scaling | first attempt inconclusive (not CPU-bound); rerun as E1b |
| E1b | 1 core 17.6 % spread; at 2-4 cores the backend binds and the spread collapses to 3.5-10 % |
| E2 cross-device | **dropped**: the workstation would need its own load path and the device-class claim is now carried by the regime analysis |
| E3 two instances | per-instance throughput unchanged; shared credential scope, so not multi-tenant |
| B3 cgroup baseline | arms collapse to 19.5k (n=2): reported as inconclusive |
| B1 c_E contradiction | fixed: table carries fitted, operating-box and idle values |
| C threats | rewritten around the accounting discovery (work counters under-report ~20x) |

| **E6 spool CPU-bound** (reviewer R1 scenario B) | **done**: 7 arms x 10 runs, CPU 81-86 %, acks off critical path; greedy +55.8 % (t=3.4), max-weight +32.6 % (t=2.0), adaptive -5.4 % (n.s.), fixed priority -59.2 % (t=-4.7) |

Still open: E6 summary + reviewer reply; then B2 (Fig. 8 relabel), C1 (statistics pass over the older
tables), D1 (tag), D2 (submission pack). Decisions needed (user): reviewer R1's single-mechanism list (back-pressure vs priority-drop vs
demand-weighted, same traces/configs) and R2's NYC-medium scenario +
scaling curves -- both need a decision and a CPU-capped run before any promise is made.
