# PLAN-E — external validity block (E1–E4)

Purpose: turn "one core, one device, one gateway" from a limitation into a measured
statement. Every experiment below is **pre-registered**: the configuration, the metric,
the expected outcome and the stop rule are fixed here, before any number is produced.
Nothing is tuned after seeing results; if an expectation fails, the failure is reported
as a boundary result.

Hardware available: Jetson Nano (4 cores, aarch64) and this workstation (16 cores, x86).
Broker on the Jetson (TLS 8883), backend on the homeserver, Postgres for counts.

---

## 0. Common configuration (identical in every E run unless stated)

```
gateway : /usr/local/bin/gatewayingest, pinned with taskset -c <cpulist>
          -policy <arm> -ccpu <P> -ce 0.011 -epasses 4000 -q-rate 40
          -duration (load + 100 s) -epoch-out /tmp/e-<tag>.csv -db /tmp/e-<tag>.db
load    : /usr/local/bin/loadgen -rate <R> -samples 40 -interval-us 1000
          -sensor sensor-00 (or a per-gateway sensor in E3)
power   : tegrastats --interval 1000 -> POM_5V_IN, one sample per second
primary metric : delivered samples = rows added to Postgres x (samples per batch)
secondary      : X~ from the epoch CSV, admitted/acked per epoch, J per delivered sample
```

Each run is 20 s of load + 40 s of drain; three repetitions per cell, arms interleaved in
a rotating order (A,B,C / B,C,A / C,A,B) so that machine drift cannot favour one arm.

---

## E1 — core scaling (1, 2, 4 cores)

**Question.** Does the ranking (adaptive >= greedy >= fair) survive when the classes can
run in parallel instead of time-sharing one core?

| cell | pin | `-ccpu` | offered load | overload factor |
|---|---|---|---|---|
| 1c | `-c 0` | 1 | 150 batch/s | 1.65 (demand 1.65 core) |
| 2c | `-c 0,1` | 2 | 300 batch/s | 1.65 |
| 4c | `-c 0-3` | 4 | 600 batch/s | 1.65 |

Overload is held constant across cells (one egress batch ≈ 11 ms, so demand = 0.011 x R
cores). Three arms x 3 repetitions x 3 cells = **27 runs, ~25 min**.

**What it proves.** That the weight rule decides *placement as well as time-sharing*: at
2 and 4 cores a class can occupy its own core, so a rule that mis-weights a class shows up
as idle cores rather than as queueing. If adaptive still leads, the mechanism is not an
artefact of serialisation. If fair or greedy overtakes, we have the crossover point, which
is itself publishable as the boundary of the mechanism.

**Pre-registered expectation** (revised after A3, where the top three are indistinguishable
at one core): the top group (max-weight, greedy, adaptive) stays flat and indistinguishable
at 1, 2 and 4 cores, fair and yield stay below it, and the gap does not grow with core
count. **Falsifier:** fair reaches the top group at 4c, or the spread at 4c exceeds twice
the spread at 1c.

**Analysis.** Per cell: mean +/- SD over 3 runs, plus measured CPU utilisation
(`work_T+work_E+work_Q` / elapsed) to confirm the cells are comparable.

**Stop rule.** If SD > 50 % of the effect at a cell, extend to 5 runs; if the effect is
inside the noise after 5, report "indistinguishable at that core count".

---

## E2 — cross-device check (aarch64 Jetson vs x86 workstation)

**Question.** Are the measured constants and the ranking a property of the rule, or of
this Jetson?

Steps:
1. Build `gatewayingest` and `loadgen` for amd64, run them here against the **same**
   broker (TLS) and backend.
2. **Rate calibration first**: find R such that measured utilisation is 80-100 % on this
   machine (the workstation is much faster, so R will be several thousand batch/s).
   Two probe runs only; the chosen R is recorded before the comparison.
3. Three arms x 3 runs at the calibrated R, same everything else.

**What it proves.** Portability of the rule (same ranking on two CPU classes) and a
device-normalised cost number (J per delivered sample on each). It also gives the paper a
second data point for `c_E`, which currently comes from one device.

**Pre-registered expectation.** Same ranking; J/sample differs by device, and the ratio
roughly tracks the measured per-batch cost ratio. **Falsifier:** a different ranking.

