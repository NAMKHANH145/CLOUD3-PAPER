# GAP-REGISTER — internal review of CLOUD-3 (Q1 draft)

Scope: read-only audit of paper (`ac9f97d` + dirty prose), frozen evidence (`4fcf644`),
Go module `CLOUD-3-GATEWAY/src`, `measurements/`, `phase-b/`.
No number, policy, seed or threshold was changed; nothing was committed.
Every entry below was checked by running the artifact, not by re-reading prose.

Legend: type ∈ {claim, reproducibility, theory, baseline, statistics, venue, release};
severity ∈ {blocker, high, medium, low}; status ∈ {confirmed, suspected, out-of-scope}.

---

## A. Confirmed by artifact

### G1 — Table XII (external baselines) and Table XIII (secondary metrics) do not reproduce
- type: reproducibility (+claim) · severity: **blocker** · status: confirmed
- Paper: `paper/CLOUD-3-CPU.tex` L969–1010 (§VI.E, `tab:baselines`, `tab:metrics`).
- Claimed source: `measurements/gate11-ablation-20261127/BASELINES-RESULT.md` §2/§4,
  grid = `trace2`, 3 corpora × `g∈{0.5,1,1.5}` × `DT=8`, n=24.
- Test: rebuilt `cmd/eval` from HEAD **and** from the frozen commit `4fcf644`
  (exported to `/tmp`, not touching the repo), then ran the exact command recorded in
  `MAXWEIGHT-RESULT.md` §4 (9 runs × 48 policies).
- Result (24 paired cells, Δ vs `fair_coalesce`):

| Policy | Paper | Reproduced (HEAD = frozen) |
|---|---:|---:|
| `quota_yield_coalesce` | +0.0018 | **+0.000034 (1/24 win; 23/24 exact ties)** |
| `quota_cap50_yield_coalesce` | +0.0005 | **−0.059813** |
| `fair_queue` | −0.0545 | **−0.001042** |
| `max_weight` | −0.1196 | −0.119602 ✔ |
| `edf` | −0.1692 | −0.122412 |
| `fifo` | −0.1791 | −0.140361 |
| `fixed_priority` | −0.1853 | −0.145551 |
| `greedy_density` | −0.1853 | −0.145551 |

  Secondary metrics (paper `fair`/`yield`, same command): `node_dropped` 111,736/96,280
  claimed vs **77,498/77,469** reproduced; `on_time_T` 0.7754/0.8223 vs **0.9697/0.9697**;
  `latp50_T` 6.708/6.229 vs **4.333/4.333**. The string `111736` appears in **no** CSV or
  markdown in the repository.
- Diagnosis: only the post-lock `max_weight` row (computed 03/12 with the documented
  command) matches. The other rows must come from an undocumented binary (`/tmp/c3eval6`,
  which had `-dt`; the frozen commit has no `-dt`) or from a different grid. `-mode trace`
  on the 11 traces gives `fair_queue` −0.0564, which is close to the paper's −0.0545, so
  the table appears to mix a `trace`-mode row set with a `trace2`-mode row set.
- Why it matters: §VI.E's narrative ("external baselines lose by a wide margin",
  "yield is positive but small", "the effect is not an artefact of X̃") rests on rows that
  cannot be recomputed. On the reproducible run `fair_coalesce` and `fair_queue` are
  identical to 3 decimals because the `trace2` traces carry no LATEST stream, so the grid
  cannot separate semantic from fair at all.
- Verification: `go build -o /tmp/c3eval_now ./cmd/eval`; the 9-command loop from
  `MAXWEIGHT-RESULT.md` §4; pair on `(file, workload)`.
- Action: (a) locate the producing binary/commit, or (b) regenerate Tables XII–XIII and
  the §VI.E text from the reproducible run, and re-freeze with a `BASELINES-CELLS.csv`
  committed next to the result. This changes no locked claim (+0.0171/+0.0964/+0.2020/
  +0.1027 are unaffected), but it changes a paper table and two sentences.

