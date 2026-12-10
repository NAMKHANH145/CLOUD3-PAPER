package schedsim

import (
	"fmt"
	"math"
	"testing"
)

// Exploratory, not confirmatory: compares the current terminal-ACK realised
// yield rule with a chain-index decision layer on deterministic gate shapes
// plus AckDelay variants. The point is to discover whether a mechanism
// outside class weights has any signal before touching hardware.
func TestChainIndexProbe(t *testing.T) {
	mk := func(mut func(*Config)) Config {
		c := DefaultConfig()
		c.Seed = 7
		c.CCpu = 0.03
		c.RCmd = 0.005
		c.CCtl = 0.001
		if mut != nil {
			mut(&c)
		}
		return c
	}
	type wl struct {
		name string
		cfg  Config
	}
	var workloads []wl
	add := func(name string, mut func(*Config)) {
		workloads = append(workloads, wl{name, mk(mut)})
	}
	add("cpu_near", func(c *Config) { c.RatePerNode = 150; c.BurstNodes = 0; c.QueryEvery = 12; c.EbytesPerEpoch = 4 << 10 })
	add("cpu_burst", func(c *Config) {
		c.RatePerNode = 250
		c.BurstNodes = 2
		c.BurstEpochs = 6
		c.BurstMult = 4
		c.QueryCost = 20 * 158.25e-6
		c.EbytesPerEpoch = 16 << 10
	})
	add("cpu_outage", func(c *Config) {
		c.RatePerNode = 200
		c.BurstNodes = 0
		c.OutageStart = 8
		c.OutageEpochs = 8
		c.OutageRUpFrac = 0.2
		c.EbytesPerEpoch = 16 << 10
	})
	add("cpu_sustained", func(c *Config) { c.RatePerNode = 600; c.BurstNodes = 0; c.QueryEvery = 3; c.EbytesPerEpoch = 24 << 10 })
	for _, tc := range []struct {
		name string
		mut  func(*Config)
	}{
		{"coalesce_near", func(c *Config) {
			c.RatePerNode = 150
			c.BurstNodes = 0
			c.QueryEvery = 12
			c.ELatestFrac = 0.5
			c.EbytesPerEpoch = 2 << 20
		}},
		{"coalesce_burst", func(c *Config) {
			c.RatePerNode = 250
			c.BurstNodes = 2
			c.BurstEpochs = 6
			c.BurstMult = 4
			c.QueryCost = 20 * 158.25e-6
			c.ELatestFrac = 0.5
			c.EbytesPerEpoch = 2 << 20
		}},
		{"coalesce_outage", func(c *Config) {
			c.RatePerNode = 200
			c.BurstNodes = 0
			c.OutageStart = 8
			c.OutageEpochs = 8
			c.OutageRUpFrac = 0.2
			c.ELatestFrac = 0.5
			c.EbytesPerEpoch = 2 << 20
		}},
		{"coalesce_sustained", func(c *Config) {
			c.RatePerNode = 600
			c.BurstNodes = 0
			c.QueryEvery = 3
			c.ELatestFrac = 0.5
			c.EbytesPerEpoch = 2 << 20
		}},
	} {
		add(tc.name, tc.mut)
	}
	for _, d := range []int{2, 4, 8, 12} {
		dd := d
		add(fmt.Sprintf("coalesce_sustained_ack%d", dd), func(c *Config) {
			c.RatePerNode = 600
			c.BurstNodes = 0
			c.QueryEvery = 3
			c.ELatestFrac = 0.5
			c.EbytesPerEpoch = 2 << 20
			c.AckDelay = dd
		})
		add(fmt.Sprintf("cpu_sustained_ack%d", dd), func(c *Config) {
			c.RatePerNode = 600
			c.BurstNodes = 0
			c.QueryEvery = 3
			c.EbytesPerEpoch = 24 << 10
			c.AckDelay = dd
		})
	}
	// Heterogeneous deadlines/rates are included because chain slack has no
	// signal when every job shares a deadline.
	add("het_sustained", func(c *Config) {
		c.RatePerNode = 600
		c.BurstNodes = 0
		c.QueryEvery = 3
		c.EbytesPerEpoch = 24 << 10
		c.NodeRates = []int{100, 400, 800, 1600}
		c.NodeDT = []int{3, 5, 8, 12}
	})
	add("het_coalesce", func(c *Config) {
		c.RatePerNode = 600
		c.BurstNodes = 0
		c.QueryEvery = 3
		c.ELatestFrac = 0.5
		c.EbytesPerEpoch = 2 << 20
		c.NodeRates = []int{100, 400, 800, 1600}
		c.NodeDT = []int{3, 5, 8, 12}
	})

	base := Quota{YieldWeights: true, NoLease: true, NoFloors: true}
	policies := []Policy{
		base,
		ChainIndexQuota{Base: base},
		AckClockQuota{Base: base},
		ChainPriorityQuota{Base: base},
		Quota{EEVDFWeights: true, NoLease: true, NoFloors: true},
		Quota{WF2QWeights: true, NoLease: true, NoFloors: true},
		FairQueue{},
	}
	for _, w := range workloads {
		for _, p := range policies {
			r, err := Run(w.cfg, p)
			if err != nil {
				t.Fatalf("%s/%s: %v", w.name, p.Name(), err)
			}
			if math.IsNaN(r.XTilde) || r.XTilde < 0 || r.XTilde > 1.000001 {
				t.Fatalf("%s/%s: invalid X_tilde %v", w.name, p.Name(), r.XTilde)
			}
			t.Logf("CHAINPROBE %s %s X=%.4f completed=%d dropped=%d qmiss=%d", w.name, p.Name(), r.XTilde, r.Completed, r.NodeDropped, r.PerClass["Q"].Missed)
		}
	}
}
