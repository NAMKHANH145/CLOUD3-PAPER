# HIL calibration and hardware results

**Authority.** Every hardware number used in `paper/CLOUD-3-CPU.tex` comes from the sections
**A1 to "Rho sweep"** below. Everything above section A1 is the chronological record of how
the testbed and the configuration were found; it contains numbers that were later superseded
and must not be quoted.

**Interval convention.** Every 95 % interval in this file is a Student-$t$ interval,
$\bar x\pm t_{0.975,n-1}\,s/\sqrt n$ (2.571 at n=6, 4.303 at n=3); intervals are not
reported for n=2. An earlier revision used the normal factor 1.96, which understated them by
about 31 % at n=6; the numbers below are the corrected ones.

**Final numbers at a glance** (Jetson Nano, one pinned core, six runs per arm unless stated):

| quantity | value |
|---|---|
| CPU-saturated spread, 7 arms, 60 s | 27.3 % (max-weight 32 327 ... equal weights 25 387) |
| adaptive vs best arm | within 3.5 %, Welch t = 1.09 (not separated) |
| equal weights vs backlog weighting | -27.3 %, t = 13.25 |
| realised yield | +8 % over equal weights only |
| energy per delivered sample at saturation | 3.97 / 4.23 / 4.91 mJ (adaptive / max-weight / fair) |
| acknowledgement-limited spread (control) | 7.7 % at 3.5 % of a core |
| 1 h pinned, ack-limited | 1.392 mJ/sample, throughput stable to 3.3 % |
| second CPU class (x86) | direction transfers, spread 4.9 % |
| rho sweep | equal weights lead at 3 ms (t = -1.10); backlog leads from 12 ms (+9.8 %, t = 2.95) and by 28 % at 50 ms |
| two gateway instances | per-instance throughput unchanged; one credential scope, not multi-tenant |
| cgroup proportional share | no effect (19 187 vs 18 993, t = 0.32) |

---

## What the boards actually do (measured on the broker, 70 s)

| item | value |
|---|---|
| active boards | **1** (esp32s3-01); esp32d-01 and esp32cam-01 publish nothing |
| topic | `gateways/gw-test/telemetry/esp32s3-01` (boards publish straight to the telemetry path) |
| batches | 345 in 70 s = **4.93 batch/s** |
| samples per batch | 40 |
| payload | 558 B |
| gateway ingest CPU (T) | 1.37 ms/batch |
| gateway **egress** CPU (E) | **2.73 ms/batch** (epoch CSV, `egress_cpuMeasured/egress_batches`) |
| committed | 169 of 345 (the rest still in flight: egress is the bottleneck, not ingest) |

The model had been using **c_E = 0.5 ms/batch**. The measured value is **2.73 ms**, i.e.
the scheduler believed egress was 5.5x cheaper than it is. That is a real calibration
result, not a tuning choice.

> Note: the boards are configured for `mqtt://<LAN_HOST_IP>:1886`, which is this laptop,
> not the Jetson (`<JETSON_IP>`). A plain-text listener on 1886 plus a bridge to the
> Jetson broker (`/tmp/c3broker/bridge.conf`) is what makes the HIL loop work. The
> broker on the Jetson gained a `listener 1886` for the same reason.

## Simulator calibrated with those constants

`validation/batsim/gen.py` now has `hil_measured` (5 batch/s, 558 B, c_E = 2.73 ms) and
`hil_x{2,4,8,16,32,64}` which scale only the offered load.

| offered load | fair X | yield X | T (fair/yield) | E |
|---|---:|---:|---|---:|
| 1x (5 batch/s) | 0.6667 | 0.6667 | 1.00 / 1.00 | 1.00 |
| 2x | 0.6667 | 0.6667 | 1.00 / 1.00 | 1.00 |
| 4x | 0.6667 | 0.6667 | 1.00 / 1.00 | 1.00 |
| 8x (~40 batch/s) | 0.6667 | 0.6667 | 1.00 / 1.00 | 1.00 |
| **16x (~80 batch/s)** | 0.3833 | 0.3927 | 0.150 / 0.178 | 1.00 |
| 32x | 0.3833 | 0.3771 | 0.150 / 0.131 | 1.00 |
| 64x | 0.3500 | 0.3396 | 0.050 / 0.019 | 1.00 |

## The limit, and why the hardware cannot show a benefit

- **Capacity limit: ~40 batch/s** of this payload (8x one board, about 30 boards). One
  board uses 12.5 % of that; the measured gateway CPU is 2.4 % of one core.
- Saturation begins between 8x and 16x, and there **T** is the class that degrades
  (E stays at 1.00). Below 16x every policy is identical, which is exactly what the
  hardware runs showed.
- Where the device saturates, fair and yield differ by +0.009 (16x), -0.006 (32x) and
  -0.010 (64x): random sign, one-batch scale. The rule has nothing to gain because T's
  work (1.37 ms/batch) is dominated by E's (2.73 ms/batch), so the only scarce resource
  is egress, and both policies fill it.
- **Therefore**: a real-system benefit would need a device where *two classes* compete
  for CPU. With one board and this payload mix, that regime is unreachable, and the
  simulator says so quantitatively rather than by assertion.

## Pushing the Jetson to its real limit (on-device load generator)

Publishing from another machine was the bottleneck, not the device. `cmd/loadgen` runs
**on the Jetson**, holds one persistent TLS connection and publishes at a fixed rate;
`-interval-us` must satisfy `samples * interval ≤ 1/rate`, otherwise the backend rejects
the whole trace as `sequence_overlap` (this is what made earlier "limits" look lower).

| offered | fair: samples delivered | yield: samples delivered |
|---|---:|---:|
| 20 batch/s (299 batches) | not run | 12 680 of ~12 000 (complete) |
| **60 batch/s (1 199 batches)** | 14 560 of 47 960 (30 %) | **4 200 of 47 960 (9 %)** |

So the real capacity of this gateway for this payload is **between 20 and 60 batch/s**
(the simulator put it at 40-80 batch/s from the measured per-batch costs).

At 60 batch/s the two policies separate strongly, and in the opposite direction to the
simulator: the realised-yield rule is **3x worse**. The reason is structural, not a
tuning artefact:

- Only **egress** can be throttled by the scheduler. Ingest work (T) happens in the
  broker callback whatever the weights say, so granting T 62 % of the CPU does not
  reduce T's CPU use; it only removes CPU from E, which is the one class that *is*
  throttled. A T-heavy weight therefore lowers total throughput.
- The simulator cannot show this because it treats every class's work as allocated by
  the quota; on the real gateway T is outside the scheduler's control.

Consequence for the paper: the hardware result is not "the rule is neutral"; at
saturation the rule **loses**, because the deployment has only one throttleable class.
That is a real finding and it must be reported as a negative result (one run each so
far: repeat three pairs before quoting any number).

## Making T throttleable (implementation now matches ALGORITHM-SPEC §2)

The spec defines `W_c` as the CPU **actually spent** on a class, so a class whose epoch
budget is exhausted must wait. The gateway did the opposite for T: the broker callback
processed every batch regardless of the weights, so only egress was throttleable.

Implemented in `cmd/gatewayingest`:

