# VALIDATION PLAN — external replication of the scheduler

Objective: re-derive the paper's *qualitative* results on a validated, third-party
discrete-event platform, so that the scheduler's ranking and envelope do not rest on
one simulator written for this project.

Status of this file: plan only. No external result exists yet. It is written before any
run so that the acceptance criteria cannot be chosen after seeing numbers.

---

## 1. Answer to "can all results move to one validated platform?"

Partly, and it must be phrased that way in the paper.

| paper result | can be re-derived externally? | how |
|---|---|---|
| Gate 5 / ci36 (36 synthetic cells) | yes | same workload parameters as job submissions |
| Gate 10 (scale holdout) | yes | same, nodes 1200–3200 logical |
| Gate 11 (32-cell ablation) | yes | same, per-arm policies |
| Gate 12 (11 ESP32 traces) | yes, and most valuable | replay trace arrivals as jobs |
| Gate 13 (metric sensitivity) | yes | change utility weights |
| Gate 14 (best-of-policies) | yes | it is a computation over the same runs |
| Theorem / fluid envelope | no (analytical) | independent LP solver already used (`bound_synth.py`) |
| Hardware mechanism (M5/M5MECH, +0.1027) | **no** | needs the boards; stays a separate evidence class |
| Calibrated constants `c_f, c_m, c_q` | **no** | measured outside any simulator |
| Data path (24/24) | **no** | a hardware property |

So: one platform can carry the *simulation* column of the paper. It cannot carry the
hardware column, and it cannot validate the constants. The supplement should say exactly
that, and never present the external run as a second field experiment.

Expected agreement is **ordinal, not numeric**: CPU cost models, batch accounting and
node-side drops differ, so absolute `X̃` will move. Acceptance is on signs and ordering.

## 2. Platform decision (after verifying the toolchain)

- **Primary: Batsim on SimGrid.** Purpose-built for "jobs + external decision process",
  reports completion events to the scheduler, supports trace replay. This is the only
  candidate that does not make the check circular.
- **Secondary: CloudSim Plus.** Independent Java code base; good for the EDF/deadline
  ordering check.
- **Harness: SimGrid Python 3.35.** Verified working here (`validation/simgrid/`).
  Used to generate workloads and to sanity-check CPU timing, **not** as the validator:
  actors expose no "work done so far", so an epoch-quota port would reproduce the quota
  by construction (circular).
- Rejected: EdgeCloudSim / iFogSim2 (task/tuple granularity, no core-second budget),
  FIT IoT-LAB (tests firmware and radio, not a gateway allocator).

## 3. Milestones

### V0 — toolchain (DONE this pass)
- SimGrid 3.35 Python bindings built and smoke-tested; recipe pinned in
  `validation/simgrid/README.md`; `validation/simgrid/smoke_test.py` passes.
- Exit: `SMOKE PASS`.
- Finding that shapes V1: no root, no Maven; boost 1.74 headers + libs present,
  `nlohmann/json` absent, Python 3.10 available.

### V1 (done: Batsim 4.2.1) — Batsim build (1–2 days) — **BLOCKED, pivoted**
- Attempted: Batsim v3.1.0 needs SimGrid C++, rapidjson, hiredis, libev, ZMQ, docopt,
  pugixml, redox, intervalset; only boost is present on this machine and there is no root.
  v4.2.1 needs the same set minus hiredis/libev.
- Discovery that removed the blocker: SimGrid `ExecTask` has
  `on_this_completion_cb`, so jobs can be modelled individually and completion is
  reported by the engine. An independent job-level harness on SimGrid is therefore a
  validator, not a self-confirmation. Batsim stays optional (if a build host appears).
- Status: harness built and run; see `validation/simgrid/RESULT.md`.

### V1 (done: Batsim 4.2.1)-old — Batsim build (superseded)
- Build SimGrid C++ (CMake, `-Denable_documentation=OFF -Denable_java=OFF`).
- Vendor `nlohmann/json.hpp` (single header, no root) and build Batsim **v3.x**
  (JSON protocol). Do not use v4 if it requires flatbuffers.
- Exit: `batsim --version` runs; a 2-job example completes with the sample decision
  process.
- Stop: if Batsim v3 cannot build against SimGrid 3.35, pin SimGrid 3.29 (Batsim's
  supported pair) in a separate prefix; do not patch Batsim.

