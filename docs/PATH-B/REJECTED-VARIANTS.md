# Rejected variants — summary of trials

This is the single retained record for algorithm variants that were
implemented, measured, and deliberately **not** carried into the submitted
scheduler. Code and raw probe data for these variants were removed from the
worktree during cleanup; they remain recoverable from Git history (see the
commits cited below). No number here is a claim about the submitted rule.

## Weight-level variants

| Variant | Idea | Simulator result | Hardware/next step |
|---|---|---|---|
| In-flight credit | Credit transmitted-but-unACKed egress to `earned_E` | Identical to plain yield in gate cells | Not ported |
| Marginal window | Replace lifetime average with last-8-epoch earned/work | Identical or worse (coalesce sustained 0.4009 vs yield 0.5881 after terminal accounting) | Not ported |
| Lag amplification | Boost yield by positive EEVDF-style lag fraction | +0.008/+0.022 in two coalesce cells, otherwise tie | Hardware scarce cell: −0.7% vs yield, CI includes 0 (former `H1-LAG-RESULT.md`, removed from worktree, in Git history) |
| Admission discount | Discount T weight by egress backlog pressure | Worse in sustained coalesce (0.5569 vs 0.5881) | Rejected in simulator |
| Cost-normalised yield | `w=(s·c)/Wtot`, removing the 1/ρ throttle | Wins sustained coalesce in sim (0.6624 vs 0.5881) | Hardware pilots reversed/tied (577↔666, 450↔403, 553↔631) and inflated late queries; rejected |
| Marginal-normalised | Windowed normalised yield with relative floor | Loses coalese cells (0.4009–0.5469 vs yield 0.5833–0.6833) | Rejected in simulator |

## Mechanism probes outside the weight formula

| Probe | Idea | Outcome |
|---|---|---|
| ACK-clocked admission | Gate T quota by downstream bytes/ACK progress | Harmful: X̃ falls to 0.34–0.58 on coalesce cells and node drops rise sharply. A permissive threshold (8 egress epochs) remains harmful. |
| Chain ordering / chain-index | Reorder E by slack/age and gate T/Q by chain state | Ordering alone is inert; the combined chain-index is harmful for the same admission reason. |
| Bulk egress | Merge adjacent enqueue requests | Inert in the frozen simulator, which has no per-service setup term. Hardware cost check shows the dominant fixed cost is deliberate crypto, not publish setup. |
| Rolling-horizon MPC | Search quota trajectories over H=1/3/5 with yield rollout | The tested short-horizon objective is harmful (often 0.3333, the floor). Not a fair test of MPC with a terminal value function; not ported. |
| Latest-start batch selection (LSBS) | Select exact T chunks/E jobs/Q jobs by latest-start feasibility | Simulator ties homogeneous cells and loses heterogeneous ACK cells (e.g. 0.4211 vs yield 0.5343). Not ported. |
| Skip-over / bulk-service checks | Drop infeasible Q work; merge egress services | Q is already budget-gated before execution; bulk saving is not present in measured costs (former `BULK-SKIPOVER-CHECK.md`, in Git history). |

## Selector

The ρ>3 switching selector remains a rejected variant, not part of the
submitted scheduler. Its spool comparison used a prior-density comparator
because of the historical spool earned-accounting bug; acknowledgement-mode
comparisons remain the valid rejection evidence. See
`REJECTED-SELECTOR.md`, `B2-RESULT.md`, and `B2ACK-RESULT.md`.

## Submitted rule retained

Plain terminal-ACK realised-yield weights (`quota_yield`) feeding the shared
weighted max-min allocator. No variant above changes that submitted rule.
