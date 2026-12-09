# E-dominant hardware cell — pre-registration (written before the official run)

Motivation: in all prior hardware cells the weight rule barely matters
because declared egress cost (`-ce 0.0004`) understates measured egress
CPU by 10–30×, so `wE` is artificially tiny and the allocator rarely enters
the weighted branch. The gateway now computes `wE` from measured egress
cost (EWMA). Two unregistered pilots at this configuration (rate 40 and
60 batch/s/sensor) both showed yield ahead of EEVDF by +13–15% DB-committed
with total gateway CPU ≈87% at rate 60; pilots are exploratory and excluded
from the confirmatory analysis below.

## Frozen configuration

- Gateway: Jetson, current binary (md5 recorded at launch), 1 core
  (`-ccpu 1`), `-egzip 9 -esign`, `-ce 0.0004` (EWMA fallback only),
  `-q-rate 400`, `-inflight-max 512`, duration 30 s/run.
- Load: 4 laptop loadgen sensors (`sensor-00..03`, seeded in `iot_paper`),
  batch 1024 samples, rate 60 batch/s each, via Jetson broker TLS.
- Arms: `yield`, `eevdf`, `wf2q`, `fair`, `greedy` — same binary,
  weight rule only. 15 blocks, arm order rotated per block.
- Primary metric: DB delta (`processed_messages` for `gw-test`,
  bracketed per run). Secondary: gateway CSV acked/egress sums,
  late queries, allocations, CPU utilisation, window-blocked epochs.

## Pass criteria (frozen)

- Manipulation (reported, not a pass gate): total gateway CPU 80–98%,
  window-blocked epochs < 10% of epochs, allocations f_T+f_E+f_Q ≈ POpt.
- Primary: yield beats the best other arm by ≥5% mean DB delta with
  paired-by-block 95% CI lower bound > 0. Anything else is reported as
  not separated. No parameter/order/metric changes after launch.
