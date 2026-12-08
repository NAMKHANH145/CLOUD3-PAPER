# Cover letter — IEEE Internet of Things Journal

Dear Editor,

We submit "Regime-Aware Weight Selection for Backlog Scheduling on Resource-Constrained IoT
Gateways" for consideration as a regular paper.

**What is new.** Schedulers for IoT gateways usually present a new allocation rule and
report a throughput gain. We show that on a real gateway the gain depends on a condition
that is rarely checked: whether the classes compete for the CPU or are stages of the same
job. Our first contribution keeps the estimator, the allocator, the admission path and the
deadline floors fixed and changes only the weight vector, selected from a *measured* ratio
of stage costs. Our second contribution is a boundary theorem: when egress is the next
stage of telemetry, every utility-bearing unit is a fused job of cost `c_T + c_E`, the
ceiling is `1/(c_T + c_E)` per core, and the weights do not matter unless a stage is
starved. The theorem tells a practitioner when a scheduler can help at all, which the
existing literature does not.

**What we measured.** The rule is evaluated in a validated Batsim/SimGrid simulator and in
a hardware loop of ESP32 boards, a Jetson Nano gateway and a Postgres backend. With the
device CPU-saturated, equal weights starve the long stage and deliver 27 % less than
backlog weighting (Welch t = 13); realised yield recovers only 8 of those 27 points because
it cannot see the fused dependency; the regime-aware selector lands within 3.5 % of the
best arm without being told which regime it is in, and at 3.97 mJ per delivered sample
against 4.91 mJ for equal weights. When the same device is instead limited by the
acknowledgement path, the spread collapses to 7.7 %, which is the regime condition the
theorem predicts. Over an hour of pinned operation throughput is stable to 3.3 %.

**Negative results are included, not hidden.** A prospective trace test of an automatic
switch fails; a blended weight variant is worse; a cgroup proportional share erases the
advantage only when it is symmetric (at 90/10 it survives, at 50/50 it does not); two earlier short-round
claims that did not reproduce at six runs per arm are explicitly withdrawn in the text,
together with the reason.

**Relation to prior baselines.** We compare against fair queueing, EDF, greedy density,
max-weight, strict priority and a cgroup share, all implemented as weight vectors so that
only the weight vector differs between arms. Max-weight and EDF are not re-derived; they
are used as the strongest available baselines, and the paper states where they win.

**Reproducibility.** Simulator sources, measurement records, firmware configuration and the
LaTeX source are released, with the hardware-in-the-loop scripts and the environment check
that gates every run.

We confirm the manuscript is original, is not under review elsewhere, and that all authors
approve the submission.

Sincerely,
<author list>
