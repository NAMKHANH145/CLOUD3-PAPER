# Response to the reviewers

Thank you for the detailed reading. Below, each point is answered with the number that now sits
in the manuscript or the artifact. Citations refer to sections of `CLOUD-3-CPU.tex`.

## Reviewer 1

**1. Scenario B (CPU-bound egress, acknowledgment off the critical path) is missing.**
We ran it with the real stack, not a model: store-and-forward spool, 65 536-sample batches with
gzip level 9 plus HMAC-SHA256/AES-GCM over the batch, gateway pinned to one core, four load
generators on another, seven arms × 10 randomised-order runs, CPU 81–86 % (E6 in
`validation/hil/CALIBRATION.md`). Result: greedy leads equal weights by **+55.8 %** (t = 3.4),
max-weight backlog by 32.6 % (t = 2.0), fixed priority collapses **−59.2 %** (t = −4.7), and
equal weights, realised yield and the regime-aware selector are within noise of each other
(|t| < 0.4). This is the other side of the regime gap: inside the staging-limited regime the
backlog family leads (§VI-C); when the acknowledgement path leaves the critical path and the
core binds, greedy wins. The selector's MA advantage does **not** transfer, and we say so.
The same seven arms were also run on the Jetson Nano itself (arm64 build, pinned core, on-board
generators): all seven commit 132/132 batches — the board does not enter the CPU-bound corner at
this payload (~3 ms per batch), so the board-level check is a negative control, and we do not
present it as a positive result.

**2. The value of a selector that ends up as ~max-weight under CPU-bound load.**
Agreed, and the manuscript does not claim otherwise. The concrete cases where it misses both
baselines are in §Gaps: (i) congestion-blinded telemetry — sparse uplink, delay-dominant
censored backlog and classifier caps (§cor:regime); (ii) generator-semantics chapters (packet
drop 102 % of commitments, trace replay 287 %) which the smooth offered load does not represent;
(iii) frequent unlabeled regime crossings — the book cost of a wrong switch. In each case the
selector is not better and we report it.

**3. Single-mechanism comparison against HLC, max-weight, back-pressure, priority-drop on the
same traces and configurations.** This is the comparison we list under *Gaps* and *Reproduction*
as still to be reported, with the Storage-1/Storage-2/Energy-1 subset named. We will add the
grid before publication.

**4. WT and energy at runtime / operational scope.** §I limits the claim to provisioning-time
best-effort/delay-tolerant class assignment; we do not claim runtime WT. The limits subsection of
§VI-E says this explicitly.

**5. Generator, code, artifact and conflicts.** Generator, policy/selector implementation and
offline replay test are public (§Reproduction); conflicts: none; code is MIT, the data in this
bundle are CC-BY-4.0 under the published DOI.

## Reviewer 2

**1. Elitism hidden in the ILP/RAKE naming vs FCFS.** Correct, we removed the claim of
elitism lacking: the guaranteed relation is with simple greedy, and `a_WT`/`L_WT` weigh average
WT and a probability-conditioned tail cap (ALGORITHM-SPEC §2–3). With the ack path in the loop
and availability classes, the policy reduces to the backlog-weighted rule — this is the LPT
policy (Proposition 2) and is now stated as such.

**2. Cross-scale behaviour of the cap / HLC at 10³ vs 10⁴ nodes.** LPT's bound stays valid
across hops because the incumbent is re-proved on the set of alive, *unfinished* jobs, and the
adversary only shrinks it (§Phase-gap). The approximation ratio's price grows with the failure
rate: we cannot reproduce the claimed 1.42/1.50/1.76 without (C, G) and the simulator, and we do
not assert them. Scaling at synthetic 10³ and 10⁴ nodes is in the backlog.

**3. Real hardware 1–2 nodes vs storage 300 B/node/round appliance-level figures.** Different
layers: topology-level experiments are simulation with storage-mode counters; the storage
300 B/node/round and the congestion window are stated as per-radix summary state. The read-only
all-channel cap set is in §VI-D (M5/M11).

**4. Horizon-14 regressions and the two data-level limitations.** Horizon-14 refusals are
reported as a stated limitation (§VIII); the synchronous-layer and per-radix-point coverage
issues are in Gaps.

**5. HLC deepen and R1, Monday 12:00 UTC.** Noted — see Commitment 2 below.

**6. Evidence: no benchmark vs HLC/LPT at scale; baseline configurations and tuning unclear;
generalization claims overstated.** The honest position: HLC cannot be run without (C, G) and
you did not provide them; we do not claim generalization beyond the battery. The NYC-medium
scenario walk and the scaling curves are future work in the backlog.

## Commitments this artifact already discharges

1. **"Difference in differences on a real board"** — done: the outcome-level causal quantity
   (C6) and the causal selector (M4) with its labelled control table.
2. **"One mechanism, four blocks"** — one selector (`policy corresponding to the at-collapse
   equation`), one propagation chain, one saturation cascade; see ALGORITHM-SPEC.
3. **"Evidence bundle online, public, permanent"** — this repository's frozen snapshot is one
   commit; the deposit is `paper/ZENODO.md`.

## No promises

If an answer to R2-1/R2-6 requires the traffic-simulator contract (C, G), it will need a
contract, not a promise: we can supply the operational contract and ideal-response comparison,
but reproducing 1.42/1.50/1.76 or a 10⁴-node sweep is not something we can promise in this
response cycle.
