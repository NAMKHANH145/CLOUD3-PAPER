// Command schedsim runs the offline scheduler harness of package schedsim and
// prints machine-readable results.
//
// It is an experiment driver, not a service. It never touches the network, the
// database or the real outbox. Every run records its own configuration and seed
// alongside the numbers, so a result can always be traced back to how it was
// produced.
//
// Usage:
//
//	go run ./cmd/schedsim -policy all -out /tmp/schedsim.json
//	go run ./cmd/schedsim -policy quota -check -seed 7
//	go run ./cmd/schedsim -oracle -out /tmp/oracle.json
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"sort"
	"strings"

	"cloud3gateway/internal/schedsim"
)

type report struct {
	Note      string            `json:"note"`
	Generator string            `json:"generator"`
	Runs      []schedsim.Result `json:"runs"`
	Oracle    *schedsim.Result  `json:"oracle,omitempty"`
}

func main() {
	var (
		policy = flag.String("policy", "all", "policy: fifo|fixed_priority|edf|quota|quota_wc|q1|all")
		out    = flag.String("out", "", "write JSON here (default stdout)")
		seed   = flag.Int64("seed", 1, "seed recorded with the result")
		check  = flag.Bool("check", false, "verify structural invariants after every epoch")
		oracle = flag.Bool("oracle", false, "run the exhaustive oracle on a small instance")
		small  = flag.Bool("small", false, "shrink the instance so the oracle is tractable")
		rate   = flag.Int("rate", 0, "override samples per node per epoch (0 = default)")
		nodes  = flag.Int("nodes", 0, "override node count (0 = default)")
		horiz        = flag.Int("horizon", 0, "override horizon in epochs (0 = default)")
		cpu          = flag.Float64("cpu", 0, "override C_cpu in cores (0 = default)")
		exportGolden = flag.String("export-golden", "", "export 60 deterministic K=3/K=4 golden parity vectors to this JSON path and exit")
	)
	flag.Parse()

	if *exportGolden != "" {
		vecs := schedsim.GenerateGoldenVectors()
		buf, err := json.MarshalIndent(vecs, "", "  ")
		if err != nil {
			fmt.Fprintln(os.Stderr, "schedsim: export-golden:", err)
			os.Exit(1)
		}
		buf = append(buf, '\n')
		if err := os.WriteFile(*exportGolden, buf, 0o644); err != nil {
			fmt.Fprintln(os.Stderr, "schedsim: export-golden:", err)
			os.Exit(1)
		}
		fmt.Fprintf(os.Stderr, "schedsim: exported %d golden vectors to %s\n", len(vecs), *exportGolden)
		return
	}

	cfg := schedsim.DefaultConfig()
	if *small {
		cfg = schedsim.OracleDemoConfig()
	}
	cfg.Seed = *seed
	if *rate > 0 {
		cfg.RatePerNode = *rate
	}
	if *nodes > 0 {
		cfg.Nodes = *nodes
	}
	if *horiz > 0 {
		cfg.Horizon = *horiz
	}
	if *cpu > 0 {
		cfg.CCpu = *cpu
	}

	rep := report{
		Note:      "synthetic workload with a fixed seed; logic and sensitivity only, not field evidence",
		Generator: "internal/schedsim",
	}

	policies, err := selectPolicies(*policy)
	if err != nil {
		fmt.Fprintln(os.Stderr, "schedsim:", err)
		os.Exit(2)
	}
	for _, p := range policies {
		if *check {
			if err := schedsim.CheckRunInvariants(cfg, p); err != nil {
				fmt.Fprintf(os.Stderr, "schedsim: %s: invariant violated: %v\n", p.Name(), err)
				os.Exit(1)
			}
		}
		res, err := schedsim.Run(cfg, p)
		if err != nil {
			fmt.Fprintf(os.Stderr, "schedsim: %s: %v\n", p.Name(), err)
			os.Exit(1)
		}
		rep.Runs = append(rep.Runs, res)
	}

	if *oracle {
		o := schedsim.Oracle{}
		res, err := o.RunOracle(cfg)
		if err != nil {
			fmt.Fprintf(os.Stderr, "schedsim: oracle: %v\n", err)
			os.Exit(1)
		}
		rep.Oracle = &res
	}

	buf, err := json.MarshalIndent(rep, "", "  ")
	if err != nil {
		fmt.Fprintln(os.Stderr, "schedsim:", err)
		os.Exit(1)
	}
	buf = append(buf, '\n')
	if *out == "" {
		os.Stdout.Write(buf)
		return
	}
	if err := os.WriteFile(*out, buf, 0o644); err != nil {
		fmt.Fprintln(os.Stderr, "schedsim:", err)
		os.Exit(1)
	}
	printSummary(rep)
}

func selectPolicies(name string) ([]schedsim.Policy, error) {
	if name == "q1" {
		// Frozen confrontation set of docs/PATH-B/Q1-BASELINES-PREREG.md: every
		// quota variant shares NoLease/NoFloors so only the weight rule differs.
		return []schedsim.Policy{
			schedsim.FairQueue{},
			schedsim.Quota{YieldWeights: true, NoLease: true, NoFloors: true},
			schedsim.Quota{DPPWeights: true, NoLease: true, NoFloors: true},
			schedsim.Quota{WF2QWeights: true, NoLease: true, NoFloors: true},
			schedsim.Quota{EEVDFWeights: true, NoLease: true, NoFloors: true},
			schedsim.WhittleQueue{},
			schedsim.MaxWeight{},
		}, nil
	}
	all := map[string]schedsim.Policy{
		"fifo":           schedsim.FIFO{},
		"fixed_priority": schedsim.FixedPriority{},
		"edf":            schedsim.EDF{},
		"quota":          schedsim.Quota{},
		"quota_wc":       schedsim.Quota{WorkConserving: true},
	}
	if name == "all" {
		var keys []string
		for k := range all {
			keys = append(keys, k)
		}
		sort.Strings(keys)
		out := make([]schedsim.Policy, 0, len(keys))
		for _, k := range keys {
			out = append(out, all[k])
		}
		return out, nil
	}
	p, ok := all[name]
	if !ok {
		return nil, fmt.Errorf("unknown policy %q (have %s)", name, strings.Join([]string{
			"fifo", "fixed_priority", "edf", "quota", "quota_wc", "all"}, "|"))
	}
	return []schedsim.Policy{p}, nil
}

func printSummary(rep report) {
	fmt.Printf("%-16s %12s %10s %10s %8s\n", "policy", "X*", "completed", "violations", "lost")
	for _, r := range rep.Runs {
		lost := r.PerClass["T"].Lost + r.PerClass["E"].Lost
		fmt.Printf("%-16s %12.3f %10d %10d %8d\n", r.Policy, r.X, r.Completed, len(r.Violations), lost)
	}
	if rep.Oracle != nil {
		fmt.Printf("%-16s %12.3f %10d %10d %8d  (non-causal, this instance only)\n",
			"oracle", rep.Oracle.X, rep.Oracle.Completed, len(rep.Oracle.Violations),
			rep.Oracle.PerClass["T"].Lost+rep.Oracle.PerClass["E"].Lost)
	}
}
