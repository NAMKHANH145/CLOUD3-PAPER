# B2-ACK amendment 1 — cell re-parameterised so that both constraints bind

The first pilot (n = 3 per arm, `-inflight-max 64`, 40 batches/s per sensor, ack QoS 1, 4 workers)
produced separation but failed criterion 1: gateway CPU was 0.35 to 0.38 of one core, so the cell
was acknowledgement-bound without being core-loaded.

Probe of the parameter pair that satisfies both conditions (single arm, `yield`):

| window | offered per sensor | ack QoS / workers | commits/s | `window_blocked` | CPU |
|---:|---:|---|---:|---:|---:|
| 64 | 40 | 1 / 4 | ~260 | 25-30 | 0.36 |
| 512 | 120 | 0 / 8 | 460 | 22 | **0.63** |
| 2 048 | 300 | 0 / 8 | 527 | **0** | 0.79 |

At a window of 2 048 the constraint disappears (`window_blocked` 0), so the acknowledgement stops
throttling and the cell is no longer the one under test. The registered cell is therefore:

* `-inflight-max 512`, ack QoS 0 with 8 publisher workers, 120 batches/s per sensor, 4 shards x 2
  sensors, 256-sample batches, gzip-9 + HMAC/AES, no spool, `-ce 0.0004`, 3-epoch warm-up discard.

Criteria 1-3 of B2ACK-PREREG.md are unchanged. n = 3 per arm (pilot sample size) is retained, and
the arms remain `adaptive`, `yield`, `backlog`, `fair`, interleaved with randomised order.
