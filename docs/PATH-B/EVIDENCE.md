# Path B evidence — merged record (single file)

This file merges the 40 former `docs/PATH-B/*.md` records (pre-registrations,
amendments, interim notes and results) into one document. Numbers and verdicts
are copied unchanged from the original result files; the originals remain in
Git history (state before commit `008a2bf`). Raw data files are untouched and
still live under `validation/hil/data/`, `validation/q1-gate/`, `validation/q1-het/`.
Pre-registration rule stands: nothing below was retuned after holdout; B6/E8
are never rerun under the same name.

## 1. B0/B1 gates and Route 1 (sharded ingest)

Definitions (B0, after fixing two unit errors — `admitted` counts batches, and
`work_T/work_E` are cumulative): `c_T = work_T/admitted`, `c_E = work_E/egress_batches`,
`rho = c_E/c_T`. Real work crosses `rho0 = 3` only at small batches (256 samples:
`c_T` 0.09 ms, `c_E` 0.31 ms, rho 3.49; 16384 samples: rho 0.42), but B1 failed in the
original implementation because ~96% of the per-batch wall budget was the epoch-loop
ledger path (~12 ms/batch), so the CPU bound could not bind.

Route 1 (sharded MQTT ingest: N `-broker-in` clients, one handler/mutex/snapshot/ledger)
closed B1: accepted ingest **8,943 msg/s** (gate ≥2,500), `rho` **9.99** (gate ≥4), `c_T`
0.043 ms, `c_E` 0.426 ms, gateway 96% of one core. At 3.2× over-offer the campaign load
for B2 was fixed at offered ≈ 1.0× capacity.

## 2. The `rho > 3` selector — rejected in three configurations

Claim withheld, no retuning of `rho0 = 3`. Same binary, weight rule only.

| configuration | binding constraint | best arm | `adaptive` | shortfall |
|---|---|---|---:|---:|
| B2 spool, no window (32 sensors, n=10) | egress quota, core 0.65 | `yield` 32,828 | 25,670 | **−22%** |
| B2-ACK pilot, window 64, QoS 1, 40/s | ack RTT, core 0.36 | `yield` 4,169 | 3,473 | **−17%** |
| B2-ACK, window 512, QoS 0, 120/s (n=3) | window + core, CPU 0.56–0.73 | `yield` 8,755 | 7,432 | **−15%** |

B2 C-HIGH detail: backlog 34,345 commits (delivery 0.918) > yield 32,828 (1.000, 0 drops) >
fair 31,870 > adaptive 25,670 (0.866, 3,980 dropped batches). Below threshold (C-VLOW,
rho ~1.2) all six work-conserving arms commit exactly 19,168 batches — the choice does not
matter there. Criterion (2) (within 5% of better branch) failed; criterion (1) failed on
C-LOW records. Mechanism: protecting egress by starving ingest drops data without buying
commits (ingest 0.09 ms vs egress 0.37 ms per batch). The B2 interim report (n=4) showed
the same ordering and is superseded by the final n=10 result. Spool caveat: pre-fix spool
runs never incremented `earned`, so spool `yield` arms ran prior-density weights
(see §7); the selector rejection also rests on the ACK-mode cells, which are unaffected.

## 3. Envelope audit (Gate 1) and proposition restatement

On the real allocations (B2 C-HIGH medians), the **balance leg is anti-correlated** with
telemetry service (satisfied by greedy/max_weight/adaptive/backlog serving 0.28–0.32 of T
demand, violated by yield/fair serving 0.46–0.50) and the **headroom leg is negative in
every measured epoch**. Both legs are demoted to a fluid-relaxation diagnostic; the
surviving empirical envelope condition is **acknowledgement in the loop** (sign agreement
5/6 existing cells). The proposition is restated as a statement about the fluid relaxation
only (A1: completion requires both stages — fails under spool egress; A2: fixed core split —
fails with ledger/publish/Q overhead; A4: stable queues — fails under overload; A5: unlimited
outstanding work — fails with `-inflight-max`), with `X = min(D, f_T/c_T, f_E/c_E)`.

## 4. B6 blind envelope test — PASS (sign 3/4, rank 4/4)

Predictions hashed before runs (`b6-blind-predictions.sha256` =
`525e8737…cea9`, hash matches). 160 runs (4 cells × 4 arms × 10 reps; data
`validation/hil/data/b6-blind.jsonl`):

| cell | egress | yield | fair | greedy | backlog | observed | predicted |
|---|---|---:|---:|---:|---:|---|---|
| C1 | spool 256/batch | 14,331 | 14,329 | 14,324 | 14,333 | 0 (+0.0%) | `−` miss |
| C2 | spool 4096/batch | 4,294 | 4,293 | 4,292 | 4,295 | 0 | `0` hit |
| C3 | ack window 512 | 9,775 | 9,623 | 9,585 | 9,567 | +1.6% | `+` hit |
| C4 | ack window 64 | 4,722 | 4,462 | 4,391 | 4,382 | +5.8% | `+` hit |