**Risk.** The workstation may reach 100 % utilisation only at a rate the broker cannot
carry (we already know the TLS broker drops above ~200 batch/s from a remote publisher).
Mitigation: run the load generator **locally on the workstation** (persistent connection,
as on the Jetson), which removed the same bottleneck before.

---

## E3 — two gateways sharing one broker and one backend

**Question.** Does the rule behave per gateway when two gateways compete for the same
backend, i.e. is the behaviour multi-tenant safe?

Steps:
1. Register a second gateway id and sensor in the backend (`gateways`, `sensors`).
2. Run gateway A on cores 0-1 (`-ccpu 2`, 300 batch/s) and gateway B on cores 2-3
   (`-ccpu 2`, 300 batch/s), each with its own load generator and its own ledger/CSV.
3. Two arms (adaptive, fair) x 3 repetitions.

**What it proves.** That per-gateway X~ is unchanged relative to the single-gateway run,
so the scheduler's accounting is local and does not depend on a quiet backend; and that
the backend keeps two tenants separate (it already subscribes to `gateways/+/telemetry/#`).

**Pre-registered expectation.** Per-gateway X~ within the run-to-run band of E1's 2c cell;
no cross-tenant row mixing (verified by counting rows per `gateway_id`).
**Falsifier:** per-gateway X~ drops by more than the 2c SD.

---

## E4 — overnight stability (optional, 4 h)

Same pinned configuration as the 1 h run, unattended, one arm (adaptive).
**What it proves.** That the 1 h result is not a warm-up artefact: throughput drift
< 5 % between the first and the last hour, and no thermal throttling.
**Falsifier:** drift > 10 %, or clock throttling visible in the power/temperature trace.

---

## Claims this block supports

| Claim | Without E | With E |
|---|---|---|
| The rule acts on CPU scarcity, not on serialisation | asserted | **shown at 1, 2 and 4 cores** |
| The boundary is a property of the rule, not of one device | asserted | **shown on aarch64 and x86** |
| The scheduler is safe with more than one gateway | untested | **two tenants measured side by side** |
| The 1 h result is stable | one run | **four-hour run (optional)** |
| Cost per delivered sample | one device | **two CPU classes** |

## Risk register and mitigations

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Device brownout / USB power (already seen with the boards) | medium | run lost | run from a stable supply, no USB-powered boards during sweeps, restart-safe scripts, per-arm checkpoints |
| R2 | Cross-device rate too low to saturate | high | E2 invalid | calibrate R first (probe runs), run the generator locally on the workstation |
| R3 | Broker drop ceiling above ~200 batch/s from a remote publisher | high | E2 invalid | local generator (persistent connection), verified by the offered-count check |
| R4 | Machine drift or order effects | medium | biased ranking | rotating arm order, interleaved cells, record ambient temperature |
| R5 | Too few repetitions | medium | no significance | 3 runs per cell as pilot; escalate to 5 when SD > 50 % of the effect |
| R6 | Second gateway not accepted by the backend (schema/credential) | medium | E3 blocked | register gateway and sensor rows up front; smoke-test with one batch before the block |
| R7 | Time overrun | medium | E4 dropped | E4 is explicitly optional; E1–E3 are the committed block |
| R8 | Results contradict the current paper | low | rewriting | pre-registration: a contradiction is reported as a boundary, never tuned away |

## Schedule and budget

| step | device | desk |
|---|---|---|
| E1 (27 runs) | 25 min | 20 min analysis |
| E2 (probe + 9 runs) | 0 min (uses the workstation) | 40 min |
| E3 (6 runs + registration) | 20 min | 20 min |
| E4 (optional) | 4 h unattended | 10 min |
| **total committed** | **45 min Jetson + workstation runs** | **1 h 30** |

Order: E1 after A3 (both need the pinned sweeps code), E3 after E1, E2 and E4 in parallel
with desk work. Nothing in this block may start before A1–A3 are analysed, so that the
baseline rankings are fixed first.

## Deliverables

- Records: the rounds produced `validation/hil/data/e1-cores.jsonl` and
  `validation/hil/data/e1b-cores-cpu.jsonl`; the per-cell narrative lives in
  `validation/hil/CALIBRATION.md` (this plan's own `results-E` files were superseded by those
  records and are not part of the release).
- Paper: one table (3 core counts x 3 arms) and one sentence per device class; the
  multi-gateway result goes into the threats/discussion if it is neutral.
