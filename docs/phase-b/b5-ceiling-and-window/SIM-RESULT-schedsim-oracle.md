# B5 SIM RESULT — schedsim exhaustive oracle on separate small instance

Command run (not field evidence; no Phase A artifact touched):

```bash
cd CLOUD-3-GATEWAY/src
go run ./cmd/schedsim -oracle -small -policy quota -check -seed 7 -out /tmp/opencode/phaseb-oracle.json
```

Output printed:

```text
policy                     X*  completed violations     lost
quota                 413.000          4          0        0
oracle                414.000          4          0        0  (non-causal, this instance only)
```

Parsed JSON:

- `quota.policy="quota"`, `X_utility=413`, `X_tilde=0.6428571428571429`, `violations=0`, `node_dropped_samples=0`.
- `oracle.policy="oracle"`, `X_utility=414`, `X_tilde=0.6666666666666666`, `violations=0`, `node_dropped_samples=0`.
- `oracle` is **non-causal, this instance only**. Not a proof of a general precise envelope; not `tối ưu`; not `Gate14` replacement; no claim Phase A.
- Invariant check `-check` passed on this run.

**Interpretation:** on a separate tiny instance, `quota` is within 1 utility unit of exhaustive oracle. This supports testing a **tighter ceiling**, not claiming `accurate predictive envelope`.
