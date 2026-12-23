package schedsim

import (
	"math"
	"testing"
)

func TestAllocNParityWith3(t *testing.T) {
	cases := []AllocInput{
		{W: [3]float64{0.1, 0.1, 0.1}, POpt: 0.9, TEpoch: 0.5, Weights: [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3}, Eps: 0.02, SMax: 5},
		{W: [3]float64{0.4, 0.4, 0.4}, POpt: 0.9, TEpoch: 0.5, Weights: [3]float64{0.5, 0.2, 0.3}, Eps: 0.02, SMax: 5},
		{W: [3]float64{0.1, 0.5, 0.5}, POpt: 0.9, TEpoch: 0.5, Weights: [3]float64{0.5, 0.2, 0.3}, WUrgent: [3]float64{0.05, 0, 0}, Starv: [3]int{0, 6, 0}, Eps: 0.02, SMax: 5},
		{W: [3]float64{0.4, 0.4, 0.4}, POpt: 0.9, TEpoch: 0.5, Weights: [3]float64{0.5, 0.2, 0.3}, WUrgent: [3]float64{0.3, 0.3, 0.3}, Eps: 0.02, SMax: 5},
	}
	for i, c := range cases {
		r3 := AllocateCPU(c)
		rn := AllocateCPUN(AllocInputN{
			W: c.W[:], WUrgent: c.WUrgent[:], POpt: c.POpt, TEpoch: c.TEpoch,
			Weights: c.Weights[:], Starv: c.Starv[:], Eps: c.Eps, SMax: c.SMax,
		})
		if rn.Infeasible != r3.Infeasible || rn.FloorScaled != r3.FloorScaled {
			t.Fatalf("case %d flags mismatch: got (%v,%v) want (%v,%v)", i, rn.Infeasible, rn.FloorScaled, r3.Infeasible, r3.FloorScaled)
		}
		for k := 0; k < 3; k++ {
			if math.Abs(rn.F[k]-r3.F[k]) > 1e-15 {
				t.Fatalf("case %d F[%d] mismatch: got %.17g want %.17g", i, k, rn.F[k], r3.F[k])
			}
		}
	}
}

func TestWindowedYieldNParityWith3(t *testing.T) {
	prior, wMin, _ := YieldDefaults()
	cases := []YieldInput{
		{Offered: [3]float64{1000, 2000, 500}, Earned: [3]float64{900, 800, 500}, Work: [3]float64{0.2, 0.3, 0.1}, Prior: prior, WMin: wMin, QFloor: 0},
		{Offered: [3]float64{1000, 2000, 500}, Earned: [3]float64{900, 800, 100}, Work: [3]float64{0.2, 0.3, 0.1}, Prior: prior, WMin: wMin, QFloor: 50},
		{Offered: [3]float64{0, 0, 0}, Earned: [3]float64{0, 0, 0}, Work: [3]float64{0, 0, 0}, Prior: prior, WMin: wMin, QFloor: 50},
		{Offered: [3]float64{1000, 2000, 0}, Earned: [3]float64{0, 0, 0}, Work: [3]float64{0, 0, 0}, Prior: prior, WMin: wMin, QFloor: 50},
	}
	for i, c := range cases {
		w3 := WeightsFromWindowedYield(c)
		wn := WeightsFromWindowedYieldN(YieldInputN{
			Offered: c.Offered[:], Earned: c.Earned[:], Work: c.Work[:],
			Prior: c.Prior[:], WMin: c.WMin, QIndex: 2, QFloor: c.QFloor,
		})
		for k := 0; k < 3; k++ {
			if math.Abs(wn[k]-w3[k]) > 1e-15 {
				t.Fatalf("case %d w[%d] mismatch: got %.17g want %.17g", i, k, wn[k], w3[k])
			}
		}
	}
}

func TestK4MultiSinkWeightsAndWaterFill(t *testing.T) {
	prior3, wMin, _ := YieldDefaults()
	prior4 := []float64{prior3[0], prior3[1], prior3[1], prior3[2]}
	// E1 degraded at q=0.40, E2 healthy at q=1.0, identical offered & work
	w := WeightsFromWindowedYieldN(YieldInputN{
		Offered: []float64{1e5, 2e5, 2e5, 1e5},
		Earned:  []float64{1e5, 0.8e5, 2e5, 1e5},
		Work:    []float64{0.15, 0.45, 0.45, 0.15},
		Prior:   prior4, WMin: wMin, QIndex: 3, QFloor: 0,
	})
	if len(w) != 4 {
		t.Fatalf("expected 4 weights, got %d", len(w))
	}
	ratio := w[1] / w[2]
	if math.Abs(ratio-0.40) > 1e-12 {
		t.Fatalf("expected w[E1]/w[E2]=0.40, got %.12f (w=%v)", ratio, w)
	}
	// B2 (attempted utility = offered utility) must treat E1 and E2 equally
	wB2 := WeightsFromAttemptedYieldN(YieldInputN{
		Offered: []float64{1e5, 2e5, 2e5, 1e5},
		Earned:  []float64{1e5, 2e5, 2e5, 1e5},
		Work:    []float64{0.15, 0.45, 0.45, 0.15},
		Prior:   prior4, WMin: wMin, QIndex: 3, QFloor: 0,
	})
	if math.Abs(wB2[1]-wB2[2]) > 1e-15 {
		t.Fatalf("B2 must give equal weight to E1 and E2, got %v", wB2)
	}
	// Golden vectors sanity check
	vecs := GenerateGoldenVectors()
	if len(vecs) < 80 {
		t.Fatalf("expected >= 80 golden vectors, got %d", len(vecs))
	}
	for _, v := range vecs {
		var wsum, fsum float64
		for _, x := range v.Weights {
			wsum += x
		}
		for _, x := range v.F {
			fsum += x
		}
		if math.Abs(wsum-1.0) > 1e-12 {
			t.Fatalf("vector %s weights sum=%.15f", v.Name, wsum)
		}
		if fsum > v.AllocIn.POpt+1e-9 {
			t.Fatalf("vector %s F sum=%.12f > POpt=%.12f", v.Name, fsum, v.AllocIn.POpt)
		}
	}
}
