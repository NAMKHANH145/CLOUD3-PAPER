package schedsim

import (
	"fmt"
	"math"
	"sort"
)

// --- Baseline policies -----------------------------------------------------
//
// Baselines implemented here: FIFO, fixed-priority, EDF, static batching and
// adaptive single-layer batching, plus the proposed quota/quota_wc. This is the
// four-baseline set of PROPOSAL §6.2 plus two ablations; it is not the larger
// nine-entry plan of ARCHITECTURE-PAPER §9.3.

// FIFO serves work strictly by arrival, ignoring class. It is the closest
// analogue of the current outbox behaviour (ORDER BY id ASC) and it is the
// weakest reasonable baseline.
type FIFO struct{}

func (FIFO) Name() string { return "fifo" }

func (FIFO) Decide(cfg Config, st State) Decision {
	return greedyBy(cfg, st, func(c cand) float64 { return float64(c.arrival) })
}

// FixedPriority serves C, then Q, then T, then E, each in arrival order. It is
// the "just add priorities" baseline: no quota, no deferral cost, no deadline
// awareness beyond the class order.
type FixedPriority struct{}

func (FixedPriority) Name() string { return "fixed_priority" }

func (FixedPriority) Decide(cfg Config, st State) Decision {
	rank := map[Class]float64{ClassQ: 0, ClassT: 1, ClassE: 2}
	return greedyBy(cfg, st, func(c cand) float64 {
		return rank[c.class]*1e9 + float64(c.arrival)
	})
}

// EDF serves by earliest deadline across all classes. It is the "deadline is the
// whole problem" baseline.
type EDF struct{}

func (EDF) Name() string { return "edf" }

func (EDF) Decide(cfg Config, st State) Decision {
	return greedyBy(cfg, st, func(c cand) float64 {
		return float64(c.deadline)*1e9 + float64(c.arrival)
	})
}

// cand is one unit a class-blind policy can serve: a node's backlog for T, or a
// pending job for Q and E.
type cand struct {
	class    Class
	node     int
	job      int
	arrival  int
	deadline int
	cost     float64
	qlen     float64 // queued work used by queue-aware baselines
}

// greedyBy builds the candidate list, sorts it by key, and serves in order until
// the CPU budget is exhausted. Every class-blind baseline shares this code so
// that only the ordering key differs.
func greedyBy(cfg Config, st State, key func(cand) float64, caps ...func(Config, State, int) int) Decision {
	dec := Decision{
		Quota:    [3]float64{math.Inf(1), math.Inf(1), math.Inf(1)},
		TotalCap: cfg.BOpt(),
		X:        make([]int, cfg.Nodes),
	}
	var cands []cand
	for i := 0; i < cfg.Nodes; i++ {
		avail := st.BacklogSamples(i)
		if avail <= 0 {
			continue
		}
		oldest := st.T
		if len(st.Backlog[i]) > 0 {
			oldest = st.Backlog[i][0].arrival
		}
		cands = append(cands, cand{
			class: ClassT, node: i, job: -1,
			arrival: oldest, deadline: oldest + cfg.nodeDT(i),
			cost: cfg.BatchCost(avail),
			qlen: float64(avail),
		})
	}
	for _, idx := range st.JobsByClass(ClassQ) {
		j := &st.Jobs[idx]
		cands = append(cands, cand{
			class: ClassQ, node: -1, job: idx,
			arrival: j.Arrival, deadline: j.Deadline, cost: j.Cost,
			qlen: 1,
		})
	}
	for _, idx := range st.JobsByClass(ClassE) {
		j := &st.Jobs[idx]
		pend := j.QueuedBytes()
		if pend <= 0 {
			continue
		}
		cands = append(cands, cand{
			class: ClassE, node: -1, job: idx,
			arrival: j.Arrival, deadline: j.Deadline,
			cost: float64(pend) * cfg.CEM,
			qlen: float64(pend),
		})
	}
	sort.SliceStable(cands, func(a, b int) bool {
		ka, kb := key(cands[a]), key(cands[b])
		if ka != kb {
			return ka < kb
		}
		return cands[a].job < cands[b].job
	})

	used := 0.0
	for _, c := range cands {
		// A partial batch is always allowed: refusing to use the remaining
		// budget would make the baseline weaker than the policy for a reason
		// that has nothing to do with scheduling.
		if c.class == ClassT {
			want := st.BacklogSamples(c.node)
			want = fitBatch(cfg, want, cfg.BOpt()-used)
			// Fairness: every baseline is bound by the same β_max as the
			// proposed policy; otherwise FIFO/EDF win by using unbounded batches.
			if cfg.BetaMax > 0 && want > cfg.BetaMax {
				want = cfg.BetaMax
			}
			if len(caps) > 0 && caps[0] != nil {
				if capN := caps[0](cfg, st, c.node); want > capN {
					want = capN
				}
			}
			if want <= 0 {
				continue
			}
			dec.X[c.node] = want
			used += cfg.BatchCost(want)
			continue
		}
		if used+c.cost > cfg.BOpt()+1e-12 {
			continue
		}
		switch c.class {
		case ClassQ:
			dec.ServeQ = append(dec.ServeQ, c.job)
			used += c.cost
		case ClassE:
			dec.Enqueue = append(dec.Enqueue, EnqReq{Job: c.job, Bytes: st.Jobs[c.job].QueuedBytes()})
			used += c.cost
		}
	}
	return dec
}

// StaticBatch uses one batch size for every node and epoch, chosen before the
// test workload. It is the "just pick the right β" baseline of PROPOSAL §6.2.
type StaticBatch struct {
	Beta  int
	Label string // distinct name when several fixed batch sizes are swept
}

func (s StaticBatch) Name() string {
	if s.Label != "" {
		return s.Label
	}
	return "static_batch"
}

func (s StaticBatch) Decide(cfg Config, st State) Decision {
	beta := s.Beta
	if beta <= 0 {
		beta = 20 // chosen on the validation sweep, not on the test trace
	}
	return greedyBy(cfg, st,
		func(c cand) float64 { return float64(c.arrival) },
		func(Config, State, int) int { return beta })
}

// AdaptiveBatch sizes each node's batch from that node's telemetry backlog
// alone. It deliberately does NOT allocate CPU across T/E/Q: every class still
// competes by arrival order, which is exactly the single-layer baseline.
type AdaptiveBatch struct{}

func (AdaptiveBatch) Name() string { return "adaptive_batch" }

func (AdaptiveBatch) Decide(cfg Config, st State) Decision {
	return greedyBy(cfg, st,
		func(c cand) float64 { return float64(c.arrival) },
		func(cfg Config, st State, node int) int {
			b := st.BacklogSamples(node) / 4 // fixed heuristic, validation only
			if b < 1 {
				b = 1
			}
			if cfg.BetaMax > 0 && b > cfg.BetaMax {
				b = cfg.BetaMax
			}
			return b
		})
}

// BatchIT-style adaptive batching (PROPOSAL ref [10]): pick β per node from the
// observed arrival rate, the latency slack before D_T, and the measured fixed
// and per-sample CPU costs. It still has NO cross-class CPU allocation: every
// class is served by arrival order. This is a re-implementation of the IDEA,
// not the published system, and must be labelled as such.
type BatchIT struct{}

func (BatchIT) Name() string { return "batchit" }

func (BatchIT) Decide(cfg Config, st State) Decision {
	return greedyBy(cfg, st,
		func(c cand) float64 { return float64(c.arrival) },
		func(cfg Config, st State, node int) int {
			n := st.BacklogSamples(node)
			if n < 1 {
				return 1
			}
			slack := cfg.nodeDT(node) - 1 // leave one epoch of drain slack
			if slack < 1 {
				slack = 1
			}
			byDeadline := n * slack
			byCapacity := 1
			if cfg.CM > 0 && cfg.BOpt() > cfg.CF {
				byCapacity = int((cfg.BOpt() - cfg.CF) / cfg.CM)
			}
			beta := minInt(cfg.BetaMax, minInt(byDeadline, byCapacity))
			if beta < 1 {
				beta = 1
			}
			return minInt(beta, n)
		})
}

// FairQueue is weighted max-min with equal weights and no deadline floor, no
// starvation insurance and no source deferral: the "just share CPU fairly"
// baseline. It isolates the contribution of the two floors and the lease.
type FairQueue struct{}

func (FairQueue) Name() string { return "fair_queue" }

func (FairQueue) Decide(cfg Config, st State) Decision {
	return Quota{NoLease: true, NoFloors: true}.Decide(cfg, st)
}

// Backpressure admits telemetry only while the node buffer is below half its
// declared capacity, then serves by arrival. It has no CPU quotas: it is the
// "throttle the source" baseline from PROPOSAL §6.2.
type Backpressure struct{}

func (Backpressure) Name() string { return "backpressure" }

func (Backpressure) Decide(cfg Config, st State) Decision {
	return greedyBy(cfg, st,
		func(c cand) float64 { return float64(c.arrival) },
		func(cfg Config, st State, node int) int {
			if st.BacklogSamples(node) > cfg.BNode/2 {
				return 0
			}
			return cfg.BetaMax
		})
}

// GreedyDensity serves the candidate with the highest utility per core·s on a
// single shared resource. It knows utility but has no per-class quota.
type GreedyDensity struct{}

func (GreedyDensity) Name() string { return "greedy_density" }

func (GreedyDensity) Decide(cfg Config, st State) Decision {
	return greedyBy(cfg, st, func(c cand) float64 {
		var u float64
		switch c.class {
		case ClassT:
			u = cfg.UTelemetry
		case ClassE:
			u = cfg.UHistory
		case ClassQ:
			u = cfg.UQuery
		}
		return -u / (c.cost + 1e-12) // higher density first
	})
}