### G2 — Gate 9 jitter ensemble is attributed to the wrong arms
- type: claim → statistics · severity: **high** · status: confirmed
- Paper: L865 "Twelve intervals from the jitter ensemble are positive" and L1262–1265
  "Its jittered ensemble produced twelve positive intervals for semantic-only,
  backlog-only, and the combination across four workloads".
- Artifact: `coalesce-multiseed-20261126/GATE9-PREREG.md` locks the arms as
  `fair_coalesce`, `quota_gapdrop`, `quota_gapdrop_coalesce`. `GATE9-RESULT.md` reports
  exactly those three. `quota_yield` and `quota_yield_coalesce` do **not** exist in
  `jitter-seed*.csv` (checked policy column: 41–48 policies, no `quota_yield*`).
- Effect: the jitter ensemble supports the *old* gapdrop family, not the A1 rule that the
  paper claims. The 12/12 statement is true only if the arms are named correctly.
- Action: name the three arms tested, or drop the sentence. No new run needed.

### G3 — qmatch is promoted in abstract/intro/conclusion but never evaluated, and its
registered trace test failed
- type: claim (selective reporting) · severity: **high** · status: confirmed
- Paper: L31–32, L93 (abstract/intro), L1466 (conclusion) present the egress-paced
  "instance" as a property of the contribution; L750–752 says "qmatch shifts the boundary
  at U<1 … which is why **its gains in Table VI** are not attributable to priority alone".
  `tab:main` (L892–903) has **no qmatch row** — the cross-reference is broken.
- Artifact: `MATCH-RESULT.md` (post-lock, preregistered): trace overall +0.00133
  CI [−0.01245, +0.01492], corpus2/original negative → **FAIL**; `TMatchK` 1.5/2.0 identical
  to k=1. `CAP50-RESULT.md` FAIL as well. `Q1-CLAIM-MAP.md` §2 records both as failures.
- Effect: a variant that lost its registered test is advertised in the abstract and its
  failure is absent from the paper. `CONSISTENCY-AUDIT.md` claims these negatives are in
  §VI.E; they are not.
- Action: either report the failure in §VI.D/E and fix the Table VI reference, or delete
  the qmatch sentence from abstract/intro/conclusion and keep it as a proposition only.

### G4 — The release promise "every table can be recomputed" is false as shipped
- type: release · severity: **high** · status: confirmed
- Paper L1544–1547 (Data Availability).
- Confirmed blockers: G1; plus these artifacts are **untracked** in git while being
  required for figures/tables: `gate11-ablation-20261127/synth-coupled-grid.csv`
  (drives `f13-phase.pdf`), `WHITTLE-CELLS.csv`, `MAXWEIGHT-CELLS.csv`, `P8-CELLS.csv`,
  `P9-CELLS.csv`, `paper/bound_synth.py`, `paper/FINITE-SAMPLE-BOUND.md`, and the whole
  `phase-b/` tree.
- `paper/make_figures.py` L9 hardcodes `BASE = "/home/namkhanh/VirtualBox VMs/CLOUD-3/..."`,
  so `reproduce.sh` only works on this machine.
- Action: commit the artifact set + `REPRO-MANIFEST.md` entries, make `BASE` relative to
  the script, and add a `git ls-files` check to `reproduce.sh`.

### G5 — The phase diagram and the U/D envelope claims come from a different simulator
- type: theory / reproducibility · severity: medium-high · status: confirmed
- Paper: L743–757 + Fig. `f13-phase`: "the rule is negative at U≤0.75 … positive at U≥1.25",
  presented as "the empirical form of Theorem 1".
- Artifact: `synth_coupled.py` is a standalone Python Monte-Carlo
  (`C=4`, `lam=(2,1,1)`, `u=(1.2,1,1)`, `b=1`, `H=300`, 5 seeds), **not** `internal/schedsim`
  and **not** the calibrated constants. The paper never says so; a reader must assume the
  same simulator as every other figure.
