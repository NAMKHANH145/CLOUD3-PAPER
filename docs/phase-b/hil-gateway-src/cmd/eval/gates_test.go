package main

import (
	"math"
	"testing"

	"cloud3gateway/internal/schedsim"
)

// TestRegisteredGates is the executable form of ARCHITECTURE-PAPER §9.11.
// It fails if a future change makes the proposed policy worse than the
// fair_queue ablation, or makes the lease destroy offered utility again.
func TestRegisteredGates(t *testing.T) {
	const seed int64 = 7
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	quota, fq := byName["quota"], byName["fair_queue"]
	legacy := byName["quota_legacy"]

	for _, wl := range workloads(seed) {
		t.Run(wl.name, func(t *testing.T) {
			q, err := schedsim.Run(wl.cfg, quota)
			if err != nil {
				t.Fatal(err)
			}
			f, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			l, err := schedsim.Run(wl.cfg, legacy)
			if err != nil {
				t.Fatal(err)
			}

			// G1: X̃ within 1pp of fair_queue, node loss no worse.
			if q.XTilde < f.XTilde-0.01 {
				t.Errorf("G1: quota X̃ %.4f < fair_queue %.4f - 0.01", q.XTilde, f.XTilde)
			}
			if q.NodeDropped > f.NodeDropped {
				t.Errorf("G1: quota dropped %d > fair_queue %d", q.NodeDropped, f.NodeDropped)
			}
			// G2: lease must not destroy offered utility of T.
			st := q.PerClass["T"]
			ft := f.PerClass["T"]
			qs, fs := 0.0, 0.0
			if st.OfferedUtility > 0 {
				qs = st.Utility / st.OfferedUtility
			}
			if ft.OfferedUtility > 0 {
				fs = ft.Utility / ft.OfferedUtility
			}
			if qs < fs-0.01 {
				t.Errorf("G2: quota s_T %.4f < fair_queue %.4f - 0.01", qs, fs)
			}
			// The pre-fix version must still be measurably worse: this proves
			// the fix, not a tune, is what moves the number.
			if l.XTilde > q.XTilde+1e-9 {
				t.Errorf("regression: legacy X̃ %.4f should not exceed fixed %.4f", l.XTilde, q.XTilde)
			}
			// Secondary, deliberately not a registered gate: the fixed policy
			// should not spend more CPU than the fair ablation for equal X̃.
			if q.TotalCPUTime > f.TotalCPUTime+1e-9 {
				t.Errorf("secondary: quota CPU %.6f > fair_queue %.6f", q.TotalCPUTime, f.TotalCPUTime)
			}
		})
	}
}

// TestCPUContentionRejectionRule encodes the OUTCOME of §9.13: the strict
// gates failed, so the governing §9.7 rejection rule applies and contributions
// 2/3 are downgraded. The failure stays visible instead of being hidden behind
// a relaxed gate. It fires if a future revision obtains a strict win without
// re-registering the rule first.
func TestCPUContentionRejectionRule(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	q, fq := byName["quota"], byName["fair_queue"]
	for _, wl := range cpuContended(7) {
		t.Run(wl.name, func(t *testing.T) {
			q, err := schedsim.Run(wl.cfg, q)
			if err != nil {
				t.Fatal(err)
			}
			f, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			t.Logf("§9.7 rejection: X̃ quota=%.4f fair_queue=%.4f (gap %+.4f); p99 T quota=%.1f fair=%.1f; drops %d/%d",
				q.XTilde, f.XTilde, q.XTilde-f.XTilde, q.PerClass["T"].LatP99, f.PerClass["T"].LatP99,
				q.NodeDropped, f.NodeDropped)
			if q.XTilde > f.XTilde+0.01 {
				t.Errorf("strict win now exists (%.4f > %.4f): §9.7 verdict must be re-registered before claiming it",
					q.XTilde, f.XTilde)
			}
		})
	}
}