// MaxWeight is a queue-aware max-weight baseline: utility times queued work
// per core-second. It knows backlog but not the realised yield.
type MaxWeight struct{}

func (MaxWeight) Name() string { return "max_weight" }

func (MaxWeight) Decide(cfg Config, st State) Decision {
	return greedyBy(cfg, st, func(c cand) float64 {
		var u float64
		switch c.class {
		case ClassT:
			u = cfg.UTelemetry
		case ClassE:
			u = cfg.UHistory
		case ClassQ:
			u = cfg.UQuery
		}
		return -u * c.qlen / (c.cost + 1e-12) // higher weighted backlog first
	})
}

// StarvationGuard is the runtime form of the P8 fallback. It serves telemetry
// with the realised-yield policy, but falls back to fair coalescing when the
// cumulative telemetry share s_T drops below Threshold after one deadline of
// warm-up. The warm-up prevents the first epochs, where no ack can have
// arrived, from looking like starvation. This is a deployed policy, not a
// per-cell oracle: the same rule is applied at every epoch.
type StarvationGuard struct {
	Threshold float64
	// Warmup overrides the default DT + AckDelay + 2 epochs. Zero keeps the
	// default; positive values exist only for the guard sweep.
	Warmup int
}

func (g StarvationGuard) Name() string {
	t := g.Threshold
	if t <= 0 {
		t = 0.30
	}
	name := fmt.Sprintf("quota_guard%02d", int(t*100+0.5))
	if g.Warmup > 0 {
		name += fmt.Sprintf("_w%02d", g.Warmup)
	}
	return name + "_yield_coalesce"
}

func (g StarvationGuard) Decide(cfg Config, st State) Decision {
	threshold := g.Threshold
	if threshold <= 0 {
		threshold = 0.30
	}
	warmup := g.Warmup
	if warmup <= 0 {
		warmup = cfg.DT + cfg.AckDelay + 2
	}
	if warmup < 2 {
		warmup = 2
	}
	yield := Quota{YieldWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true}
	if st.T < warmup || telemetryShare(cfg, st) >= threshold {
		return yield.Decide(cfg, st)
	}
	fair := Quota{CoalesceLatest: true, NoLease: true, NoFloors: true}
	return fair.Decide(cfg, st)
}

// telemetryShare returns the cumulative realised telemetry share s_T. It uses
// the same numerator and denominator as yieldWeights, so the guard and the
// allocator cannot disagree about what "starved" means.
func telemetryShare(cfg Config, st State) float64 {
	offered := float64(st.OfferedSamples) * cfg.UTelemetry
	if offered <= 0 {
		return 1
	}
	earned := 0.0
	for i := range st.Jobs {
		j := &st.Jobs[i]
		if j.Class != ClassT {
			continue
		}
		switch j.Outcome {
		case OutcomeCommitted, OutcomeAnswered, OutcomeAcked:
			earned += j.Utility
		}
	}
	return earned / offered
}

// --- The proposed policy ---------------------------------------------------

// Quota is the two-layer policy of §6.4 and §7.7: allocate_cpu() produces hard
// per-class quotas, then each class is served in prefix-greedy order by utility
// density, with class T allowed to defer at the source when the lease score beats
// the admit score.
type Quota struct {
	// WorkConserving turns the policy into the WC baseline of §3.6: quota first,
	// then unused quota is handed to classes with unmet demand.
	WorkConserving bool
	// NoLease / NoFloors turn the policy into the fair-queue ablation: same
	// weighted max-min split, but without source deferral or the two floors.
	NoLease  bool
	NoFloors bool
	// LegacyLease reproduces the pre-fix lease score (un-normalised potential
	// cost, utility omitted, no drain bound) so both versions can be measured
	// on the same trace. It is NOT the default any more.
	LegacyLease bool
	// TotalBasis compares total utility minus total cost over the whole lease.
	// X̃ is a horizon total, not a throughput, so the per-epoch /k normalisation
	// of §7.3 is only appropriate for a throughput objective.
	TotalBasis bool
	// EqualWeights aligns the split with X̃ = (s_T+s_E+s_Q)/3, which weights the
	// three classes equally after normalising by their offered utility. The
	// default density weights instead maximise raw utility, a different
	// objective, and starve T/E under CPU contention.
	EqualWeights bool
	// GapWeights allocates in proportion to the REMAINING normalised utility
	// gap (1 - s_k), measured from outcomes so far. Unlike utility density it
	// stops spending CPU on a class already capped by a non-CPU bottleneck.
	GapWeights bool
	// DropAwareGaps scales the class-T gap by the share of offered samples that
	// are still remediable by CPU. Samples already dropped at a node (buffer
	// overflow or deadline expiry) are irreversible, so their gap must not keep
	// attracting CPU that the E/Q classes could use. Only meaningful together
	// with GapWeights.
	DropAwareGaps bool
	// HybridWeights multiplies the service-gap signal by the utility-density
	// prior from demandOf. In overload a pure gap weight leaves T at 1 forever
	// (its samples are dropped at the node, not for lack of CPU); the density
	// prior keeps the split feasible while retaining backlog awareness.
	HybridWeights bool
	// EGapWeights applies the service-gap signal only to the deferrable E/Q
	// classes while keeping the utility-density split for T. Under node
	// overload T's gap is unrecoverable (samples already dropped), so moving
	// CPU to T cannot raise X̃; E/Q gaps can.
	EGapWeights bool
	// AdaptiveGap switches from pure gap weights to the E/Q-gap variant once
	// the observed node-drop fraction exceeds cfg.AdaptDropThreshold. Dropped
	// samples can no longer be served, so their T gap must not keep steered CPU.
	AdaptiveGap   bool
	AdaptDropFrac float64 // threshold carried in the name; copied into cfg in Decide
	// WindowedYield is the time-invariant estimator (revision 2): EWMA per-epoch
	// deltas of offered/earned/work normalised by the offered RATE, so the
	// weight converges to delta_k = 1/(c_k lambda_k) instead of decaying as
	// 1/t. QFloor protects the deadline-bound query class at its fluid density.
	WindowedYield bool
	QFloor        bool
	// YieldWeights allocates in proportion to the realised X̃ yield per core·s
	// of each class: s_k / work_k, where s_k is the share of offered utility
	// already earned and work_k the CPU actually spent on the class. It is the
	// empirical return on the CPU invested, so it needs no threshold: a class
	// whose backlog is unrecoverable (samples dropped at the node) or whose
	// progress is capped by a non-CPU bottleneck (uplink) has a low realised
	// yield and loses CPU to a class where the same core·s buys more X̃. It is
	// the feedback form of the backlog-aware idea: allocation follows what the
	// backlog actually turned into, not the nominal gap.
	YieldWeights bool
	// DPPWeights is the drift-plus-penalty adaptation registered in
	// docs/PATH-B/Q1-BASELINES-PREREG.md: virtual queue = remaining offered
	// utility, scored by prior density. No realised-yield feedback.
	DPPWeights bool
	// WF2QWeights is the WF²Q epoch adaptation: density shares with virtual
	// finish tags from cumulative service; only eligible classes (start tag at
	// or behind system virtual time) receive full share weight.
	WF2QWeights bool
	// EEVDFWeights is the EEVDF epoch adaptation: classes ahead of their ideal
	// share (negative lag) are floored; eligible classes are weighted by share
	// amplified by their lag fraction.
	EEVDFWeights bool
	// GapFloor applies cfg.GapDensityFloor as a lower bound on each gap weight,
	// expressed as a fraction of the utility-density prior. It protects a class
	// whose gap is already ~0 (e.g. Q at full completion) from being stripped
	// of CPU during a burst, which is what made backlog-aware allocation lose
	// at 1000 nodes.
	GapFloor   bool
	FloorRatio float64 // used only when GapFloor is set
	// SelectiveLease applies the lease only to nodes whose arrival rate is not
	// above the median and whose deadline is not below the median. Those are
	// the nodes where saving c_f cannot push samples past D_T (§6.4 step 4).
	SelectiveLease bool
	// CoalesceLatest enables §5.3 supersession of unsent LATEST E values.
	CoalesceLatest bool
	// TCap caps class T at this fraction of P_opt after allocation. Zero
	// disables the cap. Used by the backlog-aware quota candidate.
	TCap float64
	// TMatch is the theorem-driven cap: class T gets only the CPU needed to
	// match egress capacity, U = B/(lambda_T*b), instead of a fixed fraction.
	// This is the fluid-limit quota min(1,U)*demand_T/P_opt.
	TMatch bool
	// TMatchK scales U for burst headroom: min(1, K*U). Zero means 1.
	TMatchK float64
}