- Action: one sentence in the caption/V.E ("separate synthetic queueing model, parameters
  in supplement"), or rerun the phase grid in `schedsim` (also gives the `-0.1305…+0.0155`
  D-sweep a common provenance with Table X).

### G6 — `+0.1056` is the increment over semantic-only, not over the previous backlog rule
- type: claim framing · severity: medium · status: confirmed
- Paper L913–918: "the backlog-specific part 10.56 points"; concluded as the value of the
  new rule.
- Artifact: `GATE5 RESULT` / `GATE5-CI-RESULT`: `quota_gapdrop_coalesce` (the previous
  combined backlog rule) is **+0.1525** on the same 36 instances. The realised-yield rule
  is +0.2020, so the *mechanism upgrade* over the prior rule is **+0.0495**, roughly half
  the +0.1056 the paper highlights.
- Action: state the closest prior variant (0.1525) next to 0.2020, otherwise a reviewer
  will read +0.1056 as "the whole backlog idea" and find the gapdrop table in the release.

### G7 — Several registered negatives are absent and the evidence cut-off is not stated
- type: claim · severity: medium · status: confirmed
- Missing from the paper while required by `Q1-CLAIM-MAP.md` §2 / `STATS-LOCK.md`:
  P4b (+0.003758 CI [−0.000531,+0.008070]), P8 guard (+0.00423 CI [−0.00113,+0.01119]),
  P9 runtime guard (−0.00043 CI [−0.00348,+0.00282]), cap50/qmatch trace FAIL, and the
  B1 online detector (0/59 probes; R2 7/11, R3 6/11 → FAIL, `phase-b/b1-online-detector/`).
- The paper says "three follow-up attempts … failed" (P1/P2/P3) but the runtime guard and
  the detector — the two most deployment-relevant failures — are not mentioned, while
  §Operational Recommendations still recommends a detector as future work.
- Action: add a dated evidence cut-off (frozen `4fcf644` + a list of post-lock exploratory
  notes) and one limitations sentence for P8/P9 + B1; no new experiment.

### G8 — `c_E` is a placeholder in code but "registered/measured" in paper and claim map
- type: code–paper consistency · severity: medium · status: confirmed
- `internal/schedsim/model.go` L114–115: `CEF … // placeholder`, `CEM … // placeholder`
  (values 200e-6, 40e-9). Paper Table I L494: "registered". `Q1-CLAIM-MAP.md` §1b:
  "gateway/backend thật, §9.2.1".
- No artifact in `measurements/` contains 200 µs, 40 ns/byte, or the 72,300 samples/s
  writer figure used in the same table.
- Action: pick one label and make code, paper and claim map agree; if the egress cost is
  derived rather than measured, say "assumed" and add it to the sensitivity sweep.

### G9 — `p = 0.041` is reported for a CI that touches zero with 3/123 activations
- type: statistics · severity: medium · status: confirmed
- Paper L1216–1219. `ENVELOPE.md` L56 gives +0.00192, n=123, p=0.041,
  CI [+0.00000,+0.00440]; `P2-RESULT.md` shows 3 activations and no p-value computation;
  `STATS-LOCK.md` §6 says "không thêm p-value".
- Action: report the CI and "3/123 activations" instead of p, or move the p-value to the
  supplement with its test named.

### G10 — Table II is stale about Gates 2/3
- type: release/consistency · severity: low · status: confirmed
- Paper L835 and L1197 say Gates 2–4 have "no result artifact". Since 03/12 the repository
  contains `GATE2-RECONSTRUCTED-RESULT.md`/`GATE3-RECONSTRUCTED-RESULT.md` (both FAIL,
  both untracked). `GATE-ARTIFACT-GAPS.md` documents this.
- Action: reword to "no original artifact; reconstructed runs also fail", commit the
  reconstructed files, or leave them out of the release consistently.

### G11 — Traceability label in STATS-LOCK for the 36-instance claim
- type: statistics · severity: low · status: confirmed
- `STATS-LOCK.md` L20 names "Gate 11" as the source of +0.2020; the producing artifact is
  `coalesce-multiseed-20261126/GATE5-CI-RESULT.md` (Gate 11 is the 32-instance ablation).
