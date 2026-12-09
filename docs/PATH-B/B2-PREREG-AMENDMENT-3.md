# B2 pre-registration — amendment 3 (drops are a policy outcome; labelled post-hoc)

Status: written after the first C-HIGH blocks (runs 1-2 of eight arms). Everything here is
therefore **post-hoc** and is labelled as such wherever it is used.

## What was observed

At the calibrated zero-drop rate for the free-running arm (100 batches/s per sensor), the arms
separate into two groups: `fair` and `yield` overflow nothing, while `backlog`, `max_weight` and
`greedy` drop 0.8 to 1.0 million samples in the same cell. The cause is the T admission quota: an
arm that gives telemetry a smaller share admits fewer batches, and the surplus is dropped at the
queue bound (4 096 rows).

## The reading that follows

Dropped samples are **not** an environment artefact: they are the direct consequence of the weight
vector, and the paper's own accounting treats node-side loss as a separate terminal outcome. So the
honest primary metric for this campaign is not "commits" alone but the **delivery ratio**
`commits / (commits + dropped)`, with commits and drops both reported.

## Consequence for the pre-registered comparisons

* The criterion in B2-PREREG.md ("adaptive not worse than backlog by more than 5 %") is evaluated on
  **commits** as registered, and is reported as **exploratory** because the arms' drop counts
  differ.
* A second, post-hoc comparison on **delivery ratio** is reported and labelled post-hoc.
* No criterion is deleted, no threshold is moved, and no run is dropped.

## What would still falsify the selector claim

If `adaptive` delivers a lower ratio than both branches, or switches to the wrong branch in more
than 5 % of post-warm-up epochs, the claim fails regardless of which metric is used.
