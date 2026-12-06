package schedsim

import (
	"math"
	"testing"
)

func TestWhittleIndexTableFinite(t *testing.T) {
	tab := whittleIndexTable(0.8, 1.0/8, 1.0, 0.1, 4)
	if !math.IsInf(tab[0], -1) {
		t.Fatalf("state zero index = %v, want -Inf", tab[0])
	}
	for q := 1; q <= whittleQMax; q++ {
		if math.IsNaN(tab[q]) || math.IsInf(tab[q], 0) {
			t.Fatalf("state %d index = %v", q, tab[q])
		}
	}
	for q := 2; q <= whittleQMax; q++ {
		if tab[q]+1e-9 < tab[q-1] {
			t.Fatalf("index not monotone at %d: %v then %v", q, tab[q-1], tab[q])
		}
	}
}

func TestWhittleQueueRun(t *testing.T) {
	cfg := DefaultConfig()
	cfg.Nodes = 2
	cfg.RatePerNode = 50
	cfg.Horizon = 8
	cfg.Drain = 2
	cfg.EbytesPerEpoch = 1 << 10
	r, err := Run(cfg, WhittleQueue{})
	if err != nil {
		t.Fatal(err)
	}
	if r.XTilde < 0 || r.XTilde > 1.0001 {
		t.Fatalf("X = %v outside [0,1]", r.XTilde)
	}
}