- Action: fix the source label.

### G12 — Documentation drift
- type: release · severity: low · status: confirmed
- `HANDOFF.md` still says 15 pages / 12 figures / 19 tables / HEAD `c20effc`;
  `paper/README.md` says Go 1.27.2 (actual 1.27.4); `PROPOSAL.md` predates the post-lock
  P5–P9/B1 results and must not be cited as the evidence source (not edited, per brief).
- Action: refresh HANDOFF/README at release; add a one-line "PROPOSAL is historical" banner.

---

## B. Suspected — needs a decision, not another grid

### G13 — Venue feasibility: 16 pages vs 8-page limit
- type: venue · severity: **blocker** · status: confirmed-by-count, decision open
- Measured: `reproduce.sh` → 16 pages, 13 figures, 21 tables, 40 refs,
  0 overfull, 0 undefined. Abstract is **303 words** (verify the IoT-J cap; most IEEE
  journals cap at 250).
- `SUPPLEMENT-PLAN.md` targets 12.5–13.5 pages, i.e. it **does not reach 8 pages** and
  still implies ~4.5–5.5 over-length pages ($790–$960 at $175/page). The plan is honest
  about that but the paper has no path to the actual limit.
- Figures+tables alone are ~9–10 column-pages. Reaching 8 pages requires moving most of
  Tables XII–XIV and the raw tables/figures to a supplement, not 2.5–3 pages of cuts.
- Action: decide page budget before any other edit; see Q1 below.

### G14 — Exact Whittle for the full MDP vs the relaxation that exists
- type: theory/baseline · severity: medium · status: suspected
- `whittle.go` implements an exact index for a finite-state Bernoulli/geometric-deadline
  relaxation and it is not in the paper (correctly). Paper L985–987 says the exact Whittle
  index "is not computed here". A reader with the release will find `whittle_queue`.
- Recommendation: keep the branch closed. One sentence in the supplement stating the
  relaxation result (−0.130134, 0/24) is enough; do not open the full MDP.

### G15 — Finite-sample bound exists but is neither used nor cited
- type: theory · severity: medium · status: confirmed
- `paper/FINITE-SAMPLE-BOUND.md` + `bound_synth.py`: a certified finite-horizon resource
  LP bound, valid for every policy, 18/18 cells below bound, min gap +0.0294. It is
  correctly *not* a convergence theorem, and the paper correctly says the theorem has no
  finite-sample rate.
- Risk: the artifact is untracked and unmentioned, so a reviewer sees no upper bound and
  an untracked claim in the release. Either add it to the supplement (1 page) or drop it
  from the release; do not merge it into the main text as if it supported Theorem 1.

### G16 — Lemma 2 / Theorem 1 presentation
- type: theory · severity: low · status: confirmed
- Lemma 2 proof writes `Σ a_k y_k ≤ Σ f_k = P_opt` without defining `f_k = P_opt/3`
  and relying on `a_k y_k ≤ f_k` per class. Theorem 1 is a feasibility tautology
  (optimum ≥ any feasible point), which is fine but should be stated as such so a
  reviewer does not look for hidden content. Density order `1/(aλ)` is consistent with
  `u/a` only when `λ` is equal — the paper says this correctly (L442–447).
- Action: 3 lines in the supplement proof; no claim change.

### G17 — The "operating envelope" is descriptive; three independent detectors failed
- type: claim · severity: low · status: confirmed
- Gate 15 (3/11, 2/32, 7/16), P1–P3, B1-R2/R3 (7/11, 6/11) are all consistent with
  "descriptive only". The paper says this. Residual risk is only wording in
  §Operational Recommendations ("Enable … when …") which reads as a deployable rule while
  every automated version failed. Recommend adding "manually applied" or a one-line
  pointer to the detector failures.

---

## C. Out of scope (cannot be resolved inside this project)

