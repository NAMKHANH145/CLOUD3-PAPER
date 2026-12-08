package schedsim

import "testing"

// The canonical backlog vector must be w_k = lambda_k c_k normalised, sum to one, and
// must not depend on a stage's completion rate (otherwise a starved stage reports a low
// rate and keeps starving).
func TestCanonicalBacklogVector(t *testing.T) {
	got := CanonicalWeights(2.0, 0.004, 0.056, 40.0, 0.0005)
	var sum float64
	for _, v := range got {
		sum += v
	}
	if sum < 0.999 || sum > 1.001 {
		t.Fatalf("weights do not sum to 1: %v (sum %f)", got, sum)
	}
	// d_T = 0.008, d_E = 0.112, d_Q = 0.020: the expensive stage must dominate.
	if got[1] < 0.7 {
		t.Fatalf("egress share should dominate an expensive stage, got %v", got)
	}
	// doubling the ingest rate must move share towards T/E
	next := CanonicalWeights(4.0, 0.004, 0.056, 40.0, 0.0005)
	if next[2] >= got[2] {
		t.Fatalf("query share should fall when T/E work doubles: %v vs %v", next, got)
	}
}

func TestCanonicalWeightsDegenerate(t *testing.T) {
	got := CanonicalWeights(0, 0, 0, 0, 0)
	for _, v := range got {
		if v < 0.333 || v > 0.334 {
			t.Fatalf("degenerate input must fall back to equal shares, got %v", got)
		}
	}
}