Primary (sign ≥3/4): **PASS 3/4**. Secondary (rank ±1 ≥3/4): **PASS 4/4**. Paired yield−fair effects recomputed from `b6-blind.jsonl` (n=10/cell):
C1 +0.01% [−0.11%, +0.13%], C2 +0.03% [−0.06%, +0.11%],
C3 +2.20% [−6.85%, +11.25%], C4 +6.42% [−2.35%, +15.20%] — every 95% CI includes
zero, so B6 is sign/rank support, not per-cell significance. Caveat recorded
in the original result: spool cells were under-loaded (8 sensors, spread 0.06%), so the
spool side of the envelope remains untested by B6 — not refuted. Never rerun under this name.

## 5. Q1 baseline confrontation (simulator)

Policies: yield, fair, DPP adaptation, WF²Q, EEVDF, Whittle, MaxWeight; metric `X_tilde`.

- **Grid 1 (original prereg):** non-informative — quota variants tie at demand met/capped.
- **Amendment grid G1–G6 (seed 1):** yield ties fair/WF²Q/EEVDF exactly in all cells
  (e.g. G5: 0.6696 for all quota variants; G6 DPP 0.4474, Whittle 0.0209). Mechanism:
  in `schedsim` defaults E/Q demand is tiny next to T, so max-min hands T the remainder
  under almost any weights.
- **Amendment 2 (eval gate workloads, seeds 7–9, 168 runs):** paired deltas over 24 cells —
  fair +0.0836 (12W/12T/0L), DPP +0.2798 (12/12/0), WF²Q +0.0841 (12/12/0),
  EEVDF +0.0103 (6/18/0), Whittle/MaxWeight +0.1708 (24/0/0). In the coalesce
  (E-dominant) suite yield beats fair/WF²Q/DPP/Whittle/MaxWeight **12/12 cells**; vs EEVDF
  it never loses but does not separate.
- **Amendment 3 (heterogeneous, seeds 7–9):** exact tie in 12/12 cells
  (yield−fair/WF²Q/EEVDF = 0.0000). EEVDF separation attempt **fails**; EEVDF remains
  not separated from realised-yield.

## 6. Hardware cells: H1 scarce/ACK-bound and E-dominant

**H1** (3 real ESP32 boards → Jetson gateway 1 core real gzip+HMAC → HomeServer paper
backend; 56/56 runs; data `validation/hil/data/h1-boards.jsonl`). Scarce cell (window 64),
mean DB delta/run: eevdf 342.8, wf2q 340.8, **yield 338.0**, fair 335.8, backlog 326.8,
dpp 325.0, greedy 319.8. Yield vs best baseline EEVDF **−1.4%** (preregistered pass needed
≥+5% with paired 95% CI lower bound > 0; all CIs include zero) — **primary FAIL**.
ACK-bound cell (window 512): yield 345.0 vs fair 342.5 (+0.7%, inside the 2%
non-inferiority bound) — PASS on its weaker criteria.

**E-dominant** (Jetson, 4 loadgen sensors × 60 batch/s × 1024 samples, `-q-rate 400`,
window 512, 15 paired blocks × 5 arms): eevdf 1200.8, wf2q 1188.5, greedy 1167.1,
fair 1142.7, **yield 1121.9**. Yield vs EEVDF **−6.6%** (95% CI [−175,+17]); every CI
includes zero — **primary FAIL**. Provenance warning: `validation/hil/data/edominant.jsonl`
was overwritten by an aborted v2 attempt (14 partial rows, removed from worktree
in `ea0ebba` cleanup; recoverable in Git history); the numbers above are
the ones analysed at run time from the complete 75-run dataset and cannot be recomputed
from the current JSONL. Unregistered pilots (+13–15% vs EEVDF) reversed under the
registered run and are recorded as noise.

Verdict carried into the paper: on measured hardware realised-yield ties the
fair-queueing family (fair/WF²Q/EEVDF) within noise; the IoT-J novelty claim is withdrawn
to the simulation regime. No further weight variants were tried (§10).

## 7. Spool, floors, Q and ACK cells

- **Gate 5 audit:** Q is quota-enforced from the allocator share but is a registered
  synthetic load (`-q-rate`, 200 ms deadline), never node traffic; the budget only bites
  under `-wc`. Deadline floors/starvation insurance were **not wired** in the binary that
  produced the hardware numbers (zero `WUrgent`/`Starv`); they are wired in the current
  binary with a `-floors` toggle. E8's older audit (pre-B6) is superseded by this.
- **Floors A/B (B6 C4 config, n=6):** inconclusive on throughput — on 4244 vs off 4378
  commits excluding one collapsed harness-failure rep (kept in record; data
  `floors-ab.jsonl` was removed from worktree in cleanup, in Git history).