- Field evaluation on more than three boards (B3 blocked: no boards).
- Semantic contribution on hardware (B2 blocked: firmware emits history only).
- External independent workload / clean `rm=8/n` registration (B4 partial; Gate 10 defect).
- Exact Whittle index for the finite-horizon, deadline- and egress-coupled MDP.
- Finite-sample convergence rate of `X̃_H` to the fluid optimum.

---

## D. What is confirmed sound (do not "fix")

- `./reproduce.sh` rc=0, 16 pages, 13 figures, 21 tables, 40/40 refs, 0 overfull,
  0 undefined citation/reference.
- `go build ./...`, `go vet ./...`, `go test ./... -count=1` all green (Go 1.27.4).
- Locked numbers re-checked against their CSVs: Gate 10 +0.0171 CI [0.0020,0.0322]
  (8/16 strict, criterion 3 FAIL as registered); Gate 5/ci36 +0.2020 CI [0.1800,0.2240]
  in-sample, paired +0.1056 CI [0.0808,0.1305] (GATE5-CI-RESULT matches);
  Gate 11 8-node +0.0721/+0.1694/+0.1959 and interaction −0.0456/−0.0490;
  Gate 12 11-trace means +0.0564/+0.0955/+0.1053, 11/11 and 8/11 (recomputed from
  `GATE12-RESULT.md` table, all 11 rows match `tab:rawtrace`).
- Hardware Table XIV and XV: recomputed from `results-m5mech.csv` raw rounds
  (scarce fair 9547 rows / yield 14480 / +0.1027, 3/3; nominal yield 23.33% late);
  the M5 data-path paragraph (22587 vs 14587, +55%) is a *different* sweep (M5, 24 rounds)
  and is correct as labelled.
- M5/M5MECH are data-path + mechanism only, not field evaluation and not policy A/B —
  the paper says so.
- `max_weight −0.1196` (24/24) and `whittle_queue −0.130134` (0/24) reproduce.
- Negative results (em=0.5, Gate 6/7/8, Gate 12 losses, Gate 13 ties, Gate 14 weak bound,
  Gate 15 FAIL, P1–P3) remain in the text and in the frozen artifacts.

---

## E. Resolution log — patched this pass (paper stays 16 pages)

| ID | action taken | verification |
|---|---|---|
| G1 | Table XII regenerated on the registered 24-cell `trace2` grid with the documented command; Table XIII moved to the eleven-trace grid and regenerated from `gate12-*.csv` + one HEAD run; §VI.E text rewritten to say the trace corpus is history-only (coalescing inert) and to point the +10.53 gain at Table VI | 24-cell values: yield +0.0000, cap50 −0.0598, fair_queue −0.0010, max_weight −0.1196, EDF −0.1224, FIFO −0.1404, fixed/greedy −0.1456; 11-trace metrics: drops 106655→77798, on-time 0.4327→0.6784, p50 5.773→3.273. `reproduce.sh` rc=0 |
| G2 | Gate 9 sentence now names the three arms actually registered; §VII.D repeats it | `GATE9-PREREG.md`, policy column of `jitter-seed*.csv` |
| G3 | qmatch removed from abstract/intro contribution list; conclusion now says the variant failed its trace test; §V.E cross-reference fixed; §VI.E reports the +0.0013 (CI contains 0) and cap50 −0.0598 negatives | no "Table VI" reference remains; `MATCH-RESULT.md`, `CAP50-RESULT.md` |
| G5 | §V.E and the phase-figure discussion now state the grid comes from a separate three-class queueing model, not the calibrated simulator | §V.E text |
| G6 | §VI.C now reports the closest earlier rule (15.25) and the 4.95-point mechanism increment | `GATE5-RESULT.md` |
| G7 | §VI.D now reports the guard CI + 3/123 activations (no p-value), the failed fresh-grid/runtime guard, and the failed online probe | `P8/P9`, `phase-b/b1-online-detector/RESULT.md` |
| G8 | Table I provenance split into measured / assumed / design; `c_E` is "assumed" as the code says | `model.go` L114–115 |
| G9 | `p=0.041` replaced by the interval and the activation count, with an explicit "report no p-value" | `ENVELOPE.md` L56 |
| G10 | Table II and §VII.E now say Gates 2/3 have reconstructed reruns that fail | `GATE-ARTIFACT-GAPS.md` |
| G12 | `\texttt` policy name removed; README updated (Go 1.27.4, new docs) | grep |
| G13 | decision: keep 16 pages (user choice A); abstract still 303 words — verify the venue cap before submission | `pdfinfo` 16 pages |
| G15 | finite-sample LP bound left out of the paper and documented as supplement-only | `FINITE-SAMPLE-BOUND.md` |