// TestHeterogeneousRejectionRule records the OUTCOME of §9.15: the strict
// gates failed even with heterogeneous node rates and deadlines, so §9.7
// remains governing and contributions 2/3 stay downgraded. Keeping this as a
// passing assertion makes a future strict win impossible to claim silently.
func TestHeterogeneousRejectionRule(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	q, fq := byName["quota"], byName["fair_queue"]
	for _, wl := range heterogeneous(7) {
		t.Run(wl.name, func(t *testing.T) {
			q, err := schedsim.Run(wl.cfg, q)
			if err != nil {
				t.Fatal(err)
			}
			f, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			t.Logf("§9.15 rejection: X̃ quota=%.4f fair_queue=%.4f (gap %+.4f); drops %d/%d; p99 T %.1f/%.1f",
				q.XTilde, f.XTilde, q.XTilde-f.XTilde, q.NodeDropped, f.NodeDropped,
				q.PerClass["T"].LatP99, f.PerClass["T"].LatP99)
			if q.XTilde > f.XTilde+0.01 {
				t.Errorf("strict win now exists (%.4f > %.4f): §9.7 verdict must be re-registered",
					q.XTilde, f.XTilde)
			}
		})
	}
}

// TestBetaSweepRejectionRule records §9.17: no β_max in the registered sweep
// gives quota a strict win over fair_queue on all heterogeneous workloads.
func TestBetaSweepRejectionRule(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	q, fq := byName["quota"], byName["fair_queue"]
	winning := 0
	for _, beta := range []int{20, 50, 100, 200, 500} {
		all := true
		for _, wl := range heterogeneous(7) {
			wl.cfg.BetaMax = beta
			q, err := schedsim.Run(wl.cfg, q)
			if err != nil {
				t.Fatal(err)
			}
			f, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			if q.XTilde < f.XTilde+0.01 {
				all = false
			}
			t.Logf("beta=%d %s: X̃ quota=%.4f fair=%.4f (gap %+.4f)",
				beta, wl.name, q.XTilde, f.XTilde, q.XTilde-f.XTilde)
		}
		if all {
			winning++
		}
	}
	if winning > 0 {
		t.Errorf("strict win at %d beta value(s): §9.7 verdict must be re-registered", winning)
	}
}

// TestSelectiveLeaseRejectionRule records §9.20: selective lease improved on
// quota but still failed the strict gate against fair_queue. No further
// variants may be tried without a new pre-registered rule.
func TestSelectiveLeaseRejectionRule(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	q, fq := byName["quota_selective"], byName["fair_queue"]
	for _, wl := range heterogeneous(7) {
		t.Run(wl.name, func(t *testing.T) {
			q, err := schedsim.Run(wl.cfg, q)
			if err != nil {
				t.Fatal(err)
			}
			f, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			t.Logf("L1 rejection: X̃ selective=%.4f fair=%.4f (gap %+.4f); drops %d/%d; p99 T %.1f/%.1f",
				q.XTilde, f.XTilde, q.XTilde-f.XTilde, q.NodeDropped, f.NodeDropped,
				q.PerClass["T"].LatP99, f.PerClass["T"].LatP99)
			if q.XTilde > f.XTilde+0.01 {
				t.Errorf("strict win now exists: §9.7 verdict must be re-registered")
			}
		})
	}
}

// TestUrgentFixRejectionRule records §9.22: fixing the "whole backlog is
// urgent" bug closed almost all of the gap with fair_queue, but the strict
// gate U1 still failed. Keeping this as a passing assertion prevents a later
// near-parity result from being reported as a win.
func TestUrgentFixRejectionRule(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	q, fq := byName["quota"], byName["fair_queue"]
	for _, wl := range heterogeneous(7) {
		t.Run(wl.name, func(t *testing.T) {
			q, err := schedsim.Run(wl.cfg, q)
			if err != nil {
				t.Fatal(err)
			}
			f, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			t.Logf("U1 rejection: X̃ quota=%.4f fair=%.4f (gap %+.4f); sE %.4f/%.4f sQ %.4f/%.4f; drops %d/%d",
				q.XTilde, f.XTilde, q.XTilde-f.XTilde,
				sRatio(q, "E"), sRatio(f, "E"), sRatio(q, "Q"), sRatio(f, "Q"),
				q.NodeDropped, f.NodeDropped)
			if q.XTilde > f.XTilde+0.01 {
				t.Errorf("strict win now exists: §9.7 verdict must be re-registered")
			}
		})
	}
}

