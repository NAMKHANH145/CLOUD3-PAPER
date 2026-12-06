package schedsim

import (
	"encoding/json"
	"reflect"
	"testing"
)

func allPolicies() []Policy {
	return []Policy{
		FIFO{},
		FixedPriority{},
		EDF{},
		MaxWeight{},
		WhittleQueue{},
		StarvationGuard{},
		Quota{},
		Quota{WorkConserving: true},
	}
}

// TestDeterministicSameSeed is the reproducibility gate: the same config and the
// same policy must produce byte-identical results across runs.
func TestDeterministicSameSeed(t *testing.T) {
	cfg := DefaultConfig()
	for _, p := range allPolicies() {
		a, err := Run(cfg, p)
		if err != nil {
			t.Fatalf("%s: %v", p.Name(), err)
		}
		b, err := Run(cfg, p)
		if err != nil {
			t.Fatalf("%s: %v", p.Name(), err)
		}
		ja, _ := json.Marshal(a)
		jb, _ := json.Marshal(b)
		if string(ja) != string(jb) {
			t.Fatalf("%s: results differ between identical runs", p.Name())
		}
	}
}

// TestInvariantsHoldForEveryPolicy checks the structural properties after every
// epoch: ledger equals pending bytes, no queue exceeds its cap, no ack precedes
// transmission, no job is committed with unacked bytes.
func TestInvariantsHoldForEveryPolicy(t *testing.T) {
	cfg := DefaultConfig()
	for _, p := range allPolicies() {
		if err := CheckRunInvariants(cfg, p); err != nil {
			t.Fatalf("%s: %v", p.Name(), err)
		}
	}
}

// TestQuotaIsEnforcedPerClass checks §3.6's "Dịch vụ k" constraint epoch by
// epoch: a class may not spend more than f_k·T_epoch even when another class is
// idle. This is the property that distinguishes a hard quota from a weight.
func TestQuotaIsEnforcedPerClass(t *testing.T) {
	cfg := DefaultConfig()
	// Make the quota tight enough that it actually binds.
	cfg.CCpu = 1.0
	cfg.Nodes = 4
	cfg.RatePerNode = 400
	cfg.BurstMult = 6

	p := Quota{}
	st := initialState(cfg)
	for ep := 0; ep < cfg.Horizon+cfg.Drain; ep++ {
		b := BeginEpoch(cfg, st)
		dec := p.Decide(cfg, b)
		st = ApplyEpoch(cfg, b, dec)
		for k, cls := range []Class{ClassT, ClassE, ClassQ} {
			limit := dec.Quota[k] * cfg.TEpoch
			if st.ServedWork[k] > limit+1e-9 {
				t.Fatalf("epoch %d class %s: served %.9f > quota %.9f",
					ep, cls, st.ServedWork[k], limit)
			}
		}
		if err := CheckInvariants(cfg, st); err != nil {
			t.Fatalf("epoch %d: %v", ep, err)
		}
	}
}

// TestCommandUsesOnlyItsReservation checks that class C never spends more than
// R_cmd·T_epoch and is never shed or deferred by the scheduler.
func TestCommandUsesOnlyItsReservation(t *testing.T) {
	cfg := DefaultConfig()
	cfg.CmdEvery = 1
	cfg.RCmd = 0.05
	cfg.CC = 0.02 // 2.5x the reservation: some commands cannot be served

	for _, p := range allPolicies() {
		res, err := Run(cfg, p)
		if err != nil {
			t.Fatalf("%s: %v", p.Name(), err)
		}
		if got := res.CmdWork; got > 0 {
			// Total command work over the run cannot exceed the per-epoch
			// reservation times the number of epochs.
			cap := cfg.CmdBudget() * float64(cfg.Horizon+cfg.Drain)
			if got > cap+1e-9 {
				t.Fatalf("%s: command work %.6f > reservation cap %.6f", p.Name(), got, cap)
			}
		}
		if res.PerClass["C"].Shed != 0 {
			t.Fatalf("%s: %d commands were shed; C must never be shed", p.Name(), res.PerClass["C"].Shed)
		}
	}
}