### V2 — reference policy port (±5 %) (partial)
- Port `fair coalesce` only, from `paper/ALGORITHM-SPEC.md` §3, as an independent
  implementation (no Go copied).
- One 8-node workload, `D=8`, `g=1`.
- Exit: `X̃_fair` within **±5 %** of `schedsim` on the same configuration, *or* a written
  diagnosis of the difference (batch accounting, ack delay, drain window).
- Result: **not within ±5 %**; `fair` is 0.13–0.15 lower because E accounting differs.
  Diagnosis written in `validation/simgrid/RESULT.md`. The exit is the documented
  diagnosis, not a numeric match.
- Stop rule: the port is fixed, the policy is not; if ±5 % is unreachable after two
  diagnoses, record the gap and switch acceptance to §4 (ranking only).

### V3 — yield rule + ranking (2–3 days)
- Port `quota_yield_coalesce`; run the four registered workloads at 8 nodes.
- Exit: A1/A2 of §4 on this small grid.
- Stop: if the sign of yield−fair disagrees with `schedsim` on the CPU-bound workload,
  stop and diagnose before adding grids.

### V4 — grids (3–5 days)
- 36-cell calibration grid, then the 11 traces (arrival replay from
  `esp32-trace-summary.csv`), then the 32-cell ablation if time allows.
- Exit: A1–A3 of §4 with the full grids; a CSV committed under
  `validation/batsim/results/`.
- Stop: no threshold, weight or workload parameter may be changed to improve agreement.

### V5 — write-up (1–2 days)
- One supplement table: `schedsim` vs external, per policy, per regime, with signs.
- One paragraph in Threats to Validity: what was replicated, what was not, and that
  absolute values differ.
- Exit: `reproduce.sh` still 16 pages / 0 overfull / 0 undefined if anything moves into
  the main paper; otherwise supplement only.

### V6 — decision gate
- If A1–A3 hold: the paper can state "an independent implementation on a validated
  simulator reproduces the ranking".
- If A1 or A2 fails: report the disagreement as a scope limit, keep the claims, and do
  not tune. This outcome is publishable and must be kept.

## 4. Pre-registration (commit before V3 runs)

- A1 (CPU-bound): `yield` > `fair coalesce` in mean `X̃`, and > `edf`, `greedy_density`.
- A2 (uplink-bound): `yield` does **not** beat `fair coalesce`.
- A3: `edf`, `max_weight`, `greedy_density` rank below `fair coalesce`.
- A4: acceptance is on signs and ordering only; absolute `X̃` may differ.
- Unit of analysis: one (trace, configuration) cell; paired by cell; report mean Δ and a
  bootstrap interval over cells, same as the paper.
- Stop: any change of policy, workload or threshold after the first V3 run makes the run
  exploratory and it cannot be reported as confirmation.

## 5. Risks

| risk | mitigation |
|---|---|
| Batsim build needs root/deps | vendor headers; pinned SimGrid prefix; no system install |
| protocol mismatch (v3 vs v4) | pin v3 JSON protocol; record the version in the manifest |
| model gap (batch cost, ack delay, drain) | diagnose in V2, report the gap, never hide it |
| port drifts from the paper rule | port from `ALGORITHM-SPEC.md`, review the diff against the Go code |
| scope creep (2 weeks → 2 months) | V1–V3 are the minimum; V4 is optional |

## 6. Deliverables

- `validation/batsim/` — build script, decision process, workloads, results.
- `paper/SUPPLEMENT-EXTERNAL.md` — the table and the paragraph (V5).
- `paper/GAP-REGISTER.md` — G19 closed or kept open with the measured reason.

## Verdicts (Batsim 4.2.1, 5 workloads x 5 policies, reproduced after cleanup)

| criterion | pre-registered | measured | verdict |
|---|---|---|---|
| A1 | yield > fair when CPU-bound | +0.2797, +0.0119, +0.2370, -0.0256 (4/5) | partial |
| A2 | yield < fair when uplink-bound | +0.0068 | FAIL |
| A3 | EDF/greedy/max_weight < fair | 0.085-0.147 / 0.358 / 0.025 vs 0.348-0.390 | PASS on Batsim (SimGrid harness fails: no node buffer) |

Hardware (HIL): every valid pair is equal; see `validation/hil/RESULT.md`.