func (q Quota) Name() string {
	if q.DPPWeights {
		return "quota_dpp"
	}
	if q.WF2QWeights {
		return "quota_wf2q"
	}
	if q.EEVDFWeights {
		return "quota_eevdf"
	}
	if q.TMatch && q.YieldWeights && q.CoalesceLatest && q.NoLease && q.NoFloors {
		k := q.TMatchK
		if k <= 0 {
			k = 1
		}
		return fmt.Sprintf("quota_match%02d_yield_coalesce", int(k*10))
	}
	if q.TCap > 0 && q.YieldWeights && q.CoalesceLatest && q.NoLease && q.NoFloors {
		return fmt.Sprintf("quota_cap%02d_yield_coalesce", int(q.TCap*100))
	}
	if q.WindowedYield && q.CoalesceLatest && q.NoLease && q.NoFloors {
		if q.QFloor {
			return "quota_yieldwq_coalesce"
		}
		return "quota_yieldw_coalesce"
	}
	if q.WindowedYield && q.NoLease && q.NoFloors {
		if q.QFloor {
			return "quota_yieldwq"
		}
		return "quota_yieldw"
	}
	if q.YieldWeights && q.CoalesceLatest && q.NoLease && q.NoFloors {
		return "quota_yield_coalesce"
	}
	// Backlog-only ablation: without this branch the policy would fall through
	// to the bare "fair_queue" name even though Decide still applies yield
	// weights, which would silently merge it into the baseline in every CSV.
	if q.YieldWeights && q.NoLease && q.NoFloors {
		return "quota_yield"
	}
	if q.AdaptiveGap && q.CoalesceLatest && q.NoLease && q.NoFloors {
		return fmt.Sprintf("quota_adapt%02d_coalesce", int(q.AdaptDropFrac*100))
	}
	if q.GapFloor && q.GapWeights && q.DropAwareGaps && q.CoalesceLatest && q.NoLease && q.NoFloors {
		return fmt.Sprintf("quota_gapdrop_floor%02d_coalesce", int(q.FloorRatio*100))
	}
	if q.EGapWeights && q.CoalesceLatest && q.NoLease && q.NoFloors {
		return "quota_egap_coalesce"
	}
	if q.GapWeights && q.HybridWeights && q.DropAwareGaps && q.CoalesceLatest && q.NoLease && q.NoFloors {
		return "quota_hybrid_drop_coalesce"
	}
	if q.GapWeights && q.HybridWeights && q.CoalesceLatest && q.NoLease && q.NoFloors {
		return "quota_hybrid_coalesce"
	}
	if q.GapWeights && q.HybridWeights && q.NoLease && q.NoFloors {
		return "quota_hybrid"
	}
	if q.GapWeights && q.DropAwareGaps && q.CoalesceLatest && q.NoLease && q.NoFloors {
		return "quota_gapdrop_coalesce"
	}
	if q.GapWeights && q.DropAwareGaps && q.NoLease && q.NoFloors {
		return "quota_gapdrop"
	}
	if q.GapWeights && q.CoalesceLatest && q.NoLease && q.NoFloors {
		return "quota_gap_coalesce"
	}
	if q.CoalesceLatest && q.NoLease && q.NoFloors {
		return "fair_coalesce"
	}
	if q.CoalesceLatest {
		return "quota_coalesce"
	}
	if q.GapWeights && q.SelectiveLease {
		return "quota_gap_selective"
	}
	if q.GapWeights {
		return "quota_gap"
	}
	if q.SelectiveLease {
		return "quota_selective"
	}
	if q.NoLease && !q.NoFloors {
		return "quota_floor"
	}
	if q.NoLease && q.NoFloors {
		return "fair_queue"
	}
	if q.LegacyLease {
		return "quota_legacy"
	}
	if q.TotalBasis {
		return "quota_total"
	}
	if q.EqualWeights {
		return "quota_equal"
	}
	if q.WorkConserving {
		return "quota_wc"
	}
	return "quota"
}

func (q Quota) Decide(cfg Config, st State) Decision {
	demand, urgent, weights := demandOf(cfg, st)
	var starv [3]int
	if q.NoFloors {
		urgent = [3]float64{}
	} else {
		starv = st.Starv
	}
	if q.EqualWeights {
		weights = [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3}
	}
	if q.GapWeights {
		if q.GapFloor {
			cfg.GapDensityFloor = q.FloorRatio
			weights = gapWeights(cfg, st, q.DropAwareGaps)
		} else if q.HybridWeights {
			weights = hybridWeights(cfg, st, q.DropAwareGaps)
		} else {
			weights = gapWeights(cfg, st, q.DropAwareGaps)
		}
	}
	if q.EGapWeights {
		weights = eGapWeights(cfg, st)
	}
	if q.WindowedYield {
		weights = windowedWeights(cfg, st)
		if !q.QFloor {
			// recompute without the Q floor for the ablation
			yw := st.YieldWin
			if yw.Init && yw.Offered[0]+yw.Offered[1]+yw.Offered[2] > 1e-12 {
				weights = WeightsFromWindowedYield(YieldInput{
					Offered: yw.Offered, Earned: yw.Earned, Work: yw.Work,
					Prior: priorDensity(cfg), WMin: cfg.WMin,
				})
			}
		}
	}
	if q.YieldWeights {
		weights = yieldWeights(cfg, st)
	}
	if q.DPPWeights {
		weights = dppWeights(cfg, st, demand)
	}
	if q.WF2QWeights {
		weights = wf2qWeights(cfg, st, demand)
	}
	if q.EEVDFWeights {
		weights = eevdfWeights(cfg, st, demand)
	}
	if q.AdaptiveGap {
		cfg.AdaptDropThreshold = q.AdaptDropFrac
		dropFrac := 0.0
		if st.OfferedSamples > 0 {
			dropFrac = float64(st.NodeDropped) / float64(st.OfferedSamples)
		}
		if dropFrac > cfg.AdaptDropThreshold {
			weights = eGapWeights(cfg, st)
		} else {
			weights = gapWeights(cfg, st, true)
		}
	}
	alloc := AllocateCPU(AllocInput{
		W:       demand,
		WUrgent: urgent,
		POpt:    cfg.POpt(),
		TEpoch:  cfg.TEpoch,
		Weights: weights,
		Starv:   starv,
		Eps:     cfg.Eps,
		SMax:    cfg.SMax,
	})
	if q.TCap > 0 || q.TMatch {
		var limit float64
		if q.TMatch {
			rate := float64(cfg.RatePerNode * cfg.Nodes)
			if sum := 0; len(cfg.NodeRates) > 0 {
				for _, r := range cfg.NodeRates {
					sum += r
				}
				rate = float64(sum)
			}
			u := 1.0
			if denom := rate * float64(cfg.BSample); denom > 0 {
				u = float64(cfg.EbytesPerEpoch) / denom
			}
			if u > 1 {
				u = 1
			}
			if u < 0 {
				u = 0
			}
			k := q.TMatchK
			if k <= 0 {
				k = 1
			}
			if u*k > 1 {
				u = 1 / k
			}
			limit = k * u * demand[0] / cfg.TEpoch
			if limit > cfg.POpt() {
				limit = cfg.POpt()
			}
		} else {
			limit = q.TCap * cfg.POpt()
		}
		if floorT := urgent[0] / cfg.TEpoch; floorT > limit {
			limit = floorT
		}
		if alloc.F[0] > limit+1e-12 {
			excess := alloc.F[0] - limit
			alloc.F[0] = limit
			base := alloc.F[1] + alloc.F[2]
			if base > 0 {
				alloc.F[1] += excess * alloc.F[1] / base
				alloc.F[2] += excess * alloc.F[2] / base
			} else {
				alloc.F[1] += excess / 2
				alloc.F[2] += excess / 2
			}
		}
	}
	dec := buildQuotaDispatch(cfg, st, q, alloc, demand, urgent)
	return dec
}

// buildQuotaDispatch constructs the item-level dispatch (T drains, Q serves,
// E enqueues) for a quota vector. It is split from Quota.Decide so that
// lookahead probes can evaluate alternative quotas with exactly the same
// dispatch semantics instead of merely relabelling a base decision.
func buildQuotaDispatch(cfg Config, st State, q Quota, alloc AllocResult, demand, urgent [3]float64) Decision {
	dec := Decision{
		Quota:          alloc.F,
		TotalCap:       cfg.BOpt(),
		X:              make([]int, cfg.Nodes),
		CoalesceLatest: q.CoalesceLatest,
	}
	if alloc.Infeasible {
		dec.Notes = append(dec.Notes, Violation{
			Epoch: st.T, Kind: "infeasible_alloc",
			Constraint: "sum_k f_k^min <= P_opt",
			Detail:     "deadline floors exceed the budget; serving class-valid actions only",
		})
	}

	// Class T: per-node admit vs lease.
	tQuota := alloc.F[0] * cfg.TEpoch
	var tUsed float64
	for _, node := range orderNodesByDensity(cfg, st) {
		avail := st.BacklogSamples(node)
		if avail <= 0 {
			continue
		}
		cost := cfg.BatchCost(avail)
		if tUsed+cost > tQuota+1e-12 {
			// Try a smaller batch that still fits the quota.
			fit := fitBatch(cfg, avail, tQuota-tUsed)
			if fit <= 0 {
				continue
			}
			cost = cfg.BatchCost(fit)
		}
		leaseOK := !q.NoLease
		if leaseOK && q.SelectiveLease {
			leaseOK = leaseAllowedNode(cfg, node)
		}
		if leaseOK && q.shouldDefer(cfg, st, node, avail, tQuota-tUsed) {
			continue
		}
		want := avail
		if tUsed+cost > tQuota+1e-12 {
			want = fitBatch(cfg, avail, tQuota-tUsed)
			cost = cfg.BatchCost(want)
		}
		if want <= 0 {
			continue
		}
		dec.X[node] = want
		tUsed += cost
	}

	// Class Q: earliest deadline first inside the quota, never split.
	var qUsed float64
	qQuota := alloc.F[2] * cfg.TEpoch
	for _, idx := range orderJobsByDeadline(st, ClassQ) {
		j := &st.Jobs[idx]
		if qUsed+j.Cost > qQuota+1e-12 {
			continue
		}
		dec.ServeQ = append(dec.ServeQ, idx)
		qUsed += j.Cost
	}

	// Class E: history keeps order, so earliest deadline first, inside quota.
	var eUsed float64
	eQuota := alloc.F[1] * cfg.TEpoch
	for _, idx := range orderJobsByDeadline(st, ClassE) {
		j := &st.Jobs[idx]
		n := j.QueuedBytes()
		if n <= 0 {
			continue
		}
		cost := float64(n) * cfg.CEM
		if eUsed+cost > eQuota+1e-12 {
			if cfg.CEM <= 0 {
				continue
			}
			maxBytes := int64((eQuota - eUsed) / cfg.CEM)
			if maxBytes <= 0 {
				continue
			}
			n = maxBytes
			cost = float64(n) * cfg.CEM
		}
		dec.Enqueue = append(dec.Enqueue, EnqReq{Job: idx, Bytes: n})
		eUsed += cost
	}

	if q.WorkConserving {
		redistribute(cfg, st, &dec, alloc.F, demand)
	}
	return dec
}

