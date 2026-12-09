package main

import (
	"math"
	"testing"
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
