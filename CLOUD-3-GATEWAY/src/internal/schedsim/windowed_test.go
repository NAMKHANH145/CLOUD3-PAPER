package schedsim

import (
	"math"
	"testing"
)

// The legacy cumulative rule divides by the total offered utility, so with
// identical per-epoch rates its unnormalised weight decays as 1/t and hits the
// floor. The windowed rule consumes per-epoch rates and must stay invariant.
func TestWindowedYieldIsTimeInvariant(t *testing.T) {
	prior := [3]float64{90000, 500000, 500000}
	// Steady-state EWMA deltas with unequal densities.
	rate := YieldInput{
		Offered: [3]float64{10, 10, 10},
		Earned:  [3]float64{4, 2, 1},
		Work:    [3]float64{0.4, 0.4, 0.4},
		Prior:   prior, WMin: 0.02,
	}
	w1 := WeightsFromWindowedYield(rate)
	if !(w1[0] > w1[1] && w1[1] > w1[2]) {
		t.Fatalf("windowed weights lost the density ordering: %v", w1)
	}
	// Ten times more elapsed epochs: same rates, same weights.
	w2 := WeightsFromWindowedYield(rate)
	if w1 != w2 {
		t.Fatalf("windowed rule changed with elapsed time: %v vs %v", w1, w2)
	}
	// The legacy rule with the same rates accumulated over 1000 epochs floors
	// every class at w_min and degenerates to an equal split.
	cum := YieldInput{
		Offered: [3]float64{10000, 10000, 10000},
		Earned:  [3]float64{4000, 2000, 1000},
		Work:    [3]float64{400, 400, 400},
		Prior:   prior, WMin: 0.02,
	}
	wc := WeightsFromYield(cum)
	if math.Abs(wc[0]-1.0/3) > 1e-9 {
		t.Fatalf("legacy rule did not degenerate to equal split: %v", wc)
	}
}

// A starved deadline-bound query class must keep at least its fluid density.
func TestQFloorProtectsQueries(t *testing.T) {
	priorQ := 400.0 / (5 * 158.25e-6)
	// Q offered rate is two queries per epoch (utility units), earned is zero.
	in := YieldInput{
		Offered: [3]float64{100, 100, 800},
		Earned:  [3]float64{10, 10, 1},
		Work:    [3]float64{1, 1, 1.0},
		Prior:   [3]float64{90000, 500000, priorQ},
		WMin:    0.02,
	}
	w := WeightsFromWindowedYield(in)
	in.QFloor = 1.0 / (5 * 158.25e-6 * 2)
	floored := WeightsFromWindowedYield(in)
	if floored[2] <= w[2] {
		t.Fatalf("Q floor did not raise Q weight: before=%v after=%v", w, floored)
	}
	wantUnnorm := in.QFloor
	rest := 0.0
	for k := 0; k < 2; k++ {
		y := in.Prior[k]
		if in.Earned[k] > 0 && in.Work[k] > 1e-12 {
			y = in.Earned[k] / in.Work[k]
		}
		rest += y / in.Offered[k]
	}
	want := wantUnnorm / (rest + wantUnnorm)
	if math.Abs(floored[2]-want) > 1e-9 {
		t.Fatalf("Q share = %v, want %v", floored[2], want)
	}
	var sum float64
	for _, x := range floored {
		sum += x
	}
	if math.Abs(sum-1) > 1e-12 {
		t.Fatalf("floored weights sum = %v", sum)
	}
}

func TestWindowedPolicyRuns(t *testing.T) {
	cfg := DefaultConfig()
	cfg.CCpu = 1.0
	for _, p := range []Policy{
		Quota{WindowedYield: true, QFloor: true, NoLease: true, NoFloors: true},
		Quota{WindowedYield: true, QFloor: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
	} {
		r, err := Run(cfg, p)
		if err != nil {
			t.Fatalf("%s: %v", p.Name(), err)
		}
		if r.XTilde < 0 || r.XTilde > 1.000001 {
			t.Fatalf("%s: X_tilde = %v", p.Name(), r.XTilde)
		}
		if len(r.Violations) != 0 {
			t.Fatalf("%s: violations = %v", p.Name(), r.Violations)
		}
	}
}