- **Starvation cell:** prediction not supported — max zero-`f_E` run 4–5 epochs in both
  arms (insurance trigger at 5 essentially never fires at this load); egress 681 (on) vs
  627 (off), n=3. No floors benefit claimed.
- **Full-load spool cell + fixed-binary rerun:** first cell refuted/implausible under
  shared-CPU variance (CV ≈35%); the rerun (Jetson, n=10/arm, manipulation check
  earned_T > 0 in 10/10) gives backlog 1654, yield 1598, fair 1498, greedy 1456 commits —
  all paired CIs include zero (yield−greedy +142, CI [−496,+780]). Spool arms are
  indistinguishable at this harness.
- **Earned-accounting correction (applies to B2/B6/E6 spool cells):** pre-fix spool mode
  incremented `committed` but never `earned[T/E]`, so spool `yield` arms ran
  prior-density weights. ACK-mode results are unaffected.
- **ACK significance cell:** stopped early by owner decision at 34/50 records (17 blocks,
  partial pairs); excluded from all claims. Partial paired delta over first 12 complete
  pairs was −41.8 batches (trending against yield). Partial data retained with
  stopped-early marker (removed from worktree in cleanup; in Git history).

## 8. Paper stack deployment, E9 sweep, durability

Trimmed backend (`backend/cmd/cloud3`) on HomeServer (`iot_paper` DB, full platform
untouched; migrations applied with documented deviations on throwaway copies — the
trimmed set now applies cleanly on fresh volumes, see `backend/docs/PAPER-BACKEND-SLICE.md`).
Flow (laptop loadgen → Jetson broker/gateway `yield` → HomeServer paper Mosquitto →
Postgres → ACK): run 1 persisted **1030/1030** egressed batches (263,680 samples);
run 2 persisted 4096-sample batches the old stack silently rejected (+137 messages,
+561,152 samples; totals 1167 / 824,832).

E9-style sweep (2 sensors × 256 samples, window 64, 1-core gzip+HMAC): at 40/120/240
batch/s/sensor, egressed = persisted (1058 / 2261 / 2118 batches; DB delta +5,437 batches
= +1,391,872 samples exactly). Backend rejected none at any rate; saturation is
gateway-side (~120 batch/s egress). Data: `validation/hil/data/paper-stack-sweep.jsonl`.

Durability drill: gateway killed −9 with 578 ledger rows pending; restart reloaded and
drained them (DB +538 messages; gateway committed 560, difference = duplicate re-egress
deduped by the backend). Semantic gating with 3 real boards (30 s): ingested 418,
coalesced 134, committed 250 — coalescing only on the S3 `latest` stream
(+5 persisted vs +126/+121 history streams).

## 9. Regression bench (5 gateway binaries, same cell)

One fixed cell per binary (policy `yield`, 8 sensors × 40 batch/s × 256, window 64,
gzip+HMAC, 20 s; identical admitted load 4472): v1 pre-floors 198.8 egress/s,
v2 floors 190.0, v3 sysreview fixes 227.5, v4 spool fix 219.1, **v5 current 255.4** —
no monotonic degradation; accumulated fixes did not drag throughput.

## 10. Rejected variants (summary; not part of the submitted rule)

Weight-level variants tried on top of realised-yield — none separated and none ported:
in-flight credit (identical to plain yield); marginal window (worse: coalesce sustained
0.4009 vs yield 0.5881); lag amplification (hardware scarce −0.7% vs yield, CI includes 0);
admission discount (0.5569 vs 0.5881); cost-normalised (wins one sim cell, reversed on
hardware pilots, inflated late queries); marginal-normalised (loses coalesce cells).

Mechanism probes — all rejected in the simulator and not ported: ACK-clocked admission
(harmful, X̃ 0.34–0.58 on coalesce cells), chain ordering/chain-index (inert to harmful),
bulk egress (inert; measured fixed cost is deliberate crypto, not publish setup),
rolling-horizon MPC (short-horizon objective harmful; not a fair test of MPC with a
terminal value function), latest-start batch selection LSBS (ties homogeneous cells,
loses heterogeneous ACK cells, e.g. 0.4211 vs yield 0.5343). The `rho > 3` selector (§2)
is likewise rejected and must not be retuned or revived without a new pre-registration.

## 11. Laptop-path re-measurement (post-cleanup, standard cell)

After trimming the tree to the submitted rule, the full path was re-measured locally
(loadgen simulated nodes → gatewayingest `taskset` 1 core, gzip+HMAC → backendstub
durable commit-before-ACK; n=1/arm, not preregistered). Low cell (2×40 batch/s): both
arms persisted 2398/2398 (1.000). Saturated cell (2×120 batch/s × 256 samples, 20 s,
offered 4798): yield persisted **2509** batches vs fair **2244** (+11.8%; 642,304 vs
574,464 samples), X̃_gw 0.626 vs 0.526, at the cost of 10 late queries. Data:
`validation/hil/data/laptop-path.jsonl` + `laptop-path-*.csv`.

