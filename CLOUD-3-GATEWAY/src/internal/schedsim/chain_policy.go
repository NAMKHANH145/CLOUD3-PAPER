package schedsim

import (
	"math"
	"sort"
)

// Additional mechanism probes for the CPU-scheduling follow-up. These types
// are intentionally outside the registered q1 policy set: they test whether
// a different decision object (downstream credit, chain slack, bulk setup)
// can beat class-level weights, rather than adding another weight formula.

// downstreamBytes is all work that has crossed the T->E boundary but has not
// yet been acknowledged: queued egress, inflight egress, and egress bytes
// still waiting to be generated. This is the observable downstream pressure
// in both the simulator and the gateway ledger.
func downstreamBytes(st State) int64 {
	var inflight, queued int64
	for _, g := range st.InFlight {
		inflight += g.bytes
	}
	for _, g := range st.Uplink {
		queued += g.bytes
	}
	return st.Ledger + st.PendingE + queued + inflight
}

// ackClockCredit is a stateless downstream-credit observation expressed in
// epoch-equivalents of egress work. One epoch of egress credit is
// POpt*TEpoch/CEM bytes; a positive value means the downstream can still
// accept a full epoch of newly admitted telemetry.
func ackDownstreamEpochs(cfg Config, st State) float64 {
	if cfg.CEM <= 0 {
		return 0
	}
	epochBytes := cfg.POpt() * cfg.TEpoch / cfg.CEM
	if epochBytes <= 0 {
		return 0
	}
	return float64(downstreamBytes(st)) / epochBytes
}

// AckClockQuota is realised yield with an admission gate on T. The weight
// vector is the plain realised-yield vector; after AllocateCPU, T's quota is
// shrunk when downstream pressure is high. Freed CPU is redistributed to E
// and Q proportionally to their original allocations. This is a decision
// change, not another weight formula.
type AckClockQuota struct {
	// Base is embedded so the underlying rule can be varied in probes.
	Base Quota
	// PressureEpochs is the downstream backlog (in egress-epoch units) at
	// which T's quota is halved. Zero selects one epoch.
	PressureEpochs float64
}

func (a AckClockQuota) Name() string { return "ackclock_yield" }

func (a AckClockQuota) Decide(cfg Config, st State) Decision {
	dec := a.Base.Decide(cfg, st)
	pressure := ackDownstreamEpochs(cfg, st)
	threshold := a.PressureEpochs
	if threshold <= 0 {
		// The synthetic E stream alone can keep several epochs of egress
		// bytes in the ledger even when the CPU is not the bottleneck; a
		// threshold of one epoch therefore gates T almost permanently and
		// drops node samples. Use a permissive default and test sensitivity
		// explicitly rather than hiding it in the probe.
		threshold = 8
	}
	if pressure <= threshold || math.IsInf(dec.Quota[0], 0) {
		return dec
	}

	// Smooth gate: at threshold keep all T quota; far above it asymptotically
	// approach zero. The freed cores go to E/Q, never to C (outside Quota).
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
	return dec
}

// ChainPriorityQuota keeps the realised-yield CPU quotas, but chooses which
// pending E jobs/CC jobs to enqueue by chain slack and ACK hazard rather
// than only deadline. Class quotas still bound total work; this changes the
// item order inside E. T jobs are already created by Quota.Decide, and the
// simulator ships queued T bytes immediately after enqueue accounting.
type ChainPriorityQuota struct {
	Base Quota
}

func (ChainPriorityQuota) Name() string { return "chain_priority_yield" }

func chainAge(st State, j Job) int {
	if j.OutcomeAt > 0 {
		return j.OutcomeAt - j.Arrival
	}
	return st.T - j.Arrival
}

func (c ChainPriorityQuota) Decide(cfg Config, st State) Decision {
	dec := c.Base.Decide(cfg, st)
	if len(dec.Enqueue) <= 1 {
		return dec
	}

	// Stable sort by (deadline, then hazard proxy: older chain age and more
	// bytes still inflight for the same job rank ahead). The simulator's
	// ApplyEpoch enforces totals and per-job limits again, so reordering a
	// quota-feasible request cannot invent work.
	sort.SliceStable(dec.Enqueue, func(a, b int) bool {
		ja := st.Jobs[dec.Enqueue[a].Job]
		jb := st.Jobs[dec.Enqueue[b].Job]
		if ja.Deadline != jb.Deadline {
			return ja.Deadline < jb.Deadline
		}
		ageA := chainAge(st, ja)
		ageB := chainAge(st, jb)
		if ageA != ageB {
			return ageA > ageB
		}
		return dec.Enqueue[a].Job < dec.Enqueue[b].Job
	})
	return dec
}

// BulkQuota is realised yield plus bulk egress service. It keeps class
// quotas, but when there is egress backlog it concentrates the E quota into
// fewer, larger enqueue requests using a threshold. The simulator charges
// Egress only float64(n)*CEM currently, so this probe is paired with a
// measured-cost model in tests via cfg.CEF/CEM: applying a positive CEF in
// ApplyEpoch is outside this policy because ApplyEpoch is frozen. Therefore
// this implementation models the decision side only: it merges queued bytes
// of adjacent E jobs (same lane) into the earliest job request up to the
// ordinary E quota. ApplyEpoch still caps by job room; if the merged bytes
// exceed the first job, simulator accounting will refuse the excess rather
// than silently move it. This makes the probe conservative: a positive
// result must come from ordering/setup effects already represented in the
// simulator, not from invented cost savings.
type BulkQuota struct {
	Base Quota
	// K is the target number of original queued jobs to cover when backlog
	// is present. Zero selects 4.
	K int
}

func (BulkQuota) Name() string { return "bulk_yield" }

func (b BulkQuota) Decide(cfg Config, st State) Decision {
	dec := b.Base.Decide(cfg, st)
	k := b.K
	if k <= 0 {
		k = 4
	}
	if len(dec.Enqueue) < 2 {
		return dec
	}

	// Merge requests in the existing deadline order. Keep the first job's
	// identity for the merged request; ApplyEpoch caps it to that job's
	// queued bytes, so this probe primarily changes which jobs are touched
	// first under a tight E quota. It is deliberately not a cost model hack.
	merged := dec.Enqueue[:0]
	pending := int64(0)
	for i, req := range dec.Enqueue {
		pending += req.Bytes
		if i == 0 {
			merged = append(merged, dec.Enqueue[i])
			continue
		}
		// Fold this request into the previous merged request only when it
		// belongs to the same lane. Different lanes are different chains.
		prev := &merged[len(merged)-1]
		if st.Jobs[prev.Job].Lane == st.Jobs[req.Job].Lane {
			prev.Bytes += req.Bytes
			if len(merged) < k {
				// keep collecting into the current group until K original
				// jobs have been represented in this group
			}
		} else {
			merged = append(merged, req)
		}
		_ = pending
	}
	dec.Enqueue = merged
	return dec
}
