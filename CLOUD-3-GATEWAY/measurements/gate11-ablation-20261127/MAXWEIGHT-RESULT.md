# MAXWEIGHT-RESULT — queue-aware baseline (post-lock, 03/12/2026)

## 1. What was added

`max_weight` is a queue-aware baseline in `schedsim/policy.go`. For each
candidate it orders by

```
utility x queued work / core-second
```

The queue length is the node backlog for T, pending bytes for E, and one unit
for Q. It shares the candidate builder, beta cap, and CPU budget with the other
class-blind baselines. It is not a Whittle index; it is the standard
max-weight/backlog heuristic.

## 2. Grid and result

Frozen trace grid: 3 corpora x `g in {0.5,1,1.5}` x `DT=8`, nodes 8,
`trace2`, paired by workload. n=24.

| Policy | Mean delta vs fair_coalesce |
|---|---:|
| yield (ours) | +0.00178 |
| fair_queue | -0.05452 |
| **max_weight** | **-0.11964** |
| edf | -0.16916 |
| fifo | -0.17910 |
| greedy_density | -0.18529 |
| fixed_priority | -0.18529 |

`max_weight` loses in 24/24 cells; min -0.2560, max -0.0048. It is a stronger
external baseline than EDF/FIFO/greedy density on this grid, but it still does
not close the gap to fair coalescing.

## 3. Interpretation

- The queue-aware baseline confirms that the result is not an artefact of
  comparing only weak class-blind rules.
- It also shows why raw backlog is not enough: the yield rule uses realised
  conversion, not queue length. Max-weight can over-serve a class whose queue
  cannot be converted into completed utility.
- This does not replace the missing Whittle baseline. A reviewer can still ask
  for an index policy; max-weight is a cheaper, weaker check.

## 4. Command

```bash
cd CLOUD-3-GATEWAY
for corpus in corpus2 corpus3 orig; do
  case $corpus in
    corpus2) dir=measurements/esp32-trace-20261126-corpus2;;
    corpus3) dir=measurements/esp32-trace-20261126-corpus3;;
    orig) dir=measurements/esp32-trace-20261126;;
  esac
  for g in 0.5 1 1.5; do
    /tmp/c3eval6 -mode trace2 -split holdout -trace-dir "$dir" \
      -nodes 8 -escale "$g" -dt 8 -out "/tmp/mwh_${corpus}_${g}.csv"
  done
done
```

## 5. Status

Cell-level data: `MAXWEIGHT-CELLS.csv` (n=24).

Post-lock exploratory. The row can be added to the external-baseline table
without changing any existing claim; it must be labeled as a new baseline, not
as part of the frozen 24-cell evidence set.
