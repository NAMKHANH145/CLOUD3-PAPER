package schedsim

import (
	"math"
	"testing"
)

func TestAllocateNeverExceedsBudget(t *testing.T) {
	rng := newRNG(11)
	for i := 0; i < 2000; i++ {
		in := AllocInput{
			W: [3]float64{rng.float(0, 20), rng.float(0, 20), rng.float(0, 20)},
			WUrgent: [3]float64{
				rng.float(0, 8), rng.float(0, 8), rng.float(0, 8),
			},
			POpt:    rng.float(0.5, 4),
			TEpoch:  rng.float(0.05, 2),
			Weights: [3]float64{0.2, 0.3, 0.5},
			Starv:   [3]int{0, 0, 0},
			Eps:     0.02,
			SMax:    5,
		}
		// Urgent demand can never exceed total demand.
		for k := 0; k < 3; k++ {
			if in.WUrgent[k] > in.W[k] {
				in.WUrgent[k] = in.W[k]
			}
		}
		out := AllocateCPU(in)
		var sum float64
		for k := 0; k < 3; k++ {
			if out.F[k] < 0 {
				t.Fatalf("negative share %v for input %+v", out.F, in)
			}
			sum += out.F[k]
		}
		if sum > in.POpt+1e-9 {
			t.Fatalf("sum(f)=%.12f exceeds P_opt=%.12f (input %+v)", sum, in.POpt, in)
		}
	}
}

func TestAllocateIsPure(t *testing.T) {
	in := AllocInput{
		W:       [3]float64{3, 1, 2},
		WUrgent: [3]float64{0, 0.5, 1},
		POpt:    4,
		TEpoch:  1,
		Weights: [3]float64{0.3, 0.3, 0.4},
		Starv:   [3]int{0, 7, 0},
		Eps:     0.02,
		SMax:    5,
	}
	a := AllocateCPU(in)
	b := AllocateCPU(in)
	if a != b {
		t.Fatalf("allocate_cpu is not pure: %+v vs %+v", a, b)
	}
}

func TestAllocateFitsDemandWhenNotContended(t *testing.T) {
	in := AllocInput{
		W:       [3]float64{1, 0.5, 0.25},
		WUrgent: [3]float64{0, 0, 0},
		POpt:    4,
		TEpoch:  1,
		Weights: [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3},
		Eps:     0.02,
		SMax:    5,
	}
	out := AllocateCPU(in)
	for k := 0; k < 3; k++ {
		if math.Abs(out.F[k]-in.W[k]/in.TEpoch) > 1e-12 {
			t.Fatalf("class %d: got %.12f want %.12f", k, out.F[k], in.W[k]/in.TEpoch)
		}
	}
	if out.Infeasible {
		t.Fatal("uncontended allocation reported infeasible")
	}
}

func TestAllocateFloorsAreFundedOnlyFromSurplus(t *testing.T) {
	// T has a deadline floor that exceeds its weighted share; E is far below its
	// own floor, so the transfer must come from Q.
	in := AllocInput{
		W:       [3]float64{3, 3, 3},
		WUrgent: [3]float64{2.5, 0, 0},
		POpt:    4,
		TEpoch:  1,
		Weights: [3]float64{0.2, 0.3, 0.5},
		Eps:     0.02,
		SMax:    5,
	}
	out := AllocateCPU(in)
	if out.F[0] < 2.5-1e-9 {
		t.Fatalf("T floor not met: f_T=%.6f want >= 2.5", out.F[0])
	}
	var sum float64
	for k := 0; k < 3; k++ {
		sum += out.F[k]
	}
	if sum > in.POpt+1e-9 {
		t.Fatalf("budget broken while raising floors: %.9f > %.9f", sum, in.POpt)
	}
}

func TestAllocateReportsInfeasibleWhenFloorsExceedBudget(t *testing.T) {
	in := AllocInput{
		W:       [3]float64{5, 5, 5},
		WUrgent: [3]float64{3, 3, 3},
		POpt:    4,
		TEpoch:  1,
		Weights: [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3},
		Eps:     0.02,
		SMax:    5,
	}
	out := AllocateCPU(in)
	if !out.Infeasible || !out.FloorScaled {
		t.Fatalf("expected infeasible+scaled, got %+v", out)
	}
	var sum float64
	for k := 0; k < 3; k++ {
		sum += out.F[k]
	}
	if math.Abs(sum-in.POpt) > 1e-9 {
		t.Fatalf("scaled floors must use the whole budget: sum=%.9f P_opt=%.9f", sum, in.POpt)
	}
}

func TestAllocateStarvationFloor(t *testing.T) {
	in := AllocInput{
		W:       [3]float64{3, 3, 0.001},
		WUrgent: [3]float64{0, 0, 0},
		POpt:    4,
		TEpoch:  1,
		Weights: [3]float64{0.5, 0.49, 0.01},
		Starv:   [3]int{0, 0, 6},
		Eps:     0.02,
		SMax:    5,
	}
	out := AllocateCPU(in)
	if out.F[2] < in.Eps*in.POpt-1e-9 {
		t.Fatalf("starved class did not reach epsilon floor: %.9f < %.9f",
			out.F[2], in.Eps*in.POpt)
	}
	var sum float64
	for k := 0; k < 3; k++ {
		sum += out.F[k]
	}
	if sum > in.POpt+1e-9 {
		t.Fatalf("starvation floor broke the budget: %.9f", sum)
	}
}
