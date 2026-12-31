package schedsim

import (
	"encoding/json"
	"math"
	"os"
	"testing"
)

func TestDeadSinkFromStartDropsToWMin(t *testing.T) {
	prior3, wMin, _ := YieldDefaults()
	// K=3: E is dead from t=0 (Earned=0, Work=0.25 > 0).
	w := WeightsFromWindowedYield(YieldInput{
		Offered: [3]float64{1000, 1000, 1000},
		Earned:  [3]float64{1000, 0, 1000},
		Work:    [3]float64{0.1, 0.25, 0.1},
		Prior:   prior3,
		WMin:    wMin,
	})
	// Raw w[0]=10, w[1]=wMin=0.02, w[2]=10 -> normalized w[1] = 0.02/20.02
	wantE := wMin / (10.0 + wMin + 10.0)
	if math.Abs(w[1]-wantE) > 1e-12 {
		t.Fatalf("K=3 dead sink weight = %.15g, want %.15g (must drop to WMin, not Prior)", w[1], wantE)
	}

	// K=4: E1 dead from t=0, E2 healthy.
	prior4 := []float64{prior3[0], prior3[1], prior3[1], prior3[2]}
	w4 := WeightsFromWindowedYieldN(YieldInputN{
		Offered: []float64{1000, 1000, 1000, 1000},
		Earned:  []float64{1000, 0, 1000, 1000},
		Work:    []float64{0.1, 0.25, 0.1, 0.1},
		Prior:   prior4,
		WMin:    wMin,
		QIndex:  3,
	})
	wantE1 := wMin / (30.0 + wMin)
	if math.Abs(w4[1]-wantE1) > 1e-12 {
		t.Fatalf("K=4 dead sink weight = %.15g, want %.15g", w4[1], wantE1)
	}

	// Cold start (Work == 0) MUST still fall back to Prior.
	wCold := WeightsFromWindowedYieldN(YieldInputN{
		Offered: []float64{1000, 1000, 1000, 1000},
		Earned:  []float64{0, 0, 0, 0},
		Work:    []float64{0, 0, 0, 0},
		Prior:   prior4,
		WMin:    wMin,
		QIndex:  3,
	})
	if wCold[1] <= wantE1*5 {
		t.Fatalf("K=4 cold-start (Work=0) weight unexpectedly low: %.15g", wCold[1])
	}
}

func TestBiasCorrectEWMA(t *testing.T) {
	const trueRate = 20.0
	for _, gamma := range []float64{0.125, 0.025} {
		ew := 0.0
		for epoch := 1; epoch <= 40; epoch++ {
			ew = (1.0-gamma)*ew + gamma*trueRate
			corr := BiasCorrectEWMA(ew, gamma, epoch)
			if math.Abs(corr-trueRate) > 1e-11 {
				t.Fatalf("gamma=%.3f epoch=%d: bias-corrected=%.15g, want %.15g", gamma, epoch, corr, trueRate)
			}
		}
	}
}

func TestExportExpandedGoldenVectors(t *testing.T) {
	vecs := GenerateGoldenVectors()
	if len(vecs) < 80 {
		t.Fatalf("expected >= 80 golden vectors, got %d", len(vecs))
	}
	if os.Getenv("EXPORT_GOLDEN") == "1" {
		b, err := json.MarshalIndent(vecs, "", "  ")
		if err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile("/home/namkhanh/VirtualBox VMs/CLOUD-3/validation/batsim/golden_vectors.json", b, 0644); err != nil {
			t.Fatal(err)
		}
	}
}

func TestDimensionlessRelMinScaleInvariance(t *testing.T) {
	baseOff := []float64{100, 100, 100, 100}
	baseEarn := []float64{100, 0, 100, 100} // E1 dead -> hits RelMin floor
	baseWork := []float64{0.05, 0.20, 0.20, 0.15}
	basePrior := []float64{2000, 500, 500, 666.7}

	ref := WeightsFromWindowedYieldN(YieldInputN{
		Offered: baseOff, Earned: baseEarn, Work: baseWork,
		Prior: basePrior, RelMin: 0.01, QIndex: 3, QFloor: 0.0,
	})
	if ref[1] <= 0.005 || ref[1] >= 0.02 {
		t.Fatalf("expected dead sink near rel_min=0.01, got %.6f", ref[1])
	}
	// Scale T_epoch in {0.5, 1.0, 2.0} (250/500/1000ms) and CPU speed in {0.5, 1.0, 2.0}
	for _, tScale := range []float64{0.5, 1.0, 2.0} {
		for _, cpuScale := range []float64{0.5, 1.0, 2.0} {
			off := make([]float64, 4)
			earn := make([]float64, 4)
			work := make([]float64, 4)
			for i := range off {
				off[i] = baseOff[i] * tScale
				earn[i] = baseEarn[i] * tScale
				work[i] = baseWork[i] * tScale / cpuScale
			}
			got := WeightsFromWindowedYieldN(YieldInputN{
				Offered: off, Earned: earn, Work: work,
				Prior: basePrior, RelMin: 0.01, QIndex: 3, QFloor: 0.0,
			})
			for i := range ref {
				if math.Abs(got[i]-ref[i]) > 1e-14 {
					t.Fatalf("scale invariance failed (tScale=%.1f cpuScale=%.1f idx=%d): got %.16f vs %.16f", tScale, cpuScale, i, got[i], ref[i])
				}
			}
		}
	}
}

func TestSLAQGuardInvariants(t *testing.T) {
	// (i) When eta_Q <= theta, m_Q stays at 1.0 (exact reduction to EFF).
	m := 1.0
	for i := 0; i < 10; i++ {
		m = UpdateSLAQGuard(m, 99, 1, 0.02, 4.0, 1.15, 0.96, 8.0)
		if m != 1.0 {
			t.Fatalf("expected m_Q=1.0 when eta_Q<=theta, got %.12f", m)
		}
	}
	// (ii) When eta_Q > theta, m_Q increases monotonically up to mMax.
	prev := m
	for i := 0; i < 20; i++ {
		m = UpdateSLAQGuard(m, 80, 20, 0.02, 4.0, 1.15, 0.96, 8.0)
		if m < prev || m > 8.0 {
			t.Fatalf("invalid monotone rise: prev=%.12f got=%.12f", prev, m)
		}
		prev = m
	}
	if math.Abs(m-8.0) > 1e-12 {
		t.Fatalf("expected m_Q to saturate at mMax=8.0, got %.12f", m)
	}
	// (iii) Decays cleanly back to 1.0 once SLA is restored.
	for i := 0; i < 100; i++ {
		m = UpdateSLAQGuard(m, 100, 0, 0.02, 4.0, 1.15, 0.96, 8.0)
	}
	if m != 1.0 {
		t.Fatalf("expected m_Q to decay to 1.0, got %.12f", m)
	}
}
