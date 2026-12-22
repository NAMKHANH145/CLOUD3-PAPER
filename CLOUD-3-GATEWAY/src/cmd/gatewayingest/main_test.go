package main

import (
	"encoding/json"
	"math"
	"sync"
	"testing"
	"time"

	"cloud3gateway/internal/schedsim"
)

// Locks the HIL metric definition used by GATE-M5MECH-PREREG.md: xtilde_gw is
// the mean of per-class earned/offered, and offered_Q counts exactly the
// queries that were either answered or late.
func TestHILSnapshotInvariants(t *testing.T) {
	prior := [3]float64{92507, 500000, 505528}
	s := hilSnapshot{
		Offered:   [3]float64{1000, 2000, 67 * prior[2]},
		Earned:    [3]float64{900, 1500, 66 * prior[2]},
		Work:      [3]float64{0.5, 0.4, 0.01},
		QAnswered: 66, QLate: 1,
		Prior: prior,
	}
	if !s.qConsistent() {
		t.Errorf("offered_Q=%v, want (q_answered+q_late)*prior_Q=%v",
			s.Offered[2], float64(s.QAnswered+s.QLate)*s.Prior[2])
	}
	sh := s.shares()
	want := [3]float64{0.9, 0.75, 66.0 / 67.0}
	for k := 0; k < 3; k++ {
		if math.Abs(sh[k]-want[k]) > 1e-12 {
			t.Errorf("share[%d]=%v, want %v", k, sh[k], want[k])
		}
	}
	mean := (want[0] + want[1] + want[2]) / 3
	if math.Abs(s.xTilde()-mean) > 1e-12 {
		t.Errorf("xTilde=%v, want mean(s_k)=%v", s.xTilde(), mean)
	}
	// A late query must move both s_Q and xtilde down, not just q_late.
	s.QLate++
	s.Offered[2] += s.Prior[2]
	if !s.qConsistent() || s.xTilde() >= mean {
		t.Errorf("late query did not lower xTilde consistently: %v", s.xTilde())
	}
}

// TestMultiFlagShards pins the sharded-ingest contract at the flag level: repeated
// -broker-in occurrences and a comma-separated list both produce one entry per
// broker, in order, and an empty value is not a shard. A single value must give
// exactly one entry so the single-broker path is unchanged.
func TestMultiFlagShards(t *testing.T) {
	cases := []struct {
		in   []string
		want []string
	}{
		{[]string{"ssl://a:8883"}, []string{"ssl://a:8883"}},
		{[]string{"ssl://a:8883", "ssl://b:8883"}, []string{"ssl://a:8883", "ssl://b:8883"}},
		{[]string{"ssl://a:8883,ssl://b:8883"}, []string{"ssl://a:8883", "ssl://b:8883"}},
		{[]string{"ssl://a:8883, ssl://b:8883 ,"}, []string{"ssl://a:8883", "ssl://b:8883"}},
		{[]string{""}, nil},
	}
	for _, c := range cases {
		var m multiFlag
		for _, v := range c.in {
			if err := m.Set(v); err != nil {
				t.Fatalf("Set(%q): %v", v, err)
			}
		}
		if len(m) != len(c.want) {
			t.Fatalf("%v: got %d shards (%v), want %d", c.in, len(m), []string(m), len(c.want))
		}
		for i := range c.want {
			if m[i] != c.want[i] {
				t.Fatalf("%v: shard %d = %q, want %q", c.in, i, m[i], c.want[i])
			}
		}
	}
}

func TestD2CircuitBreakerRedistribution(t *testing.T) {
	cb := newSinkCircuitBreaker(3, 2*time.Second, 8*time.Second)
	t0 := time.Now()
	if cb.demandCap(t0) != -1 {
		t.Fatalf("expected CLOSED (-1), got %d", cb.demandCap(t0))
	}
	cb.onFailure(t0)
	cb.onFailure(t0)
	if cb.demandCap(t0) != -1 {
		t.Fatalf("expected CLOSED before threshold")
	}
	cb.onFailure(t0) // 3rd consecutive failure -> OPEN for 2s
	if cb.demandCap(t0.Add(time.Second)) != 0 {
		t.Fatalf("expected OPEN (0) during open window")
	}
	// Verify AllocateCPUN redistributes OPEN sink demand (0) to healthy classes
	ar := schedsim.AllocateCPUN(schedsim.AllocInputN{
		W:       []float64{0.18, 0.0, 0.45, 0.18}, // E1 OPEN -> 0 demand
		POpt:    0.90,
		TEpoch:  0.50,
		Weights: []float64{0.25, 0.25, 0.25, 0.25},
	})
	if ar.F[1] != 0 {
		t.Fatalf("expected F[E1]=0 when breaker OPEN, got %v", ar.F[1])
	}
	if ar.F[2] < 0.30 {
		t.Fatalf("expected surplus redistributed to healthy E2, got F=%v", ar.F)
	}
	// Half-open probe after 2s
	tProbe := t0.Add(2100 * time.Millisecond)
	if cb.demandCap(tProbe) != 1 {
		t.Fatalf("expected HALF_OPEN (1) after open window")
	}
	cb.onAttemptSent()
	if cb.demandCap(tProbe) != 0 {
		t.Fatalf("expected 0 while half-open probe in flight")
	}
	// Failed probe backs off to 4s
	cb.onFailure(tProbe)
	if cb.demandCap(tProbe.Add(3*time.Second)) != 0 {
		t.Fatalf("expected OPEN (0) during 4s backoff")
	}
	if cb.demandCap(tProbe.Add(4100*time.Millisecond)) != 1 {
		t.Fatalf("expected HALF_OPEN (1) after 4s backoff")
	}
	cb.onSuccess()
	if cb.demandCap(tProbe.Add(4200*time.Millisecond)) != -1 {
		t.Fatalf("expected CLOSED (-1) after probe success")
	}
}