Still open after this pass:

- **G4 (release):** the untracked artifacts, the absolute `BASE` path in `make_figures.py`,
  and the `phase-b/` tree. Nothing was committed; the release still needs a manifest pass.
- **G11:** STATS-LOCK source label for +0.2020 (Gate 5-CI, not Gate 11).
- **G14:** decide whether the finite-state Whittle relaxation is mentioned in the supplement.
- **G18 (new, algorithm):** the starvation floor is absolute (`1/core·s`), so it binds earlier
  as offered utility grows. Derived in `ALGORITHM-SPEC.md` §2.1; a scale-free variant is
  listed as candidate improvement #1 and must be preregistered before any run.
- **G19 (new, algorithm):** no external-platform validation yet; plan and acceptance
  criteria are in `VALIDATION-PLATFORMS.md` (Batsim/SimGrid primary, CloudSim Plus secondary).

### E.2 Update — validation environment and cleanup

- **G19 (external validation):** SimGrid 3.35 Python bindings built and smoke-tested
  (`validation/simgrid/`, `SMOKE PASS`). Finding: actors give no job-completion
  notification, so a SimGrid epoch port is circular; the validator must be Batsim or
  CloudSim Plus. Detailed pre-registered plan: `validation/PLAN.md` (V0 done, V1–V5 next).
- **G4 (release, partial):** `paper/make_figures.py` no longer hardcodes the absolute
  path; `reproduce.sh` still produces 16 pages / 0 overfull from the repo root.
- **G11 (traceability):** `STATS-LOCK.md` source for +0.2020 corrected to Gate 5-CI.
- Still open in G4: the untracked measurement CSVs and `phase-b/` are not in the release
  manifest yet, and nothing has been committed.

### E.3 Update — external harness (this pass)

- **G19:** a first external harness exists (`validation/simgrid/`): SimGrid 3.35 owns time
  and job completion; the scheduler is an independent implementation. On the four
  registered workloads the **sign** of yield−fair matches `schedsim` 4/4; magnitudes do
  not (`validation/simgrid/RESULT.md`). Batsim is blocked by missing system libraries and
  no root; the completion-callback API makes SimGrid sufficient for a job-level check.
- Full matrix now exists (`validation/simgrid/results/external-matrix.csv`, 5 policies x 5
  workloads): A1 (yield>fair, CPU-bound) PASS 4/4; A1b and A3 FAIL because EDF is above
  the baselines externally; A2 FAIL by +0.007 on the uplink-bound workload. Diagnosis:
  the harness has no node-side buffer, so EDF cannot cause the drops that make it lose
  in `schedsim`. Per the stop rule this is reported, not tuned. The paper may cite the
  yield-vs-fair sign only, and must not cite external baseline ordering.
- Still open: node buffer + drop accounting, writer-batch fidelity, then re-run A1b/A3.

### E.4 Update — Batsim is running

- Built Batsim 4.2.1 on SimGrid 3.35 (recipe: `validation/batsim/README.md`); Batsim
  now owns submission/execution/completion and the scheduler is an independent
  implementation (`validation/batsim/sched.py`).
- First matrix (`validation/batsim/results/matrix.jsonl`): yield beats fair on near
  budget (+0.275), outage (+0.094), ties burst (+0.0001) and loses on sustained
  overload (-0.033). Sign agreement with `schedsim` is 3/4; the sustained sign differs
  and is reported, not tuned.