// TestDrainBoundRejectionRule records §9.24: with a correct drain bound, the
// lease almost never fires and quota collapses to parity with fair_queue.
func TestDrainBoundRejectionRule(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	q, fq := byName["quota"], byName["fair_queue"]
	for _, wl := range heterogeneous(7) {
		t.Run(wl.name, func(t *testing.T) {
			q, err := schedsim.Run(wl.cfg, q)
			if err != nil {
				t.Fatal(err)
			}
			f, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			t.Logf("§9.23: X̃ quota=%.4f fair=%.4f (gap %+.4f); drops %d/%d; sT %.4f/%.4f; p99 %.1f/%.1f",
				q.XTilde, f.XTilde, q.XTilde-f.XTilde, q.NodeDropped, f.NodeDropped,
				sRatio(q, "T"), sRatio(f, "T"), q.PerClass["T"].LatP99, f.PerClass["T"].LatP99)
			if q.XTilde > f.XTilde+0.01 {
				t.Errorf("strict win now exists: §9.7 verdict must be re-registered")
			}
		})
	}
}

// TestHorizonCohortRejectionRule records §9.26: after fixing the cohort bug,
// quota still does not strictly beat fair_queue (lease is inert once its drain
// bound is correct, and starvation insurance slightly lowers s_T).
func TestHorizonCohortRejectionRule(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	q, fq := byName["quota"], byName["fair_queue"]
	for _, wl := range heterogeneous(7) {
		t.Run(wl.name, func(t *testing.T) {
			q, err := schedsim.Run(wl.cfg, q)
			if err != nil {
				t.Fatal(err)
			}
			f, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			t.Logf("§9.25: X̃ quota=%.4f fair=%.4f (gap %+.4f); sT %.4f/%.4f; drops %d/%d; p99 %.1f/%.1f",
				q.XTilde, f.XTilde, q.XTilde-f.XTilde, sRatio(q, "T"), sRatio(f, "T"),
				q.NodeDropped, f.NodeDropped, q.PerClass["T"].LatP99, f.PerClass["T"].LatP99)
			if q.XTilde > f.XTilde+0.01 {
				t.Errorf("strict win now exists: §9.7 verdict must be re-registered")
			}
		})
	}
}

// TestQuotaGapCoalesceGate is §9.31 (exploratory 2026-11-25, artifact
// measurements/coalesce-gap-20261125.csv): gap weights (allocation reacts to
// the realised service gap 1-s_k) combined with LATEST coalescing, both
// without lease/floors. Registered conditions: X̃ strictly above fair_queue
// on every registered workload, node drops not worse, COALESCED counted, no
// LOST, zero constraint violations.
func TestQuotaGapCoalesceGate(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	g, fq := byName["quota_gap_coalesce"], byName["fair_queue"]
	for _, wl := range coalesceWorkloads(7) {
		t.Run(wl.name, func(t *testing.T) {
			q, err := schedsim.Run(wl.cfg, g)
			if err != nil {
				t.Fatal(err)
			}
			f, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			t.Logf("F4: X̃ quota_gap_coalesce=%.4f fair_queue=%.4f (gap %+.4f); drops %d/%d; p99T %.1f/%.1f",
				q.XTilde, f.XTilde, q.XTilde-f.XTilde,
				q.NodeDropped, f.NodeDropped, q.PerClass["T"].LatP99, f.PerClass["T"].LatP99)
			if q.XTilde < f.XTilde+0.01 {
				t.Errorf("F4: quota_gap_coalesce X̃ %.4f must exceed fair_queue %.4f by >=0.01", q.XTilde, f.XTilde)
			}
			if q.NodeDropped > f.NodeDropped || q.PerClass["E"].Lost > f.PerClass["E"].Lost {
				t.Errorf("F4: quota_gap_coalesce worse on loss")
			}
			if q.PerClass["E"].Coalesced <= 0 {
				t.Errorf("F4: COALESCED must be counted and >0")
			}
			if len(q.Violations) != 0 {
				t.Errorf("F4: constraint violations = %v", q.Violations)
			}
		})
	}
}