## 12. R1 separation cell — PRE-REGISTRATION (written before any R1 run)

Question: can realised-yield be separated from the fair-queueing family
(EEVDF / WF²Q / fair adaptations) on real gateway hardware in a regime
designed for the weight signal to bite? Prior attempts failed: H1 scarce
(yield −1.4% vs EEVDF), E-dominant (−6.6%), simulator Amendment 3 (exact
ties). Mechanism analysis says the failures share a cause: class demands
were either met within the horizon or capped by the credit window, so the
weight signal never differentiated. This cell changes the regime, not the
criterion:

- **Topology (real hardware):** laptop `loadgen` (2 sensors × 120 batch/s ×
  256 samples, 45 s) → Jetson broker :8883 → Jetson `gatewayingest`
  (fresh arm64 build of current source, `taskset -c 0`, `-ccpu 1`, real
  gzip+HMAC egress, `-inflight-max 64`, `-q-rate 100`, measured EWMA egress
  cost, fresh ledger per run, gateway duration 60 s) → HomeServer paper
  Mosquitto :18883 → deployed `cloud3-paper` → Postgres `iot_paper` → ACK.
  Declared deviations from H1: simulated nodes instead of ESP32 boards
  (identical wire protocol; radio/SRAM are not part of the scheduler
  mechanism), stricter 1-core pinning, longer 45 s load and q-rate 100 so
  class demands are comparable and the cumulative yield estimator has time
  to differentiate.
- **Arms:** yield, eevdf, wf2q, fair — same binary, weight rule only.
  6 paired blocks, order rotated per block (24 runs).
- **Primary metric:** per-run `processed_messages` DB delta for `gw-test`
  (bracketed counts, H1 convention). **Primary criterion (frozen, same bar
  as H1/E-dominant):** yield beats the best baseline mean by ≥5% AND the
  paired (by block) 95% CI lower bound of yield−best is > 0. Anything else
  is a fail; no retuning after seeing results.
- **Secondary:** yield−fair paired CI; per-arm means; manipulation checks
  (offered = admitted, window_blocked > 0 in most runs, gateway CPU from
  epoch CSVs). Raw record: `validation/hil/data/r1-separation.jsonl`.
- Result will be appended below this registration regardless of outcome.
- **Amendment (harness fault, before any valid run):** the first three
  attempts (block 1: yield/eevdf/wf2q) produced `db_delta = 0`, `acked = 0`,
  egress stuck at the 64-batch window. Diagnosis from the backend log:
  every batch rejected `unknown_sensor` — `gw-test` in `iot_paper` only had
  the ESP32 board sensor ids seeded, not the loadgen ids `sensor-00/01`.
  Provisioning fault, not a result: those runs are excluded, the sensors
  and their twin graph were seeded, and the cell was restarted clean from
  block 1. No criterion, arm, load or duration changed.

- **Result (24/24 runs, after restart): FAIL on the primary criterion.**
  Means (DB delta/run): eevdf 4730.8, yield 4684.3, wf2q 4671.2, fair 4379.8.
  Yield vs best baseline (EEVDF): **−1.0%**, paired diffs by block
  [+1712, −2400, +1060, −1945, +2500, −1206], 95% CI [−2212, +2119], 3W/3L.
  Yield−WF²Q +0.3% (CI [−2485, +2511]); yield−fair +7.0% mean but CI
  [−1769, +2378] includes zero. Manipulation checks pass (window blocked
  ~100/120 epochs every run; admitted ≈9,500–9,900 of 10,798 offered), so
  the cell was in the intended ACK-bound regime — but run-to-run spread
  (SD ≈1,200–1,400, ~25% of the mean) swamps arm effects at n=6. Even in a
  regime built for the weight signal to bite, realised-yield does not
  separate from EEVDF/WF²Q/fair on hardware. Data:
  `validation/hil/data/r1-separation.jsonl`.

## 13. R2 efficiency-heterogeneity cell — PRE-REGISTRATION (written before any R2 run)

Question: in a regime built from the yield mechanism itself — persistent
per-class efficiency heterogeneity with a non-CPU cap on one class — does
realised-yield separate from the fair-queueing family on a real
gateway+backend path? Rationale (from §5–§6 mechanism analysis): static or
lag-based weights keep granting CPU by entitlement/share; yield grants by
measured earned-per-core-second, so a class whose completions are capped by
a non-CPU limit (here: tight query deadlines) loses weight automatically.
EEVDF's lag term may partially mimic this, so the primary bar is unchanged.

- **Topology (all-local for variance control):** laptop `loadgen` (2 sensors
  × 120 batch/s × 256 samples, 45 s) → local TLS broker :8883 →
  `gatewayingest` (current build, `taskset -c 0`, `-ccpu 1`, real gzip+HMAC
  egress, `-inflight-max 64`, `-q-rate 300`, `-q-deadline 50ms`, fresh ledger
  per run, gateway duration 60 s) → `cloud3-paper` (current build) →
  local Postgres container (trimmed migrations) → ACK. Simulated nodes are
  declared: the scheduler mechanism sees identical wire traffic; radio/SRAM
  are not part of it.
