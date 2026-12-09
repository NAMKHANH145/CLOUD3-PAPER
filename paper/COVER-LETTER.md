# Cover letter — IEEE Internet of Things Journal

**Manuscript:** *Backlog-Aware CPU Scheduling with an Operating Envelope for
Resource-Constrained IoT Gateways*

## What the paper claims, and what it does not

The contribution is one realised-yield CPU scheduler together with its measured
**operating envelope**: explicit conditions under which the rule is worth enabling, and the
measured cost of being on each side of the boundary. Inside the envelope the rule delivers
20–22 % more than equal weights with a real gzip transform (t = 2.4–3.1) on the second device
class; at synthetic egress cost the backlog family gains 27 % and realised yield only 8.1 %
(labelled exploratory). Outside it the spread collapses to
7.7 %, query timeliness degrades to 23.3 % late at nominal load, and in the acknowledgement-free
CPU-bound corner the ordering inverts. The envelope is derived from
`min(D, f_T/c_T, f_E/c_E)` and two conditions (stage balance, headroom) that decide when the
objective is independent of the weights; those conditions exclude vectors (feasible ones land
within 7 % of the ceiling, violating ones lose 14–62 %) but do not rank the ones that pass.

The paper states plainly where the region does **not** establish the claim: the regime-switch
variant above ρ₀ = 3 was later measured directly (sharded ingest reaching ρ ≈ 3.8–9.5 with real
work) and **rejected** — it loses 22 % to the realised-yield rule in the spool cell and 15 % in a
credit-window pilot — so it appears only as a rejected variant, never as part of the proposed
scheduler. A subsequent pre-registered blind session (160 runs) confirmed the empirical
acknowledgement condition: sign correct in 3/4 cells and rank in 4/4, with null effects in both
spool cells. Three earlier claims from short rounds did not reproduce at six runs per arm and
are withdrawn in the abstract itself.

## Answers to the editor's five questions (round 1)

1. **Where is ρ > 3 defined and why is it never crossed?** Defined a priori (`ρ₀ = 3`, no
   fitting). It was initially unreachable because ρ and CPU saturation are coupled on our
   devices; sharded ingest later reached ρ ≈ 3.8–9.5 with real work, the switch was measured
   above threshold, and it lost 22 % / 15 % to the realised-yield rule, so it is now reported
   as a rejected variant. Real gzip workloads without sharding sit at ρ 0.62–1.20.
2. **Why does the abstract claim Batsim?** It now cites Batsim as an *independent*
   re-implementation, with `schedsim` described as generating only its frozen tables, and a
   table of the five calibrated workloads is in the body (§VI).
3. **Real egress cost and ρ at `-epasses 20000`?** Real work cannot reach that configuration;
   the measured cost there is 56 ms per batch, ρ ≈ 4 × 10², and the paper says the transform is
   a stress model, on the same page as the 27.3 % figure.
4. **The 72 300 samples/s figure and the n ≥ 8 claim?** The former is relabelled a legacy log;
   every hardware comparison is n = 6 with Student-t intervals, and the statistics section now
   names the *run*, not the batch, as the unit of analysis.
5. **What makes this more than a manual switch?** The proposed scheduler itself is automatic
   (weights from measured yield each epoch); the switch was an automation of the envelope
   decision and was rejected by measurement. The envelope's fluid conditions remain a
   retrospective diagnostic, while the empirical acknowledgement condition passed a
   pre-registered blind test (sign 3/4, rank 4/4). A cost-weighted differential backlog
   collapses by 62.5 %, and a work-conserving budget and an asynchronous publisher were
   tried and rejected. Against on-the-shelf families on the gate workloads, the rule beats
   fair, WF²Q, DPP, Whittle and max-weight adaptations in 12/12 E-dominant cells and never
   loses to an EEVDF adaptation (6W/18T/0L), which it does not yet separate from.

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
- **A pre-registered blind envelope test** (160 runs; predictions hashed before the runs):
  sign 3/4 and rank 4/4 correct, null effects in both spool cells — the first confirmatory
  support that the acknowledgement condition predicts direction on this testbed.
- **Textbook-baseline confrontation** in the simulator (DPP, WF²Q, EEVDF adaptations and the
  Whittle index on identical gate workloads), reported with its tie against EEVDF intact.

Negative results retained: the prospective trace test fails, a blended weight variant is worse,
the crossing experiments above are inconclusive by construction, and Section VI reports the
work-conserving budget (+3.1 %) and asynchronous publisher (−7 %) as rejected redesigns.

**Why IoT-J.** The setting is gateway-side resource management for multi-class IoT traffic, the
audience that cares about the interaction between telemetry ingest, durable egress and query
answering on one small CPU, and the released artifact (board traces, gateway CSVs, simulator
inputs, one command to rebuild) is meant for reuse rather than citation.

Sincerely,
<author names, affiliations, ORCID>
