# Cover letter — IEEE Internet of Things Journal

**Manuscript:** *Weight-Vector Feasibility and the Scheduling Ceiling on Resource-Constrained
IoT Gateways*

## What the paper claims, and what it does not

The contribution is a **stability-region result, not a winning rule**. When egress is the next
stage of telemetry, the delivered rate is `min(f_T/c_T, f_E/c_E)`, so the objective is invariant
to the weight vector only inside `f_E/f_T ≥ ρ = c_E/c_T`. From that we derive a **feasibility
test** on the weight vector and show it classifies all eleven vectors we measured: feasible ones
land within 7 % of the ceiling, violating ones lose 14–62 %.

The paper states plainly where the region does **not** establish the claim: real workloads on
both device classes sit at a measured ρ between 0.62 and 1.20, below the threshold at which a
regime switch would engage, so **regime selection is presented as a design rule with an
unvalidated upper branch, not as a validated algorithm**. Three earlier claims from short rounds
did not reproduce at six runs per arm and are withdrawn in the abstract itself.

## Answers to the editor's five questions (round 1)

1. **Where is ρ > 3 defined and why is it never crossed?** Defined a priori in §III-C
   (`ρ₀ = 3`, no fitting). It is not crossed because ρ and CPU saturation are coupled on our
   devices: making egress expensive enough to saturate the core also makes the acknowledgement
   path bind. We now report the attempt (hardware crossing table and a Batsim crossing family,
   both negative) and the measured real range; the switch is no longer sold as validated.
2. **Why does the abstract claim Batsim?** It now cites Batsim as an *independent*
   re-implementation, with `schedsim` described as generating only its frozen tables, and a
   table of the five calibrated workloads is in the body (§VI).
3. **Real egress cost and ρ at `-epasses 20000`?** Real work cannot reach that configuration;
   the measured cost there is 56 ms per batch, ρ ≈ 4 × 10², and the paper says the transform is
   a stress model, on the same page as the 27.3 % figure.
4. **The 72 300 samples/s figure and the n ≥ 8 claim?** The former is relabelled a legacy log;
   every hardware comparison is n = 6 with Student-t intervals, and the statistics section now
   names the *run*, not the batch, as the unit of analysis.
5. **What makes this more than a manual switch?** Nothing, and we no longer claim otherwise: the
   switch is a design rule, the algorithmic content is the feasibility test and the region that
   predicts when *any* weight vector can help — including the negative result that a
   cost-weighted differential backlog collapses by 62.5 % and that a work-conserving budget and
   an asynchronous publisher were tried and rejected.

## What changed after the round-2 report

Substantial new experiments, not just editing:

- **A second device class with a real egress transform** (x86, gzip-9, 900 kB batches, local
  broker plus acknowledgement service). Equal weights finish last among the working arms and
  lose 17–23 % to the backlog-weighted family (t = 3.1–4.0); fixed priority collapses by 66.6 %.
  The ordering is the reverse of the acknowledgement-limited Jetson configuration, as the region
  predicts when egress becomes the expensive stage.
- **A real-cost ratio sweep** (payload × compression, four runs per cell) showing measured ρ
  between 0.62 and 1.20 and the ordering following the ratio.
- **One selector definition** across paper, gateway, specification and simulator.
- **Run-level statistics**, with the batch-level bound removed; the chronology moved to the
  released records; a result → record → command manifest; a fresh clone rebuilds the PDF.

Negative results retained: the prospective trace test fails, a blended weight variant is worse,
the crossing experiments above are inconclusive by construction, and Section VI reports the
work-conserving budget (+3.1 %) and asynchronous publisher (−7 %) as rejected redesigns.

**Why IoT-J.** The setting is gateway-side resource management for multi-class IoT traffic, the
audience that cares about the interaction between telemetry ingest, durable egress and query
answering on one small CPU, and the released artifact (board traces, gateway CSVs, simulator
inputs, one command to rebuild) is meant for reuse rather than citation.

Sincerely,
<author names, affiliations, ORCID>
