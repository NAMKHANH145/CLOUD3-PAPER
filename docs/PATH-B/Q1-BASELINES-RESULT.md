# Q1 baselines confrontation (schedsim) — result

Pre-registrations: `Q1-BASELINES-PREREG.md` and
`Q1-BASELINES-PREREG-AMENDMENT-1.md`. Policies: `quota_yield` (proposed),
`fair_queue`, `quota_dpp`, `quota_wf2q`, `quota_eevdf`, `whittle_queue`,
`max_weight`, run through the same `schedsim.Run` on identical configs.
Primary metric `X_tilde`. No parameter was tuned after seeing results.

## Grid 1 (original preregistration): separation failure

S0/S1: every quota variant completes all offered work (`X_tilde = 1`);
S2: identical across quota variants. Demand is either below budget or
capped by non-CPU limits, so the weight rule cannot matter. Recorded as
non-informative; see Amendment 1.

## Amendment grid (contention configs G1–G6, seed 1)

| Config | fair | yield | dpp | wf2q | eevdf | whittle | max_weight |
|---|---:|---:|---:|---:|---:|---:|---:|
| G1 8n·250·cpu0.25 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.8015 | 0.8015 |
| G2 8n·1000·cpu0.25 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.7004 | 0.7004 |
| G3 50n·250·cpu1.15 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.8140 | 0.8140 |
| G4 50n·1000·cpu1.15 | 0.5326 | 0.5326 | 0.5326 | 0.5326 | 0.5326 | 0.7035 | 0.7035 |
| G5 1500n·250·cpu4 | 0.6696 | 0.6696 | 0.6141 | 0.6696 | 0.6696 | 0.6708 | 0.6708 |
| G6 1500n·250·cpu1.15 | 0.6696 | 0.6696 | 0.4474 | 0.6696 | 0.6696 | 0.0209 | 0.6708 |

Two separation probes (8n·1000·cpu0.16; 4n·1000·cpu0.16) show the same
pattern: yield = fair = wf2q = eevdf exactly, dpp below, whittle/max_weight
slightly below.

## Honest conclusion

- In every config run here, realised-yield **ties** fair/WF²Q/EEVDF exactly
  and beats the DPP adaptation and (except G4) the greedy Whittle/MaxWeight
  implementations. It does **not** separate itself from the fair-queueing
  family on these configs.
- Mechanism: in `schedsim` defaults the E/Q demands are tiny next to T, so
  weighted max-min hands T the remainder under almost any weights; the
  weight rule only bites when class demands are comparable, which is the
  regime of the eval gate workloads (8-node grids with large E/Q offered
  utility), not of `cmd/schedsim` defaults.
- Therefore this confrontation is **inconclusive against WF²Q/EEVDF** and
  must be rerun on the gate workload suite before any novelty claim against
  those families is made in the paper. The DPP adaptation losing (G5/G6,
  probes) is reported as-is; it is an epoch adaptation, not textbook DPP.
- Paper wording allowed now: "a first schedsim confrontation ties the
  fair-queueing family and beats greedy/DPP adaptations in the configs run;
  separation from WF²Q/EEVDF is not yet demonstrated."

## Amendment 2 grid (eval gate workloads, `cmd/eval -mode q1`, seeds 7/8/9)

8 workloads × 3 seeds × 7 policies = 168 runs. Paired delta yield−baseline
over 24 cells: fair `+0.0836` (12W/12T/0L), DPP `+0.2798` (12/12/0),
WF²Q `+0.0841` (12/12/0), EEVDF `+0.0103` (6/18/0), Whittle `+0.1708`
(24/0/0), MaxWeight `+0.1708` (24/0/0).

- `cpuContended` suite: all quota variants tie at `X_tilde ≈ 1` (demand met
  within horizon+drain); only the greedy Whittle/MaxWeight implementations
  fall below.
- `coalesce` suite (E-dominant, the class-contention regime): yield beats
  fair, WF²Q, DPP, Whittle and MaxWeight in **12/12 cells** (mean deltas
  +0.17, +0.17, +0.56, +0.17, +0.17); against the EEVDF adaptation it wins
  the sustained-overload cells, ties near-budget/outage exactly, mean
  `+0.0206`.

Per the frozen interpretation rule: separation from DPP, WF²Q, Whittle and
MaxWeight is demonstrated **in the coalesce regime only**; separation from
EEVDF is **not** demonstrated (6W/18T/0L overall). Paper wording allowed:
"on the E-dominant gate workloads realised-yield beats fair, WF²Q, DPP,
Whittle and MaxWeight in 12/12 cells and never loses to the EEVDF
adaptation (6W/18T/0L), which it does not yet separate from."

## Amendment 3 grid (heterogeneous workloads, `eval -mode q1het`, seeds 7–9)

Registered in `Q1-BASELINES-PREREG-AMENDMENT-3.md` before the run; CSVs in
`validation/q1-het/`. All quota variants tie exactly in all 12 cells
(`X_tilde` 0.935–0.941 per workload; yield−fair = yield−WF²Q =
yield−EEVDF = 0.0000, 0W/12T/0L each). DPP is mixed (3W/6T/3L vs yield,
mean +0.0282); Whittle/MaxWeight fall below in all cells (+0.2207).
The heterogeneous regime as configured does not separate the quota family
either — demand is met within the horizon — so the EEVDF separation
attempt **fails**: EEVDF remains not separated from realised-yield.
