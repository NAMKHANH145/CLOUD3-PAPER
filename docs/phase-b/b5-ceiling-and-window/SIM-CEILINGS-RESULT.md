# B5 SIM RESULT — eval ceilings separate sweep

Command run (not field evidence; no Phase A artifact touched):

```bash
cd CLOUD-3-GATEWAY/src
go run ./cmd/eval -mode ceilings -seed 20261202 -out ../phase-b/b5-ceiling-and-window/SIM-CEILINGS-RESULT.csv
```

Actual output path absolute `/home/namkhanh/VirtualBox VMs/CLOUD-3/phase-b/b5-ceiling-and-window/SIM-CEILINGS-RESULT.csv`; `wc -l=43`, 42 policy rows + header.

Rows of interest (same synthetic `ceilings` sweep; not `Gate14`; not hardware verify; not `tối ưu`):

```text
fair_queue             zero_drop_max_rate=11900 xtilde95_max_rate=5300 ontime95_max_rate=5300 xtilde_at_last_rate=0.491666 max_rate_tested=12000
quota_yield            zero_drop_max_rate=11900 xtilde95_max_rate=5300 ontime95_max_rate=5300 xtilde_at_last_rate=0.491666 max_rate_tested=12000
quota_yield_coalesce   zero_drop_max_rate=11900 xtilde95_max_rate=5300 ontime95_max_rate=5300 xtilde_at_last_rate=0.491666 max_rate_tested=12000
fair_coalesce          zero_drop_max_rate=11900 xtilde95_max_rate=5300 ontime95_max_rate=5300 xtilde_at_last_rate=0.491666 max_rate_tested=12000
```

**Interpretation:** no tighter ceiling advantage in this separate `ceilings` sweep; not proof. Keep schedsim oracle partial. Phase A `Gate14 3,24 + 5/16`, `H=40`, `1:0,02:400`, no `Q1 accepted`. `dy/df`, control/report split, `EMA/N-ack/marginal`, new value/deadline contract, hardware verify not done.
