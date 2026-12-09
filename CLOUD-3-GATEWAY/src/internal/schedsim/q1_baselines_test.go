package schedsim

import "testing"

// The Q1 confrontation baselines must never alias the proposed policy name:
// a merged name would silently merge them in every CSV (the quota_yield bug).
func TestQ1BaselineNamesDistinct(t *testing.T) {
	policies := []Policy{
		Quota{YieldWeights: true, NoLease: true, NoFloors: true},
		Quota{DPPWeights: true, NoLease: true, NoFloors: true},
		Quota{WF2QWeights: true, NoLease: true, NoFloors: true},
		Quota{EEVDFWeights: true, NoLease: true, NoFloors: true},
		FairQueue{},
		WhittleQueue{},
		MaxWeight{},
	}
	want := []string{"quota_yield", "quota_dpp", "quota_wf2q", "quota_eevdf", "fair_queue", "whittle_queue", "max_weight"}
	seen := map[string]bool{}
	for i, p := range policies {
		if p.Name() != want[i] {
			t.Fatalf("policy %d name = %q, want %q", i, p.Name(), want[i])
		}
		if seen[p.Name()] {
			t.Fatalf("duplicate policy name %q", p.Name())
		}
		seen[p.Name()] = true
	}
}

// Cold-start sanity: with no service history every weight rule must return a
// proper distribution over demanded classes (no NaN, no negative, sum 1).
func TestQ1BaselineColdStartWeights(t *testing.T) {
	cfg := DefaultConfig()
	st := State{}
	demand := [3]float64{1, 1, 1}
	for name, w := range map[string][3]float64{
		"dpp":   dppWeights(cfg, st, demand),
		"wf2q":  wf2qWeights(cfg, st, demand),
		"eevdf": eevdfWeights(cfg, st, demand),
	} {
		var sum float64
		for _, x := range w {
			if x < 0 || x != x {
				t.Fatalf("%s: bad weight %v in %v", name, x, w)
			}
			sum += x
		}
		if sum < 0.999999 || sum > 1.000001 {
			t.Fatalf("%s: weights sum = %v, want 1 (%v)", name, sum, w)
		}
	}
}

// Smoke: each new baseline runs the default instance to completion.
func TestQ1BaselinesRun(t *testing.T) {
	cfg := DefaultConfig()
	for _, p := range []Policy{
		Quota{DPPWeights: true, NoLease: true, NoFloors: true},
		Quota{WF2QWeights: true, NoLease: true, NoFloors: true},
		Quota{EEVDFWeights: true, NoLease: true, NoFloors: true},
	} {
		r, err := Run(cfg, p)
		if err != nil {
			t.Fatalf("%s: %v", p.Name(), err)
		}
		if r.XTilde < 0 || r.XTilde > 1.000001 {
			t.Fatalf("%s: X_tilde = %v outside [0,1]", p.Name(), r.XTilde)
		}
	}
}