- `tBudget` = `F[0] * T_epoch` reset every epoch; each admitted batch charges the
  measured cost (EWMA of the handler's own CPU, starting at 1.37 ms).
- Batches that arrive with no budget left go to a bounded queue (4096) and are dropped
  oldest-first beyond that (`t_drops` in the CSV). The queue length is added to the T
  demand so the allocator sees the backlog instead of granting zero, and one batch of
  progress per epoch is guaranteed to avoid a deadlock.
- CSV gained `t_queue,t_drops`.

Verified locally at 60 batch/s (899 sent): 899 admitted, 543 still queued, 0 drops, so
the quota is what limits T and not the broker.

## HIL at 60 batch/s with T throttling — not yet usable

| run | policy | samples delivered | xtilde_gw |
|---|---|---:|---:|
| 1 | fair | 2 480 / 47 960 | 0.000 |
| 1 | yield | 2 200 / 47 960 | 0.000 |
| 2 | fair | 3 920 / 47 960 | 0.173 |
| 2 | yield | 3 840 / 47 960 | 0.000 |

Delivery is 5-8 % of the trace and varies by a factor of 1.6 between identical runs of
the same policy, with `xtilde_gw` often 0 (acks lag behind). The bottleneck is now the
ledger+ack loop of the gateway, not the allocation rule, and the epoch CSV does not yet
say which limit binds (`F`, `tBudget`, egress budget, or queue drain rate).

**Conclusion: SIM and HIL cannot be compared at saturation yet.** The next step is
instrumentation, not more runs: export `F[0..2]`, `tBudget` used/left, admitted and
egress-completed per epoch, then a controlled sweep (30/45/60 batch/s, 3 runs each)
before any claim.

## After the blocking-publish fix: the real capacity is much higher

`validation/hil/env_check.sh` now gates every run (broker 8883+1886, board bridge,
backend `readyz`, binary md5, loadgen, registered sensor, no stale process).

Three defects found by instrumenting the epoch CSV, all fixed:

1. **Egress publish blocked the epoch loop.** Each publish waited up to 5 s on the MQTT
   token, so under 60 batch/s the loop produced only 6 epochs in 25 s and almost nothing
   was delivered. Publishing is now asynchronous (failure reaped in the background).
2. **The T backlog was not fed to the allocator.** Queue length now enters the T demand,
   with one batch of guaranteed progress per epoch, so the queue always drains.
3. **`t_queue` reported a cumulative counter** instead of the queue depth.

Measured with the environment check passing and an identical offered load
(`offered_T` equal to the last digit) at 15-20 s per run:

| offered | fair delivered | yield delivered | fair X̃ | yield X̃ |
|---|---:|---:|---:|---:|
| 60 batch/s | 47 960 / 47 960 | 47 960 / 47 960 | 0.6661 | 0.6533 |
| 90 batch/s | 71 960 / 71 960 | 71 960 / 71 960 | 0.6496 | 0.6663 |
| 120 batch/s | 95 960 / 95 960 | 95 960 / 95 960 | 0.6303 | 0.6161 |
| 200 batch/s | 103 520 / 120 000 | 102 160 / 120 000 | 0.4434 | 0.4973 |
| 300 batch/s | 41 760 / 180 000 | 72 200 / 180 000 | 0.1442 | 0.2475 |
| 300 batch/s (repeat) | 109 440 | 93 640 | 0.3371 | 0.3291 |

- **Capacity is ~200 batch/s**, not the 40-80 batch/s the simulator predicted from a
  single low-load `c_E` measurement. At high concurrency the per-batch egress cost is
  much lower than the idle-load figure, so the calibrated model is conservative.
- Up to 120 batch/s the policy difference is within noise and its sign changes
  (-0.013, +0.017, -0.014), which matches the simulator's "no effect below capacity".
- Above capacity (300 batch/s) repeat runs of the *same* policy differ by 2.6x, so no
  comparison is valid there: the run is limited by drain timing, not by the rule.

## Recalibration at load, and the ceiling of this device

The 2.73 ms/batch figure was measured at idle (first-call TLS and cold-cache effects
included). Measured again under load:

| load | c_E | c_T (ingest) |
|---|---:|---:|
| 120 batch/s x 40 samples | **0.210 ms** | 0.110 ms |
| 150 batch/s x 256 samples | 0.259 ms | 0.444 ms |

So the model was **13x conservative** on `c_E`; `gen.py` now uses 0.21 ms for
`hil_measured` / `hil_x*`. With that value the simulator no longer saturates anywhere
near the measured ceiling, because CPU is not what limits this device.

## Where the device actually saturates

| load | delivered | note |
|---|---:|---|
| 120 batch/s x 40 | 95 960 / 95 960 (100 %) | CPU ~2 % of a core |
| 200 batch/s x 40 | 217 120 / 240 000 (90 %) mean | inflight grows |
| 300 batch/s x 40 | 41 760-109 440 (23-61 %) | not repeatable |
| 150 batch/s x 256 | 530 944 / 768 000 (69 %) | `inflight`=925, `pending`=0 |

At 150 batch/s x 256 the measured class CPU is T 0.067 core and E ~0.04 core: **the
device uses ~10 % of one core while dropping a third of the trace**. The limit is the
ack/backend round trip (`inflight` 925, `pending` 0), not CPU.

## HIL comparison at the ceiling (alternating, offered load matched)

200 batch/s x 40 samples, 20 s each, alternating order:

| run | policy | samples delivered | X̃ |
|---|---|---:|---:|
| 1 | yield | 92 600 | 0.3554 |
| 2 | fair | 125 600 | 0.4489 |
| 3 | yield | 124 520 | 0.4274 |
| 4 | fair | 120 640 | 0.3890 |

Mean: fair X̃ 0.419 / 245 240 samples; yield X̃ 0.391 / 217 120 samples.

**There is no HIL benefit, and fair is slightly ahead.** That is not a bug: a
CPU-allocation rule cannot help a device whose bottleneck is the ack path, and at this
load the rule's own weight shift (0.72 T / 0.28 E) moves CPU that neither class needs.

## What would be needed for a genuine HIL benefit

1. A device where CPU genuinely saturates at the offered load (a single-core pin with
   CPU-heavy per-sample work, or a much bigger payload per sample), so that the weights
   decide *throughput* rather than *which idle class is credited*.
2. Or a rule that allocates the real bottleneck (egress/ack concurrency), which is a
   different contribution from the one in this paper.

## CPU-bound regime (option A): one core, declared capacity 1, real E cost

Configuration: `taskset -c 0`, `-ccpu 1 -ce 0.011 -epasses 4000`, 150 batch/s x 40
samples (E transform measures 11.0 ms/batch, so the demand is ~1.7x one core). The
model is given the *measured* per-batch E cost, so its view of the device matches the
device.

| pair | fair delivered | yield delivered | fair X̃ | yield X̃ |
|---|---:|---:|---:|---:|
| 1 | 81 160 | 77 640 | 0.4461 | 0.4197 |
| 2 | 81 520 | 81 400 | - | - |

Mean: fair 81 340, yield 79 520 (-2.2 %, i.e. equal within run-to-run spread).

Same costs in the simulator (`hil_cpu` in `gen.py`):

| policy | X̃ | T | E |
|---|---:|---:|---:|
| fair | 0.1000 | 0.15 | 0.15 |
| yield | 0.1000 | 0.00 | 0.30 |
| edf | **0.3833** | 1.00 | 0.15 |
| greedy | **0.3833** | 1.00 | 0.15 |
| max_weight | **0.3833** | 1.00 | 0.15 |

### Conclusion

- **SIM and HIL agree on the headline**: in the CPU-bound regime the realised-yield
  rule gives no gain over fair (SIM 0.1000 vs 0.1000; HIL 81 340 vs 79 520 per run).
  The model is therefore not contradicted by hardware in the regime it was written for.
- They **disagree on the composition**: SIM shifts the yield arm toward E
  (T 0.15 -> 0, E 0.15 -> 0.30), HIL shifts it toward T (w = 0.98 T / 0.02 E), because
  the gateway derives `w` from measured work and T's realised yield per core-second is
  enormous. Both end up delivering the same total, but for opposite reasons; the model
  does not reproduce the split, and that is a limitation of the estimator section.
- The simulator also predicts that plain ordering baselines (edf / greedy / max_weight)
  are **3.8x better** in this regime (0.3833 vs 0.1000). The gateway does not implement
  those policies, so this prediction is untested on hardware; it is the next test, and
  it is the one that decides whether the paper's scheduler has a hardware case at all.

## Baselines on hardware, same pinned CPU-bound configuration

The gateway now implements `edf`, `greedy` and `max_weight` as **weight vectors only**
(the estimator, allocator and admission path are unchanged). Configuration as above:
`taskset -c 0`, `-ccpu 1 -ce 0.011 -epasses 4000`, 150 batch/s x 40 samples, ENV OK.

| policy | samples delivered | X̃ |
|---|---:|---:|
| fair | 81 340 (mean of 2) | 0.4461 |
| yield | 79 520 (mean of 2) | 0.4197 |
| edf | 81 360 | 0.4408 |
| greedy | 81 960 | 0.5642 |
| max_weight | 81 720 | 0.5335 |

**All five arms deliver the same number of samples within 3 %.** The simulator predicted
edf/greedy/max_weight would be **3.8x** better (0.3833 vs 0.1000). That prediction
**fails on hardware**.

### Why the simulator is wrong here, and what it means

In the simulator T and E are independent classes: each has its own utility term, so
moving CPU from one to the other changes the sum. On the gateway E is **not an
independent class**: it is the next stage of the same job. A batch must be admitted as
T *and* egressed as E before it earns anything, so shifting CPU between the two stages
only changes which pipe is idle, and total throughput is set by
`1 core / (c_T + c_E)` = 90 batch/s. All five policies sit at that ceiling.

Consequences, to be stated plainly in the paper:

- The rule's benefit exists only where classes are genuinely independent consumers of
  CPU (the simulator's regime, and the paper's model).
- In a pipeline deployment the real lever is balancing the two stages, and the
  realised-yield weights do not change throughput at all (0.5-3 % spread).
- The simulator's separate-utility accounting therefore **overstates** policy effects in
  this deployment by up to 3.8x; this must be reported as a model limitation, not
  hidden.

## Three independent classes on hardware (Q enabled)

Pinned CPU-bound configuration as above plus `-q-rate 40` (Q queries with a 200 ms
deadline, independent of T and E). Two runs per policy.

| policy | samples delivered | X̃ run 1 | X̃ run 2 | q_answered | q_late |
|---|---:|---:|---:|---:|---:|
| greedy | 80 840 / 80 520 | **0.8880** | **0.8427** | 1877 / - | 4 |
| fair | 76 520 / 76 240 | 0.7434 | 0.7514 | 1822 | 4 |
| yield | 76 880 / 78 680 | 0.6907 | 0.7351 | 1835 | 4 |

**The ranking is stable across both repetitions: greedy > fair > yield.** Q is answered
almost identically by all three (1 822-1 877 answered, 4 late), so the difference is T/E
throughput, not query latency.

### What this settles

- With three genuinely independent classes the policy does separate on hardware, which
  confirms the regime condition: independent classes are required.
- But the winner is the **backlog-density weight** (`greedy`), not the realised-yield
  rule: yield is last in both repetitions. The simulator says the same for the ordering
  (greedy 0.3833 vs fair 0.1000 vs yield 0.1000) while overstating the gap.
- The algorithm is unchanged throughout: estimator, allocator, admission and deadline
  handling are identical across all five arms; only the weight vector differs.

Consequence for the contribution: the defensible claim is about the **weight rule**
("backlog-aware density weighting beats equal weights and the realised-yield rule, in
simulation and on hardware"), not about realised yield itself.

## Industrial baseline: strict priority T > E > Q

Added to the gateway as `strict_priority` (no weights, no estimator: the
highest-priority class with a backlog takes the whole budget). Same pinned
configuration, Q at 40/s.

| arm | samples delivered | n | mean |
|---|---|---:|---:|
| adaptive | 81 770 | 8 | **81 770** |
| greedy | 80 874 | 7 | 80 874 |
| yield | 77 780 | 2 | 77 780 |
| fair | 76 380 | 2 | 76 380 |
| strict priority | 52 560 / 50 760 / 48 760 | 3 | **50 693** |

Strict priority is **38 % worse than adaptive**: serving telemetry first starves the
egress stage, and a batch that is never egressed earns nothing. This is the clearest
hardware evidence that a stage-blind priority rule fails on a pipeline device.

## Energy per delivered sample (1 h run, in flight)

`INA3221` is claimed by the `ina3221x` driver with no hwmon node on this image, so the
measurement path is `tegrastats POM_5V_IN` (board input power), sampled once per second
into `/tmp/power.csv` during the run.

Interim, t = 428 s of the 1 h adaptive run (150 batch/s, Q 40/s, pinned core):

| quantity | value |
|---|---|
| admitted / acked | 41 / 19 per epoch |
| samples delivered | 686 960 |
| input power | 2.34 W (mean) |
| energy | 1 000 J |
| **energy per delivered sample** | **1.46 mJ** |

The same figure for the other arms is a one-line change to the analysis (the run logs
`acked` per epoch and power in parallel), so the energy column of the comparison table
can be filled at the end of the hour.

## 1 h stability run — completed (adaptive, pinned, Q 40/s, 150 batch/s)

| quantity | value |
|---|---|
| wall time | 3 700 s (61.7 min), 7 263 epochs |
| batches acked | 154 605 (6 184 200 samples) |
| mean input power | 2.326 W (2 873 one-second samples) |
| energy | 8 606 J |
| **energy per delivered sample** | **1.392 mJ** |
| throughput, first quarter -> last quarter | 20.9 -> 21.6 batches/epoch (**+3.3 %**) |
| ingest queue | pinned at ~3 700 of 4 096 for the whole hour |

Two findings:

1. **Throughput is stable** over the hour (+3.3 %, inside the 5 % acceptance), so the
   pinned configuration does not thermally degrade.
2. The **cumulative `xtilde_gw` column is not a stability metric**: it moves +23 % from
   the first to the last quarter purely because `offered` stops growing once the ingest
   quota caps admission while `earned` keeps catching up. Stability must be read from
   per-epoch throughput, not from cumulative X~.
3. **`t_drops` is correct; my earlier 1.32e9 was a summation error** (I summed the
   cumulative counter over all 7 263 rows). The final value is **370 810 drops** against
   166 738 batches admitted and ~555 000 offered, i.e. one count per lost batch
   (67 % loss at 150 batch/s), which is what the pinned overload should produce.

# Authoritative rounds

## A1 — energy per delivered sample, six arms (10 min each)

Configuration identical to the pinned baseline: `taskset -c 0`, `-ccpu 1 -ce 0.011
-epasses 4000`, 150 batch/s x 40 samples for 600 s, Q at 40/s, gateway 700 s.
Power from `tegrastats POM_5V_IN` (mW, 1 Hz; the INA3221 has no hwmon node on this
image), 519-527 samples per arm. Data: `data/energy_summary.json`.

| arm | power (W) | samples | samples/s | mJ per sample |
|---|---:|---:|---:|---:|
| greedy | 2.198 | 1 156 320 | 1 652 | **1.330** |
| max_weight | 2.210 | 1 121 800 | 1 603 | 1.378 |
| edf | 2.213 | 1 099 120 | 1 571 | 1.409 |
| strict_priority | 2.248 | 1 007 280 | 1 439 | 1.561 |
| fair | 2.184 | 967 760 | 1 383 | 1.579 |
| yield | 2.219 | 961 720 | 1 374 | 1.615 |

**Power does not discriminate the arms** (2.184-2.248 W, 2.9 % spread): the board is
idle-dominated, so energy per sample is set by throughput. The energy ranking is
therefore the throughput ranking, not a property of the scheduler's own cost.

### The 10 min runs separate the arms; the 60 s runs did not

Samples per second in successive 2 min windows:

| arm | 0-2 | 2-4 | 4-6 | 6-8 | 8-10 |
|---|---:|---:|---:|---:|---:|
| edf | 1598 | 1525 | 1525 | 1560 | 1590 |
| greedy | 1597 | 1711 | 1638 | 1645 | 1639 |
| max_weight | 1394 | 1573 | 1629 | 1642 | 1677 |
| fair | 1482 | 1437 | 1321 | 1294 | 1270 |
| yield | 1424 | 1385 | 1364 | 1295 | 1244 |
| strict_priority | 1509 | 1480 | 1430 | 1365 | 1297 |

The earlier "five arms within 3 %" result comes from ~60 s runs (81 340-81 960
samples); at 10 min the same arms differ by 19.5 % (greedy 1 156 320 vs fair 967 760)
and three of them degrade through the run: fair -14 %, yield -13 %, strict priority
-14 %, while edf, greedy and max-weight stay flat or improve. The invariance is a
fluid-limit statement that requires every stage to keep flowing; a rule that lets the
egress queue grow eventually leaves it. This is reported as a limitation of the
boundary result, not tuned away.

## A2 — cost model fit (10 cells x 5 reps)

50 runs, `calibrate.py --reps 5`, data `data/calibration.jsonl`. Per-cell means (+- SD):

| rate | payload | c_E (ms) | c_T (ms) |
|---:|---:|---:|---:|
| 20 | 40 | 0.317 +- 0.052 | 0.874 +- 0.243 |
| 20 | 256 | 0.347 +- 0.068 | 1.359 +- 0.530 |
| 50 | 40 | 0.188 +- 0.064 | 0.318 +- 0.126 |
| 50 | 256 | 0.198 +- 0.030 | 0.801 +- 0.304 |
| 80 | 40 | 0.143 +- 0.020 | 0.228 +- 0.207 |
| 80 | 256 | 0.189 +- 0.030 | 0.221 +- 0.063 |
| 120 | 40 | 0.162 +- 0.013 | 0.250 +- 0.185 |
| 120 | 256 | 0.215 +- 0.043 | 0.359 +- 0.202 |
| 150 | 40 | 0.175 +- 0.035 | 0.213 +- 0.160 |
| 150 | 256 | 0.205 +- 0.031 | 0.245 +- 0.088 |

**Fits**

```
c_E = 0.121 ms + 0.2 us * samples + 3.55 ms / rate     R2 = 0.654, RMSE 0.043 ms
c_T = -0.071 ms + 1.0 us * samples + 20.8 ms / rate    R2 = 0.656, RMSE 0.254 ms
```

Per-cell residuals of the `c_E` fit are all within +-0.035 ms (`+0.0115` at 20/s/40 up to
`+0.0242` at 120/s/256), i.e. the shape is right and the remaining scatter is device noise.
`c_T` is noisier: its residual reaches 0.69 ms because the ingest path has a heavy tail.

**Validity window.** Over the operating box (at least 50 batch/s, 40-256 samples)
`c_E = 0.184 +- 0.040 ms` (range 0.118-0.300), so a single constant is valid only to
about **+-50 %**; there is no +-10 % window in this box. Going below 50 batch/s or to
idle breaks any constant: `c_E` rises to 2.73 ms, 14.8x the operating mean.

**Consequence for the paper.** The frozen simulator constant of 500 us is 2.7x the
measured operating cost, i.e. conservative: the model assumes egress is more expensive than
it is, which cannot manufacture the invariance result. The constants table now carries the
fitted value, the operating-box value and the idle value, and the text states the +-50 %
window instead of a point estimate.

## A3 — repetitions under one measurement definition (n=6 per arm)

42 runs, 7 arms x 6, 60 s of load at 150 batch/s, pinned one core, `-ccpu 1 -ce 0.011
-epasses 4000`, Q 40/s. Samples = `sum(acked) * 40` from the gateway ledger, one definition
for every arm. Data: `data/a3-reps.jsonl`.

| arm | samples | SD | CI95 | X~ | CPU used |
|---|---:|---:|---:|---:|---:|
| max_weight | 119 273 | 4 418 | 4 636 | 0.636 | 3.5 % |
| greedy | 118 867 | 2 375 | 2 492 | 0.733 | 3.5 % |
| adaptive | 117 687 | 5 791 | 6 077 | 0.604 | 3.5 % |
| edf | 114 000 | 4 778 | 5 014 | 0.548 | 3.4 % |
| strict_priority | 113 833 | 3 698 | 3 881 | 0.542 | 3.4 % |
| yield | 113 053 | 3 214 | 3 373 | 0.541 | 3.4 % |
| fair | 110 773 | 1 649 | 1 730 | 0.537 | 3.3 % |

Welch tests against the best arm: max-weight vs greedy `t=0.20`, vs adaptive `t=0.53`
(both indistinguishable), vs edf `t=1.99`, vs fixed priority `t=2.31`, vs yield `t=2.79`,
vs fair `t=4.42`. Spread over all seven arms: 7.7 %.

### Three earlier claims do not reproduce, and are withdrawn

| earlier claim | source | at n=6, one definition |
|---|---|---|
| five arms within 3 % | 60 s runs, 2-3 reps, database counter | spread 7.7 %; top three within 1.3 % |
| fixed priority delivers 38 % less | 3 runs, earlier binary | fixed priority 113 833, 1.8 % *below* max-weight and *above* fair |
| adaptive beats greedy, `t=2.76`, `p~0.022` | adaptive n=10 vs greedy n=9, two rounds | adaptive 117 687 vs greedy 118 867, `t=-0.44`, not significant |

The 38 % figure predates the allocator revert, so it measures a superseded binary; the
other two are underpowered windows. The paper now reports the n=6 table, states that the
top group is indistinguishable, and marks both claims as withdrawn.

## E1 — core scaling (1, 2, 4 cores), three runs per cell

27 runs, arms adaptive / greedy / fair, overload held at 1.65x by scaling the offered rate
(150 / 300 / 600 batch/s) and `-ccpu` with the pin. Data: `data/e1-cores.jsonl`.

| cores | adaptive | greedy | fair | spread |
|---:|---:|---:|---:|---:|
| 1 | 113 387 +- 9 284 | 108 907 +- 22 363 | 108 813 +- 2 682 | 4.2 % |
| 2 | 106 453 +- 9 372 | 106 813 +- 8 874 | **131 667 +- 8 927** | 23.7 % |
| 4 | 116 493 +- 7 742 | 107 120 +- 2 237 | 116 360 +- 8 195 | 8.8 % |

**Verdict: inconclusive, and the reason is more important than the numbers.** Two design
faults:

1. At 4 cores the load generator runs on the same machine and competes with the gateway
   for the cores it is supposed to saturate, so that cell is confounded.
2. More fundamentally, the measured CPU use of the gateway is **3.3-4.6 % of one core** in
   every cell. The device is **not CPU-bound** in any of these runs: the ack/backend round
   trip caps throughput at ~35 batch/s and 77 % of the offered batches are dropped at
   admission. The weight vector therefore has almost no leverage, which is exactly what a
   4-8 % spread shows.

**Consequence.** The hardware tower has so far measured an *ack-limited* operating point,
not a CPU-scarce one. The invariance and the weight effect must be measured with the CPU
actually saturated, i.e. with the synthetic egress cost raised until the gateway uses
70-90 % of its core. That is the next experiment (calibrate `-epasses`, then repeat the arm
comparison), and until it is done the paper must not present the hardware spread as a test
of the CPU-scarcity boundary.

## A4 — the arm comparison with the CPU actually saturated (this is the hardware result)

What forced this run: at `-epasses 4000` the *process* really does use only about 3.5 % of
a core (the acknowledgement path caps throughput at 35 batch/s), so the earlier arm
comparisons were measuring an acknowledgement-limited device, not a CPU-bound one. Raising
`-epasses` to 20000 drives the process to 60-81 % of one pinned core (`ps -o pcpu`) and
throughput to 14 batch/s — the regime the rule is for.

Note on the CSV counters: `work_T/work_E/work_Q` are **cumulative** CPU seconds per class.
Differenced over a run they sum to 77 % of a core for max-weight (0.5 + 44.9 + 0.3 s over
59 s), which matches the external 79 %. The "3.5 % of a core" figures reported in the A1/E1
tables were computed by summing the cumulative column, so they describe the growth of the
counter rather than utilisation; only the samples/throughput columns of those tables are
used, and the utilisation claim now rests on `ps` and on the differenced counters.

42 runs, 7 arms x 6, 60 s of load at 150 batch/s, `-epasses 20000`, pinned one core,
`-ccpu 1 -ce 0.011`. Data: `data/a4-cpu-bound.jsonl`.

| arm | samples | SD | CI95 | X~ | gateway CPU |
|---|---:|---:|---:|---:|---:|
| max_weight | 32 327 | 1 088 | 1 141 | 0.430 | 79.2 % |
| adaptive | 31 220 | 2 236 | 2 346 | 0.435 | 79.8 % |
| greedy | 31 187 | 1 125 | 1 181 | 0.451 | 80.5 % |
| strict_priority | 30 240 | 2 920 | 3 065 | 0.403 | 79.1 % |
| edf | 28 427 | 1 964 | 2 061 | 0.400 | 78.2 % |
| yield | 27 433 | 919 | 964 | 0.397 | 73.6 % |
| fair | 25 387 | 680 | 714 | 0.392 | 71.8 % |

Spread 27.3 %. Welch against the best arm: adaptive `t=1.09` (indistinguishable), greedy
`t=1.78`, fixed priority `t=1.64`, edf `t=4.26`, yield `t=8.42`, fair `t=13.25`.

**Reading.** With the CPU scarce and egress the next stage of telemetry, equal weights
starve the long stage and lose 27 %; backlog weighting keeps it flowing and wins; realised
yield, which cannot see that the stages are one job, recovers only 8 of those 27 points.
The regime-aware selector lands in the top group without being told the regime (+23 % over
equal weights, within 3.5 % of the best). This is the hardware confirmation of the
boundary, and it replaces the acknowledgement-limited numbers everywhere.

**Regime dependence, measured.** Same arms, smaller transform, 3.5 % of a core: spread
7.7 % (A3). Same arms, ten minutes of the smaller transform: spread 19.5 %, and three arms
degrade across the run (A1). Leverage appears only with CPU scarcity, which is exactly the
condition the fluid argument requires.

## A5 — energy per delivered sample under CPU saturation (3 arms x 10 min)

Same configuration as A4 (`-epasses 20000`, pinned one core, 150 batch/s x 40, Q 40/s),
ten minutes per arm, `tegrastats POM_5V_IN` at 1 Hz. The raw power traces (`pw5-*.csv`)
and epoch ledgers (`ep5-*.csv`) are archived on the device under `/tmp`; the derived table
below is the record kept in this repository.

| arm | power (W) | samples | samples/s | mJ per sample |
|---|---:|---:|---:|---:|
| adaptive | 2.280 | 401 920 | 574 | **3.97** |
| max_weight | 2.270 | 375 800 | 537 | 4.23 |
| fair | 2.280 | 324 840 | 464 | 4.91 |

Power is identical to within 0.4 %, so the difference is throughput, not power draw.
Backlog weighting is 14 % cheaper per delivered sample than equal weights and the
regime-aware arm is 19 % cheaper. Over ten minutes adaptive also overtakes max-weight
(574 against 537 samples/s), which the 60 s runs of A4 could not resolve.

**The earlier energy numbers (1.33-1.62 mJ) belong to the acknowledgement-limited
configuration and are not comparable; the paper now reports these.**

## E1b — core scaling with the CPU actually saturated

27 runs, arms adaptive / greedy / fair, `-epasses 20000`, offered rate and `-ccpu` scaled
with the pin (150/300/600 batch/s), load generator pinned to core 3. Data:
`data/e1b-cores-cpu.jsonl`.

| cores | adaptive | greedy | fair | spread | gateway CPU |
|---:|---:|---:|---:|---:|---:|
| 1 | 30 000 +- 3 372 | **32 400 +- 1 937** | 27 547 +- 1 237 | 17.6 % | 74-83 % |
| 2 | 22 840 +- 935 | 23 640 +- 2 948 | 23 467 +- 2 045 | 3.5 % | 91-106 % |
| 4 | 23 267 +- 523 | 21 133 +- 2 746 | 23 027 +- 484 | 10.1 % | 100-118 % |

At one core the backlog family wins by 15-18 % over equal weights. At two and four cores
the delivered throughput stops rising (about 10-11 batch/s) while the gateway CPU goes past
100 %: the bottleneck has moved to the acknowledgement/backend path, and the arms converge.
The weight vector has leverage only while the gateway's CPU is the binding constraint,
which is the same regime condition the fluid argument states.

## E3 — two gateway instances, one broker and one backend

Two instances on separate cores (0 and 2), each `-ccpu 1 -epasses 20000`, 150 batch/s x 40
on sensors `sensor-00` and `sensor-01`, own ledger and epoch CSV. Data: `data/e3-two-gw.jsonl` (device copy; archived 2026-12-08).

| run | instance A | instance B |
|---|---|---|
| A=adaptive, B=adaptive (1) | 34 200 | 31 320 |
| A=adaptive, B=adaptive (2) | 33 840 | 33 680 |
| A=adaptive, B=adaptive (3) | 33 920 | 26 880 |
| A=adaptive, B=fair | 27 160 | 25 600 |

Per-instance throughput stays in the single-instance band of A4 (adaptive 31 220), so the
accounting is local and the two loops do not corrupt each other. **Limitation:** both
instances must use the registered `gw-test` credential scope, because the broker's ACL and
the `gateway_mqtt_credentials` table have no entry for a second tenant; this is therefore a
two-instance test, not a multi-tenant test, and the paper says so.

## B3 — proportional cgroup share (deployment baseline)

cgroup v1 `cpu.shares` = 1024 for the gateway and 1024 for a competing CPU hog on the same
core, so the process is throttled to about half a core by the operating system rather than
by our scheduler. Two runs per arm.

| arm | n | mean | SD | CI95 |
|---|---:|---:|---:|---:|
| adaptive | 6 | 19 187 | 1 057 | 846 |
| fair | 6 | 18 993 | 1 055 | 844 |

adaptive - fair = +193 samples (+1.0 %), Welch `t = 0.32`: **no difference**. Under an
external proportional throttle the class-level rule has no measurable effect, while both
arms sit at about 60 % of the unthrottled throughput. The mechanism therefore needs the
process to own its core; a cgroup share that caps the whole process removes the benefit.
This is reported as a limitation of the deployment story, not as support.

## E2 — second CPU class (x86 laptop), same broker, backend and trace

Gateway and load generator built for amd64 and run on this workstation against the same
broker (TLS, over the tailnet), the same backend and the same sensor. `-epasses` raised to
150000 so that the process holds ~73 % of one pinned core, matching the Jetson condition.
Three runs per arm. Data: `data/e2-laptop.jsonl`.

| arm | mean samples | SD | CI95 |
|---|---:|---:|---:|
| adaptive | 40 867 | 2 707 | 6 725 |
| max_weight | 40 307 | 6 158 | 15 299 |
| fair | 38 947 | 2 703 | 6 715 |

Direction transfers (the two backlog arms above equal weights) but the magnitude does not:
the spread is 4.9 % here against 27.3 % on the Jetson. The laptop is faster per unit of
synthetic work (18 against 14 batch/s), so the acknowledgement path co-limits and the arms
converge, which is the same mechanism the core-scaling experiment showed. The paper reports
the direction as portable and the magnitude as device-dependent; it does not claim the
27.3 % generalises.

## Rho sweep — declared and real egress cost moved together

Five cells, declared `-ce` and the real transform raised together (0.003/1200, 0.006/2500,
0.012/5000, 0.025/10000, 0.050/20000), three arms, two runs per cell plus two extra runs at
the two informative cells (n=4 there). Gateway CPU 54-56 % in every cell. Data:
`data/rho-sweep.jsonl`.

| c_E (ms) | n | adaptive | max_weight | fair | adaptive/fair |
|---:|---:|---:|---:|---:|---:|
| 3 | 4 | 3 019 +- 537 | 2 761 +- 295 | **3 477 +- 618** | 0.87 |
| 6 | 2 | 2 420 | 2 241 | 1 987 | 1.22 |
| 12 | 4 | 1 359 +- 70 | 1 362 +- 29 | 1 238 +- 39 | 1.10 |
| 25 | 2 | 668 | 679 | 642 | 1.04 |
| 50 | 2 | 373 | 375 | 291 | 1.28 |

**The ordering reverses at the cheap end.** With a cheap egress stage equal weights lead
(3 477 against 3 019 samples/s, Welch `t = -1.10`, not resolved), and from 12 ms upwards the
backlog family leads (at 12 ms adaptive +9.8 %, `t = 2.95`; at 50 ms +28 %). This is the
crossover the regime argument predicts: a rule that weights by backlog over-serves a stage
that is cheap to serve, and wins only once that stage is the expensive one.

## X1 — declared-cost sweep (reviewer request), inconclusive by construction

Four declared `c_E` values (0.5, 1.5, 3, 12 ms) with the real work held constant
(`-epasses 20000`), four arms, three runs. Data: `data/x1-threshold.jsonl`.

| c_E declared | adaptive | max_weight | yield | fair |
|---:|---:|---:|---:|---:|
| 0.5 | 33 600 | 36 900 | 32 400 | 36 800 |
| 1.5 | 36 100 | 37 600 | 34 900 | 36 800 |
| 3 | 34 500 | 38 800 | 33 900 | 33 100 |
| 12 | 35 600 | 35 100 | 30 600 | 29 600 |

The selector uses the **measured** cost ratio, so changing the declared value moves the
model, not the trigger: adaptive stays flat across the sweep, backlog weighting stays on top,
and realised yield stays last. The threshold itself is therefore still untested below
`rho0 = 3`; reaching `rho < 3` requires an egress stage cheaper than ingest while the CPU is
saturated, which this device cannot offer at reachable offered rates. Reported as a negative
result, not as validation.

## X2 — three nominally independent classes, n = 6

Q at 40/s, `-ce 0.0005 -epasses 4000`, four arms, six runs. Data:
`data/x2-three-class.jsonl`.

| arm | samples | CI95 (t) | X~ | late Q |
|---|---:|---:|---:|---:|
| yield | 99 773 | 15 087 | 0.575 | 9.8 |
| fair | 99 367 | 12 972 | 0.574 | 9.3 |
| max_weight | 97 693 | 12 322 | 0.577 | 9.8 |
| adaptive | 95 473 | 11 386 | 0.569 | 8.5 |

All four within 4.5 % with heavily overlapping intervals. On this device the CPU is at 3.5 %
of a core in this configuration, so there is no scarce resource for a weight rule to allocate;
the independent-class regime cannot be driven to saturation because egress is always the next
stage of telemetry. Reported as inconclusive about the regime, not about the rule.

## X4 — differential backpressure baseline (reviewer request)

A `backpressure` arm was added to the gateway: `w ∝ max(0, Q_T−Q_E)`, `max(0, Q_E−Q_T)` for
the two stages plus an independent share for Q. Only the weight vector changes. A4
configuration, six runs per arm. Data: `data/x4-backpressure.jsonl`.

| arm | samples | CI95 (t) |
|---|---:|---:|
| adaptive | 34 467 | 4 807 |
| **backpressure** | **33 567** | **609** |
| max_weight | 32 427 | 3 405 |

Backpressure is +3.5 % over max-weight (Welch `t = 0.85`, not significant) and indistinguishable
from adaptive, with a far smaller spread. **A differential-backpressure vector is at least as
good as the switch and much more stable**, so the paper no longer claims the regime selector as
a necessary mechanism: it claims the stability region and the weight family, and reports the
selector as one member of it.

## X5 — asymmetric cgroup shares (reviewer request)

cgroup v1 shares between the gateway and a competing hog, adaptive vs fair, six runs per arm
per ratio. Data: `data/x5-cgroup-share.jsonl`.

| share | adaptive | fair | difference | Welch t |
|---|---:|---:|---:|---:|
| 90/10 | 30 520 | 27 633 | **+10.4 %** | 3.12 |
| 75/25 | 26 480 | 24 833 | +6.6 % | 1.89 |
| 50/50 (B3) | 19 187 | 18 993 | +1.0 % | 0.32 |

The earlier 50/50 result is not the whole story: the class-level advantage **survives a mild
OS throttle** and shrinks smoothly as the throttle tightens. This corrects the earlier
statement that a cgroup share "removes the benefit".

## X6 — cost-aware weight vectors (11 arms measured)

Two further vectors were implemented to test whether the *algorithm* can beat the family, at
the A4 configuration, six runs per arm (`data/x6-work-weighting.jsonl`):

- `wip`: weight by queued work, `w_k ∝ c_k Q_k` (the work-conserving analogue of backlog count);
- `bp_cost`: cost-weighted differential backlog, `w_T ∝ max(0, c_E Q_T − c_T Q_E)`.

| arm | samples | CI95 (t) |
|---|---:|---:|
| adaptive | 34 720 | 1 742 |
| wip | 33 580 | 2 226 |
| backpressure | 32 787 | 1 465 |
| max_weight | 32 460 | 2 874 |
| **bp_cost** | **12 167** | 1 648 |

Adaptive is +7.0 % over max-weight (`t = 1.73`, not significant at n = 6); `wip` +3.5 %
(`t = 0.79`); plain backpressure +1.0 %. **`bp_cost` collapses by 62.5 %** (`t = −15.75`)
because the measured `c_E` is two orders of magnitude above `c_T`, so the difference is always
positive and the vector starves egress. Two conclusions: the family saturates within about
7 %, and naive cost weighting is actively harmful — the right quantity is queued *work*, not a
cost-scaled queue difference.

## A1 control — a real egress transform (gzip) instead of the synthetic loop

The gateway gained `-egzip <level>`, which compresses the batch payload with gzip inside the
timed section, i.e. a genuine egress algorithm. Measured with the same broker and backend:

| setting | offered | gateway CPU | batches delivered |
|---|---|---:|---:|
| gzip 6, 256 samples | 60 batch/s | 23 % | 1 448 |
| gzip 9, 256 samples | 60 batch/s | 21 % | 1 678 |
| gzip 9, 2048 samples | 15 batch/s | 14 % | 0 (load generator cannot carry the payload) |

**A real gzip transform does not saturate this device at reachable rates**: it holds about a
fifth of one core while the acknowledgement path caps delivery. That is the honest reason the
CPU-saturated comparison uses the synthetic transform, and it bounds the claim: the 27.3 %
spread applies to a gateway whose egress stage is genuinely CPU-bound, which gzip on this
hardware is not.

## X8 — is the residual idle an epoch-barrier artefact?

Hypothesis: the ~20 % of the core that no arm uses is lost at epoch boundaries, so a shorter
epoch should raise utilisation and throughput. Tested with max-weight at the A4 configuration,
two runs per epoch length.

| epoch | samples (run 1 / run 2) |
|---|---|
| 500 ms | 34 040 / 35 440 |
| 100 ms | 32 080 / 37 000 |
| 50 ms | 31 960 / — |

**No improvement; if anything a small loss.** The residual idle is therefore not the epoch
barrier but the serialised epoch body itself (ledger transaction, mutex, TLS publish, and the
ack round trip). Recovering it needs a different system design (concurrent egress workers,
asynchronous publish), not a different weight vector, and that is outside the scheduling
claim of this paper. Recorded so that "why not tune the weights further?" has a measured
answer.

## X9 — work-conserving dispatch (Option B), measured and negative

Hypothesis: the ~20 % of the core that no arm uses can be recovered by letting egress consume
the share that T and Q do not need, so throughput should rise 15 % or more.

Two implementations were tested at the A4 configuration, six runs per arm and mode:

1. **Backlog-empty test** (`-wc`, first version): egress gets T's share when T's queue is
   empty. Under overload T's queue is never empty, so this barely fires:
   adaptive 35 540 (+9.6 %, `t=1.27`) against 32 413, max-weight 34 073 (+1.4 %, `t=0.38`).
2. **Demand-based reservation** (final): T and Q are reserved exactly the CPU their own
   queues need this epoch, and the remainder of their shares goes to egress:
   max-weight 35 227 (**+3.1 %**, `t=1.28`) against 34 173; adaptive 34 480 (−0.1 %, `t=−0.06`).

**Neither reaches the pre-registered 15 %**, so the hypothesis is rejected. Together with the
epoch-length test (X8: 500/100/50 ms give 34.0/32.1/32.0 thousand samples) the conclusion is
that the residual capacity is bound by the serialised epoch body — one batch costs about
56 ms of CPU and the loop cannot overlap that work with the acknowledgement wait in a way
that shows up as throughput. Recovering it needs concurrent workers and asynchronous publish,
i.e. a system redesign, not a scheduling rule.

## X10 — where the epoch actually goes (phase breakdown)

`-phase-out` records wall time per phase inside the epoch body (500 ms period, max-weight,
A4 configuration, 107 epochs after warm-up):

| phase | mean | median | share of the 500 ms epoch |
|---|---:|---:|---:|
| egress scheduled work | 468.4 ms | 440.0 | **93.7 %** |
| wait for the next tick | 40.9 ms | 54.6 | 8.2 % |
| ledger transaction | 6.7 ms | 2.1 | 1.3 % |
| T drain | 3.4 ms | 2.1 | 0.7 % |
| epoch CSV write | 0.1 ms | 0.1 | 0.0 % |

The egress phase occupies 93.7 % of the period while the process uses 79 % of the core, so
about **15 % of the epoch is spent blocked inside the egress loop** — the TLS publish call and
its token, not the transform. That is the only sizeable recoverable block, and it is exactly
what an asynchronous publisher would remove. Recovering it would land at +10–15 %, i.e. at the
pre-registered threshold, so the redesign is worth one attempt but cannot be expected to give
more.

## X11 — asynchronous publisher (the system redesign), measured and rejected

The phase breakdown (X10) showed about 15 % of the epoch blocked inside the publish path, so a
sender goroutine was added (`-asyncpub`): the epoch loop hands each batch to a buffered channel
and never waits for a token. Same vectors, same configuration, six runs per arm and mode.

| arm | synchronous | asynchronous | change |
|---|---:|---:|---:|
| max-weight | 33 580 | 31 220 | **−7.0 %** (`t=−1.14`) |
| adaptive | 32 633 | 30 167 | **−7.6 %** (`t=−1.72`) |

**Asynchronous publishing is worse, not better**, most plausibly because the sender goroutine
competes for the single pinned core and for the state mutex, so the blocked time is replaced by
contention rather than by useful work.

Together X8 (epoch length), X9 (work-conserving budget, +3.1 % at best) and X11 (async publish,
−7 %) close the question: on this device the residual capacity cannot be recovered by changing
the scheduling period, the dispatch budget or the publish path. The ceiling is set by the
serialised work per batch, so weight selection can only decide whether a stage starves — which
is exactly what the feasibility test of Section III says.

## S1 — the selector cannot cross its own threshold on this device (negative)

The selector was unified across paper, gateway and Batsim (one definition: yield weights below
ρ0 = 3, `w_k ∝ λ_k c_k` above it). A crossing experiment then moved the declared and real
egress cost together so that ρ spans 0.4 to 16, four arms, four runs per cell, 256-sample
batches at 120 batch/s (`data/s1-crossing.jsonl`).

| c_E (ms) | adaptive | yield | max-weight | equal weights | device state |
|---:|---:|---:|---:|---:|---|
| 0.4 | 3 118 | 3 085 | 2 975 | **3 190** | acknowledgement-limited |
| 1.5 | 2 140 | 1 987 | 1 880 | **2 269** | acknowledgement-limited |
| 4.0 | 1 352 | 1 305 | **1 470** | 1 422 | transitioning |
| 16.0 | 384 | 385 | 385 | 369 | acknowledgement-limited |

Two findings, both inconvenient and both real:

1. **Below ρ0 there is no CPU scarcity to allocate.** With cheap egress the device is limited by
   the acknowledgement path, the arms are indistinguishable, and equal weights are if anything
   slightly ahead. The "yield branch is correct at low ρ" claim has no supporting measurement.
2. **Above ρ0 everything collapses to the same acknowledgement ceiling.** At 16 ms per batch the
   delivered rate is the ack rate, not the CPU rate, so all four arms coincide.

ρ and CPU saturation are therefore **coupled on this device**: the only way to make egress
expensive enough to saturate the CPU also makes the acknowledgement path the binding
constraint. The selector cannot be validated here, which is exactly reviewer M1's point, and
the paper must not present it as a validated algorithm until a device or workload decouples the
two.

Open route for a real crossing: payloads large enough that a *real* transform (gzip) saturates
the core at a rate the ack path can carry, e.g. 4 096 samples (~200 kB) at 20 batch/s. The load
generator currently fails to publish at that size and needs fixing first.

## E4 — second device class with a real egress transform (2026-12-09)

`e4_x86_real_egress.sh`, data in `data/e4-real-egress.jsonl`, harness: local mosquitto over TLS
(`/tmp/mosq-c3.conf`) plus `cmd/acksvc`, a stand-in backend that acknowledges every batch so the
run needs no uplink. Batches of 65 536 samples (about 900 kB) compressed at gzip level 9, gateway
pinned to one core, four load generators on another, 65 s per run, n = 6.

| arm | batches | ± s.d. | Δ vs equal | t |
|---|---:|---:|---:|---:|
| greedy | 3 445 | 27 | +23.2 % | 29.0 |
| realised yield | 3 404 | 484 | +21.7 % | 3.1 |
| regime-aware | 3 362 | 573 | +20.2 % | 2.4 |
| max-weight backlog | 3 286 | 301 | +17.5 % | 3.9 |
| earliest deadline | 3 006 | 127 | +7.5 % | 3.8 |
| equal weights | 2 797 | 48 | — | — |
| fixed priority | 934 | 64 | −66.6 % | −57.0 |

Reading: with a **real** transform on the egress stage, equal weights are last among the working
arms and the backlog-weighted family leads. The ordering is the reverse of the
acknowledgement-limited Jetson configuration, which is the regime dependence of Proposition 2
seen from the other side. Honest limits: the host holds 60–64 % of its core, so the
acknowledgement path still binds first; this is a *ranking transfer* on a second device class,
not a second saturation point. Fixed priority collapses because egress (the expensive stage) is
starved.

Jetson control: the same transform at 200 kB batches costs ~1.2 s per batch and stops the epoch
loop (12 epochs in 60 s, zero commits), so the synthetic cost remains the only way to reach a
CPU-bound egress stage on that board at usable throughput.

Reproducing needs TLS material (`openssl` self-signed CA) and `pyzmq` is not required here; the
script assumes the local broker on 8883 and `acksvc` running.

## E5 — real-cost ratio sweep on the x86 class (2026-12-09)

`e5_rho_real.sh`, data `data/e5-rho-real.jsonl`. Payload and gzip level move the measured
`c_E/c_T`; three arms, four runs per cell, 45 s runs, one pinned core. `rho` in each row is read
back from that run's own cost estimates (`t_cost_ms` against `egress_cpuMeasured/egress_batches`),
so the x-axis is measured, not declared.

| samples/batch | gzip | measured ρ | CPU | yield | max-weight | regime-aware |
|---:|---:|---:|---:|---:|---:|---:|
| 8 192 | 1 | 0.67 | 9 % | 2 716 | 2 716 | 2 716 |
| 8 192 | 9 | 0.96 | 10 % | 2 716 | 2 716 | 2 716 |
| 32 768 | 9 | 0.62 | 28 % | 2 521 | 2 553 | 2 450 |
| 65 536 | 9 | 0.64 | 47 % | 2 224 | 2 228 | 2 195 |
| 131 072 | 9 | 1.20 | 74 % | 715 | 606 | 681 |

Findings:

1. **Real work never approaches ρ0 = 3.** Across payload and compression the measured ratio stays
   in 0.62–1.20. The selector's upper branch is only reachable under the synthetic stress model.
   This is the honest answer to reviewer M1: the threshold sits above what a real gzip egress
   produces on either device class.
2. **The ordering does follow the ratio.** Near ρ ≈ 1 the three arms agree within 3 %. At
   131 072 samples, where ingest becomes the expensive stage, realised yield leads backlog
   weighting by 18.0 % (t = 1.64, not significant at n = 4).
3. Registration note: the 131 072 cell was added after the first four cells were seen; the
   +18.0 % figure is therefore exploratory and is reported as such in the paper.

## E6 — spool CPU-bound, seven arms (2026-12-09)

`e6_spool_cpu_bound.sh`, data `data/e6-spool-cpubound.jsonl`. Reviewer R1's scenario B: egress
CPU-bound with the acknowledgement round trip **off the critical path** (real store-and-forward
spool, gzip 9 + HMAC-SHA256/AES-GCM over the batch, 65 536-sample batches, gateway pinned to one
core, four load generators on another, 55 s runs, 7 arms x 10 randomised-order runs, first three
epochs discarded). CPU 81-86 %.

| arm | commits | s.d. | Δ vs equal | t | c_T (ms) |
|---|---:|---:|---:|---:|---:|
| greedy | 1 952 | 515 | +55.8 % | 3.4 | 4.8 |
| max-weight backlog | 1 662 | 511 | +32.6 % | 2.0 | 4.9 |
| equal weights | 1 253 | 412 | — | — | 4.8 |
| realised yield | 1 235 | 397 | −1.5 % | −0.1 | 4.9 |
| regime-aware | 1 185 | 509 | −5.4 % | −0.3 | 5.0 |
| earliest deadline | 1 031 | 519 | −17.7 % | −1.1 | 4.8 |
| fixed priority | 511 | 279 | −59.2 % | −4.7 | 4.7 |

Reading: exactly what the mechanism predicts for the other side of the regime gap. When the
acknowledgement path is off the critical path and the core is the bottleneck, greedy leads by
+56 % (t = 3.4) and the backlog family follows; equal weights, realised yield and the
regime-aware selector are within noise of each other (|t| < 0.4); fixed priority collapses by
59 % (t = −4.7) because the expensive stage is starved. The selector's advantage measured in the
acknowledgement-limited regime (MA) does **not** transfer here — reported as a regime boundary,
not hidden. This is the spool/CPU experiment, not a replay of MA numbers: no policy was retuned.

## Why the CPU-bound result sits on the x86 class, not the Jetson

The paper's device under test is the Jetson Nano; every MA/A number is the board. The CPU-bound
seven-arm result (E6) is the *second* device class, and this is stated in the paper. The reason
is physical: one gzip-9 pass over a 65 536-sample batch costs ~1.2 s on the board, so a 55 s run
completes 12 epochs and zero commits; at the 200 kB batch size that fits, the board's sustainable
rate is ~0.5-0.8 batch/s. E7 (`e7_jetson_cpu_bound.sh`) is the on-device re-measurement script
for when the board is reachable; it is not part of the published evidence and does not replace
E6, it confirms the direction at the board's own rate.

## E7 — on-device check on the Jetson Nano (2026-12-09)

`e7_jetson_cpu_bound.sh`, data `data/e7-jetson-cpu-bound.jsonl`; the same seven arms on the board
itself: gateway built for arm64 (Go 1.27.4 on the board), pinned to core 0, three on-board load
generators on cores 1-3, 4 096-sample batches, gzip 9 + HMAC/AES, spool egress, 55 s runs,
3 runs per arm.

Result: **all seven arms commit 132/132 batches** (s.d. 0) — no separation, and the board is
not in the regime the comparison needs. The reason is on the record in the same data: at this
payload the on-board transform costs ~3 ms per batch (self-reported `t_cost_ms` 2.2-2.9 ms;
`egress_cpuMeasured` 0.004-0.024 cores per epoch), so even 36 batch/s offered leave no core
pressure. A saturation probe at 4, 8 and 12 batch/s per generator (up to 36 batch/s) commits
every offered batch (357/717/1077).

Consequence for the paper's claims: the seven-arm CPU-bound comparison stays on the x86 class
(E6), where the gzip-9 transform can be made the bottleneck; the board-level check is reported
as a **negative control** — the ordering does not separate because the board never reaches the
acknowledgement-free, CPU-bound corner. This matches the existing limits text ("the device stays
acknowledgement-limited; the CPU-bound regime needs a heavier payload or the second class").