- **Arms:** yield, eevdf, wf2q, fair. 8 paired blocks, order rotated per
  block (32 runs), fresh gateway DB per run, DB-delta bracketing.
- **Primary metric/criterion (frozen, same bar):** yield beats best baseline
  mean by ≥5% AND paired (by block) 95% CI lower bound > 0.
- **Secondary:** yield vs fair and vs wf2q paired CIs separately.
- **Manipulation checks:** Q completion fraction low under the 50 ms deadline
  (q_answered/(q_answered+q_late) reported per arm); per-class work shares
  from epoch CSVs differ by arm (yield's Q share below fair's); window
  blocked > 0 in most runs; admitted ≈ offered sent.
- Raw record: `validation/hil/data/r2-efficiency.jsonl`. Result appended
  below regardless of outcome. No criterion changes after seeing runs.
- **Amendment (infra fault, before any valid run):** the first five attempts
  produced no CSVs and `db_delta = 0`: the `/tmp/x3ca` certificate directory
  had been cleaned from the machine and the local broker had exited, so every
  binary failed at CA load. Provisioning fault, not a result: attempts
  excluded, certificates regenerated and broker restarted, cell restarted
  clean from block 1. No criterion, arm, load or duration changed.
- **Amendment R2b (manipulation failure in v1, before any analysed run):**
  the first 15 attempts under the v1 parameters are **excluded**: measured
  Q completion was 99.2–100% at the 50 ms deadline (the synthetic query is
  a ~1 ms SQLite count, so the deadline never binds), and with window 64
  over a loopback backend every arm persisted 7,161–7,336 batches (spread
  2.4%) — throughput was window/RTT-bound, not CPU-bound, so the weight
  signal had nothing to act on. Excluded pilot (not analysed): at
  `-q-deadline 1ms` with no window cap, Q completion falls to 79.7% and
  egress becomes CPU-bound (window_blocked = 0, inflight grows).
  **R2b parameters (frozen now):** `-q-deadline 1ms`, no `-inflight-max`
  (unbounded window), everything else unchanged (arms, 8 blocks, load,
  durations, primary criterion). Manipulation checks for R2b: Q completion
  fraction ∈ [0.2, 0.9] per arm reported; window_blocked ≈ 0 expected.

## 14. R3 spool-corner cell — PRE-REGISTRATION (written before any R3 run)

Envelope completion probes (R2–R4) map one axis each; every cell is
registered before its runs and reported regardless of outcome, so the
envelope gains both a predicted-win region and predicted-null/loss regions.

- **Region:** acknowledgement *off* the critical path (spool egress,
  `-spool`), with the same efficiency heterogeneity as R2 (q-rate 300,
  50 ms deadlines). Envelope theory prediction: yield does **not** separate
  here (B6 spool cells tied; fixed-binary spool rerun tied; R1-grid spool
  corner favours density order). A ≥5% win with CI > 0 would refute the
  current envelope statement and be recorded as such.
- **Topology:** all-local as R2, plus `-spool <dir>` on the gateway (fresh
  dir per run; spool drainer ships to the same Postgres backend, DB-delta
  metric unchanged). Load: 2 × 120 batch/s × 256 samples, 45 s; gateway 75 s
  (drain window so the spool empties before exit).
- **Amendment (before any R3 run):** query deadline is **1 ms**, not the
  50 ms originally written here — the R2 manipulation audit showed 50 ms
  never binds (Q completion 99–100%). Everything else in this registration
  is unchanged.
- **Arms/blocks/criterion:** yield/eevdf/wf2q/fair, 6 paired blocks rotated,
  same frozen primary bar (≥5% + paired CI lower bound > 0 vs best baseline).
  Raw record: `validation/hil/data/r3-spool.jsonl`.

## 15. Envelope predictor exploration — sim-trained, hardware transfer fails (negative result)

Question: can a small predictor over measurable cell features forecast the
sign of realised-yield's advantage (vs fair) before running a cell?
Training data are simulator cells only; hardware cells are held out.

- **Sweep:** 96 configurations from `schedsim` (temporary sweep driver,
  deleted after use): rate {150, 600} × E-bytes {4 KiB, 2 MiB} × AckDelay
  {0, 1, 4} × homogeneous/heterogeneous nodes × ELatestFrac {0, 0.5} ×
  seeds {7, 8}, contended budget (CCpu 0.03). Policies: yield, fair, EEVDF,
  WF²Q. Features (config-derived): ack_loop, log1p(ack_delay), log saturation
  (offered work / P_opt), log E-share, log Q-share, min-class comparable
  share, heterogeneity flag. Target: yield − fair > 0.005 (win).