- Open port gaps: E is not split to quota (so E is starved), no node buffer, no uplink
  model, Q quota by running count. These are the next fixes before any paper sentence.

### E.5 Update — real system runs; the rule is neutral because nothing is scarce

- Backend `readyz=200`; arm64 gateway deployed on the Jetson; v1 batches reach Postgres
  and are acked.
- Gateway ingest fixed twice: QoS 1 + one ledger transaction per epoch (timing-dependent
  loss gone), and the T-class CPU is now attributed in the handler. Without the second
  fix `work_T=0`, `WeightsFromYield` fell back to priors and returned equal weights, so
  both policies ran the same allocation and the first "yield loses 1-2 batches" reading
  was an artefact. That reading is withdrawn.
- With the rule acting, measured utilisation is **~2.5 % of one core** (T 0.0018, E
  0.0065, Q 0.0163 cores). Nothing competes, so valid fair/yield pairs differ by ±1-2
  batches with random sign (+0.0334, -0.0167). This is consistent with the rule's own
  regime condition: it reallocates work, and there is no backlog to reallocate.
- A real E-class cost was then added on purpose (`-epasses`: a numeric transform over
  each batch, measured and charged to E). At 800 passes the pair is valid and **exactly
  identical** (fair X̃ = yield X̃ = 0.711111); at 4 000/32 000 passes the transform makes
  ingest lossy, so no valid pair exists.
- **Calibration result (new):** with one ESP32-S3 board through the gateway the measured
  egress cost is **c_E = 2.73 ms/batch** against the 0.5 ms the model assumed (5.5x
  low), and ingest is 1.37 ms/batch. Offering 4.93 batch/s uses 2.4 % of one core.
- Simulator re-run with those constants (`hil_measured`, `hil_x*`): every policy is
  identical up to 8x the board rate (~40 batch/s, about 30 boards), saturation starts
  between 8x and 16x and degrades **T** only (E stays 1.00), and at 16x/32x/64x the
  fair-yield gap is +0.009 / -0.006 / -0.010 (one batch, random sign).
- **Pushed to the real limit** with an on-device generator (`cmd/loadgen`, one
  persistent TLS connection): 20 batch/s is served completely, 60 batch/s is not.
  At 60 batch/s fair delivers 14 560/47 960 samples (30 %) and yield 4 200 (9 %).
- The rule is **3x worse** there for a structural reason: only egress is throttleable,
  ingest work happens in the broker callback regardless of the weights, so a T-heavy
  weight only removes CPU from the one class that is throttled. The simulator cannot
  reproduce this because it assumes every class is quota-controlled.
- T is now throttleable (bounded queue + epoch budget), so the implementation matches
  ALGORITHM-SPEC §2 instead of only throttling egress. Verified locally at 60 batch/s
  (899 admitted, 543 queued, 0 drops).
- Instrumenting the epoch CSV exposed three defects, all fixed: the egress publish
  blocked the epoch loop (6 epochs in 25 s), the T backlog was not fed to the
  allocator, and the queue-depth column was cumulative.
- With `validation/hil/env_check.sh` passing and identical offered load, the gateway
  delivers the full trace at 60/90/120 batch/s, ~86 % at 200 batch/s and is unstable at
  300 batch/s. **Capacity is ~200 batch/s**, not the 40-80 the simulator predicted from
  a single idle-load `c_E`, so the calibrated model is conservative.
- `c_E` re-measured under load is 0.21-0.26 ms/batch, **13x smaller** than the idle
  figure, so the calibrated simulator was conservative; `gen.py` now uses 0.21 ms.
- The device saturates at ~200 batch/s while using ~10 % of one core: the limit is the
  ack/backend round trip (`inflight` grows, `pending`=0), not CPU. At 200 batch/s with
  matched offered load and alternating order, fair delivers 245 240 samples (X̃ 0.419)
  and yield 217 120 (X̃ 0.391). **No HIL benefit; fair is slightly ahead.**
