# What to do the moment the 1 h run ends

State: PID 17504 (`gatewayingest`, adaptive, pinned, Q 40/s, 150 batch/s) ends ~61m40s;
`loadgen` (17533) ~100 s earlier; `tegrastats` sampler ~equal. Three boards
(`esp32s3-01`, `esp32d-01`, `esp32cam-01`) publish ~16 batch/s in total and will flow
again once the ledger drains.

## Step 0 — collect (5 min, no new run)

```bash
ssh root@100.80.1.14 'ps -p 17504 >/dev/null || echo DONE'
scp root@100.80.1.14:/tmp/epoch-long.csv /tmp/power.csv root@100.80.1.14:/tmp/gw-long.log .
```
Compute and record in `validation/hil/CALIBRATION.md`:
- total samples delivered = sum(acked) x 40, wall time, **J/sample** = P x t / samples;
- X~ drift: mean of first quarter vs last quarter (**accept < 5 %**);
- drop rate from `t_drops` and queue saturation;
- temperature/clock from a second `tegrastats` capture (already in the log).
- Acceptance: if drift > 5 % the 1 h result is reported as "device drifts" and the
  paper keeps the 20 s runs only.

## Step 1 — energy per arm (60 min, device)

Six arms x 10 min, same pinned configuration, power sampler running:
`fair, yield, greedy, edf, max_weight, strict_priority`.
- Acceptance: J/sample for each arm, with the same 150 batch/s offered load, so the
  energy column is measured for every row of the comparison table.

## Step 2 — close the calibration (35 min, device)

`python3 validation/hil/calibrate.py --reps 5` (10 cells x 5).
- Fit `c_E(payload, concurrency)` and `c_T(payload)`; report residuals.
- State the ±10 % validity window for the constant-cost assumption the paper uses.
- Acceptance: a table of 50 measurements plus the fit; `calibration.jsonl` committed.

## Step 3 — repetitions to n >= 10 (50 min, device)

adaptive n=10 and greedy n=9 are done. Run 10 each for
`fair, yield, edf, max_weight, strict_priority`.
- Acceptance: per-arm mean ± CI95 and a paired bootstrap of adaptive vs each arm.

## Step 4 — parallel, no device

- **F** already finished: 5 seeds x 6 policies x 5 workloads in
  `validation/batsim/results/seeds-matrix.jsonl`; produce the mean ± SD table.
- **D**: the allocator was reverted, so the frozen tables match the code again. Verify
  with `paper/reproduce.sh` (16 pages) and tag the evidence commit; no re-freeze needed.
- Update `validation/REVIEW-Q1.md` with the final status of all seven weaknesses.

## Step 5 — paper edits (after steps 1-3)

1. Contribution sentence: regime-aware weight selection (not realised yield alone).
2. Pipeline boundary subsection: fused-job model, ceiling `1/(c_T+c_E)`, hardware proof
   that strict priority is 38 % worse.
3. Energy paragraph: J/sample for six arms (step 1).
4. Replace the assumed `c_E` with the fitted value + sensitivity band (step 2).
5. Hoeffding/Chernoff bound on X~ in the theory section.
6. Threats: one device, synthetic Q, 1 h horizon, model boundary.
- Acceptance: 16 pages, 0 overfull, 0 undefined; every number traceable to a script.

## Step 6 — package and submit

Tag `q1-submission`, archive `validation/` + recipes, write the cover letter
(novelty vs cgroup shares, strict-priority EDF, MaxWeight) and the data-availability
statement. Target IEEE IoT-J, fallback IEEE Access.

## Time budget

| step | device | desk |
|---|---|---|
| 0 collect | — | 5 min |
| 1 energy/arm | 60 min | 10 min |
| 2 calibration | 35 min | 20 min |
| 3 repetitions | 50 min | 15 min |
| 4 (F, D) | — | 30 min |
| 5 paper | — | ~1 day |
| 6 package | — | ~2 h |
