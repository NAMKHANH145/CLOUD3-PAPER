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