// TestFairCoalesceGate is §9.29, registered before the confirmation run.
func TestFairCoalesceGate(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	q, fq := byName["fair_coalesce"], byName["fair_queue"]
	for _, wl := range coalesceWorkloads(7) {
		t.Run(wl.name, func(t *testing.T) {
			q, err := schedsim.Run(wl.cfg, q)
			if err != nil {
				t.Fatal(err)
			}
			f, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			t.Logf("F1: X̃ fair_coalesce=%.4f fair_queue=%.4f (gap %+.4f); coalesced=%d lost=%d drops %d/%d; p99T %.1f/%.1f",
				q.XTilde, f.XTilde, q.XTilde-f.XTilde,
				q.PerClass["E"].Coalesced, q.PerClass["E"].Lost,
				q.NodeDropped, f.NodeDropped, q.PerClass["T"].LatP99, f.PerClass["T"].LatP99)
			if q.XTilde < f.XTilde+0.01 {
				t.Errorf("F1: fair_coalesce X̃ %.4f must exceed fair_queue %.4f by >=0.01", q.XTilde, f.XTilde)
			}
			if q.NodeDropped > f.NodeDropped || q.PerClass["E"].Lost > f.PerClass["E"].Lost {
				t.Errorf("F2: fair_coalesce worse on loss")
			}
			if q.PerClass["E"].Coalesced <= 0 {
				t.Errorf("F2: COALESCED must be counted and >0")
			}
		})
	}
}

// TestBreakingPointGate is G3 in executable form.
func TestBreakingPointGate(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	base := schedsim.DefaultConfig()
	base.Seed = 7
	base.BurstNodes = 0
	base.QueryEvery = 7
	breaking := func(p schedsim.Policy) int {
		last := 0
		for rate := 100; rate <= 12000; rate += 200 {
			base.RatePerNode = rate
			r, err := schedsim.Run(base, p)
			if err != nil {
				t.Fatal(err)
			}
			if r.XTilde >= 0.95 {
				last = rate
			}
		}
		return last
	}
	q, f := breaking(byName["quota"]), breaking(byName["fair_queue"])
	if q < f-200 {
		t.Errorf("G3: quota breaking point %d < fair_queue %d - 200", q, f)
	}
	t.Logf("breaking points: quota=%d fair_queue=%d", q, f)
}

// TestYieldSharedRuleGate locks the pure allocation function used by both the
// simulator (State-backed input) and the hardware gateway (counter-backed
// input): deterministic, honours WMin, falls back to the prior cold-start and
// stops feeding a closed gap.
func TestYieldSharedRuleGate(t *testing.T) {
	prior := [3]float64{90000, 500000, 500000}
	in := schedsim.YieldInput{
		Offered: [3]float64{100, 50, 10},
		Earned:  [3]float64{0, 5, 2},
		Work:    [3]float64{0, 0.001, 0.0005},
		Prior:   prior, WMin: 0.02,
	}
	a := schedsim.WeightsFromYield(in)
	b := schedsim.WeightsFromYield(in)
	for k := range a {
		if a[k] != b[k] {
			t.Fatalf("not deterministic at k=%d: %v vs %v", k, a, b)
		}
		if a[k] < 0.02-1e-12 {
			t.Errorf("weight %d below WMin: %v", k, a[k])
		}
	}
	var sum float64
	for _, x := range a {
		sum += x
	}
	if math.Abs(sum-1) > 1e-12 {
		t.Errorf("weights do not sum to 1: %v", a)
	}
	// T has earned nothing: its weight must come from the density prior.
	if a[0] <= 0 {
		t.Errorf("cold-start prior gave zero weight to T: %v", a)
	}
	// A fully earned class gets no further CPU.
	closed := in
	closed.Earned[1] = closed.Offered[1]
	c := schedsim.WeightsFromYield(closed)
	if c[1] != 0 {
		t.Errorf("closed gap still allocated %v to E", c[1])
	}
}

// TestYieldAblationGate locks the naming collision fix: YieldWeights without
// CoalesceLatest must be reported as quota_yield (never fair_queue), must emit
// no coalescing, and must actually differ from fair_queue. Without the naming
// branch in Quota.Name this policy silently overwrites the baseline in CSVs.
func TestYieldAblationGate(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	y, fq := byName["quota_yield"], byName["fair_queue"]
	if y.Name() != "quota_yield" {
		t.Fatalf("ablation policy name = %q, want quota_yield", y.Name())
	}
	wl := coalesceWorkloads(7)[0]
	ry, err := schedsim.Run(wl.cfg, y)
	if err != nil {
		t.Fatal(err)
	}
	rf, err := schedsim.Run(wl.cfg, fq)
	if err != nil {
		t.Fatal(err)
	}
	t.Logf("yield-only X̃=%.4f fair_queue X̃=%.4f coalesced=%d",
		ry.XTilde, rf.XTilde, ry.PerClass["E"].Coalesced)
	if ry.PerClass["E"].Coalesced != 0 {
		t.Errorf("backlog-only ablation coalesced %d values, want 0", ry.PerClass["E"].Coalesced)
	}
	if math.Abs(ry.XTilde-rf.XTilde) < 1e-9 {
		t.Errorf("yield-only X̃ equals fair_queue: ablation has no effect")
	}
}

