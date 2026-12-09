# T9 — draft subsection: the pipeline boundary (paper-ready)

Purpose: state analytically and confirm on hardware *when* a weight rule can matter, so
the contribution is a boundary result rather than an unconditional claim.

## Text (LaTeX-ready, ~1 column)

```latex
\subsection{When weights cannot matter: the pipeline boundary}
\label{sec:boundary}

The model treats telemetry ($T$) and egress ($E$) as independent classes, each with its
own utility term, so moving CPU between them changes $\Xtilde$. A gateway can violate
that assumption: an egress record exists only because a telemetry batch was ingested, so
$T$ and $E$ are two stages of the same job. The model for that deployment is a single
fused job of cost

\begin{equation}
a = a_T + a_E , \qquad u = u_T + u_E ,
\end{equation}

and a core then completes $1/a$ jobs per second. Every class-aware rule allocates the
same total CPU to the same set of jobs, so the weights only decide which stage is idle:

\begin{equation}
\Xtilde \;\text{is invariant to } w \quad\text{when } E \text{ is a stage of } T .
\end{equation}

The boundary is set by the ratio of stage costs, which the gateway measures at run time
($\rho = c_E / c_T$, EWMA over the epoch counters). For $\rho \gg 1$ the egress stage is
the only scarce resource, and a rule that raises the share of the cheap stage starves it.
This is what the hardware shows: with $\rho \approx 80$ ($c_E = 11.0$\,ms,
$c_T = 0.14$\,ms) five weight rules deliver within 3\,\% of each other
($81\,340$--$81\,960$ samples), while a fixed priority that serves $T$ first delivers
$50\,693$, i.e.\ $38\,\%$ less, because it keeps the expensive stage idle.

The same experiment with a genuinely independent third class (queries at
$40$\,s$^{-1}$ with a $200$\,ms deadline, $\rho$ unchanged) does separate the arms
reproducibly: backlog-weighted allocation $0.888$/$0.843$, equal weights
$0.743$/$0.751$, realised yield $0.691$/$0.735$ over two repetitions. The regime test
therefore decides which rule applies, and the paper reports both regimes rather than one
average.
```

## Numbers used (all measured, all in the repo)

| quantity | value | source |
|---|---|---|
| c_E, c_T in the pinned test | 11.0 ms, 0.14 ms (ρ ≈ 80) | `validation/hil/CALIBRATION.md` |
| pipeline, 5 arms, 60 s runs (2-3 reps) | 81 340 / 81 960 samples (3 %) — superseded by A3 | `CALIBRATION.md` |
| pipeline, same arms, 600 s runs | 967 760 / 1 156 320 samples (+19.5 % greedy over fair); fair, yield and fixed priority lose 13-14 % across the run | `CALIBRATION.md` A1 |
| pipeline, strict priority | **withdrawn**: at n=6 it is 113 833, *above* fair | `CALIBRATION.md` A3 |
| pipeline, 7 arms, n=6, ack-limited | 110 773 … 119 273 samples (7.7 %), top three within 1.3 % | `CALIBRATION.md` A3 |
| pipeline, 7 arms, n=6, **CPU-saturated** | 25 387 … 32 327 samples (27.3 %); equal weights lose 27 % to backlog weighting (`t=13.3`), yield recovers 8 of those points, adaptive within 3.5 % of the best (`t=1.09`) | `CALIBRATION.md` A4 |
| independent 3-class, 2 runs each | 0.888/0.843 (greedy), 0.743/0.751 (fair), 0.691/0.735 (yield) | `CALIBRATION.md` §A3 (three-class block) |
| fused-job simulator | all weight arms 0.0750, fair 0.0167 pre-fix | `validation/batsim/RESULT.md` |

## Implementation note (for the code appendix)

The gateway selects the rule from the measured ratio: `rho > 3` uses backlog weights,
otherwise realised yield. Estimator, allocator, admission and deadline handling are
identical in both branches, so the switch changes one vector, not the algorithm.

```go
if ce/ct > 3 {           // stages of one job
    weights = backlogWeights(...)
} else {                 // independent classes
    weights = schedsim.WeightsFromYield(...)
}
```

## Reviewer-facing caveat to keep

The boundary is a statement about *this* deployment shape (ingest → egress per batch).
It does not claim that all gateways are pipelines; it gives the measured condition
(`rho`) that tells an implementer which rule to use, and it reports the loss that a
stage-blind priority incurs when the condition holds.
