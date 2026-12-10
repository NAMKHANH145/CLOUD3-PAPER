package schedsim

import (
	"fmt"
	"testing"
)

// Exploratory MPC probe. It is separated from the chain probe so a failure
// here does not contaminate the registered q1 comparisons.
func TestMPCProbe(t *testing.T) {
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
	add := func(name string, mut func(*Config)) { workloads = append(workloads, wl{name, mk(mut)}) }
	add("cpu_sustained", func(c *Config) { c.RatePerNode = 600; c.BurstNodes = 0; c.QueryEvery = 3; c.EbytesPerEpoch = 24 << 10 })
	add("coalesce_sustained", func(c *Config) {
		c.RatePerNode = 600
		c.BurstNodes = 0
		c.QueryEvery = 3
		c.ELatestFrac = 0.5
		c.EbytesPerEpoch = 2 << 20
	})
	for _, d := range []int{2, 4, 8} {
		dd := d
		add(fmt.Sprintf("coalesce_ack%d", dd), func(c *Config) {
			c.RatePerNode = 600
			c.BurstNodes = 0
			c.QueryEvery = 3
			c.ELatestFrac = 0.5
			c.EbytesPerEpoch = 2 << 20
			c.AckDelay = dd
		})
		add(fmt.Sprintf("cpu_ack%d", dd), func(c *Config) {
			c.RatePerNode = 600
			c.BurstNodes = 0
			c.QueryEvery = 3
			c.EbytesPerEpoch = 24 << 10
			c.AckDelay = dd
		})
	}
	add("het_coalesce", func(c *Config) {
		c.RatePerNode = 600
		c.BurstNodes = 0
		c.QueryEvery = 3
		c.ELatestFrac = 0.5
		c.EbytesPerEpoch = 2 << 20
		c.NodeRates = []int{100, 400, 800, 1600}
		c.NodeDT = []int{3, 5, 8, 12}
	})
	add("het_sustained", func(c *Config) {
		c.RatePerNode = 600
		c.BurstNodes = 0
		c.QueryEvery = 3
		c.EbytesPerEpoch = 24 << 10
		c.NodeRates = []int{100, 400, 800, 1600}
		c.NodeDT = []int{3, 5, 8, 12}
	})

	base := Quota{YieldWeights: true, NoLease: true, NoFloors: true}
	policies := []Policy{
		base,
		MPCQuota{Base: base, HorizonMPC: 1},
		MPCQuota{Base: base, HorizonMPC: 3},
		MPCQuota{Base: base, HorizonMPC: 5},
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
			if r.XTilde < 0 || r.XTilde > 1.000001 {
				t.Fatalf("%s/%s: invalid X_tilde %v", w.name, p.Name(), r.XTilde)
			}
			t.Logf("MPCPROBE %s %s X=%.4f completed=%d dropped=%d", w.name, p.Name(), r.XTilde, r.Completed, r.NodeDropped)
		}
	}
}
