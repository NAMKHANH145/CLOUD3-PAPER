package schedsim

import "testing"

// Exploratory comparison (logged, not asserted beyond sanity): does crediting
// in-flight egress to earned_E separate realised-yield from EEVDF/WF2Q on the
// gate workload shapes (cpuContended + coalesce) where plain yield ties?
func TestYieldInflightGateComparison(t *testing.T) {
	mk := func(seed int64, mutate func(*Config)) Config {
		c := DefaultConfig()
		c.Seed = seed
		c.CCpu = 0.03
		c.RCmd = 0.005
		c.CCtl = 0.001
		if mutate != nil {
			mutate(&c)
		}
		return c
	}
	workloads := map[string]Config{}
	for _, seed := range []int64{7, 8, 9} {
		_ = seed
	}
	near := mk(7, func(c *Config) { c.RatePerNode = 150; c.BurstNodes = 0; c.QueryEvery = 12; c.EbytesPerEpoch = 4 << 10 })
	burst := mk(7, func(c *Config) {
		c.RatePerNode = 250
		c.BurstNodes = 2
		c.BurstEpochs = 6
		c.BurstMult = 4
		c.QueryCost = 20 * 158.25e-6
		c.EbytesPerEpoch = 16 << 10
	})
	outage := mk(7, func(c *Config) {
		c.RatePerNode = 200
		c.BurstNodes = 0
		c.OutageStart = 8
		c.OutageEpochs = 8
		c.OutageRUpFrac = 0.2
		c.EbytesPerEpoch = 16 << 10
	})
	sustained := mk(7, func(c *Config) { c.RatePerNode = 600; c.BurstNodes = 0; c.QueryEvery = 3; c.EbytesPerEpoch = 24 << 10 })
	for name, base := range map[string]Config{"near": near, "burst": burst, "outage": outage, "sustained": sustained} {
		workloads["cpu_"+name] = base
		co := base
		co.ELatestFrac = 0.5
		co.EbytesPerEpoch = 2 << 20
		workloads["coalesce_"+name] = co
	}
	policies := []Policy{
		Quota{YieldWeights: true, NoLease: true, NoFloors: true},
		Quota{YieldInflightWeights: true, NoLease: true, NoFloors: true},
		Quota{MarginalYieldWeights: true, NoLease: true, NoFloors: true},
		Quota{YieldLagWeights: true, NoLease: true, NoFloors: true},
		Quota{YieldAdmWeights: true, NoLease: true, NoFloors: true},
		Quota{YieldCostNormWeights: true, NoLease: true, NoFloors: true},
		Quota{MarginalNormWeights: true, NoLease: true, NoFloors: true},
		Quota{EEVDFWeights: true, NoLease: true, NoFloors: true},
		Quota{WF2QWeights: true, NoLease: true, NoFloors: true},
		FairQueue{},
	}
	for wname, cfg := range workloads {
		for _, p := range policies {
			r, err := Run(cfg, p)
			if err != nil {
				t.Fatalf("%s/%s: %v", wname, p.Name(), err)
			}
			if r.XTilde < 0 || r.XTilde > 1.000001 {
				t.Fatalf("%s/%s: X_tilde %v outside [0,1]", wname, p.Name(), r.XTilde)
			}
			t.Logf("%s %s X=%.4f", wname, p.Name(), r.XTilde)
		}
	}
}