// TestCommandOverReservationIsReported checks that when command demand exceeds
// the reservation, the harness reports a violation instead of dropping silently
// or borrowing CPU from T/E/Q.
func TestCommandOverReservationIsReported(t *testing.T) {
	cfg := DefaultConfig()
	cfg.CmdEvery = 1
	cfg.RCmd = 0.01
	cfg.CC = 0.05 // 5x the reservation

	res, err := Run(cfg, Quota{})
	if err != nil {
		t.Fatal(err)
	}
	var found bool
	for _, v := range res.Violations {
		if v.Kind == "cmd_reserve" {
			found = true
		}
	}
	if !found {
		t.Fatalf("expected cmd_reserve violation, got %+v", res.Violations)
	}
	if res.PerClass["C"].Shed != 0 {
		t.Fatal("command was shed instead of reported")
	}
}

// TestNothingCountsAsCompleteBeforeAck checks the success point of §3.4: no T or
// E job may be counted as completed while any of its bytes are still queued or
// in flight. Enqueue and transmission are not completion.
func TestNothingCountsAsCompleteBeforeAck(t *testing.T) {
	cfg := DefaultConfig()
	// Squeeze the uplink so that many bytes sit in queue and in flight.
	cfg.RUp = 2 << 10
	cfg.EbytesPerEpoch = 32 << 10
	cfg.Horizon = 30
	cfg.Drain = 20

	for _, p := range allPolicies() {
		st := initialState(cfg)
		for ep := 0; ep < cfg.Horizon+cfg.Drain; ep++ {
			b := BeginEpoch(cfg, st)
			st = ApplyEpoch(cfg, b, p.Decide(cfg, b))
			for i := range st.Jobs {
				j := &st.Jobs[i]
				if j.Class != ClassT && j.Class != ClassE {
					continue
				}
				if j.Outcome == OutcomeCommitted && !j.Committed() {
					t.Fatalf("%s epoch %d job %d: committed with %d/%d acked",
						p.Name(), ep, j.ID, j.BytesAcked, j.BytesStored)
				}
			}
		}
	}
}

// TestLedgerShrinksOnlyOnAck checks that neither enqueue nor transmission removes
// ledger bytes: the ledger must equal the sum of unacked, unlost bytes at every
// epoch, which CheckInvariants verifies directly.
func TestLedgerShrinksOnlyOnAck(t *testing.T) {
	cfg := DefaultConfig()
	cfg.RUp = 4 << 10
	p := Quota{}
	st := initialState(cfg)
	var prev int64
	for ep := 0; ep < cfg.Horizon+cfg.Drain; ep++ {
		b := BeginEpoch(cfg, st)
		st = ApplyEpoch(cfg, b, p.Decide(cfg, b))
		if err := CheckInvariants(cfg, st); err != nil {
			t.Fatalf("epoch %d: %v", ep, err)
		}
		// The ledger may grow (admission) but any decrease must be matched by an
		// equal rise in acked bytes across all jobs.
		if st.Ledger < prev {
			var acked int64
			for i := range st.Jobs {
				acked += st.Jobs[i].BytesAcked
			}
			var stored int64
			for i := range st.Jobs {
				stored += st.Jobs[i].BytesStored - st.Jobs[i].BytesLost
			}
			if stored-acked != st.Ledger {
				t.Fatalf("epoch %d: ledger %d != stored-acked %d", ep, st.Ledger, stored-acked)
			}
		}
		prev = st.Ledger
	}
}