// redistribute hands unused quota to classes that still have demand, in the
// protection order of §7.3. This is the WC baseline: it deliberately breaks the
// "quota is a commitment" property so that the cost of idle quota can be
// measured against the strict policy on the same trace.
func redistribute(cfg Config, st State, dec *Decision, quota [3]float64, demand [3]float64) {
	// Recompute what the decision actually asks for, in core·s.
	var used [3]float64
	var tWork float64
	for i, x := range dec.X {
		if x > 0 {
			tWork += cfg.BatchCost(minInt(x, st.BacklogSamples(i)))
		}
	}
	used[0] = tWork
	for _, idx := range dec.ServeQ {
		used[2] += st.Jobs[idx].Cost
	}
	for _, req := range dec.Enqueue {
		used[1] += float64(req.Bytes) * cfg.CEM
	}
	var spare float64
	for k := 0; k < 3; k++ {
		if s := quota[k]*cfg.TEpoch - used[k]; s > 0 {
			spare += s
		}
	}
	if spare <= 1e-12 {
		return
	}
	// Give the spare to T first (largest backlog per core·s), then Q, then E,
	// because T is the class whose deferral has a real cost.
	for _, k := range []int{0, 2, 1} {
		if demand[k]/cfg.TEpoch <= quota[k]+1e-12 {
			continue
		}
		switch k {
		case 0:
			for _, node := range orderNodesByDensity(cfg, st) {
				if spare <= cfg.CF {
					return
				}
				extra := fitBatch(cfg, st.BacklogSamples(node)-dec.X[node], spare)
				if extra <= 0 {
					continue
				}
				dec.X[node] += extra
				c := cfg.BatchCost(extra)
				spare -= c
			}
		case 2:
			for _, idx := range orderJobsByDeadline(st, ClassQ) {
				if contains(dec.ServeQ, idx) {
					continue
				}
				j := &st.Jobs[idx]
				if j.Cost > spare {
					continue
				}
				dec.ServeQ = append(dec.ServeQ, idx)
				spare -= j.Cost
			}
		case 1:
			for _, idx := range orderJobsByDeadline(st, ClassE) {
				if hasEnqueue(dec.Enqueue, idx) {
					continue
				}
				n := st.Jobs[idx].QueuedBytes()
				if n <= 0 || cfg.CEM <= 0 {
					continue
				}
				maxBytes := int64(spare / cfg.CEM)
				if maxBytes <= 0 {
					continue
				}
				if n > maxBytes {
					n = maxBytes
				}
				dec.Enqueue = append(dec.Enqueue, EnqReq{Job: idx, Bytes: n})
				spare -= float64(n) * cfg.CEM
			}
		}
	}
}

// shouldDefer implements the admit-vs-lease comparison of §7.3 for one node.
//
// Simplifications, all of them deliberate and reported:
//   - only the "defer everything at this node" action is scored, not a mix;
//   - h_i is linear in the backlog (HoldCost per sample per epoch);
//   - P_miss is a linear ramp, because no age-deadline distribution has been
//     measured (§9.4 lists it as an unmeasured input);
//   - the witness term C_witness is zero here: the harness does not model the
//     twin lane, so claiming it would be inventing a cost.
func (q Quota) shouldDefer(cfg Config, st State, node, avail int, remaining float64) bool {
	if cfg.KMax < 2 || avail <= 0 || cfg.BetaMax <= 0 {
		return false
	}
	oldest := st.T
	if len(st.Backlog[node]) > 0 {
		oldest = st.Backlog[node][0].arrival
	}
	age := float64(st.T - oldest)
	// Deferring even one epoch would put the oldest sample past its deadline:
	// this is the "urgent" set of §6.4 step 3, and it must be admitted.
	dt := cfg.nodeDT(node)
	if age+1+float64(ackDelay(cfg))+1 > float64(dt) {
		return false
	}

	beta0 := avail
	// Samples keep arriving during the lease. Both the batch-count estimate
	// and the drain bound must include them (§9.23).
	arrivals := cfg.nodeRatePerEpoch(node, st.T)
	mPerEpoch := (beta0 + arrivals + cfg.BetaMax - 1) / cfg.BetaMax

	// λ_cpu is the dual price of the CPU budget, not a free parameter (§7.3): it
	// is the utility density of the marginal admitted job. Using a configured
	// constant here would make the lease score incomparable with the admit score,
	// because the two are written in different units (utility vs core·s).
	lambda := shadowPrice(cfg, st)

	admit := float64(avail)*cfg.UTelemetry -
		lambda*cfg.BatchCost(avail) +
		potentialGain(cfg, st, node, avail)

	// X̃ charges utility for every offered sample. A lease whose repayment
	// finishes after horizon+drain therefore contributes ZERO, however good its
	// per-epoch score looks. Bound k by the time actually left (root-cause fix).
	remainingEpochs := cfg.Horizon + cfg.Drain - st.T
	if remainingEpochs <= 1 {
		return false
	}

	best := math.Inf(-1)
	bestK := 0
	for k := 2; k <= cfg.KMax; k++ {
		if age+float64(k)+float64(ackDelay(cfg)) > float64(dt) {
			break
		}
		// Holding k epochs keeps roughly k times the backlog at the node.
		if float64(avail)*float64(k) > float64(cfg.BNode) {
			break
		}
		nb := (k*(beta0+arrivals) + cfg.BetaMax - 1) / cfg.BetaMax
		if !q.LegacyLease && float64(k+nb) > float64(remainingEpochs) {
			break
		}
		// S_i(k) = c_f·(k·m_i − ⌈k·β_0/β_max⌉), over the whole lease (§7.3).
		saving := cfg.CF * (float64(k*mPerEpoch) - float64(nb))
		hold := cfg.HoldCost * float64(avail) * float64(k)
		risk := cfg.LambdaD * (pMissDT(cfg, dt, age+float64(k)) - pMissDT(cfg, dt, age))
		returnCPU := lambda * math.Max(0,
			cfg.CF*float64(nb)+float64(k*beta0)*cfg.CM-remaining)
		pc := potentialCost(cfg, st, node, avail, k)
		var lease float64
		if q.LegacyLease {
			lease = (lambda*saving-hold-risk-returnCPU)/float64(k) - pc
		} else if q.TotalBasis {
			// X̃ is a horizon total: no /k. Drain bound still applies.
			lease = float64(avail)*cfg.UTelemetry + lambda*saving -
				hold - risk - returnCPU - float64(k)*pc
		} else {
			// Both options must be scored in the same units: total utility
			// minus total cost, divided by k (§7.3). The old code divided only
			// the CPU terms by k and omitted the utility term on the lease side.
			lease = (float64(avail)*cfg.UTelemetry + lambda*saving -
				hold - risk - returnCPU - float64(k)*pc) / float64(k)
		}
		if lease > best {
			best, bestK = lease, k
		}
	}
	if bestK == 0 {
		return false
	}
	return best > admit
}

// shadowPrice returns the utility density of the marginal core·s: the best
// utility-per-core·s among classes that currently have demand. When nothing has
// demand the budget is not binding and the price is zero.
func shadowPrice(cfg Config, st State) float64 {
	var best float64
	has := [3]bool{}
	for i := 0; i < cfg.Nodes; i++ {
		if st.BacklogSamples(i) > 0 {
			has[0] = true
		}
	}
	for _, idx := range st.JobsByClass(ClassQ) {
		_ = idx
		has[2] = true
		break
	}
	for _, idx := range st.JobsByClass(ClassE) {
		_ = idx
		has[1] = true
		break
	}
	d := [3]float64{
		cfg.UTelemetry / math.Max(cfg.CM, 1e-12),
		cfg.UHistory / math.Max(cfg.CEM, 1e-12),
		cfg.UQuery / math.Max(cfg.CQ, 1e-12),
	}
	for k := 0; k < 3; k++ {
		if has[k] && d[k] > best {
			best = d[k]
		}
	}
	return best
}

// potentialGain is ΔΨ_admit: the drop in backlog potential from draining x
// samples, i.e. Ψ(B) − Ψ(B − x). It is positive and bounded by Ψ(B).
func potentialGain(cfg Config, st State, node, x int) float64 {
	b := float64(st.BacklogSamples(node))
	return psi(cfg, b) - psi(cfg, math.Max(0, b-float64(x)))
}

// potentialCost is ΔΨ_lease: the rise in potential from holding the backlog k
// more epochs, i.e. Ψ(B + r·k·T_epoch) − Ψ(B).
func potentialCost(cfg Config, st State, node, avail, k int) float64 {
	b := float64(st.BacklogSamples(node))
	return psi(cfg, b+float64(avail)*float64(k)) - psi(cfg, b)
}

func psi(cfg Config, b float64) float64 {
	room := float64(cfg.BNode) - b + 1e-9
	if room <= 0 {
		return cfg.Pi * 1e9
	}
	return cfg.Pi * b / room
}

