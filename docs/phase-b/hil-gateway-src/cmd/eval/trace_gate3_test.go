package main

import (
	"os"
	"testing"

	"cloud3gateway/internal/schedsim"
)

// TestTraceHoldout3Gate is the executable form of corpus3/GATE3-PREREG.md.
// escale=8 and WMin=0.02 are frozen; do not edit thresholds after the run.
func TestTraceHoldout3Gate(t *testing.T) {
	if os.Getenv("C3_RUN_HISTORICAL_GATES") == "" {
		t.Skip("negative historical gate; see corpus3 result; set C3_RUN_HISTORICAL_GATES=1 to reproduce")
	}
	dir := os.Getenv("C3_TRACE_DIR")
	if dir == "" {
		dir = "/home/namkhanh/VirtualBox VMs/CLOUD-3/CLOUD-3-GATEWAY/measurements/esp32-trace-20261126-corpus3"
	}
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	names := []string{"fair_queue", "fair_coalesce", "quota_gap", "quota_gap_coalesce", "quota_gapdrop", "quota_gapdrop_coalesce"}
	seeds := []int64{7, 11, 13, 17, 19}

	for _, seed := range seeds {
		for _, wl := range traceWorkloadsV2(seed, dir, "holdout3", 8, 0.02, 8) {
			res := map[string]schedsim.Result{}
			for _, name := range names {
				r, err := schedsim.Run(wl.cfg, byName[name])
				if err != nil {
					t.Fatalf("seed=%d %s/%s: %v", seed, wl.name, name, err)
				}
				res[name] = r
			}
			fq, fc := res["fair_queue"], res["fair_coalesce"]
			gd, gdc := res["quota_gapdrop"], res["quota_gapdrop_coalesce"]
			t.Logf("seed=%d %s: X̃ fq=%.4f fc=%.4f gapdrop=%.4f both=%.4f; drops %d/%d; coalesced=%d",
				seed, wl.name, fq.XTilde, fc.XTilde, gd.XTilde, gdc.XTilde,
				fq.NodeDropped, gdc.NodeDropped, gdc.PerClass["E"].Coalesced)

			if fc.XTilde < fq.XTilde+0.02 {
				t.Errorf("H1 semantic: seed=%d %s: %.4f vs %.4f", seed, wl.name, fc.XTilde, fq.XTilde)
			}
			if gd.XTilde < fq.XTilde+0.02 {
				t.Errorf("H2 backlog: seed=%d %s: %.4f vs %.4f", seed, wl.name, gd.XTilde, fq.XTilde)
			}
			if gdc.XTilde < fq.XTilde+0.02 || gdc.XTilde <= fc.XTilde || gdc.XTilde <= gd.XTilde {
				t.Errorf("H3 combined: seed=%d %s: %.4f (fq %.4f, fc %.4f, gd %.4f)",
					seed, wl.name, gdc.XTilde, fq.XTilde, fc.XTilde, gd.XTilde)
			}
			if gdc.NodeDropped > fq.NodeDropped {
				t.Errorf("H3 drops: seed=%d %s: %d > %d", seed, wl.name, gdc.NodeDropped, fq.NodeDropped)
			}
			for _, name := range names {
				r := res[name]
				if name != "fair_queue" && name != "quota_gap" && name != "quota_gapdrop" && r.PerClass["E"].Coalesced <= 0 {
					t.Errorf("COALESCED: seed=%d %s/%s = %d", seed, wl.name, name, r.PerClass["E"].Coalesced)
				}
				if len(r.Violations) != 0 {
					t.Errorf("violations: seed=%d %s/%s = %v", seed, wl.name, name, r.Violations)
				}
			}
		}
	}
}
