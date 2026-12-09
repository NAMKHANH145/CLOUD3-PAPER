# Lag-amplified yield — hardware scarce cell (decisive test)

Follow-up to `H1-HARDWARE-RESULT.md`: after plain yield failed the scarce
criterion vs EEVDF, one principled variant was tried — realised-yield raw
weights amplified by positive EEVDF-style lag fraction `(1 + lagFrac)`
(`yieldlag` in gateway and simulator; inflight-credit and marginal-window
variants were also implemented and were inert in simulation, identical to
plain yield in all gate cells).

Setup: H1 scarce cell only (window 64, real boards, real backend),
arms `yieldlag` / `yield` / `eevdf` / `wf2q`, 4 reps each, rotating order
(`validation/hil/h1_lag.sh`, data `validation/hil/data/h1-lag.jsonl`).

| arm | mean DB delta/run | reps |
|---|---:|---|
| yield | 342.2 | 334, 351, 329, 355 |
| wf2q | 336.5 | 346, 337, 333, 330 |
| yieldlag | 340.0 | 335, 337, 330, 358 |
| eevdf | 308.2 | 312, 347, 330, 244 |

Paired vs yieldlag: −yield −0.7% (CI [−15,+10]), −wf2q +1.0%
(CI [−24,+31]), −eevdf +10.3% (CI [−58,+122], driven by one low EEVDF rep).
**No separation: every interval includes zero.** Three principled
weight-rule variants (in-flight credit, marginal window, lag amplification)
were tried; none separates realised-yield from the fair-queueing family on
simulator or hardware, because demand caps/window/floors dominate the
weight signal in the measured regimes. The submitted algorithm therefore
remains plain realised-yield (lag/inflight/marginal variants are recorded
here and in code, not claimed).
