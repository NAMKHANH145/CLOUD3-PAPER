package schedsim

import (
	"math"
	"testing"
)

func TestBaselinesLagClampingAndConservation(t *testing.T) {
	w := []float64{0.10, 0.25, 0.25, 0.40}
	eevdf := NewEEVDFClamp(w, 0.010)
	wf2q := NewWF2QClamp(w, 0.010)
	pOpt, tEp := 0.90, 0.50

	// Run 50 epochs with intermittent idle Q to verify lag stays bounded and Q never collapses.
	for ep := 0; ep < 50; ep++ {
		qDem := 0.20
		if ep%5 == 0 {
			qDem = 0.0
		}
		dem := []float64{0.01, 0.40, 0.40, qDem}
		fe := eevdf.Allocate(dem, pOpt, tEp)
		fw := wf2q.Allocate(dem, pOpt, tEp)
		fp := AllocateFixedPrioN(dem, pOpt, tEp, 0.45)

		for _, f := range [][]float64{fe, fw, fp} {
			sum := 0.0
			for _, v := range f {
				sum += v
			}
			if sum > pOpt+1e-9 {
				t.Fatalf("budget exceeded: sum=%.6f > %.6f", sum, pOpt)
			}
		}
		for k := 0; k < 4; k++ {
			if math.Abs(eevdf.Lag[k]) > 0.010+1e-9 {
				t.Fatalf("EEVDF lag unclamped: lag[%d]=%.6f", k, eevdf.Lag[k])
			}
		}
		if qDem > 0 && fe[3] < 0.30 {
			t.Fatalf("EEVDF starved Q: f_Q=%.4f", fe[3])
		}
		if qDem > 0 && fw[3] < 0.30 {
			t.Fatalf("WF2Q+ starved Q: f_Q=%.4f", fw[3])
		}
	}
}
