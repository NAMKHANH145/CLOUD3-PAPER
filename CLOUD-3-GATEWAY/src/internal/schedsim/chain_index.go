package schedsim

import (
	"math"
	"sort"
)

// ChainIndexQuota is an exploratory mechanism probe, separate from the
// registered q1 policy set. It does not introduce a new class weight. It
// first obtains the realised-yield quota vector, then changes the serving
// decision inside that vector in three ways:
//
//  1. T admission is credited by downstream egress capacity: when ledger,
//     uplink queue, inflight bytes and ungenerated egress bytes exceed a
//     configurable number of egress epochs, the T quota is reduced and the
//     freed CPU is given to E/Q.
//  2. E enqueue order is by per-job slack (deadline minus age) and an
//     ACK-age hazard proxy (inflight age), not deadline alone.
//  3. Q jobs that are already infeasible at the epoch are not selected if
//     enough later feasible Q work exists; the freed quota remains available
//     through the ordinary T/E decisions.
//
// This is intentionally a mechanism ablation, not a renamed weight rule.
// The simulator does not model a per-service setup cost, so no bulk saving
// is claimed here.
type ChainIndexQuota struct {
	Base Quota
	// PressureEpochs is expressed in egress-epoch units (downstreamBytes /
	// (POpt*TEpoch/CEM)). Zero selects the permissive probe default used to
	// avoid gating T on synthetic E bytes alone.
	PressureEpochs float64
	// GateOrdering, when true, disables only the E reordering part. It exists
	// to identify whether any probe effect comes from admission or ordering.
	GateOrdering bool
}

func (ChainIndexQuota) Name() string { return "chain_index_yield" }

func (c ChainIndexQuota) Decide(cfg Config, st State) Decision {
	dec := c.Base.Decide(cfg, st)

	// (1) Downstream-credit admission gate for T.
	threshold := c.PressureEpochs
	if threshold <= 0 {
		threshold = 8
	}
	if pressure := ackDownstreamEpochs(cfg, st); pressure > threshold && !math.IsInf(dec.Quota[0], 0) {
		scale := threshold / pressure
		freed := dec.Quota[0] * (1 - scale)
		dec.Quota[0] *= scale
		base := dec.Quota[1] + dec.Quota[2]
		if base > 0 {
			dec.Quota[1] += freed * dec.Quota[1] / base
			dec.Quota[2] += freed * dec.Quota[2] / base
		} else {
			dec.Quota[1] += freed / 2
			dec.Quota[2] += freed / 2
		}
	}

	// (2) Chain-order E requests by slack, then observed inflight age.
	// GateOrdering disables only this reordering, for probe ablation.
	if !c.GateOrdering && len(dec.Enqueue) > 1 {
		inflightAge := map[int]int{}
		for i, g := range st.InFlight {
			age := st.T - (st.AckAt[i] - ackDelay(cfg))
			if age > inflightAge[g.jobID] {
				inflightAge[g.jobID] = age
			}
		}
		sort.SliceStable(dec.Enqueue, func(a, b int) bool {
			ja := st.Jobs[dec.Enqueue[a].Job]
			jb := st.Jobs[dec.Enqueue[b].Job]
			slackA := ja.Deadline - st.T
			slackB := jb.Deadline - st.T
			if slackA != slackB {
				return slackA < slackB
			}
			if inflightAge[ja.ID] != inflightAge[jb.ID] {
				return inflightAge[ja.ID] > inflightAge[jb.ID]
			}
			ageA := st.T - ja.Arrival
			ageB := st.T - jb.Arrival
			if ageA != ageB {
				return ageA > ageB
			}
			return dec.Enqueue[a].Job < dec.Enqueue[b].Job
		})
	}

	// (3) Skip-over already-infeasible Q jobs when a feasible later Q job can
	// use the slot. The simulator would mark a late-served Q expired; this
	// probe simply does not select it in that epoch. It remains pending and
	// expires through the ordinary BeginEpoch path.
	if len(dec.ServeQ) > 1 {
		kept := dec.ServeQ[:0]
		for _, idx := range dec.ServeQ {
			j := &st.Jobs[idx]
			// A query served this epoch is answered iff t <= deadline in
			// ApplyEpoch; jobs with deadline < t are already infeasible.
			if j.Deadline >= st.T {
				kept = append(kept, idx)
			}
		}
		dec.ServeQ = kept
	}
	return dec
}