func pMissDT(cfg Config, dt int, age float64) float64 {
	if dt <= 0 {
		return 1
	}
	latency := float64(cfg.AckDelay) + 1
	v := (age + latency - float64(dt)) / float64(dt)
	return math.Min(1, math.Max(0, v))
}

// leaseAllowedNode implements §9.19: only nodes with at most the median rate
// and at least the median deadline may defer. No new numeric constant is used.
func leaseAllowedNode(cfg Config, node int) bool {
	rate := func(i int) int {
		if i < len(cfg.NodeRates) && cfg.NodeRates[i] > 0 {
			return cfg.NodeRates[i]
		}
		return cfg.RatePerNode
	}
	dt := cfg.nodeDT(node)
	rates := make([]int, cfg.Nodes)
	dts := make([]int, cfg.Nodes)
	for i := 0; i < cfg.Nodes; i++ {
		rates[i] = rate(i)
		dts[i] = cfg.nodeDT(i)
	}
	sort.Ints(rates)
	sort.Ints(dts)
	return rate(node) <= rates[cfg.Nodes/2] && dt >= dts[cfg.Nodes/2]
}

// gapWeights allocates in proportion to (1 - s_k), the share of offered
// utility still missing. A class already capped by writer/uplink (s_k≈1)
// therefore stops absorbing CPU that another class could still turn into
// completed utility. No new constant is introduced: WMin is the existing
// starvation floor from the registered configuration.
func gapWeights(cfg Config, st State, dropAware bool) [3]float64 {
	offered := [3]float64{float64(st.OfferedSamples) * cfg.UTelemetry, 0, 0}
	earned := [3]float64{}
	for i := range st.Jobs {
		j := &st.Jobs[i]
		idx := classIndex(j.Class)
		if idx < 0 || j.Class == ClassC {
			continue
		}
		if j.Class != ClassT {
			offered[idx] += j.Utility
		}
		switch j.Outcome {
		case OutcomeCommitted, OutcomeAnswered, OutcomeAcked:
			earned[idx] += j.Utility
		}
	}
	var w [3]float64
	for k := 0; k < 3; k++ {
		s := 0.0
		if offered[k] > 0 {
			s = earned[k] / offered[k]
		}
		w[k] = 1 - s
		if dropAware && k == 0 && st.OfferedSamples > 0 {
			remediable := 1.0 - float64(st.NodeDropped)/float64(st.OfferedSamples)
			if remediable < 0 {
				remediable = 0
			}
			w[k] *= remediable
		}
		if w[k] < cfg.WMin {
			w[k] = cfg.WMin
		}
	}
	if cfg.GapDensityFloor > 0 {
		_, _, density := demandOf(cfg, st)
		for k := 0; k < 3; k++ {
			floor := cfg.GapDensityFloor * density[k]
			if w[k] < floor {
				w[k] = floor
			}
		}
	}
	var sum float64
	for k := 0; k < 3; k++ {
		sum += w[k]
	}
	if sum > 0 {
		for k := 0; k < 3; k++ {
			w[k] /= sum
		}
	}
	return w
}

func eGapWeights(cfg Config, st State) [3]float64 {
	_, _, density := demandOf(cfg, st)
	gap := gapWeights(cfg, st, true)
	w := [3]float64{density[0], gap[1], gap[2]}
	for k := 0; k < 3; k++ {
		if w[k] < cfg.WMin {
			w[k] = cfg.WMin
		}
	}
	var sum float64
	for k := 0; k < 3; k++ {
		sum += w[k]
	}
	if sum > 0 {
		for k := 0; k < 3; k++ {
			w[k] /= sum
		}
	}
	return w
}

// hybridWeights keeps the service-gap signal but anchors it to the
// utility-density prior. This prevents an unrecoverable class (T with all
// samples already dropped at the node) from monopolising the CPU split.
func hybridWeights(cfg Config, st State, dropAware bool) [3]float64 {
	_, _, density := demandOf(cfg, st)
	gap := gapWeights(cfg, st, dropAware)
	var w [3]float64
	for k := 0; k < 3; k++ {
		w[k] = gap[k] * density[k]
		if w[k] < cfg.WMin {
			w[k] = cfg.WMin
		}
	}
	var sum float64
	for k := 0; k < 3; k++ {
		sum += w[k]
	}
	if sum > 0 {
		for k := 0; k < 3; k++ {
			w[k] /= sum
		}
	}
	return w
}

// YieldInput is the policy-neutral input of the realised-return rule. The
// simulator fills it from State; the hardware gateway fills it from its own
// per-class counters. Both then call the same WeightsFromYield, so there is one
// rule and only the measurement source differs.
type YieldInput struct {
	Offered [3]float64 // V_k^off, offered utility (cumulative or EWMA rate)
	Earned  [3]float64 // utility actually committed/answered so far
	Work    [3]float64 // CPU core·s actually spent on each class
	Prior   [3]float64 // theoretical utility density U_k/c_k, used cold-start
	WMin    float64    // registered starvation floor
	// QFloor is an unnormalised lower bound on w_Q in the same units as w_k
	// (epoch/core·s), i.e. the fluid density 1/(c_Q lambda_Q). Zero disables.
	QFloor float64
}

// YieldDefaults exposes the registered calibration constants so the hardware
// gateway uses exactly the same prior, floor and query cost as the simulator.
// Values come from DefaultConfig; they are measured calibration, not tuned here.
func YieldDefaults() (prior [3]float64, wmin, cq float64) {
	cfg := DefaultConfig()
	return [3]float64{
		cfg.UTelemetry / math.Max(cfg.CM, 1e-12),
		cfg.UHistory / math.Max(cfg.CEM, 1e-12),
		cfg.UQuery / math.Max(cfg.CQ, 1e-12),
	}, cfg.WMin, cfg.CQ
}

// WeightsFromYield is the pure realised-return allocation:
//
//	w_k = (earned_k / work_k) / offered_k,
//
// with the density prior until a class earns anything, and a closed gap
// (earned/offered >= 1) getting no more CPU. No threshold beyond WMin.
func WeightsFromYield(in YieldInput) [3]float64 {
	var w [3]float64
	for k := 0; k < 3; k++ {
		if in.Offered[k] <= 0 {
			continue
		}
		if in.Earned[k]/in.Offered[k] >= 1-1e-9 {
			continue // gap closed: more CPU cannot raise X̃ through this class
		}
		y := in.Prior[k]
		if in.Earned[k] > 0 && in.Work[k] > 1e-12 {
			y = in.Earned[k] / in.Work[k]
		}
		w[k] = y / in.Offered[k]
		if w[k] < in.WMin {
			w[k] = in.WMin
		}
	}
	var sum float64
	for _, x := range w {
		sum += x
	}
	if sum <= 0 {
		return [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3}
	}
	for k := range w {
		w[k] /= sum
	}
	return w
}

// WeightsFromWindowedYield is the time-invariant allocation rule. Its inputs
// are EWMA per-epoch deltas (Offered is a utility RATE, utility/epoch), so
// y/Offered has unit epoch/core-s and does not shrink with run time. A class
// with a closed gap keeps its natural density weight instead of being zeroed:
// new arrivals reopen the gap every epoch, and zeroing caused the Q deadline
// oscillation measured on hardware.
// BiasCorrectEWMA applies Adam-style initialization bias correction to an EWMA
// value initialized at 0 with smoothing factor gamma after t >= 1 epochs.
func BiasCorrectEWMA(val, gamma float64, t int) float64 {
	if t <= 0 || gamma <= 0 || gamma >= 1 {
		return val
	}
	denom := 1.0 - math.Pow(1.0-gamma, float64(t))
	if denom <= 1e-15 {
		return val
	}
	return val / denom
}

func WeightsFromWindowedYield(in YieldInput) [3]float64 {
	var w [3]float64
	for k := 0; k < 3; k++ {
		if in.Offered[k] <= 1e-12 {
			continue
		}
		y := in.Prior[k]
		// D1 fix: only fall back to prior when no work has been measured yet;
		// if work > eps_work and earned == 0 (e.g., dead sink from t=0), y = 0 -> WMin.
		if in.Work[k] > 1e-12 {
			y = in.Earned[k] / in.Work[k]
		}
		w[k] = y / in.Offered[k]
		if w[k] < in.WMin {
			w[k] = in.WMin
		}
	}
	if in.QFloor > 0 && in.Offered[2] > 1e-12 && w[2] < in.QFloor {
		w[2] = in.QFloor
	}
	var sum float64
	for _, x := range w {
		sum += x
	}
	if sum <= 0 {
		return [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3}
	}
	for k := range w {
		w[k] /= sum
	}
	return w
}

// YieldInputN is the K-class generalization of YieldInput (supporting K=3 for
// single-sink S1 and K=4 for multi-sink S2).
type YieldInputN struct {
	Offered []float64 // EWMA offered utility/epoch, len K
	Earned  []float64 // EWMA earned (EFF) or attempted (B2) utility/epoch, len K
	Work    []float64 // EWMA CPU core·s/epoch, len K
	Prior   []float64 // cold-start marginal density, len K
	WMin    float64   // legacy unnormalized probe floor (used when RelMin <= 0)
	RelMin  float64   // dimensionless relative probe floor on normalized weights (e.g., 0.01)
	QIndex  int       // index of Q class (-1 disables; 2 for K=3, 3 for K=4)
	QFloor  float64   // unnormalized lower bound on w[QIndex] (epoch/core·s)
}