- CPU-bound regime measured (`taskset -c 0`, `-ccpu 1 -ce 0.011 -epasses 4000`,
  150 batch/s, E transform 11 ms/batch so demand is ~1.7x one core): fair delivers
  81 340 samples, yield 79 520 (equal within spread). The simulator with the same costs
  gives fair 0.1000 and yield 0.1000. **Headline agreement: no gain from the rule in
  its own regime.**
- The two disagree on composition (SIM moves the yield arm to E, HIL moves it to T
  because T's measured yield per core-second is enormous): a limitation of the
  estimator, to be stated.
- Those baselines are now implemented in the gateway (weight vector only) and measured
  in the same pinned configuration: fair 81 340, yield 79 520, edf 81 360, greedy
  81 960, max_weight 81 720 samples. **All within 3 %**; the simulator's 3.8x
  prediction FAILS on hardware.
- Reason: in the model T and E are independent classes with separate utility, but on
  the gateway E is the next stage of the same job, so throughput is set by
  `1 core / (c_T + c_E)` and moving CPU between the stages only idles a pipe. The
  simulator overstates policy effects by up to 3.8x in a pipeline deployment.
- With three independent classes (Q enabled, `-q-rate 40`) on the same pinned device,
  the ranking is stable over two runs: **greedy 0.888/0.843 > fair 0.743/0.751 >
  yield 0.691/0.735** (samples 80 840/80 520 vs 76 520/76 240 vs 76 880/78 680).
  Q is answered identically by all arms (1 822-1 877, 4 late), so the gap is T/E
  throughput.
- A **regime-aware switch** was added (measured `rho = c_E/c_T`; >3 selects backlog
  weighting, else realised yield). Estimator/allocator/admission are unchanged.
  HIL pinned, Q on, n=5: adaptive 81 808 +/- 380 samples vs greedy 80 440 (n=4),
  yield 77 780, fair 76 380. SIM: adaptive equals yield in all five independent-class
  workloads (inherits +0.28 / +0.24 over fair) and beats fair/yield 2.4x in `hil_cpu`.
- Seeds: 3 Batsim seeds with +/-10 % arrival jitter give near_budget 0.3903+/-0.0005
  (fair) vs 0.6693+/-0.0003 (yield/adaptive) and outage 0.3643 vs 0.6014; the effect is
  two orders of magnitude above the seed spread.
- **Quota redistribution added** to `schedsim.AllocateCPU` and to the Batsim decision
  process: a class with no demand no longer holds a share, and remaining slack is given
  to classes that still need CPU. Effect: `hil_fused` fair rises from 0.0167 to 0.0750
  (now equal to every weight arm, as on hardware) and `near_budget` fair rises from
  0.3896 to 0.4240 while yield stays at 0.6727. The Go tests and `reproduce.sh` still
  pass (16 pages), but the frozen evidence predates this change, so the paper's tables
  must be re-frozen before submission.
- The paired-job coupled model failed (E never completed) and was replaced by a fused
  job (cost c_T+c_E, utility u_T+u_E): all weight arms now give 0.0750 and fair 0.0167,
  matching the hardware finding that no weight rule changes pipeline throughput. Fair is
  lower only because a three-class allocator with one class present leaves two thirds of
  the budget idle; unused quota must be redistributed before any claim.
- A stage-aware paired model was also implemented and diagnosed: all 320 paired E jobs are
  promoted, none completes, because the port's platform is 24 x 0.001 core so an 11 ms
  egress job costs ~11.6 epoch-slots and the E quota per epoch cannot drain the backlog.
  The fix is a units/scale rework of the port or a per-batch egress model, not a
  parameter tweak. Disabled; the coupled-regime disagreement remains the Q1 blocker.
- Remaining: cgroup/EDF baselines, energy metric, runs of seconds not hours, one
  device, no finite-sample theory.
- Consequence: the paper must not claim a real-system gain.
