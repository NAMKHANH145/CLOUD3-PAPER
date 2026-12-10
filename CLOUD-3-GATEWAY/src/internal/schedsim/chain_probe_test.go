package schedsim

import "testing"

// Exploratory simulator probe for the three mechanism candidates. This is
// intentionally not registered as confirmatory evidence: it reports the
// ordering on the existing gate-workload shapes before any hardware port.
func TestChainMechanismProbe(t *testing.T) {
	mk := func(name string, mutate func(*Config)) (string, Config) {
		c := DefaultConfig()
		c.Seed = 7
		c.CCpu = 0.03
		c.RCmd = 0.005
		c.CCtl = 0.001
		if mutate != nil {
			mutate(&c)
		}
		return name, c
	}

	var workloads []struct {
		name string
		cfg  Config
	}
	add := func(name string, mutate func(*Config)) {
		n, c := mk(name, mutate)
		workloads = append(workloads, struct {
			name string
			cfg  Config
		}{n, c})
	}
	add("cpu_near", func(c *Config) {
		c.RatePerNode = 150
		c.BurstNodes = 0
		c.QueryEvery = 12
		c.EbytesPerEpoch = 4 << 10
	})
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
	add("cpu_sustained", func(c *Config) {
		c.RatePerNode = 600
		c.BurstNodes = 0
		c.QueryEvery = 3
		c.EbytesPerEpoch = 24 << 10
	})
	for _, base := range []struct {
		name   string
		mutate func(*Config)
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
		add(base.name, base.mutate)
	}
	// ACK-delay variants: the regime in which downstream credit should matter.
	for _, d := range []int{4, 12} {
		add("cpu_sustained_ackdelay", func(c *Config) {
			c.RatePerNode = 600
			c.BurstNodes = 0
			c.QueryEvery = 3
			c.EbytesPerEpoch = 24 << 10
			c.AckDelay = d
		})
		add("coalesce_sustained_ackdelay", func(c *Config) {
			c.RatePerNode = 600
			c.BurstNodes = 0
			c.QueryEvery = 3
			c.ELatestFrac = 0.5
			c.EbytesPerEpoch = 2 << 20
			c.AckDelay = d
		})
	}

	base := Quota{YieldWeights: true, NoLease: true, NoFloors: true}
	policies := []Policy{
		base,
		ChainIndexQuota{Base: base},
		ChainIndexQuota{Base: base, GateOrdering: true},
		ChainIndexQuota{Base: base, PressureEpochs: 1},
		AckClockQuota{Base: base},
		ChainPriorityQuota{Base: base},
		BulkQuota{Base: base},
		Quota{EEVDFWeights: true, NoLease: true, NoFloors: true},
		Quota{WF2QWeights: true, NoLease: true, NoFloors: true},
		FairQueue{},
	}
	for _, wl := range workloads {
		for _, p := range policies {
			r, err := Run(wl.cfg, p)
			if err != nil {
				t.Fatalf("%s/%s: %v", wl.name, p.Name(), err)
			}
			if r.XTilde < 0 || r.XTilde > 1.000001 {
				t.Fatalf("%s/%s: X_tilde %v outside [0,1]", wl.name, p.Name(), r.XTilde)
			}
			t.Logf("PROBE %s %s X=%.4f completed=%d dropped=%d", wl.name, p.Name(), r.XTilde, r.Completed, r.NodeDropped)
		}
	}
}
