# B1 SIM RESULT — controlled CPU comparison (not per-epoch probe)

Commands run on separate Phase B outputs, not modifying Phase A:

```bash
go run ./cmd/schedsim -policy quota -nodes 8 -rate 150 -horizon 40 -seed 7 -cpu 0.20 -check -out /tmp/opencode/b1-before.json
go run ./cmd/schedsim -policy quota -nodes 8 -rate 150 -horizon 40 -seed 7 -cpu 0.25 -check -out /tmp/opencode/b1-after.json
```

Same `policy`, `nodes`, `rate`, `horizon`, `seed`; `-cpu` controlled `+0.05`; `-check` passed.

Printed output includes `X*=62353.600`, `completed=131 -> 128`, `violations=0`, `lost=0`. Parsed JSON:

- before `X_tilde=1`, after `X_tilde=1`.
- `E` per_class before/after: `offered=40`, `offered_utility=6553.600000000003`, `completed=40`, `completed_on_time=40`, `work_core_s=0.01474560000000001`, `lost=0`, `coalesced=0`.
- differences shown are elsewhere (`T.completed=77 -> 74`, completed total `131 -> 128`); no `Δs_E` because no per-epoch `s_E` before/after probe output.
- **`Δs_E`, `Δpending_E`, `Δcommitted_E`, `Δlate_Q`, decision latency, false-alarm rate not measured; no T1/T2/T3; no `τ=0,01` result; no `τ_late=0,10` result.** `schedsim` does not expose `-epoch-out`; `gatewayingest` does, but broker+gateway not ready.

**Status:** PARTIAL SIM / NOT MET. Not `Gate15` fix; Gate15 `3/11`,`2/32`,`7/16` kept. No Phase A change.