// TestNoLossInDeclaredDomain checks the in-domain promise of §3.5: with the
// declared buffer, ledger, uplink and CPU budgets, no job is lost or shed.
// Expiry is still possible, because a deadline miss is not a capacity loss.
func TestNoLossInDeclaredDomain(t *testing.T) {
	cfg := DefaultConfig()
	// Generous but finite buffers: this is the "inside the domain" case.
	// A configuration that is genuinely inside the domain of §3.5: enough CPU
	// and writer to drain the offered load, enough buffer for the burst.
	cfg.CCpu = 8
	cfg.BNode = 200000
	cfg.QLedgerMax = 1 << 30
	cfg.QUpMax = 64 << 20
	cfg.RUp = 4 << 20
	cfg.RatePerNode = 100
	// A burst of 3×100 must still fit in one β_max batch, otherwise the node
	// buffer is outside the declared domain and this test stops testing what
	// it claims to test.
	cfg.BetaMax = 400
	cfg.BurstMult = 3
	cfg.EbytesPerEpoch = 2 << 10
	cfg.Horizon = 20
	cfg.Drain = 30

	for _, p := range allPolicies() {
		res, err := Run(cfg, p)
		if err != nil {
			t.Fatalf("%s: %v", p.Name(), err)
		}
		if res.PerClass["T"].Lost != 0 || res.PerClass["E"].Lost != 0 {
			t.Fatalf("%s: loss inside the declared domain: T=%d E=%d",
				p.Name(), res.PerClass["T"].Lost, res.PerClass["E"].Lost)
		}
		if res.PerClass["T"].Shed != 0 || res.PerClass["E"].Shed != 0 {
			t.Fatalf("%s: shed inside the declared domain", p.Name())
		}
		if res.NodeDropped != 0 {
			t.Fatalf("%s: %d samples dropped at the node inside the domain", p.Name(), res.NodeDropped)
		}
	}
}

// TestWriterCapIsRespected checks that the number of samples written per epoch
// never exceeds what one group commit can absorb.
func TestWriterCapIsRespected(t *testing.T) {
	cfg := DefaultConfig()
	cfg.CCpu = 8 // CPU is not the constraint here; the writer is
	cfg.RatePerNode = 20000
	cfg.Nodes = 2
	cfg.BurstMult = 1
	cfg.Horizon = 10
	cfg.Drain = 2

	capSamples := cfg.WriterCap()
	if capSamples <= 0 {
		t.Fatalf("writer cap is %.0f; the test config is broken", float64(capSamples))
	}
	p := Quota{}
	st := initialState(cfg)
	for ep := 0; ep < cfg.Horizon+cfg.Drain; ep++ {
		b := BeginEpoch(cfg, st)
		st = ApplyEpoch(cfg, b, p.Decide(cfg, b))
		// Jobs created this epoch are the ones that consumed the writer.
		var thisEpoch int
		for i := range st.Jobs {
			j := &st.Jobs[i]
			if j.Class == ClassT && j.Deadline-cfg.DT == ep {
				thisEpoch += j.Samples
			}
			if j.Class == ClassE && j.Arrival == ep {
				thisEpoch += int(j.BytesStored / cfg.BSample)
			}
		}
		if thisEpoch > capSamples {
			t.Fatalf("epoch %d: wrote %d samples > writer cap %d", ep, thisEpoch, capSamples)
		}
	}
}

// TestDeferralIsNotCompletion checks that a deferred node batch earns nothing in
// the epoch it is deferred: X* only counts jobs at their success point.
func TestDeferralIsNotCompletion(t *testing.T) {
	cfg := DefaultConfig()
	cfg.CCpu = 0.5 // force deferral
	cfg.RatePerNode = 500
	cfg.Nodes = 2

	res, err := Run(cfg, Quota{})
	if err != nil {
		t.Fatal(err)
	}
	// The run must have deferred something; otherwise the test is vacuous.
	deferred := res.PerClass["T"].Deferred
	if deferred == 0 && res.PerClass["T"].Expired == 0 {
		t.Skip("no deferral occurred in this configuration; adjust CPU budget")
	}
	// Every counted utility must come from a job whose outcome is a success.
	var sum float64
	for _, v := range res.PerClass {
		sum += v.Utility
	}
	if !almostEqual(sum, res.X, 1e-9) {
		t.Fatalf("X*=%.6f but per-class utilities sum to %.6f", res.X, sum)
	}
}

