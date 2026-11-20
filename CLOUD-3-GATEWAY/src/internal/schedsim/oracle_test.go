package schedsim

import (
	"errors"
	"testing"
)

func TestOracleBeatsEveryPolicyOnItsInstance(t *testing.T) {
	cfg := OracleDemoConfig()
	res, err := Oracle{MaxStates: 200000}.RunOracle(cfg)
	if err != nil {
		t.Fatalf("oracle: %v", err)
	}
	for _, p := range allPolicies() {
		got, err := Run(cfg, p)
		if err != nil {
			t.Fatalf("%s: %v", p.Name(), err)
		}
		if res.X < got.X-1e-9 {
			t.Fatalf("oracle %.6f < %s %.6f: exhaustive search must be an upper bound",
				res.X, p.Name(), got.X)
		}
		t.Logf("%-15s X*=%.3f", p.Name(), got.X)
	}
	t.Logf("%-15s X*=%.3f", "oracle", res.X)
}

func TestOracleIsDeterministic(t *testing.T) {
	cfg := OracleDemoConfig()
	a, err := Oracle{MaxStates: 200000}.RunOracle(cfg)
	if err != nil {
		t.Fatal(err)
	}
	b, err := Oracle{MaxStates: 200000}.RunOracle(cfg)
	if err != nil {
		t.Fatal(err)
	}
	if a.X != b.X || a.Completed != b.Completed {
		t.Fatalf("oracle is not deterministic: %v vs %v", a, b)
	}
}

func TestOracleRefusesOversizedInstance(t *testing.T) {
	cfg := DefaultConfig()
	cfg.Horizon = 10
	_, err := Oracle{MaxStates: 1}.RunOracle(cfg)
	if !errors.Is(err, ErrOracleTooLarge) {
		t.Fatalf("expected ErrOracleTooLarge, got %v", err)
	}
}

func TestOracleUsesSameObjectiveAndHorizon(t *testing.T) {
	cfg := OracleDemoConfig()
	res, err := Oracle{MaxStates: 200000}.RunOracle(cfg)
	if err != nil {
		t.Fatal(err)
	}
	if res.Config.Horizon != cfg.Horizon || res.Config.Drain != cfg.Drain {
		t.Fatal("oracle result does not carry the same horizon and drain")
	}
	// X* must equal the sum of per-class utility of jobs at their success point.
	var sum float64
	for _, v := range res.PerClass {
		sum += v.Utility
	}
	if !almostEqual(sum, res.X, 1e-9) {
		t.Fatalf("oracle X*=%.6f but per-class utilities sum to %.6f", res.X, sum)
	}
}