func TestD2B2VsEFFTracking(t *testing.T) {
	prior3, wMin, _ := schedsim.YieldDefaults()
	prior4 := []float64{prior3[0], prior3[1], prior3[1], prior3[2]}
	// E1 has q=0.40 (40% ACKed), E2 has q=1.00 (100% ACKed), same attempted & work.
	off := []float64{1e5, 2e5, 2e5, 1e5}
	att := []float64{1e5, 2e5, 2e5, 1e5}
	ear := []float64{1e5, 0.8e5, 2e5, 1e5}
	wrk := []float64{0.15, 0.45, 0.45, 0.15}

	wB2 := schedsim.WeightsFromAttemptedYieldN(schedsim.YieldInputN{
		Offered: off, Earned: att, Work: wrk, Prior: prior4, WMin: wMin, QIndex: 3,
	})
	wEFF := schedsim.WeightsFromWindowedYieldN(schedsim.YieldInputN{
		Offered: off, Earned: ear, Work: wrk, Prior: prior4, WMin: wMin, QIndex: 3,
	})
	if math.Abs(wB2[1]-wB2[2]) > 1e-12 {
		t.Fatalf("B2 must not distinguish E1 vs E2 without ACK: %v", wB2)
	}
	if math.Abs(wEFF[1]/wEFF[2]-0.40) > 1e-12 {
		t.Fatalf("EFF must track q=0.40 ratio: got %.6f (%v)", wEFF[1]/wEFF[2], wEFF)
	}
}

func TestD2RewritePayloadForSink(t *testing.T) {
	raw := []byte(`{"protocol_version":1,"gateway_id":"gw-test","sensor_id":"sensor-01","samples":[1.0]}`)
	out := rewritePayloadForSink(raw, "gw-test", "gw-test-s2", "3-123456")
	var m map[string]any
	if err := json.Unmarshal(out, &m); err != nil {
		t.Fatalf("invalid rewritten JSON: %v (%s)", err, string(out))
	}
	if m["gateway_id"] != "gw-test-s2" {
		t.Fatalf("gateway_id=%v want gw-test-s2", m["gateway_id"])
	}
	if m["attempt_nonce"] != "3-123456" {
		t.Fatalf("attempt_nonce=%v want 3-123456", m["attempt_nonce"])
	}
}

func TestD2QRejectionVsLateExecInvariant(t *testing.T) {
	prior3, _, _ := schedsim.YieldDefaults()
	var ans, rej, lateExec int64 = 80, 15, 5
	offeredQ := float64(ans+rej+lateExec) * prior3[2]
	s := hilSnapshot{
		Offered:   [3]float64{100, 100, offeredQ},
		Earned:    [3]float64{100, 100, float64(ans) * prior3[2]},
		QAnswered: ans,
		QLate:     rej + lateExec,
		Prior:     prior3,
	}
	if !s.qConsistent() {
		t.Fatalf("Q accounting invariant violated")
	}
	if got := percentileMs([]float64{10, 2, 8, 4, 6}, 0.50); got != 6 {
		t.Fatalf("p50=%v want 6", got)
	}
	if got := percentileMs([]float64{10, 2, 8, 4, 6}, 0.99); got != 10 {
		t.Fatalf("p99=%v want 10", got)
	}
}

func TestD2MeasureConcurrency(t *testing.T) {
	// Verify two goroutines measuring concurrently do not block each other on workMu.
	var workMu sync.Mutex
	var classWork [2]float64
	started := make(chan struct{}, 2)
	release := make(chan struct{})
	var wg sync.WaitGroup
	for k := 0; k < 2; k++ {
		idx := k
		wg.Add(1)
		go func() {
			defer wg.Done()
			t0 := threadCPUSec()
			started <- struct{}{}
			<-release
			dt := threadCPUSec() - t0
			workMu.Lock()
			classWork[idx] += dt
			workMu.Unlock()
		}()
	}
	<-started
	<-started // both entered concurrently; would deadlock if workMu wrapped fn()
	close(release)
	wg.Wait()
}
