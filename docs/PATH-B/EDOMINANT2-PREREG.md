# E-dominant cell v2 (fixed accounting) — pre-registration, written before the confirmatory run

Root-cause fix vs the first E-dominant run: telemetry now earns utility at
durable ledger insert (its own stage completing), egress earns at backend
ACK — mirroring the simulator invariant. Previously both earned at ACK, so
`s_T ≈ s_E` and `w_E/w_T ≈ 1/ρ`, throttling the expensive egress stage.
Q now also runs under its allocated budget (`alloc.F[2]`), so yield can
actually move CPU from Q to E. Load retuned so the credit window does not
bind first: 4 sensors × 12 batch/s × 4096 samples.
Pilot (unregistered, excluded): yield 562 vs eevdf 517 DB delta (+8.7%),
CPU 0.61–0.64, window-blocked 12–24 of 54 epochs (window still binds
intermittently; reported, not hidden).

## Pilot sequence after the accounting fix (all unregistered, excluded)

| config | yield | eevdf | note |
|---|---:|---:|---|
| first pilots (rate 40, q400) | 1458 | 1264 | pre-fix accounting, exploratory |
| q150, window 512 | 445 | 434 | CPU 0.49–0.53, winBlk 18–28/54 |
| q150, window 2048 | 454 | 466 | CPU 0.61–0.62, winBlk 0/54, tie |

With the credit window fully open (2048) and CPU-bound operation, the
Q1-realistic pilot ties (yield 454 vs eevdf 466). The confirmatory cell
is therefore **not registered**: the manipulation now satisfies its own
checks (CPU-bound, window unblocked) but the pilot effect is null, and
registering a foreknown-null cell adds no information. The accounting fix
itself (T earns at durable insert; Q under budget) is retained as correct
instrumentation, identical in simulator and gateway.

## Frozen configuration

- Binary: Jetson `gatewayingest.fix` md5 `5414a79e…` (Way-1A accounting +
  Q budget + measured wE). 1 core, gzip9+HMAC, `-q-rate 400`,
  `-inflight-max 512`, 30 s/run.
- Arms: `yield`, `eevdf`, `wf2q`, `fair`, `greedy`; 15 paired blocks,
  rotated order. Primary metric: DB delta (`gwtest` processed_messages).
- Pass: yield beats best other arm by ≥5% mean DB delta with paired 95%
  CI lower bound > 0. Otherwise reported as not separated. No changes
  after launch; pilots excluded from this analysis.