- **Fit:** L2 logistic regression (numpy, standardised features).
  Leave-one-out accuracy on sim cells: **95.8%** (majority baseline 54.2%).
  Largest coefficients: E-share +2.33, saturation +1.48, Q-share −1.10,
  ack_delay −1.02, comparable −0.41. Note: in this sweep the win-vs-fair and
  win-vs-best labels coincide on all 96 cells (no cell where yield beats
  fair but not EEVDF/WF²Q), so the sweep cannot teach the vs-best distinction.
- **Transfer to hardware cells (held out, hand-mapped features from records):**
  E4-real-gzip, H1-scarce, H1-ack-bound, E-dominant, B6 C1–C4, R1 = 9 cells.
  The sim-trained model predicts win-probability ≈ 0.00 for every hardware
  cell: 6/9 "correct" by predicting not-win everywhere, missing all three
  actual wins (E4, B6 C3, B6 C4). **Transfer fails** — config-proxy feature
  scales do not carry across domains; a usable detector needs measured
  (same-scale) features on both sides.
- **Frozen predictions recorded before R2/R3 outcomes are analysed:**
  R2 (efficiency-heterogeneous, ACK-bound): predict **not-win** vs fair
  (model p≈0.00; disagrees with the §13 mechanism hypothesis — the
  disagreement itself is the test). R3 (spool): predict not-win/tie.
  R4 (regime shift, not yet run): predict not-win vs fair.
- **R2 check (2026-12-10):** frozen prediction for R2 was not-win; R2b
  outcome is not-win vs best baseline (see §13 result) — predictor correct
  on this cell, mechanism hypothesis wrong.
- **R3 check (2026-12-10):** frozen prediction was not-win/tie; R3 outcome
  is not-win vs best baseline (see §14 result) — predictor correct again
  (2/2 frozen hardware predictions).
- **R4 check (2026-12-10):** frozen prediction was not-win; R4 outcome is
  not-win vs best baseline (§16) — predictor 3/3 on hardware cells, with
  the caveat that it predicts not-win for every hardware feature vector
  tried, so the record is consistent with a base-rate artifact.
- **Conclusion:** the sim-trained envelope predictor is a negative result
  and is **not** implemented in the gateway or simulator (no `PredictEnvelope`
  code was added; a measured-feature version remains future work, consistent
  with the manuscript's statement that no online boundary detector has yet
  passed a pre-registered test). Predictor fitting code and sweep CSV were
  exploratory artifacts, not committed.

- **Result R2b (32/32 runs): FAIL on the primary criterion.** Means
  (persisted batches/run): fair 7468.5, eevdf 7273.8, yield 7130.8,
  wf2q 6986.5. Yield vs best baseline (fair): **−4.5%**, paired diffs
  [+52, −1470, +33, −332, +1167, −292, −1017, −843], 95% CI [−1012, +337],
  3W/5L. Yield−eevdf −2.0% (CI [−1146, +860]); yield−wf2q +2.1%
  (CI [−980, +1269]). Manipulation checks pass (Q completion 55–59% on all
  arms under the 1 ms deadline; window_blocked = 0; admitted = offered),
  so the regime was as designed — but allocator behaviour converged:
  Q completion fractions are nearly identical across arms, and the yield
  mechanism (cut Q weight by earn/work) produced no throughput edge.
  The §15 sim-trained predictor's frozen R2 prediction (not-win) was
  **correct**; the §13 mechanism hypothesis was not. Data:
  `validation/hil/data/r2-efficiency.jsonl`.

- **Result R3 (24/24 runs): FAIL on the primary criterion — as predicted.**
  Means (persisted batches/run): eevdf 9001.7, fair 8933.3, yield 8869.2,
  wf2q 8860.5. Yield vs best (EEVDF): **−1.5%**, paired diffs
  [−19, −868, +32, +35, +11, +14], 95% CI [−511, +246], 4W/2L — the width
  is driven by one incomplete-drain run (yield block 2: 8144); excluding
  no data, every other run in every arm lands in [8956, 9032]. Yield−fair
  −0.7% (CI [−522, +394]). Manipulation checks pass (spool mode,
  admitted = offered 10,798 every run, Q completion ≈90% on all arms).
  The spool corner is a confirmed null region of the envelope. Data:
  `validation/hil/data/r3-spool.jsonl`.

## 16. R4 regime-shift cell — PRE-REGISTRATION (written before any R4 run)

Envelope completion probes (R2–R4) map one axis each; every cell is
registered before its runs and reported regardless of outcome, so the
envelope gains both a predicted-win region and predicted-null/loss regions.

- **Region:** mid-run regime shift. Load is continuous (2 × 120 batch/s ×
  256 samples, 60 s); at load-second 25 the backend container is paused
  for 20 s (ACKs stall, credit window fills, egress stalls while ingest
  continues), then resumed. Prediction from adaptation speed: EEVDF's lag
  term rebalances faster after the shift than yield's cumulative earn/work
  averages, so yield is expected **not** to separate (predicted-loss/tie
  region). The §15 sim-trained predictor also predicts not-win here
  (recorded in §15).