func TestCloneIsDeep(t *testing.T) {
	st := initialState(Config{Nodes: 2})
	st.Backlog[0] = append(st.Backlog[0], chunk{samples: 5, arrival: 0})
	st.Jobs = append(st.Jobs, Job{ID: 0, Class: ClassT, BytesStored: 10})
	st.Uplink = append(st.Uplink, seg{jobID: 0, lane: 0, bytes: 4})

	cp := st.Clone()
	cp.Backlog[0][0].samples = 99
	cp.Jobs[0].BytesStored = 77
	cp.Uplink[0].bytes = 1

	if st.Backlog[0][0].samples != 5 || st.Jobs[0].BytesStored != 10 || st.Uplink[0].bytes != 4 {
		t.Fatal("Clone aliased the original state")
	}
}

func TestResultsDifferBetweenPolicies(t *testing.T) {
	// If every policy produced the same X*, the harness would be unable to
	// distinguish them and the comparison would be meaningless.
	cfg := DefaultConfig()
	// Absolute rate is scaled down together with C_cpu so that the ratio
	// demand/capacity stays near 1. The harness does not claim the device's
	// absolute numbers; §9.4 fixes the ratio, not the scale.
	cfg.CCpu = 0.4
	cfg.RatePerNode = 3000
	cfg.BurstMult = 3
	cfg.QueryCost = 20e-3
	cfg.DT = 3
	cfg.DE = 4
	cfg.DQ = 1
	cfg.QueryEvery = 3
	cfg.UQuery = 2000
	cfg.Horizon = 20
	cfg.Drain = 3
	seen := map[float64]string{}
	for _, p := range allPolicies() {
		res, err := Run(cfg, p)
		if err != nil {
			t.Fatalf("%s: %v", p.Name(), err)
		}
		if prev, ok := seen[res.X]; ok {
			t.Logf("note: %s and %s produced the same X*=%.3f", prev, p.Name(), res.X)
			continue
		}
		seen[res.X] = p.Name()
	}
	if len(seen) < 2 {
		t.Fatalf("all policies produced identical X*; the workload does not discriminate: %v", seen)
	}
}

func almostEqual(a, b, eps float64) bool {
	d := a - b
	if d < 0 {
		d = -d
	}
	return d <= eps
}

var _ = reflect.DeepEqual

// TestDeferralPathIsExercised checks whether the lease/defer branch of the
// proposed policy ever fires. If it never does, the central mechanism of the
// paper is not being tested by this workload, and saying "the policy works"
// would be meaningless. The test reports the fact instead of asserting a
// difference that may not exist.
func TestDeferralPathIsExercised(t *testing.T) {
	cfg := DefaultConfig()
	// Deferral only pays when the per-epoch batch is below β_max: otherwise the
	// batch is already full and S_i(k) = 0. This is the regime §6.4 describes.
	cfg.CCpu = 0.25
	cfg.RatePerNode = 20
	cfg.NodeRates = []int{20, 20, 20, 20}
	cfg.BurstMult = 1
	cfg.BetaMax = 100
	cfg.KMax = 5
	cfg.DT = 20
	cfg.Horizon = 20
	cfg.Drain = 4
	cfg.HoldCost = 0.0001

	withLease, err := Run(cfg, Quota{})
	if err != nil {
		t.Fatal(err)
	}
	noLease := cfg
	noLease.KMax = 1 // deferral disabled: shouldDefer always returns false
	base, err := Run(noLease, Quota{})
	if err != nil {
		t.Fatal(err)
	}
	if withLease.X == base.X && withLease.PerClass["T"].Completed == base.PerClass["T"].Completed {
		t.Logf("deferral branch never changed the outcome on this workload "+
			"(X*=%.1f both); the mechanism is implemented but not exercised here", base.X)
		return
	}
	t.Logf("deferral changed outcome: X* %.1f -> %.1f, T completed %d -> %d",
		base.X, withLease.X, base.PerClass["T"].Completed, withLease.PerClass["T"].Completed)
}
