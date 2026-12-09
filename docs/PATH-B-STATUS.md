# Path B status — multi-broker sharded ingest

## What changed
- `cmd/gateway`: `-broker` is now a **repeatable** flag; the gateway dials N brokers,
  subscribes the same topic on each, and feeds them into one shared admission path
  (one mutex, one snapshot, one `ownPublished` set, one ledger).
- Duplicate delivery is suppressed by `message_id` in the shared handler; cross-broker
  duplicates are therefore dropped exactly as same-broker ones were.
- Arrival order across shards is not assumed by any consumer (slot territory is keyed
  by `nodeID`, and `eval` counts distinct `message_id`s).
- Shard loss is not silent: a shard whose connection dies is logged and counted in
  `ingestShardDown` / `ingestShardReconnect`; the run keeps going on the survivors.
- New harness `validation/hil/b1_sharded_ingest.sh` (8 shards, per-sensor topics).
- Design note: `docs/path-b/ROUTE1-SHARDED-INGEST.md`.

## Why it matters
Single-broker ingest plateaus near ~1.1k msg/s regardless of load. Sharding moves the
ceiling to N x broker throughput while keeping one authoritative gateway state, so the
event-time and ledger invariants are unchanged.
