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

// LatestStartQuota is an exploratory discrete-batch policy. It starts from
// the realised-yield class quotas, then replaces dispatch inside each class
// by latest-start order and feasibility filtering:
//
//   - T: exact backlog chunks are selected by latest start
//     (arrival+DT - drain/ACK margin), using Decision.TChunks so the
//     simulator really drains those chunks rather than FIFO totals.
//   - E: queued jobs are ordered by latest start computed from deadline
//     minus remaining egress time and ACK delay.
//   - Q: jobs are ordered by latest start; a job is skipped only when it is
//     already infeasible in this epoch and a later feasible job exists.
//
// A starvation guard forces the oldest item of a class after GuardEpochs so
// feasibility filtering cannot become indefinite exclusion. This file is a
// probe, not a registered q1 policy.
type LatestStartQuota struct {
	Base        Quota
	GuardEpochs int
}

func (LatestStartQuota) Name() string { return "lateststart_yield" }

func (l LatestStartQuota) Decide(cfg Config, st State) Decision {
	dec := l.Base.Decide(cfg, st)
	if math.IsInf(dec.Quota[0], 0) && math.IsInf(dec.Quota[1], 0) && math.IsInf(dec.Quota[2], 0) {
		return dec
	}
	guard := l.GuardEpochs
	if guard <= 0 {
		guard = 4
	}
	ack := ackDelay(cfg)

	// --- T discrete chunk selection under the base T quota/location caps.
	// dec.X is retained as the total per node for compatibility; TChunks
	// carries the exact selections. ApplyEpoch clamps the total again.
	dec.TChunks = nil
	tQuota := dec.Quota[0] * cfg.TEpoch
	var tUsed float64
	type tCand struct {
		node    int
		arrival int
		samples int
		lst     float64
	}
	var tcands []tCand
	for node := 0; node < cfg.Nodes; node++ {
		for _, c := range st.Backlog[node] {
			if c.samples <= 0 {
				continue
			}
			// Latest start in epoch units: latest time drain can begin and
			// still finish T plus one ACK epoch before the sample deadline.
			lst := float64(c.arrival+cfg.nodeDT(node)) - float64(ack) - 1
			// A chunk is feasible to start now only if its latest start is
			// not already in the past; chunks past that point are retained
			// only by the starvation guard below.
			feasible := lst >= float64(st.T)
			age := st.T - c.arrival
			if feasible || age >= guard {
				tcands = append(tcands, tCand{node: node, arrival: c.arrival, samples: c.samples, lst: lst})
			}
		}
	}
	sort.SliceStable(tcands, func(a, b int) bool {
		if tcands[a].lst != tcands[b].lst {
			return tcands[a].lst < tcands[b].lst
		}
		if tcands[a].arrival != tcands[b].arrival {
			return tcands[a].arrival < tcands[b].arrival
		}
		return tcands[a].node < tcands[b].node
	})
	dec.X = make([]int, cfg.Nodes)
	for _, cand := range tcands {
		// Do not let one node consume the whole T quota merely because its
		// chunks have the earliest latest-start; process in global LST order
		// but cap each selection to the remaining quota through fitBatch.
		avail := cand.samples
		// Remaining samples in this chunk at decision time. Another selected
		// chunk cannot have the same arrival/node in this simulator.
		want := fitBatch(cfg, avail, tQuota-tUsed)
		if want <= 0 {
			continue
		}
		if want > avail {
			want = avail
		}
		dec.X[cand.node] += want
		dec.TChunks = append(dec.TChunks, ChunkSel{Node: cand.node, Arrival: cand.arrival, Samples: want})
		tUsed += cfg.BatchCost(want)
	}

	// --- Q: LST order and skip infeasible jobs first.
	if len(dec.ServeQ) > 0 {
		// Feasibility at this epoch uses the same simulator rule as
		// ApplyEpoch: served Q is answered iff t <= deadline.
		sort.SliceStable(dec.ServeQ, func(a, b int) bool {
			ja := st.Jobs[dec.ServeQ[a]]
			jb := st.Jobs[dec.ServeQ[b]]
			lsta := float64(ja.Deadline-ack) - ja.Cost/cfg.TEpoch
			lstb := float64(jb.Deadline-ack) - jb.Cost/cfg.TEpoch
			if lsta != lstb {
				return lsta < lstb
			}
			return ja.Deadline < jb.Deadline
		})
		qUsed := 0.0
		qQuota := dec.Quota[2] * cfg.TEpoch
		kept := dec.ServeQ[:0]
		deferred := []int{}
		for _, idx := range dec.ServeQ {
			j := &st.Jobs[idx]
			age := st.T - j.Arrival
			feasible := j.Deadline >= st.T
			if (feasible || age >= guard) && qUsed+j.Cost <= qQuota+1e-12 {
				kept = append(kept, idx)
				qUsed += j.Cost
			} else {
				deferred = append(deferred, idx)
			}
		}
		_ = deferred
		dec.ServeQ = kept
	}

	// --- E: LST order under the unchanged E quota.
	if len(dec.Enqueue) > 0 {
		sort.SliceStable(dec.Enqueue, func(a, b int) bool {
			ja := st.Jobs[dec.Enqueue[a].Job]
			jb := st.Jobs[dec.Enqueue[b].Job]
			ra := float64(ja.QueuedBytes()) * cfg.CEM / cfg.TEpoch
			rb := float64(jb.QueuedBytes()) * cfg.CEM / cfg.TEpoch
			lsta := float64(ja.Deadline-ack) - ra
			lstb := float64(jb.Deadline-ack) - rb
			if lsta != lstb {
				return lsta < lstb
			}
			if ja.Deadline != jb.Deadline {
				return ja.Deadline < jb.Deadline
			}
			return dec.Enqueue[a].Job < dec.Enqueue[b].Job
		})
		eUsed := 0.0
		eQuota := dec.Quota[1] * cfg.TEpoch
		keptE := dec.Enqueue[:0]
		for _, req := range dec.Enqueue {
			j := &st.Jobs[req.Job]
			cost := float64(req.Bytes) * cfg.CEM
			age := st.T - j.Arrival
			feasible := j.Deadline >= st.T
			if (feasible || age >= guard) && eUsed+cost <= eQuota+1e-12 {
				keptE = append(keptE, req)
				eUsed += cost
			}
		}
		dec.Enqueue = keptE
	}
	return dec
}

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
