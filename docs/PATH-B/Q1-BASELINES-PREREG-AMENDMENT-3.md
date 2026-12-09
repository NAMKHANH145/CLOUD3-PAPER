# Q1 baselines — Amendment 3 (EEVDF separation attempt on heterogeneous workloads)

Registered before running. Rationale: on cpu/coalesce workloads the EEVDF
adaptation ties realised-yield in most cells (6W/18T/0L overall) because
all classes stay near their ideal shares. Heterogeneous nodes (rates
100/400/800/1600, deadlines 4/8/12/16 epochs, CPU-limited) are the regime
where lag-based eligibility and yield feedback should diverge.

- Runner: `cmd/eval -mode q1het` (new mode; `q1` mode unchanged).
- Workloads: `heterogeneous(seed)` (4 workloads), seeds 7, 8, 9.
- Policies: the frozen q1 set (fair, yield, DPP, WF²Q, EEVDF, Whittle,
  MaxWeight), quota variants `NoLease/NoFloors` as before.
- Primary metric `X_tilde`; paired delta yield−EEVDF per cell.
  Separation requires mean delta > 0 with wins in a majority of the 12
  cells; anything else is reported as not separated. No tuning afterwards.
