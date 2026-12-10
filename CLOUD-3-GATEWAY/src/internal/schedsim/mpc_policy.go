package schedsim

import "math"

// MPCQuota is an exploratory rolling-horizon policy for the simulator only.
//
// It does not introduce a new class-weight formula. At each epoch it searches
// a small set of quota trajectories over the next HorizonMPC epochs. For
// every candidate first action, the remaining steps use the realised-yield
// base policy. The simulator rollout is deterministic given Config, so this
// is a lookahead ablation: it tests whether choosing quotas with future
// ACK/backlog consequences can beat one-step yield/EEVDF adaptations.
// It is intentionally not in the registered q1 policy set.
type MPCQuota struct {
	// Base supplies the follow-up policy inside the horizon and the fallback
	// decision if the search cannot run.
	Base Quota
	// HorizonMPC is the number of epochs evaluated, including the current
	// epoch. Zero selects 3.
	HorizonMPC int
	// Step is the quota-grid increment as a fraction of POpt. Zero selects
	// the default grid used by the probe.
	Step float64
}

func (MPCQuota) Name() string { return "mpc_yield" }

// mpcCandidates enumerates quota vectors on a coarse simplex grid. Q is
// included because the probe is allowed to idle CPU and to move quota
// between all three optimised classes.
func mpcCandidates(cfg Config, step float64) [][3]float64 {
	if step <= 0 {
		step = 0.25
	}
	p := cfg.POpt()
	n := int(math.Round(1 / step))
	var out [][3]float64
	for i := 0; i <= n; i++ {
		for j := 0; j <= n-i; j++ {
			k := n - i - j
			out = append(out, [3]float64{
				float64(i) * step * p,
				float64(j) * step * p,
				float64(k) * step * p,
			})
		}
	}
	// Also allow deliberate idling levels. A work-conserving policy cannot
	// express these; including them tests the non-work-conserving claim.
	for _, f := range []float64{0, 0.25, 0.5, 0.75} {
		out = append(out, [3]float64{f * p / 3, f * p / 3, f * p / 3})
	}
	return out
}

func cloneDecision(d Decision) Decision {
	out := d
	out.X = append([]int(nil), d.X...)
	out.Enqueue = append([]EnqReq(nil), d.Enqueue...)
	out.ServeQ = append([]int(nil), d.ServeQ...)
	out.Notes = append([]Violation(nil), d.Notes...)
	return out
}

// withQuotaDecision rebuilds the item-level dispatch for candidate quota q
// using the same builder as Quota.Decide. Replacing only the quota numbers
// on a base decision would leave too many items in that decision and test
// quota enforcement rather than the candidate allocation itself.
func withQuotaDecision(cfg Config, st State, basePolicy Quota, q [3]float64, urgent [3]float64, demand [3]float64) Decision {
	alloc := AllocResult{F: q}
	return buildQuotaDispatch(cfg, st, basePolicy, alloc, demand, urgent)
}

func rollout(cfg Config, st State, first Decision, base Policy, horizon int) float64 {
	// Decide is called on the post-BeginEpoch state by Step/Run. Applying the
	// first decision must therefore not BeginEpoch again: that would inject
	// an extra arrival batch and expire jobs twice in every rollout step.
	begun := st
	cur := ApplyEpoch(cfg, begun, first)
	score := terminalRewardDelta(cfg, begun, cur)
	for h := 1; h < horizon; h++ {
		b := BeginEpoch(cfg, cur)
		d := base.Decide(cfg, b)
		next := ApplyEpoch(cfg, b, d)
		score += terminalRewardDelta(cfg, b, next)
		cur = next
	}
	// Small backlog penalty avoids choosing a first action that looks good
	// only by pushing work beyond the horizon. It is part of the probe, not
	// a tuned claim: one epoch of E work is valued at the history utility.
	score -= float64(cur.Ledger) * cfg.UHistory * 0.01
	return score
}

func terminalRewardDelta(cfg Config, before, after State) float64 {
	// Use the same transition reward accounting as the oracle: utility of
	// jobs that reach a terminal success outcome in this transition. This is
	// deliberately based on State outcomes, not on the summarised XTilde.
	_ = cfg
	var v float64
	n := len(before.Jobs)
	if len(after.Jobs) < n {
		n = len(after.Jobs)
	}
	for i := 0; i < n; i++ {
		if before.Jobs[i].Outcome != OutcomePending {
			continue
		}
		switch after.Jobs[i].Outcome {
		case OutcomeCommitted, OutcomeAnswered, OutcomeAcked:
			v += before.Jobs[i].Utility
		}
	}
	return v
}

func (m MPCQuota) Decide(cfg Config, st State) Decision {
	h := m.HorizonMPC
	if h <= 0 {
		h = 3
	}
	if h > 5 {
		h = 5
	}
	baseDecision := m.Base.Decide(cfg, st)
	best := baseDecision
	bestScore := rollout(cfg, st, baseDecision, m.Base, h)
	demand, urgent, _ := demandOf(cfg, st)
	if m.Base.NoFloors {
		urgent = [3]float64{}
	}
	for _, q := range mpcCandidates(cfg, m.Step) {
		cand := withQuotaDecision(cfg, st, m.Base, q, urgent, demand)
		score := rollout(cfg, st, cand, m.Base, h)
		if score > bestScore+1e-12 {
			bestScore = score
			best = cand
		}
	}
	return best
}
