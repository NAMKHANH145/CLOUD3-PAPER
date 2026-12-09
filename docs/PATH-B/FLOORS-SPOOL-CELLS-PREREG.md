# Floors starvation cell + full-load spool cell — pre-registration (written before runs)

Two closing cells from `CURRENT-STATUS.md`. Predictions and success rules
are frozen here before any run; outcomes are reported either way.

## Cell S — floors starvation regime (Jetson gateway + paper backend)

- Setup: B6 C4 stack (ACK in loop via HomeServer paper backend), policy
  `yield`, batch 4096, 2 sensors × 120 batch/s, credit window 64,
  gateway 56 s / loadgen 48 s. T floods; egress class E is at risk of
  multi-epoch zero service.
- Arms: `floors_off` = `/tmp/gw-x86` (pre-floors binary),
  `floors_on` = `/tmp/gw-floors` (current source). n=3 per arm,
  alternating order per rep.
- Prediction: `floors_on` reduces the maximum run of consecutive epochs
  with zero E service (`f_E = 0`) versus `floors_off`, without reducing
  total egress batches by more than 10%.
- Metrics from gateway CSV: max zero-`f_E` run, egress batches, ACKs,
  late queries. Primary: zero-run length; secondary: egress batches.

## Cell F — full-load spool envelope cell (laptop shard brokers + spool)

- Setup: B6 spool harness but 32 sensors (4 shards × 8), batch 4096,
  rate 30/sensor, spool egress (no ACK), gateway 26 s / loadgen 18 s.
  This is the B2-style overload the B6 spool cells (8 sensors) failed to
  reach, where all arms tied.
- Arms: `yield`, `fair`, `greedy`, `backlog` (current x86 gateway binary,
  floors constant across arms), n=3 per arm, rotating order.
- Prediction (envelope negative side): mean commits of `greedy` exceed
  `yield` by ≥10%; `yield` vs `fair` within ±10%.
- Metric: committed egress batches per run (B6 accounting).

## Rules

No parameter changes after seeing outcomes. A missed prediction is
reported as a refuted prediction for that cell, not tuned away.
Exploratory label if a run collapses for harness reasons (kept in data).
