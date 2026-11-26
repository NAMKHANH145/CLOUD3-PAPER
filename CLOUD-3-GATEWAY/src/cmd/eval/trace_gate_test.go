package main

import (
	"os"
	"testing"

	"cloud3gateway/internal/schedsim"
)

// TestTraceHoldoutGate is the executable form of
// measurements/esp32-trace-20261126/GATE-PREREG.md. It must not be edited
// after the holdout corpus has been run; change the pre-registration instead
// and declare a new experiment.
func TestTraceHoldoutGate(t *testing.T) {
	if os.Getenv("C3_RUN_HISTORICAL_GATES") == "" {
		t.Skip("negative historical gate; see GATE-RESULT.md; set C3_RUN_HISTORICAL_GATES=1 to reproduce")
	}
	dir := os.Getenv("C3_TRACE_DIR")
	if dir == "" {
		dir = "/home/namkhanh/VirtualBox VMs/CLOUD-3/CLOUD-3-GATEWAY/measurements/esp32-trace-20261126"
	}
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	names := []string{"fair_queue", "fair_coalesce", "quota_gap", "quota_gap_coalesce"}
	seeds := []int64{7, 11, 13, 17, 19}

	for _, seed := range seeds {
		for _, wl := range traceWorkloads(seed, dir, "holdout", 8, 0.02) {
			res := map[string]schedsim.Result{}
			for _, name := range names {
				r, err := schedsim.Run(wl.cfg, byName[name])
				if err != nil {
					t.Fatalf("seed=%d %s/%s: %v", seed, wl.name, name, err)
				}
				res[name] = r
			}
			fq, fc, gap, both := res["fair_queue"], res["fair_coalesce"], res["quota_gap"], res["quota_gap_coalesce"]
			t.Logf("seed=%d %s: X̃ fq=%.4f fc=%.4f gap=%.4f both=%.4f; drops %d/%d; coalesced=%d",
				seed, wl.name, fq.XTilde, fc.XTilde, gap.XTilde, both.XTilde,
				fq.NodeDropped, both.NodeDropped, both.PerClass["E"].Coalesced)

			if fc.XTilde < fq.XTilde+0.02 {
				t.Errorf("H1 semantic: seed=%d %s: X̃ %.4f vs fair_queue %.4f", seed, wl.name, fc.XTilde, fq.XTilde)
			}
			if gap.XTilde < fq.XTilde+0.02 {
				t.Errorf("H2 backlog: seed=%d %s: X̃ %.4f vs fair_queue %.4f", seed, wl.name, gap.XTilde, fq.XTilde)
			}
			if both.XTilde < fq.XTilde+0.02 || both.XTilde <= fc.XTilde || both.XTilde <= gap.XTilde {
				t.Errorf("H3 combined: seed=%d %s: X̃ %.4f (fq %.4f, fc %.4f, gap %.4f)",
					seed, wl.name, both.XTilde, fq.XTilde, fc.XTilde, gap.XTilde)
			}
			if both.NodeDropped > fq.NodeDropped {
				t.Errorf("H3 drops: seed=%d %s: %d > %d", seed, wl.name, both.NodeDropped, fq.NodeDropped)
			}
			for _, name := range names {
				r := res[name]
				if name != "fair_queue" && name != "quota_gap" && r.PerClass["E"].Coalesced <= 0 {
					t.Errorf("COALESCED: seed=%d %s/%s = %d", seed, wl.name, name, r.PerClass["E"].Coalesced)
				}
				if len(r.Violations) != 0 {
					t.Errorf("violations: seed=%d %s/%s = %v", seed, wl.name, name, r.Violations)
				}
			}
		}
	}
}