- **Topology:** all-local as R2b but `-inflight-max 64`, `-q-rate 100`,
  default query deadline (200 ms), gateway duration 85 s, fresh ledger
  per run. Arms yield/eevdf/wf2q/fair, 8 paired blocks rotated (32 runs).
- **Primary metric/criterion (frozen, same bar):** total DB delta per run;
  yield beats best baseline mean by ≥5% AND paired 95% CI lower bound > 0.
- **Secondary (frozen):** recovery egress = `egress_batches` summed over
  epoch CSV rows with gateway-clock t ≥ 50 s (resume at ≈48 s).
- **Manipulation checks (amended before runs):** egress in epoch-CSV rows
  with gateway-clock t in the pause window [28 s, 48 s] ≈ 0 and
  window-blocked epochs > 0 in that window (DB counts cannot be taken
  while the container is paused); admitted ≈ offered.
- Raw record: `validation/hil/data/r4-shift.jsonl`. Result appended below
  regardless of outcome.

### 15.1 Why sim and hardware win-rates differ (audited 2026-12-10)

Breakdowns of the §15 sweep (win = yield − fair > 0.005 in X̃):

| slice | win/tie/lose | win rate |
|---|---:|---:|
| Ebytes = 4 KiB | 0 / 48 / 0 | 0% |
| Ebytes = 2 MiB (coalesce-like) | 44 / 4 / 0 | 92% |
| AckDelay 0 / 1 / 4 | 16/16/0 · 16/16/0 · 12/20/0 | 50% / 50% / 38% |
| ELatestFrac 0 vs 0.5 (E-large) | 22/2/0 both | 92% both |

Four measured causes, in decreasing order of effect size:

1. **E-load exogeneity (dominant).** In the simulator, E offered load is an
   exogenous per-epoch injection (`PendingE += EbytesPerEpoch`, sim.go),
   independent of T throughput: at 2 MiB/epoch it demands ≈0.084 core·s
   against a 0.024 core·s budget (3.5×), so the allocator's E/T split
   directly decides how much of a huge E backlog converts to utility —
   hence 92% wins. On hardware, E jobs are *produced by* T completions
   (one egress per ingested batch): E work shares measure 54–59% (R2 epoch
   CSVs) yet shifting CPU to E only drains the same pipeline — throughput
   is min(stage rates), and most weight vectors near balance tie. The sim
   win region is largely an artifact of exogenous E pressure that the
   deployed pipeline cannot generate.
2. **Cost-model placeholders.** Sim egress cost is per-byte (`CEM` 40 ns/B,
   commented "placeholder: unmeasured in the paper" in model.go) plus a
   small fixed term; hardware egress is fixed-dominated crypto
   (≈0.37 ms/batch at 256 samples, gzip+HMAC). The sweep's winning knob
   (per-byte E volume) barely exists on hardware at fixed batch sizes.
3. **Feedback exactness and lag.** Sim allocator sees exact
   offered/earned/work each epoch; AckDelay 4 already cuts the sim win
   rate to 38%. Hardware yield feedback is delayed (500 ms epochs + ACK
   drain lag; EWMA egress-cost estimate) — the same degradation applies
   to EEVDF's lag signal, so both arms converge to tie rather than yield
   losing alone.
4. **Statistical power.** Sim cells are deterministic per seed; hardware
   blocks vary with SD 12% (R2, all-local) to 25% (R1, distributed) of the
   mean. At R2's paired-difference SD (≈1,100 batches), resolving a 5%
   effect (≈357 batches) at 95% confidence needs ≈53 paired blocks —
   beyond any run so far (n=6–10). Hardware cells to date can only exclude
   effects ≳15–20%; they cannot confirm or refute 2–7% effects.

**Ablation (measured, 2026-12-10):** toggling one sim feature at a time
from the coalesce base (5 seeds × 4 policies; base mean Δyield−fair
+0.1725, win 5/5 vs fair and vs best): endogenous E
(`EbytesPerEpoch = 0`) collapses the advantage to 0.0000 on every seed;
fixed-dominated egress cost (`CEF` 8 ms, `CEM` 0, endogenous E) likewise
0.0000; long feedback alone (`AckDelay` 8, exogenous E retained) collapses
it to −0.0008. Each cause is individually sufficient to erase the sim win
region; the deployed pipeline has all of them at once.

Conclusion: the sim/hardware win-rate gap is explained, not anomalous.
The simulator's coalesce win region measures allocator behaviour under
exogenous E pressure with placeholder costs and exact feedback; the
deployed pipeline has endogenous E load, fixed-dominated egress cost,
delayed feedback and irreducible run variance. An envelope predictor
must therefore be trained on measured (same-scale) features from both
domains — the §15 transfer failure is this same gap seen from the
feature side.

