# VALIDATION-PLATFORMS — external validation of the scheduler

Status: assessment and prepared plan. **Nothing in this file has been run.** It exists so
that the next phase can validate the policy on a third-party, maintained platform instead
of only on `internal/schedsim`. It changes no paper number and no claim.

> **Verification added after the first attempt (see `validation/PLAN.md`):**
> SimGrid 3.35 Python bindings build and run on this machine with Python 3.10 and
> `pybind11==2.10.4 --no-build-isolation`; the working recipe and the XML/API gotchas
> are in `validation/simgrid/README.md`, and `validation/simgrid/smoke_test.py` passes.
> The attempt also settled the platform choice: SimGrid actors expose no job-completion
> notification, so an epoch-quota port would reproduce its own quota. The validator must
> therefore be **job-level** (Batsim, or CloudSim Plus), and SimGrid is only the harness.
> Batsim build next: SimGrid C++ + vendored nlohmann JSON, no root.

Search date: 2026-12; sources listed in §6.

## 1. Why an external platform

Every quantitative claim rests on one simulator written for this project. Reviewers of a
scheduling paper will ask two questions that a self-written simulator cannot answer:

1. Is the policy ranking an artefact of the simulator's cost/queue model?
2. Would an independent implementation reproduce the same qualitative envelope?

Neither question needs the ESP32 hardware. Both need a *validated* discrete-event engine
with CPU, storage and network resources, where our policy is a plug-in rather than the
engine.

## 2. Candidates (fit for this problem, not general popularity)

| platform | what it validates | fit to a per-core epoch scheduler | effort | verdict |
|---|---|---|---|---|
| **Batsim / SimGrid** | job scheduling on a validated CPU/network engine; decision process is an external process | high: jobs with profiles, time limits, external allocator callback; trace replay built in | 3–5 days | **primary** |
| **SimGrid alone** (C++/Python) | CPU + link models, flow-level network | medium: you write the scheduler loop yourself | 3–4 days | fallback if Batsim is unavailable |
| **CloudSim Plus** | deadline/EDF-style VM scheduling; widely used for EDF validation | medium: CPU as VMs, deadlines as cloudlets; no per-epoch quota | 2–3 days | **secondary** |
| **EdgeCloudSim** | edge topology + WLAN + VM capacity | low–medium: task-level, not core-second accounting | 3 days | optional |
| **iFogSim2** | tuple-based fog placement, microservices | low: application tuples, not CPU budgets | 3 days | optional |
| **FIT IoT-LAB** | real nodes, radio, energy, repeatability | none for the gateway allocator; would test firmware, not the scheduler | 2–4 weeks + access | not for this claim |
| **Grid'5000** | real multi-core hosts under controlled contention | medium: could host the gateway with real CPU pressure | 1–2 weeks + access | optional, later |

Notes from the sources:

- SimGrid is described as a framework "used by many PDC researchers for over two decades"
  with emphasis on accuracy, scalability and repeatability; the 2025 paper documents the
  extension/usability work that makes custom simulators practical [1].
- The Batsim/SimGrid edge toolkit explicitly targets "evaluation and comparison of
  scheduling and data movement policies for edge computing" and includes a replay
  injector for captured traces [2] — the closest published match to our use case.
- CGSim (SC Workshops 2025) builds on SimGrid as a "validated simulation framework" [3],
  which is independent evidence that the base engine is accepted for scheduling studies.
- CloudSim Plus is used in 2025 work to compare EDF, greedy and a deadline-aware variant
  on IoT task sets [4], i.e. exactly the baseline family a reviewer expects.
- EdgeCloudSim [5] and iFogSim2 [6] are established but model tasks/tuples, not a
  core-second budget; a 2025 benchmark study finds materially different behaviour between
  them under load [7], which is a reason not to rely on either alone.
- FIT IoT-LAB is a real, characterised, open testbed [8] and is used to parameterise
  simulators [9]; it validates node behaviour, not a gateway CPU allocator.

## 3. Primary plan — Batsim / SimGrid

Mapping (one grid, one policy set, no new tuning):

| our object | Batsim object |
|---|---|
| epoch | scheduling time step (1 s) |
| class T/E/Q job | job with `cpu` profile; T has a `bytes` payload |
| `P_opt` | total cores available to the scheduler |
| `B`, `b` | link bandwidth and job byte volume (network model) |
| `D_c` | job `time_limit` |
| `utility u_c` | job priority weight (integer) |
| realised-yield rule | decision-process callback returning allocations each step |
| ESP32 traces | job submissions replayed from `esp32-trace-summary.csv` |

