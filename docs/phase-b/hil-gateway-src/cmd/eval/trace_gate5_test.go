package main

import (
	"testing"

	"cloud3gateway/internal/schedsim"
)

// TestPerturbationGate is the executable form of
// measurements/coalesce-multiseed-20261126/GATE5-PREREG.md. It is the current
// acceptance gate; the trace holdout tests are historical negative experiments.
func TestPerturbationGate(t *testing.T) {
	byName := map[string]schedsim.Policy{}
	for _, p := range policies() {
		byName[p.Name()] = p
	}
	targets := []string{"fair_coalesce", "quota_gapdrop", "quota_gapdrop_coalesce"}
	wins := map[string]int{}
	total := 0
	for _, rm := range []float64{0.75, 1, 1.25} {
		for _, em := range []float64{0.5, 1, 2} {
			for _, wl := range coalesceWorkloads(7) {
				cfg := wl.cfg
				cfg.RatePerNode = int(float64(cfg.RatePerNode) * rm)
				cfg.EbytesPerEpoch = int64(float64(cfg.EbytesPerEpoch) * em)
				fq, err := schedsim.Run(cfg, byName["fair_queue"])
				if err != nil {
					t.Fatal(err)
				}
				total++
				for _, name := range targets {
					r, err := schedsim.Run(cfg, byName[name])
					if err != nil {
						t.Fatal(err)
					}
					if r.XTilde > fq.XTilde {
						wins[name]++
					}
					if len(r.Violations) != 0 {
						t.Errorf("violations: %s rate=%v ebytes=%v: %v", name, rm, em, r.Violations)
					}
				}
			}
		}
	}
	t.Logf("instances=%d wins=%v", total, wins)
	for _, name := range targets {
		if wins[name] != total {
			t.Errorf("G5: %s wins %d/%d, expected %d/%d", name, wins[name], total, total, total)
		}
	}
}