- **Result R4 (32/32 runs): FAIL on the primary criterion — as predicted.**
  Means (persisted batches/run): fair 6917.2, wf2q 6902.5, eevdf 6887.9,
  yield 6752.6. Yield vs best baseline (fair): **−2.4%**, paired diffs
  [−132, +261, −369, −795, +7, +3, +6, −298], 95% CI [−434, +105], 4W/4L.
  Yield−eevdf −2.0% (CI [−343, +72]); yield−wf2q −2.2% (CI [−342, +43],
  1W/7L point-wise). Secondary recovery egress (t ≥ 50 s): yield 997.5 vs
  eevdf 1023.5 / fair 1025.4 per run; yield−eevdf −26.0 (CI [−72, +20]),
  yield−fair −27.9 (CI [−72, +16]) — direction matches the adaptation-speed
  prediction (EEVDF recovers slightly faster) without significance.
  Manipulation checks pass: pause-window egress ≈0 beyond the pre-pause
  window fill (17–64 batches = window size), window-blocked 40/40 epochs
  in the pause window on every run. Run variance is low (SD 2–4% of mean,
  all-local setup), so the cell resolves ~5% effects: yield is not ≥5%
  above any baseline here. Data: `validation/hil/data/r4-shift.jsonl`.

### 15.2 Simulator fidelity upgrade (`hwlike` preset) and what sim results mean

`cmd/eval -mode hwlike` (added to the existing eval driver, frozen modes
unchanged) mirrors the deployed pipeline inside the simulator: endogenous
E (`EbytesPerEpoch = 0`), fixed-dominated egress cost (`CEF` 8 ms,
`CEM = 0`), delayed ACK feedback (`AckDelay = 4`), contended budget.
Records: `validation/hil/data/hwlike-seed{7,8,9}.csv` (12 cells × 7 policies).

- **Win/tie/lose vs fair, WF²Q, EEVDF: 0 / 12 / 0 on every comparison**
  (mean Δ = 0.0000). The hardware-like preset reproduces the hardware tie
  pattern that the exogenous-E coalesce preset did not (92% wins).
- **Absolute level:** sim hwlike mean X̃ = 0.6569 for every arm; hardware
  final-epoch X̃_gw means are 0.634–0.651 (R4) and 0.530–0.602 (R2b, Q
  deadline-capped). The preset lands at the top of the hardware range.
- **What simulator results mean after this:** the simulator is a mechanism
  laboratory — it measures allocator behaviour under specified pressures
  (and falsified the selector, LSBS, MPC and chain probes cheaply). Its
  coalesce win region is real allocator behaviour under exogenous E
  pressure, but that pressure cannot arise in the deployed pipeline;
  quoting sim win-rates as expected hardware gains would be a category
  error. With the hwlike preset the same simulator now also reproduces
  the hardware null, which is the fidelity check §15.1 asked for.
  Remaining gap: hardware run variance (12–25% SD) has no sim counterpart
  (deterministic per seed); effect sizes below ~5% remain unresolvable
  on hardware at feasible block counts regardless of sim fidelity.

### 15.3 Simulator noise: calibrated service-time jitter

The simulator is deterministic per seed, so sim cells carry no run-to-run
variance to set against hardware block spread. `Config.Noise` (default 0 =
frozen behaviour, no RNG draw; existing tests and records unchanged) adds
a multiplicative service-time factor drawn once per run from the seeded
state RNG and applied to every job cost (T drain, E generation/enqueue, Q).
Variants measured on the hwlike preset (10 seeds × 4 workloads):

| noise model | level | X̃ CV across seeds | vs-fair outcome |
|---|---:|---:|---|
| per-job i.i.d. | 0.15 / 0.3 / 0.5 | 2.8% / 3.4% / 3.5% | 40/40 tie all levels |
| per-epoch shared | 0.15 / 0.3 / 0.5 | 2.5% / 3.1% / 3.8% | 40/40 tie |
| per-run shared (adopted) | 0.15 / 0.3 | 3.3% / 4.1% | 40/40 tie |

Per-job and per-epoch draws average out over the 40-epoch horizon; the
per-run factor at Noise 0.3 gives per-workload CV 1.6% mean (6.6% max),
pooled 4.1% — same order as the best-controlled hardware cell (R4 yield
CV 3.8%, single config). R2's larger spread (12.6%) comes from
deadline-cap dynamics the hwlike workloads do not model (sim DQ is in
epochs, hardware cap was 1 ms), not from service-time jitter alone.
Hardware-side variance reduction already in the protocol: core pinning,
all-local topology, rotated paired blocks, fresh ledger per run.
Sim noise makes future sim cells honestly powered (a 5% effect needs
either many seeds or the per-run factor accounted in CIs); it does not
change any frozen record (Noise defaults to 0 everywhere it was not set).

## Submitted rule retained

Plain terminal-ACK realised-yield weights (`quota_yield`) feeding the shared weighted
max-min allocator, with the measured operating envelope. No variant above changes it.