// WeightsFromWindowedYieldN generalizes WeightsFromWindowedYield to K classes
// with bit-identical math for K=3. When RelMin > 0, it applies a dimensionless,
// scale-invariant relative probe floor after normalization instead of WMin.
func WeightsFromWindowedYieldN(in YieldInputN) []float64 {
	K := len(in.Offered)
	w := make([]float64, K)
	if K == 0 {
		return w
	}
	active := make([]bool, K)
	for k := 0; k < K; k++ {
		if in.Offered[k] <= 1e-12 {
			continue
		}
		active[k] = true
		y := 0.0
		if k < len(in.Prior) {
			y = in.Prior[k]
		}
		// D1 fix: only use prior when W_dot <= eps_work (no work measured yet).
		// When work > eps_work and earned == 0 (dead sink from t=0), y = 0 -> floor.
		if k < len(in.Earned) && k < len(in.Work) && in.Work[k] > 1e-12 {
			y = in.Earned[k] / in.Work[k]
		}
		w[k] = y / in.Offered[k]
		if in.RelMin <= 0 && w[k] < in.WMin {
			w[k] = in.WMin
		}
	}
	if in.QIndex >= 0 && in.QIndex < K && in.QFloor > 0 && active[in.QIndex] && w[in.QIndex] < in.QFloor {
		w[in.QIndex] = in.QFloor
	}
	var sum float64
	for _, x := range w {
		sum += x
	}
	if sum <= 0 {
		nAct := 0
		for _, a := range active {
			if a {
				nAct++
			}
		}
		if nAct == 0 {
			for k := range w {
				w[k] = 1.0 / float64(K)
			}
			return w
		}
		for k := range w {
			if active[k] {
				w[k] = 1.0 / float64(nAct)
			}
		}
		return w
	}
	for k := range w {
		w[k] /= sum
	}
	if in.RelMin > 0 {
		var rsum float64
		for k := range w {
			if active[k] && w[k] < in.RelMin {
				w[k] = in.RelMin
			}
			rsum += w[k]
		}
		if rsum > 0 {
			for k := range w {
				w[k] /= rsum
			}
		}
	}
	return w
}

// WeightsFromAttemptedYieldN implements B2 (offered-rate-only without ACK) by
// feeding EWMA attempted utility in place of ACK-earned utility, preserving
// identical units, EWMA lag, WMin, and QFloor as EFF.
func WeightsFromAttemptedYieldN(in YieldInputN) []float64 {
	return WeightsFromWindowedYieldN(in)
}

// WeightsFromWindowedYieldNOld reproduces the pre-fix D1 behavior (solely for
// HIL-4 dead-sink-from-start regression comparison against yield): it only
// leaves Prior when BOTH Earned > 0 and Work > 1e-12.
func WeightsFromWindowedYieldNOld(in YieldInputN) []float64 {
	K := len(in.Offered)
	w := make([]float64, K)
	if K == 0 {
		return w
	}
	for k := 0; k < K; k++ {
		if in.Offered[k] <= 1e-12 {
			continue
		}
		y := 0.0
		if k < len(in.Prior) {
			y = in.Prior[k]
		}
		if k < len(in.Earned) && k < len(in.Work) && in.Earned[k] > 0 && in.Work[k] > 1e-12 {
			y = in.Earned[k] / in.Work[k]
		}
		w[k] = y / in.Offered[k]
		if w[k] < in.WMin {
			w[k] = in.WMin
		}
	}
	if in.QIndex >= 0 && in.QIndex < K && in.QFloor > 0 && in.Offered[in.QIndex] > 1e-12 && w[in.QIndex] < in.QFloor {
		w[in.QIndex] = in.QFloor
	}
	var sum float64
	for _, x := range w {
		sum += x
	}
	if sum <= 0 {
		for k := range w {
			w[k] = 1.0 / float64(K)
		}
		return w
	}
	for k := range w {
		w[k] /= sum
	}
	return w
}

// GoldenVector captures one deterministic (YieldInputN, AllocInputN) -> (Weights, F)
// test case used to verify 1e-12 cross-language parity with Batsim/SimGrid sched.py.
type GoldenVector struct {
	Name        string      `json:"name"`
	YieldIn     YieldInputN `json:"yield_in"`
	Weights     []float64   `json:"weights"`
	AllocIn     AllocInputN `json:"alloc_in"`
	F           []float64   `json:"f"`
	Infeasible  bool        `json:"infeasible"`
	FloorScaled bool        `json:"floor_scaled"`
}