Policies to port, in this order: `fair coalesce` (reference), `quota_yield_coalesce`,
`edf`, `max_weight`, `greedy_density`. Port the rule as a direct transcription of
`paper/ALGORITHM-SPEC.md` §3, not by copying Go code, so the port is an independent
implementation.

Grid: 8 and 1000 logical nodes; `g ∈ {0.5, 1, 1.5}`; the four registered workloads.
Metric: `X̃` as defined in the paper (`Y_c/V_c^off`, equal class weights).

**Acceptance criteria (register before running):**

- A1: on the CPU-bound regime, `quota_yield_coalesce` beats `fair coalesce` and the
  non-yield baselines, with the same sign as the paper (≥ 4 of 5 regime cells agree).
- A2: on the uplink-bound regime, the yield rule does not beat `fair coalesce` (the paper
  predicts a mild loss); a win there would contradict the envelope.
- A3: the ranking of `edf` / `max_weight` / `greedy_density` below `fair coalesce` holds.
- A4: absolute `X̃` is allowed to differ; only signs and ordering are acceptance-tested.
- Stop rule: if A1 or A2 fails, the paper must report the disagreement as a scope limit;
  no parameter is re-tuned to make the external platform agree.

Effort: 3–5 days (SimGrid install, decision-process skeleton, trace replay, one grid).
Risk: Batsim's job model has no per-epoch quota semantics; the port must implement quotas
inside the decision process. This is expected and is why the port is a real test.

## 4. Secondary plan — CloudSim Plus

Use cloudlets with deadlines and three VM classes; implement the same weight function in a
`CloudletScheduler`. Purpose: check A1/A3 in a second, independently maintained code base
with a different CPU abstraction. Effort 2–3 days. If CloudSim Plus disagrees on ordering,
report it; do not merge the two results into one number.

## 5. What is deliberately not proposed

- Re-running the ESP32 field test: it tests the data path, which is already validated
  (24/24), and cannot separate policies with three boards.
- FIT IoT-LAB: it would validate firmware and radio, not the allocator; the paper's claim
  is about gateway CPU allocation.
- A third self-written simulator: it would add work without adding independence.

## 6. Sources

1. H. Casanova, A. Giersch, A. Legrand, M. Quinson, F. Suter, "Lowering entry barriers to
   developing custom simulators of distributed applications and platforms with SimGrid,"
   *Parallel Computing*, vol. 123, 2025. doi:10.1016/j.parco.2025.103125.
2. A. A. Da Silva et al., "Evaluating Computation and Data Placements in Edge
   Infrastructures through a Common Simulator," SBAC-PAD 2020.
   doi:10.1109/sbac-pad49847.2020.00020.
3. S. S. Vatsavai et al., "CGSim: A Simulation Framework for Large Scale Distributed
   Computing Environment," SC Workshops 2025. doi:10.1145/3731599.3769277.
4. A. Hamada, J. Škrinárová, "Experimental verification of the performance of the iEDF
   scheduling algorithm for IoT tasks in an Edge cloud system," 2025 (CloudSim Plus).
5. C. Sonmez, A. Ozgovde, C. Ersoy, "EdgeCloudSim: An environment for performance
   evaluation of edge computing systems," *Trans. Emerging Tel. Tech.*, 2018.
   doi:10.1002/ett.3493.
6. R. Mahmud, S. Pallewatta, M. Goudarzi, R. Buyya, "iFogSim2," arXiv:2109.05636.
7. F. Bendaouch et al., "Benchmarking IoT Simulation Frameworks for Edge–Fog–Cloud
   Architectures," *Future Internet*, 17(9):382, 2025. doi:10.3390/fi17090382.
8. G. Z. Papadopoulos et al., "Thorough IoT testbed characterization: From proof-of-concept
   to repeatable experimentations," *Computer Networks*, 2017.
   doi:10.1016/j.comnet.2017.03.012.
9. P. Coelho et al., "IoTEventSim: an Event-Driven Simulator for Large-Scale IoT
   Applications in Cloud–Fog–Edge Architectures," SBC 2025 (parameterised from FIT
   IoT-LAB measurements).

## 7. Next step

Install SimGrid + Batsim in an isolated directory, port `fair coalesce` first and verify
that its `X̃` is within ±5 % of `schedsim` on the same 8-node workload. Only then port the
yield rule. A port that cannot reproduce the reference policy is a port bug, not a result.
