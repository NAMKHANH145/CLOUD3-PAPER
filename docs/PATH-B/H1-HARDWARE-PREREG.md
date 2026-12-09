# H1 hardware baseline confrontation — pre-registration (written before runs)

Question: on the real stack (3 ESP32 boards → Jetson gateway → HomeServer
paper backend, ACK in loop), does realised-yield separate from the strong
baselines it merely ties in simulation (EEVDF/WF²Q) and the board winner
(demand-proportional approximation)?

## Setup (frozen)

- Sources: the 3 physical boards publishing continuously (S3 latest-stream,
  ESP32D/CAM history; ~4.7 batch/s each, 40 samples/batch).
- Gateway: Jetson, 1 pinned core (`-ccpu 1`), real gzip-9+HMAC egress,
  `-backend-topic`, broker-in Jetson local TLS 8883, broker-out HomeServer
  paper backend TLS 18883, gateway id `gw-test`, duration 30 s/run.
- Cells: `scarce` = `-inflight-max 64`; `ackbound` = `-inflight-max 512`.
- Arms (same binary, weight rule only): `yield`, `fair`, `backlog`
  (demand-proportional approximation), `greedy`, `dpp`, `wf2q`, `eevdf`
  (epoch adaptations mirroring the schedsim q1 set, registered in
  `Q1-BASELINES-PREREG.md`).
- Blocks: 4 per cell, arm order rotated by rep; 56 runs total.
- Primary metric: DB delta — `processed_messages` rows for `gw-test`
  bracketed around each run (postgreSQL counts before/after, +2 s settle).
  Secondary: gateway CSV acked/egress sums, late queries.

## Pass criteria (frozen)

- Scarce cell: yield beats the best other arm by ≥5% mean DB delta with
  paired-by-rep 95% CI lower bound > 0 against that arm.
- ACK-bound cell: yield within 2% of the best arm (non-inferiority) and
  above `fair`.
- Any other outcome (tie/loss vs EEVDF, WF²Q or approximation on hardware)
  is reported as not separated; the IoT-J novelty claim is then withdrawn
  to the simulation regime only. No arm/order/metric changes after runs.
