# Proposal — restatement of the pipeline proposition (no `.tex` edit yet)

This is a proposed replacement for Proposition 2 (`thm:pipeline`) and for the paragraph that
follows it in `paper/CLOUD-3-CPU.tex`. It is written to be applied only after review; the
manuscript is untouched.

The reason for the change is Gate 1 (`docs/PATH-B/B5-ENVELOPE-AUDIT.md`): evaluated on the
allocation the deployed allocator actually produced, the balance leg is satisfied by exactly the
arms that under-serve telemetry, and the headroom leg is negative in every measured epoch. A
theorem whose hypotheses select the losing arm cannot stay in the paper in its present form.

## P1. Scope, stated before the claim

> Proposition 2 is a statement about the **fluid relaxation** of a two-stage gateway: continuous
> time, infinite queues, no credit limit, no per-epoch overhead, demand known exactly. Nothing in
> it is a claim about the deployed allocator. What the deployed system contributes is a *measured
> map* (Table `tab:envelope`), not a proof of optimality.

## P2. Assumptions (each one named, each one testable)

| id | assumption | how the deployment violates it |
|---|---|---|
| A1 | a job completes only when both stages finish (T then E) | holds when acknowledgements are in the loop; **fails** with spool egress, where the stage completes locally |
| A2 | the weight vector splits a fixed core budget, \(f_T+f_E=F\), with no other consumer | fails: ledger transaction, publish path and the Q class consume CPU outside the split |
| A3 | each stage is capped by offered demand, \(f_k/c_k \le D\) | fails transiently every epoch, because demand arrives one epoch late |
| A4 | both stages work-conserving, queues stable | fails under overload, where the queue bound drops samples |
| A5 | no limit on outstanding unacknowledged work | fails when a credit window is configured (`-inflight-max`) |

## P3. The claim, with dimensions written out

Let \(c_T, c_E\) be core-seconds per batch, \(\lambda_T, \lambda_E\) batches per second,
\(D\) the job arrival rate in jobs per second, \(F=1\) core, \(f_k\) in cores. Then
\(f_k/c_k\) is batches per second, \(c_k\lambda_k\) is cores, and

\[
X \;=\; \min\!\big(D,\; f_T/c_T,\; f_E/c_E\big) \quad[\text{jobs/s}]
\]

with the region where \(w\) does not matter given by

\[
f_E/f_T \;\ge\; \rho = c_E/c_T \quad(\text{dimensionless}),
\qquad
f_T \;\ge\; c_T\,D \quad(\text{cores}).
\]

**Allowed conclusion (inside the relaxation).** Ordering the classes by the normalised density
\(\delta_k = 1/(a_k\lambda_k)\) - the objective earned per core-second - attains the optimum
\(\tilde X^\star\) of the fluid LP, and \(\tilde X^\star \ge \tilde X_{\rm fair}\) with equality
iff equal split is itself optimal. The envelope region is exactly the set of weight vectors for
which \(\tilde X = D\), i.e. where the choice of \(w\) cannot matter.

**Forbidden conclusion (outside the relaxation).** That the deployed allocator is optimal, that a
vector satisfying the two inequalities will win, or that violating them predicts a measured loss.

## P4. What the measurements actually license

Gate 1 measured the two legs on the real allocation over 160 spool runs and 2 acknowledgement-bound
cells:

* **balance**: satisfied in 100 % of epochs by `greedy`, `max_weight`, `adaptive`, `backlog`, and
  violated in 100 % by `yield` and `fair` - the two arms that serve telemetry best. On the deployed
  allocator the leg is **anti-correlated** with service to the protected class.
* **headroom**: negative in every measured arm (-0.016 to -0.475 cores), so it is never satisfied
  and cannot be a runtime criterion.

Consequently the proposal is to

1. keep Lemma 1 / Lemma 2 / Theorem 1 as the *relaxation* result they are, with the scope
   paragraph above attached at the point of statement rather than 40 lines later;
2. demote Proposition 2 from a proposition about the gateway to a **diagnostic on the model**: the
   two inequalities locate the boundary of the fluid regime, and the measurements show the deployed
   system sits outside it in every configuration tested;
3. delete the headroom leg from every runtime or envelope claim, keeping it only as a modelling
   remark with the measured margin that shows it is not identifiable;
4. state the measured envelope with the condition that survives the audit - **acknowledgement in
   the loop** - as an empirical regularity with 5/6 sign agreement, explicitly labelled empirical,
   with the failing cell (spool, +3.0 %) reported alongside.

## P5. Sentence-level replacement, ready to paste

> Proposition 2 is a statement about the fluid relaxation of a two-stage gateway. Ordering classes
> by the objective earned per core-second attains the relaxation optimum, and the relaxation is
> insensitive to the weight vector exactly on the set where stage balance and headroom hold. The
> deployed gateway violates at least one hypothesis in every configuration we measured: spool
> egress breaks the coupling (A1), the ledger and publish paths break the two-class budget (A2), and
> the credit window (A5) replaces the balance condition with a hard limit on outstanding work.
> The measurements therefore bound the relaxation and map the deployed behaviour; they do not
> demonstrate that the deployed allocator is optimal, and this paper makes no such claim.

## P6. What this costs and what it buys

* **Costs** the "theorem explains our rule" narrative. The rule stays as one feasible instance of
  density ordering, not as a validated algorithm.
* **Buys** a statement that survives a reviewer opening the code: every hypothesis is named, its
  violation is measured, and the envelope is presented as a map with a stated condition
  (acknowledgement in the loop) that a reviewer can falsify with one configuration change.