// TestYieldGate is the executable regression for the realised-yield policy
// (§9.33). At the registered 8-node coalesce workloads it must beat the
// semantic-only ablation on every workload, beat fair_queue by at least 1 pp,
// keep node loss no worse, and record coalesced values with no violation.
// This is a regression check of an already-measured result, not a new gate.
func TestYieldGate(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	y, fc, fq := byName["quota_yield_coalesce"], byName["fair_coalesce"], byName["fair_queue"]
	for _, wl := range coalesceWorkloads(7) {
		t.Run(wl.name, func(t *testing.T) {
			ry, err := schedsim.Run(wl.cfg, y)
			if err != nil {
				t.Fatal(err)
			}
			rc, err := schedsim.Run(wl.cfg, fc)
			if err != nil {
				t.Fatal(err)
			}
			rf, err := schedsim.Run(wl.cfg, fq)
			if err != nil {
				t.Fatal(err)
			}
			t.Logf("yield=%.4f fair_coalesce=%.4f fair_queue=%.4f; drops %d/%d/%d",
				ry.XTilde, rc.XTilde, rf.XTilde, ry.NodeDropped, rc.NodeDropped, rf.NodeDropped)
			if ry.XTilde < rc.XTilde-1e-9 {
				t.Errorf("yield X̃ %.4f < fair_coalesce %.4f", ry.XTilde, rc.XTilde)
			}
			if ry.XTilde < rf.XTilde+0.01 {
				t.Errorf("yield X̃ %.4f must exceed fair_queue %.4f by >=0.01", ry.XTilde, rf.XTilde)
			}
			if ry.NodeDropped > rf.NodeDropped {
				t.Errorf("yield drops %d > fair_queue %d", ry.NodeDropped, rf.NodeDropped)
			}
			if ry.PerClass["E"].Coalesced <= 0 {
				t.Errorf("COALESCED must be counted and >0")
			}
			if len(ry.Violations) != 0 {
				t.Errorf("violations = %v", ry.Violations)
			}
		})
	}
}

// TestYieldScaleGate encodes the Gate 10 post-hoc non-degenerate subset
// (nodes 1200 and 1600, rate-mult = 8/nodes, ebytes-mult = 1). This subset was
// selected after seeing that rate-mult=8/nodes truncates RatePerNode to zero at
// 2400/3200 (GATE10-RESULT.md §2); it is a regression check, NOT the registered
// holdout criterion (which failed at 8/16 strict wins). It requires
// the realised-yield policy not to lose to fair_coalesce on any of the eight
// instances and to beat it on the mean. Larger node counts are excluded
// because rate-mult = 8/nodes truncates the per-node rate to zero there
// (GATE10-RESULT.md §2); this test must not be widened without a new
// pre-registration.
func TestYieldScaleGate(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	y, fc := byName["quota_yield_coalesce"], byName["fair_coalesce"]
	var sum float64
	n := 0
	for _, nodes := range []int{1200, 1600} {
		rm := 8.0 / float64(nodes)
		for _, wl := range coalesceWorkloads(7) {
			cfg := wl.cfg
			cfg.Nodes = nodes
			cfg.RatePerNode = int(float64(cfg.RatePerNode) * rm)
			ry, err := schedsim.Run(cfg, y)
			if err != nil {
				t.Fatal(err)
			}
			rc, err := schedsim.Run(cfg, fc)
			if err != nil {
				t.Fatal(err)
			}
			d := ry.XTilde - rc.XTilde
			sum += d
			n++
			t.Logf("n=%d %s: yield=%.4f fair_coalesce=%.4f delta=%+.4f", nodes, wl.name, ry.XTilde, rc.XTilde, d)
			if d < -1e-9 {
				t.Errorf("n=%d %s: yield %.4f < fair_coalesce %.4f", nodes, wl.name, ry.XTilde, rc.XTilde)
			}
			if len(ry.Violations) != 0 {
				t.Errorf("n=%d %s: violations = %v", nodes, wl.name, ry.Violations)
			}
		}
	}
	if mean := sum / float64(n); mean <= 0 {
		t.Errorf("mean delta vs fair_coalesce = %+.4f, want > 0", mean)
	}
}