// GenerateGoldenVectors produces 60 deterministic K=3 and K=4 parity vectors
// covering cold start, zero offered, partial/full saturation, QFloor binding,
// degraded sinks q in {0.2, 0.4, 0.5}, and B7 breaker-open zero-demand.
func GenerateGoldenVectors() []GoldenVector {
	prior3, wMin, _ := YieldDefaults()
	prior4 := []float64{prior3[0], prior3[1], prior3[1], prior3[2]}
	var out []GoldenVector
	rng := newRNG(20261222)
	u01 := func() float64 { return rng.float(0, 1) }

	addCase := func(name string, yi YieldInputN, wDemand []float64, pOpt, tEpoch float64, wUrgent []float64, starv []int) {
		w := WeightsFromWindowedYieldN(yi)
		ai := AllocInputN{
			W:       wDemand,
			WUrgent: wUrgent,
			POpt:    pOpt,
			TEpoch:  tEpoch,
			Weights: w,
			Starv:   starv,
			Eps:     0.02,
			SMax:    5,
		}
		ar := AllocateCPUN(ai)
		out = append(out, GoldenVector{
			Name:        name,
			YieldIn:     yi,
			Weights:     w,
			AllocIn:     ai,
			F:           ar.F,
			Infeasible:  ar.Infeasible,
			FloorScaled: ar.FloorScaled,
		})
	}

	// 1. Deterministic edge cases for K=3 (6 cases)
	addCase("k3_cold_start",
		YieldInputN{Offered: []float64{1000, 500, 400}, Earned: []float64{0, 0, 0}, Work: []float64{0, 0, 0}, Prior: prior3[:], WMin: wMin, QIndex: 2, QFloor: 0},
		[]float64{0.25, 0.30, 0.25}, 0.90, 0.5, nil, nil)
	addCase("k3_zero_offered",
		YieldInputN{Offered: []float64{0, 0, 0}, Earned: []float64{0, 0, 0}, Work: []float64{0, 0, 0}, Prior: prior3[:], WMin: wMin, QIndex: 2, QFloor: 100},
		[]float64{0.10, 0.10, 0.10}, 0.90, 0.5, nil, nil)
	addCase("k3_qfloor_binds",
		YieldInputN{Offered: []float64{1e6, 2e6, 1e5}, Earned: []float64{1e6, 2e6, 1e4}, Work: []float64{0.2, 0.2, 0.05}, Prior: prior3[:], WMin: wMin, QIndex: 2, QFloor: 25.0},
		[]float64{0.30, 0.30, 0.20}, 0.90, 0.5, nil, nil)
	addCase("k3_underloaded_fastpath",
		YieldInputN{Offered: []float64{100, 100, 100}, Earned: []float64{100, 50, 100}, Work: []float64{0.05, 0.05, 0.05}, Prior: prior3[:], WMin: wMin, QIndex: 2, QFloor: 0},
		[]float64{0.10, 0.10, 0.10}, 0.90, 0.5, nil, nil)
	addCase("k3_b7_breaker_open_zero_e",
		YieldInputN{Offered: []float64{500, 500, 500}, Earned: []float64{500, 0, 500}, Work: []float64{0.2, 0.2, 0.2}, Prior: prior3[:], WMin: wMin, QIndex: 2, QFloor: 0},
		[]float64{0.30, 0.0, 0.30}, 0.90, 0.5, nil, nil)
	addCase("k3_starv_and_urgent",
		YieldInputN{Offered: []float64{500, 500, 500}, Earned: []float64{500, 10, 500}, Work: []float64{0.2, 0.2, 0.2}, Prior: prior3[:], WMin: wMin, QIndex: 2, QFloor: 0},
		[]float64{0.40, 0.40, 0.40}, 0.90, 0.5, []float64{0.10, 0, 0}, []int{0, 6, 0})

	// 2. 24 randomized K=3 cases (total 30 K=3)
	for i := 0; i < 24; i++ {
		off := []float64{100 + u01()*5000, 100 + u01()*5000, u01() * 2000}
		qE := []float64{0.2, 0.3, 0.4, 0.5, 1.0}[i%5]
		ear := []float64{off[0] * (0.5 + 0.5*u01()), off[1] * qE, off[2] * (0.5 + 0.5*u01())}
		wrk := []float64{0.02 + u01()*0.3, 0.02 + u01()*0.3, 0.01 + u01()*0.2}
		dem := []float64{0.05 + u01()*0.45, 0.05 + u01()*0.45, 0.05 + u01()*0.45}
		qfl := 0.0
		if i%3 == 0 {
			qfl = 1.0 + u01()*20.0
		}
		addCase(fmt.Sprintf("k3_rand_%02d", i),
			YieldInputN{Offered: off, Earned: ear, Work: wrk, Prior: prior3[:], WMin: wMin, QIndex: 2, QFloor: qfl},
			dem, 0.90, 0.5, nil, nil)
	}

	// 3. Deterministic edge cases for K=4 (6 cases: S2 multi-sink)
	addCase("k4_s2_e1_degraded_q40",
		YieldInputN{Offered: []float64{1e5, 2e5, 2e5, 1e5}, Earned: []float64{1e5, 0.8e5, 2e5, 1e5}, Work: []float64{0.15, 0.45, 0.45, 0.15}, Prior: prior4, WMin: wMin, QIndex: 3, QFloor: 6.0},
		[]float64{0.16, 0.60, 0.42, 0.16}, 1.85, 0.5, nil, nil)
	addCase("k4_s2_e2_degraded_q40",
		YieldInputN{Offered: []float64{1e5, 2e5, 2e5, 1e5}, Earned: []float64{1e5, 2e5, 0.8e5, 1e5}, Work: []float64{0.15, 0.45, 0.45, 0.15}, Prior: prior4, WMin: wMin, QIndex: 3, QFloor: 6.0},
		[]float64{0.16, 0.42, 0.60, 0.16}, 1.85, 0.5, nil, nil)
	addCase("k4_s2_b7_e1_breaker_open",
		YieldInputN{Offered: []float64{1e5, 2e5, 2e5, 1e5}, Earned: []float64{1e5, 0, 2e5, 1e5}, Work: []float64{0.15, 0.01, 0.45, 0.15}, Prior: prior4, WMin: wMin, QIndex: 3, QFloor: 0},
		[]float64{0.18, 0.0, 0.45, 0.18}, 0.90, 0.5, nil, nil)
	addCase("k4_s2_cold_start",
		YieldInputN{Offered: []float64{1e5, 2e5, 2e5, 1e5}, Earned: []float64{0, 0, 0, 0}, Work: []float64{0, 0, 0, 0}, Prior: prior4, WMin: wMin, QIndex: 3, QFloor: 0},
		[]float64{0.20, 0.45, 0.45, 0.20}, 1.85, 0.5, nil, nil)
	addCase("k4_s2_floor_scaled",
		YieldInputN{Offered: []float64{100, 100, 100, 100}, Earned: []float64{100, 40, 100, 100}, Work: []float64{0.1, 0.1, 0.1, 0.1}, Prior: prior4, WMin: wMin, QIndex: 3, QFloor: 0},
		[]float64{0.40, 0.40, 0.40, 0.40}, 0.90, 0.5, []float64{0.30, 0.30, 0.30, 0.30}, nil)
	addCase("k4_s2_wmin_probe_floor",
		YieldInputN{Offered: []float64{1e6, 1e6, 1e6, 1e6}, Earned: []float64{1e6, 1.0, 1e6, 1e6}, Work: []float64{0.15, 0.50, 0.15, 0.15}, Prior: prior4, WMin: wMin, QIndex: 3, QFloor: 0},
		[]float64{0.30, 0.50, 0.30, 0.30}, 1.85, 0.5, nil, nil)

	// 4. 24 randomized K=4 cases (total 30 K=4, grand total 60)
	for i := 0; i < 24; i++ {
		off := []float64{100 + u01()*5000, 100 + u01()*5000, 100 + u01()*5000, u01() * 2000}
		qDeg := []float64{0.2, 0.3, 0.4, 0.5}[i%4]
		q1, q2 := qDeg, 1.0
		if i%2 == 1 {
			q1, q2 = 1.0, qDeg
		}
		ear := []float64{off[0], off[1] * q1, off[2] * q2, off[3] * (0.7 + 0.3*u01())}
		wrk := []float64{0.05 + u01()*0.3, 0.05 + u01()*0.5, 0.05 + u01()*0.5, 0.02 + u01()*0.3}
		dem := []float64{0.08 + u01()*0.3, 0.10 + u01()*0.6, 0.10 + u01()*0.6, 0.08 + u01()*0.3}
		pOpt := 1.85
		if i%3 == 0 {
			pOpt = 0.90
		}
		qfl := 0.0
		if i%3 == 1 {
			qfl = 2.0 + u01()*15.0
		}
		addCase(fmt.Sprintf("k4_rand_%02d", i),
			YieldInputN{Offered: off, Earned: ear, Work: wrk, Prior: prior4, WMin: wMin, QIndex: 3, QFloor: qfl},
			dem, pOpt, 0.5, nil, nil)
	}

	// 5. Phase 1 JSA expansion: 24 extra vectors (grand total 84) covering D1 dead-from-start
	// sinks (Earned=0, Work>0 -> drops to WMin), cold-start zero work (uses Prior),
	// zero-demand, and multi-sink saturation.
	addCase("k3_dead_from_start_t0",
		YieldInputN{Offered: []float64{1000, 1000, 1000}, Earned: []float64{1000, 0, 1000}, Work: []float64{0.1, 0.25, 0.1}, Prior: prior3[:], WMin: wMin, QIndex: 2, QFloor: 0},
		[]float64{0.1, 0.4, 0.2}, 0.90, 0.5, nil, nil)
	addCase("k4_dead_sink1_from_start_t0",
		YieldInputN{Offered: []float64{1e5, 2e5, 2e5, 1e5}, Earned: []float64{1e5, 0, 2e5, 1e5}, Work: []float64{0.015, 0.33, 0.33, 0.33}, Prior: prior4, WMin: wMin, QIndex: 3, QFloor: 0},
		[]float64{0.015, 0.3336, 0.3336, 0.332}, 0.90, 0.5, nil, nil)
	addCase("k4_dead_both_sinks_t0",
		YieldInputN{Offered: []float64{1e5, 2e5, 2e5, 1e5}, Earned: []float64{1e5, 0, 0, 1e5}, Work: []float64{0.015, 0.33, 0.33, 0.33}, Prior: prior4, WMin: wMin, QIndex: 3, QFloor: 1.5},
		[]float64{0.015, 0.3336, 0.3336, 0.332}, 0.90, 0.5, nil, nil)
	addCase("k3_cold_start_zero_work",
		YieldInputN{Offered: []float64{500, 500, 500}, Earned: []float64{0, 0, 0}, Work: []float64{0, 0, 0}, Prior: prior3[:], WMin: wMin, QIndex: 2, QFloor: 0},
		[]float64{0.2, 0.3, 0.3}, 0.90, 0.5, nil, nil)
	for i := 0; i < 20; i++ {
		off := []float64{200 + u01()*4000, 200 + u01()*4000, 200 + u01()*4000, 200 + u01()*4000}
		ear := []float64{off[0], 0.0, off[2] * (0.3 + 0.7*u01()), off[3]}
		if i%3 == 0 {
			ear[2] = 0.0
		}
		if i%5 == 0 {
			off[3] = 0.0
			ear[3] = 0.0
		}
		wrk := []float64{0.01 + u01()*0.2, 0.05 + u01()*0.4, 0.05 + u01()*0.4, 0.02 + u01()*0.3}
		if i%7 == 0 {
			wrk[1] = 0.0 // verify zero-work prior fallback still triggers
		}
		dem := []float64{0.02 + u01()*0.2, 0.1 + u01()*0.5, 0.1 + u01()*0.5, 0.1 + u01()*0.4}
		addCase(fmt.Sprintf("k4_dead_sat_%02d", i),
			YieldInputN{Offered: off, Earned: ear, Work: wrk, Prior: prior4, WMin: wMin, QIndex: 3, QFloor: float64(i%4) * 0.5},
			dem, 0.90, 0.5, nil, nil)
	}
	return out
}
// theoretical density prior is used (normalised, floored).
func windowedWeights(cfg Config, st State) [3]float64 {
	// Q floor from a slow EWMA of offered query rate (gamma_q = 0.025):
	// smooth for sparse queries yet time-invariant across long runs.
	yw := st.YieldWin
	var qFloor float64
	if yw.QRateSlow > 1e-12 {
		qFloor = priorDensity(cfg)[2] / yw.QRateSlow
	} else if offered, _ := offeredEarned(cfg, st); offered[2] > 1e-12 {
		elapsed := float64(st.T + 1)
		if elapsed < 1 {
			elapsed = 1
		}
		if rate := offered[2] / elapsed; rate > 1e-12 {
			qFloor = priorDensity(cfg)[2] / rate
		}
	}
	if !yw.Init || yw.Offered[0]+yw.Offered[1]+yw.Offered[2] <= 1e-12 {
		d := priorDensity(cfg)
		return finishWeights(d, [3]float64{1, 1, 1}, cfg.WMin)
	}
	return WeightsFromWindowedYield(YieldInput{
		Offered: yw.Offered, Earned: yw.Earned, Work: yw.Work,
		Prior: priorDensity(cfg), WMin: cfg.WMin, QFloor: qFloor,
	})
}

// yieldWeights implements the realised-return allocation. For each class it
// measures y_k = (earned utility)/(CPU work spent so far), i.e. how much X̃ the
// class has actually returned per core·s, and divides by the offered utility
// V_k^off so that raw utility is converted into the fraction X̃ counts:
//
//	w_k = y_k / V_k^off.
//
// A class whose served work does not turn into committed utility (telemetry
// samples dropped at the node or batches expiring, egress capped by the
// uplink, queries missing their deadline) has a low realised y_k and loses
// CPU; a class where the same core·s still buys X̃ keeps it. Dividing by
// V_k^off is what makes the rule scale-adaptive: at 8 nodes a telemetry core·s
// is a large share of V_T^off and wins, at 1500 nodes it is a small share and
// egress wins. Classes with no demand or a closed gap get zero. Until a class
// has earned anything its theoretical utility density is used, so the first
// epochs cannot starve a class that has simply not completed work yet. No
// threshold or tuned constant is introduced.
// offeredEarned returns cumulative offered and earned utility per class with
// the same accounting as yieldWeights (T offered counts every generated
// sample; Q falls back to Utility when UtilityOffered is unset).
func offeredEarned(cfg Config, st State) (offered, earned [3]float64) {
	offered = [3]float64{float64(st.OfferedSamples) * cfg.UTelemetry, 0, 0}
	for i := range st.Jobs {
		j := &st.Jobs[i]
		k := classIndex(j.Class)
		if k < 0 || j.Class == ClassC {
			continue
		}
		if j.Class != ClassT {
			off := j.UtilityOffered
			if off == 0 && j.Class == ClassQ {
				off = j.Utility
			}
			offered[k] += off
		}
		switch j.Outcome {
		case OutcomeCommitted, OutcomeAnswered, OutcomeAcked:
			earned[k] += j.Utility
		}
		// Terminal accounting (matches gateway): utility is earned only at
		// backend ACK (OutcomeCommitted for fused T→E jobs). Stored-but-
		// unacked telemetry earns nothing — the earlier Way-1A insert credit
		// let the scheduler win by filling the ledger (review F1).
	}
	return offered, earned
}

