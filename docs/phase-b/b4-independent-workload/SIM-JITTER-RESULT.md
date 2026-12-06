# B4 SIM RESULT — independent jittered workloads, separate artifact

Command run on separate Phase B output, not modifying Phase A `measurements/`:

```bash
cd CLOUD-3-GATEWAY/src
go run ./cmd/eval -mode jitter -seed 20261202 -out ../phase-b/b4-independent-workload/SIM-JITTER-RESULT.csv
```

Note: output path in actual run was absolute `/home/namkhanh/VirtualBox VMs/CLOUD-3/phase-b/b4-independent-workload/SIM-JITTER-RESULT.csv`; no Phase A artifact touched. Seed `20261202` chosen before run. Not field evidence; not external independent dataset; no clean `rm=8/n` fix; no retroactive Gate11.

Output evidence:

```text
169 SIM-JITTER-RESULT.csv   # 168 data rows + header
rows 168 workloads 4 policies 42
```

Paired on `X_tilde`, same `workload`, same `seed`, no changing thresholds after seeing output:

- `quota_yield_coalesce` vs `fair_queue`: n=4, mean `+0.184222`, wins `4`, ties `0`, loss `0`.
- `quota_yield_coalesce` vs `quota_yield`: n=4, mean `+0.01345525`, wins `3`, ties `0`, loss `1`.
- `quota_yield_coalesce` vs `fair_coalesce`: n=4, mean `+0.09131775`, wins `4`, ties `0`, loss `0`.
- `quota_yield` vs `fair_queue`: n=4, mean `+0.17076675`, wins `4`, ties `0`, loss `0`.

**Status:** PARTIAL SIM / NOT MET. Cannot claim clean independent-workload B4 because `mode=jitter` is still synthetic, not external, and **not clean `rm=8/n` registration**; `Gate10 strict vẫn FAIL`, `Gate11 rm=8/n 12/16`, no retroactive fix, no subset1200/1600 as main. `1/4` loss `quota_yield_coalesce` vs `quota_yield` kept. No Phase A change.
