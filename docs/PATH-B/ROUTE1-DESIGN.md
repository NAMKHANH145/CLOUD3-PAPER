# Route 1 — sharded MQTT ingest

Goal: raise accepted ingest above 2 500 messages/s at 256-sample batches so that the transform, not
the transport, can bind one core while `rho > 3`. Nothing in the allocator, the selector, the
policy semantics or the counters changes; only the way batches enter the gateway.

## Why the transport, not the gateway, is the limit

Measured (docs/PATH-B/B0-B1.md): the epoch body runs 190 ms of a 500 ms epoch, the transform costs
0.29 ms per 256-sample batch, and the delivered rate saturates at ~1 100 to 1 260 batches/s with 4,
6, 8 or 10 TLS load generators. That plateau is the single-broker TLS ingest path.

## Architecture

```
 sensors 0..k   ->  broker A (127.0.0.1:8883)  \
 sensors k..m   ->  broker B (127.0.0.1:8884)   >-->  gatewayingest  (N broker-in clients,
 sensors m..n   ->  broker C (127.0.0.1:8885)  /      one handler, one mutex, one snapshot,
 ...                                                  one SQLite ledger, one allocator)
```

* **One process, N clients.** `gatewayingest` accepts the new `-broker-in` repeatedly (and a
  comma-separated list for convenience). No flag means the previous single-broker behaviour, so
  every existing script and every recorded round keeps its meaning.
* **One snapshot.** All clients call the same handler, which takes the existing `mu` for counter
  updates and enqueues into the same `tQueue`. The epoch loop's snapshot is unchanged: one instant,
  one set of offered/earned/work counters, one `X_cpu`, one allocator call.
* **One ledger.** The SQLite ledger is shared; `message_id` remains the primary key, so a batch
  duplicated across shards is inserted once (and the duplicate acknowledgement path is unchanged).
* **Echo suppression.** `ownPublished` is unchanged and global; a message the gateway itself
  published is ignored on whichever shard it returns.
* **Ordering.** Arrival order across shards is *not* assumed. The counters are sums and the ledger
  is keyed, so no policy depends on order. The paper's metrics are rates over an epoch; a shard
  that delivers late delivers into the next epoch, which widens the variance of `rho` slightly and
  is reported, not hidden.
* **Backpressure.** The existing bound is `tQueue >= 4096` rows, after which the oldest row is
  dropped and `tDrops` increments. With sharding the same bound applies to the merged queue; the
  drop counter therefore measures the *gateway's* inability to keep up regardless of which shard
  fed it. A slow shard cannot starve the snapshot: counters from that shard are simply lower.
* **Shard failure.** paho reconnects with backoff. If a shard is down for part of an epoch, the
  counters omit its traffic for that epoch and `ingested` (a monotone counter) shows the gap. The
  run-level metadata records the shard list; a run with a disconnect is flagged and excluded from
  calibration cells, exactly as the voided sweeps were handled before.

## Flags (backward compatible)

| flag | meaning |
|---|---|
| `-broker-in URL` | repeatable; each occurrence adds one ingest shard. A single value behaves exactly as before |
| `-broker-in URL1,URL2,...` | same, comma-separated |

No other flag changes. `-broker-out`, `-policy`, `-ce`, `-egzip`, `-esign`, `-spool`, `-epoch`,
`-phase-out` keep their meaning.

## Harness

* `validation/hil/b1_sharded_brokers.sh` starts N mosquitto instances (ports 8883+ i) with the same
  TLS material, round-robins sensors across brokers, and records the assignment in the run
  metadata (`shards`, `sensor->broker`, `-ce` used, commit hash).
* One `loadgen` process per sensor (the tool already supports that), each pointed at its shard.
* Spool egress (`-spool`), `-egzip 9 -esign`, no `-epasses`, 3-epoch warm-up discard
  pre-registered, ledger and spool removed after every run.

## Success criteria (fixed before the first sharded run)

1. Accepted ingest at the gateway ≥ 2 500 messages/s with 256-sample batches.
2. `c_T` measured under sharding within 10 % of the single-broker value at the same payload
   (the join must not itself add measurable ingest cost).
3. One core at 75 to 90 % in the same cell.
4. `rho ≥ 4` in that cell, from the run's own counters.

If (1) is reached but (3) is not, the improvement loop in the brief allows exactly one more round
(more shards, more load-generator cores, persistent connections); after that the gate is recorded
as failed and no selector claim is made.

## Tests to add

* two shards deliver, counters equal the sum, no double counting;
* a duplicate message_id across shards is inserted once;
* closing one client mid-run leaves counters monotone and the epoch loop alive.