// priorDensity is the theoretical utility density U_k/c_k per class.
func priorDensity(cfg Config) [3]float64 {
	return [3]float64{
		cfg.UTelemetry / math.Max(cfg.CM, 1e-12),
		cfg.UHistory / math.Max(cfg.CEM, 1e-12),
		cfg.UQuery / math.Max(cfg.CQ, 1e-12),
	}
}

// finishWeights floors active entries at wmin and normalises to sum 1. If no
// entry is active it falls back to equal shares over demanded classes, then
// over all classes.
func finishWeights(w [3]float64, demand [3]float64, wmin float64) [3]float64 {
	var sum float64
	for k := 0; k < 3; k++ {
		if w[k] > 0 {
			if w[k] < wmin {
				w[k] = wmin
			}
			sum += w[k]
		}
	}
	if sum <= 0 {
		var n float64
		for k := 0; k < 3; k++ {
			if demand[k] > 0 {
				n++
			}
		}
		if n == 0 {
			return [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3}
		}
		for k := 0; k < 3; k++ {
			if demand[k] > 0 {
				w[k] = 1.0 / n
			}
		}
		return w
	}
	for k := range w {
		w[k] /= sum
	}
	return w
}

// dppWeights is the drift-plus-penalty epoch adaptation: the virtual queue of
// class k is its remaining offered utility (V_k - E_k), and the drift term
// scores service by that queue times the prior density. Under a fixed
// work-conserving budget the penalty constant scales all classes equally, so
// the allocation reduces to these scores; realised yield is never consulted.
func dppWeights(cfg Config, st State, demand [3]float64) [3]float64 {
	offered, earned := offeredEarned(cfg, st)
	density := priorDensity(cfg)
	var w [3]float64
	for k := 0; k < 3; k++ {
		if demand[k] <= 0 {
			continue
		}
		if gap := offered[k] - earned[k]; gap > 0 {
			w[k] = gap * density[k]
		}
	}
	return finishWeights(w, demand, cfg.WMin)
}

// wf2qWeights is the WF²Q epoch adaptation: shares are the normalised prior
// densities, the virtual finish tag of a class is its cumulative service
// divided by its share, and system virtual time is the smallest finish tag
// among backlogged classes. A class is eligible when its own finish tag is
// at virtual time (start tag ≈ previous finish tag); ineligible classes keep
// only the floor weight.
func wf2qWeights(cfg Config, st State, demand [3]float64) [3]float64 {
	density := priorDensity(cfg)
	var dsum float64
	for _, d := range density {
		dsum += d
	}
	var share, finish [3]float64
	vt := math.Inf(1)
	for k := 0; k < 3; k++ {
		share[k] = density[k] / dsum
		if share[k] > 0 {
			finish[k] = st.TotalWork[k] / share[k]
		}
		if demand[k] > 0 && finish[k] < vt {
			vt = finish[k]
		}
	}
	var w [3]float64
	for k := 0; k < 3; k++ {
		if demand[k] <= 0 {
			continue
		}
		if finish[k] <= vt+1e-9 {
			w[k] = share[k]
		} else {
			w[k] = cfg.WMin
		}
	}
	return finishWeights(w, demand, cfg.WMin)
}

// eevdfWeights is the EEVDF epoch adaptation: lag_k compares cumulative
// actual service with the ideal share of total service. Eligible classes
// (lag >= 0) are weighted by share amplified by their lag fraction; classes
// ahead of ideal service keep only the floor weight.
func eevdfWeights(cfg Config, st State, demand [3]float64) [3]float64 {
	density := priorDensity(cfg)
	var dsum, wtot float64
	for _, d := range density {
		dsum += d
	}
	for _, wrk := range st.TotalWork {
		wtot += wrk
	}
	var w [3]float64
	for k := 0; k < 3; k++ {
		if demand[k] <= 0 {
			continue
		}
		share := density[k] / dsum
		lagFrac := 0.0
		if wtot > 0 {
			lagFrac = share - st.TotalWork[k]/wtot
		}
		if lagFrac >= 0 {
			w[k] = share * (1 + lagFrac)
		} else {
			w[k] = cfg.WMin
		}
	}
	return finishWeights(w, demand, cfg.WMin)
}

func yieldWeights(cfg Config, st State) [3]float64 {
	offered, earned := offeredEarned(cfg, st)
	density := [3]float64{
		cfg.UTelemetry / math.Max(cfg.CM, 1e-12),
		cfg.UHistory / math.Max(cfg.CEM, 1e-12),
		cfg.UQuery / math.Max(cfg.CQ, 1e-12),
	}
	return WeightsFromYield(YieldInput{
		Offered: offered, Earned: earned, Work: st.TotalWork,
		Prior: density, WMin: cfg.WMin,
	})
}

func demandOf(cfg Config, st State) (demand, urgent, weights [3]float64) {
	for i := 0; i < cfg.Nodes; i++ {
		b := st.BacklogSamples(i)
		if b <= 0 {
			continue
		}
		demand[0] += cfg.BatchCost(b)
		if len(st.Backlog[i]) > 0 {
			oldest := st.Backlog[i][0]
			age := st.T - oldest.arrival
			// Only the oldest chunk is certain to miss next epoch. Marking the
			// whole backlog urgent makes every node urgent under overload and
			// starves E/Q through the deadline floor (§9.21).
			if age+1 >= cfg.nodeDT(i) {
				urgent[0] += cfg.BatchCost(oldest.samples)
			}
		}
	}
	for _, idx := range st.JobsByClass(ClassE) {
		j := &st.Jobs[idx]
		demand[1] += j.Cost
		if j.Deadline <= st.T+1 {
			urgent[1] += j.Cost
		}
	}
	for _, idx := range st.JobsByClass(ClassQ) {
		j := &st.Jobs[idx]
		demand[2] += j.Cost
		if j.Deadline <= st.T {
			urgent[2] += j.Cost
		}
	}
	// Weights are utility density, normalised. They are not a dual price: the
	// dual price is LambdaCPU and it decides admission, not the split (§6.4).
	d := [3]float64{
		cfg.UTelemetry / math.Max(cfg.CM, 1e-12),
		cfg.UHistory / math.Max(cfg.CEM, 1e-12),
		cfg.UQuery / math.Max(cfg.CQ, 1e-12),
	}
	var sum float64
	for k := 0; k < 3; k++ {
		if d[k] <= 0 {
			d[k] = 1e-9
		}
		sum += d[k]
	}
	for k := 0; k < 3; k++ {
		weights[k] = d[k] / sum
		if weights[k] < cfg.WMin {
			weights[k] = cfg.WMin
		}
	}
	var wsum float64
	for k := 0; k < 3; k++ {
		wsum += weights[k]
	}
	for k := 0; k < 3; k++ {
		weights[k] /= wsum
	}
	return demand, urgent, weights
}

func orderNodesByDensity(cfg Config, st State) []int {
	type item struct {
		node int
		den  float64
	}
	var items []item
	for i := 0; i < cfg.Nodes; i++ {
		b := st.BacklogSamples(i)
		if b <= 0 {
			continue
		}
		items = append(items, item{node: i, den: float64(b) * cfg.UTelemetry / cfg.BatchCost(b)})
	}
	sort.SliceStable(items, func(a, b int) bool {
		if items[a].den != items[b].den {
			return items[a].den > items[b].den
		}
		return items[a].node < items[b].node
	})
	out := make([]int, len(items))
	for i := range items {
		out[i] = items[i].node
	}
	return out
}

func orderJobsByDeadline(st State, c Class) []int {
	idx := st.JobsByClass(c)
	sort.SliceStable(idx, func(a, b int) bool {
		ja, jb := st.Jobs[idx[a]], st.Jobs[idx[b]]
		if ja.Deadline != jb.Deadline {
			return ja.Deadline < jb.Deadline
		}
		return ja.ID < jb.ID
	})
	return idx
}

func contains(xs []int, v int) bool {
	for _, x := range xs {
		if x == v {
			return true
		}
	}
	return false
}

func hasEnqueue(xs []EnqReq, job int) bool {
	for _, x := range xs {
		if x.Job == job {
			return true
		}
	}
	return false
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}

// UpdateSLAQGuard updates the dimensionless closed-loop SLA query-floor
// multiplier m_Q(t) in [1.0, mMax]. When rejection rate eta_Q <= theta (or no
// queries occurred), m_Q decays cleanly back to 1.0, preserving Proposition 1
// and scale invariance of EFF.
func UpdateSLAQGuard(mult float64, dqAns, dqRej int64, theta, kUp, minUp, bDown, mMax float64) float64 {
	if mult < 1.0 {
		mult = 1.0
	}
	if mMax < 1.0 {
		mMax = 1.0
	}
	tot := dqAns + dqRej
	if tot <= 0 {
		return mult
	}
	etaQ := float64(dqRej) / float64(tot)
	if etaQ > theta {
		step := math.Max(minUp, 1.0+kUp*(etaQ-theta))
		next := mult * step
		if next > mMax {
			return mMax
		}
		return next
	}
	next := mult * bDown
	if next < 1.0 {
		return 1.0
	}
	return next
}
