# T6 — finite-sample statement for X~ (paper-ready)

The paper currently proves a fluid limit (Theorem 1) and says nothing about how close a
measured `X~` is to the fluid value. This note supplies the missing statement, its
sample-size requirement, and the numbers our runs actually achieve.

## Definitions

For class `c ∈ {T, E, Q}` let the offered items be `i = 1..N_c` with utility `u_{c,i} ∈
[0, u_c^max]`, and let `D_{c,i} ∈ {0,1}` be the indicator "delivered on time". Define

```
Y_c = Σ_i D_{c,i} u_{c,i}          (earned utility)
V_c = Σ_i u_{c,i}                  (offered utility)
p_c = Y_c / V_c                    (fraction of offered utility delivered)
X~  = (1/3) (p_T + p_E + p_Q)
```

`p_c` is a ratio estimator over weighted items, not a plain proportion.

## Lemma (weighted Hoeffding for one class)

Let `ξ_i = D_{c,i} u_{c,i}` with `ξ_i ∈ [0, u_c^max]`, independent across items, and
`p_c = E[Y_c]/V_c`. Then for any `ε > 0`

```
P( |Y_c/V_c - p_c| >= ε )  <=  2 exp( -2 N_c ε² V_c² / (N_c u_c^max)² )
                            =  2 exp( -2 N_c ε² / (u_c^max/ū_c)² )
```

where `ū_c = V_c/N_c`. For items of equal utility (`u_c^max = ū_c`, the case in every
workload we run) this is the textbook bound `2 exp(-2 N_c ε²)`.

Solving for the sample size at confidence `1-δ` and half-width `ε`:

```
N_c  >=  ln(2/δ) / (2 ε²)          (equal-utility case)
```

## Corollary (bound on X~)

With three classes, `p_c` are independent, so

```
P( |X~_hat - X~| >= ε ) <= 6 exp( -2 N_min ε² )
```

with `N_min = min_c N_c`. For `δ = 0.05`:

| ε (half-width) | N_c needed (equal utility) |
|---|---|
| 0.05 | 738 |
| 0.02 | 4 609 |
| 0.01 | 18 445 |
| 0.005 | 73 778 |

## What our evidence actually achieves

| source | items per class | ε at δ=0.05 | comment |
|---|---|---|---|
| one HIL run (150 batch/s x 20 s, 40 samples/batch) | ~3 000 batches | 0.025 | a single run cannot resolve the 1.1 % adaptive-vs-greedy difference |
| HIL block, n=8 + n=7 runs | ~46 000 | 0.008 | this is why the paper reports the **mean over runs**, not a single run |
| Batsim cell (8 nodes x 40 epochs) | 320 T jobs, 1 280 E jobs | 0.049 | the simulator is deterministic per seed; the bound applies to the *seed* ensemble, whose SD is < 0.001 |
| 5-seed Batsim cell | 1 600 / 6 400 items | 0.014 | observed SD across seeds is 0.000-0.038, consistent with the bound |

Two consequences to state explicitly in the paper:

1. A **single HIL run** cannot support a 1 % claim. The adaptive-vs-greedy result must be
   reported as a paired comparison over runs (we report mean ± CI95 and a Welch test,
   n=8/9), which is what the bound above justifies.
2. The **Batsim seed spread is not a sampling effect**: it is far below the interval the
   same bound predicts, because each seed is a deterministic simulation of a different
   arrival trace. The paper should call it trace dispersion, not sampling error, and must
   not attach a Hoeffding interval to it.

## Text to insert (LaTeX, ~6 lines)

```latex
\emph{Finite-sample error.} For equal-utility items, Hoeffding gives
$\Pr(|\Xtilde-\Xtilde^\star| \ge \varepsilon) \le 6e^{-2N_{\min}\varepsilon^{2}}$
with $N_{\min}=\min_c N_c$. At $\delta=0.05$ a single run with $N_c=3\,000$ resolves
$\varepsilon=0.025$, so we report comparisons over $n\ge8$ runs
($N_{\min}\approx4.6\times10^4$, $\varepsilon=0.008$) rather than single runs. The
$0.001$ spread across Batsim seeds is trace dispersion, not sampling error.
```
