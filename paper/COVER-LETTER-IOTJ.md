# Cover letter — IEEE Internet of Things Journal

Dear Editor-in-Chief,

We submit the manuscript **“Backlog-Aware CPU Scheduling with an Operating
Envelope for Resource-Constrained IoT Gateways”** for consideration in the IEEE
Internet of Things Journal.

The paper studies a fixed-capacity IoT gateway in which telemetry ingestion,
durable egress, and query answering share one CPU budget while storage and uplink
can become the bottleneck. Its contributions are:

1. **An operating envelope with a fluid-limit foundation.** We derive an
   epoch-level allocator that orders CPU by realised utility density, and prove
   that a density-ordered allocation dominates fair sharing in the fluid limit.
   The result is conditional: a strict gain requires fair sharing to misallocate
   CPU, and the paper states the equality condition explicitly.
2. **A semantic-aware ablation.** Declared latest streams supersede unsent older
   values; these are accounted as coalesced rather than lost. The ablation shows
   that the semantic and backlog mechanisms overlap, so their gains are
   complementary rather than additive.
3. **A measurement-driven boundary.** We report where the rule stops helping,
   including a failed prospective test of the switching rule, a negative
   interaction, and a degenerate scale registration. These negative results are
   retained because they define the envelope.

The work fits IoT-J because it addresses a deployed edge-gateway scheduling
problem, combines a formal fluid model with physical-board measurements, and
releases the full evidence set for reproduction. The manuscript is 16 pages with
13 figures and 21 tables; we are prepared to move detailed gate and policy tables
to supplementary material if the editor prefers a shorter main paper.

We do not claim finite-sample optimality or dominance over every baseline. The
trace-level switching rule fails its registered test, and the paper says so.
Fair coalescing remains the strongest competitor; the measured margin over it is
small and is reported with a cluster bootstrap interval.

The manuscript is not under consideration elsewhere. All simulator sources,
measurement records, firmware, and the LaTeX source are available in the
reproduction package described in the Data Availability section.

Sincerely,

The authors