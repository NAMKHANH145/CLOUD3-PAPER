package schedsim

import (
	"errors"
	"fmt"
	"math"
	"strings"
)

// Oracle is an exhaustive, non-causal search over a very small instance.
//
// It is a bound for THIS instance and THIS model only. It knows the future
// arrivals because it enumerates the whole tree, so it must never be presented
// as an implementable policy (§3.7, §9.3).
//
// The search is memoised on the canonical state, and it refuses to run when the
// instance is too large instead of silently degrading into a heuristic.
type Oracle struct {
	MaxStates int
}

// ErrOracleTooLarge is returned when the instance would need more states than
// the configured cap. The caller must shrink the instance, not fake the bound.
var ErrOracleTooLarge = errors.New("schedsim: oracle instance too large; shrink nodes, rates or horizon")

type oracleEntry struct {
	value float64
	dec   Decision
}

type oracleSearch struct {
	cfg   Config
	memo  map[string]oracleEntry
	limit int
	last  int
}

// OracleDemoConfig returns the small, deliberately contended instance used to
// demonstrate the oracle gap. Heterogeneous node rates and an inflated cost
// model make the per-epoch CPU budget bind, so the choice of which node to
// serve is real. It is exported so the CLI and the tests use one instance
// rather than two that happen to look similar but give different answers.
//
// The costs are NOT Jetson measurements. They amplify the real cost model to
// keep the instance tiny enough for exhaustive search.
func OracleDemoConfig() Config {
	cfg := DefaultConfig()
	cfg.Nodes = 2
	cfg.RatePerNode = 3
	cfg.NodeRates = []int{4, 1}
	cfg.BurstNodes = 1
	cfg.BurstMult = 2
	cfg.BurstEpochs = 1
	cfg.Horizon = 2
	cfg.Drain = 1
	cfg.DT = 2
	cfg.DQ = 1
	cfg.QueryEvery = 3
	cfg.EbytesPerEpoch = 0
	cfg.CmdEvery = 0
	cfg.CF = 0.20
	cfg.CM = 0.05
	cfg.QueryCost = 0.30
	cfg.CCpu = 1.0
	cfg.BSample = 10
	cfg.BNode = 64
	cfg.RUp = 200
	cfg.QUpMax = 4096
	cfg.QLedgerMax = 1 << 20
	return cfg
}

// RunOracle enumerates every decision sequence on a small instance and returns
// the best achievable result under the same objective and constraints as the
// policies.
func (o Oracle) RunOracle(cfg Config) (Result, error) {
	if err := cfg.Validate(); err != nil {
		return Result{}, err
	}
	limit := o.MaxStates
	if limit <= 0 {
		limit = 300000
	}
	s := &oracleSearch{
		cfg:   cfg,
		memo:  make(map[string]oracleEntry, 1024),
		limit: limit,
		last:  cfg.Horizon + cfg.Drain,
	}
	st := initialState(cfg)
	if _, err := s.search(st); err != nil {
		return Result{}, err
	}
	// Replay the memoised optimal decisions to produce a Result.
	st = initialState(cfg)
	for st.T < s.last {
		b := BeginEpoch(cfg, st)
		e, ok := s.memo[canon(b)]
		if !ok {
			return Result{}, fmt.Errorf("schedsim: oracle lost the optimal path at epoch %d", st.T)
		}
		st = ApplyEpoch(cfg, b, e.dec)
	}
	return summarize(cfg, "oracle", st), nil
}

func (s *oracleSearch) search(st State) (float64, error) {
	if st.T >= s.last {
		return 0, nil
	}
	b := BeginEpoch(s.cfg, st)
	// BeginEpoch can itself complete a job (an ack arrives) or expire one. That
	// reward belongs to this transition, not to the decision, so it is added
	// before the decision loop and never stored in the memo entry.
	pre := rewardOf(st, b)
	key := canon(b)
	if e, ok := s.memo[key]; ok {
		return pre + e.value, nil
	}
	if len(s.memo) >= s.limit {
		return 0, ErrOracleTooLarge
	}
	decs, err := enumerate(s.cfg, b)
	if err != nil {
		return 0, err
	}
	best := math.Inf(-1)
	var bestDec Decision
	for _, d := range decs {
		next := ApplyEpoch(s.cfg, b, d)
		v, err := s.search(next)
		if err != nil {
			return 0, err
		}
		v += rewardOf(b, next)
		if v > best {
			best, bestDec = v, d
		}
	}
	s.memo[key] = oracleEntry{value: best, dec: bestDec}
	return pre + best, nil
}

// enumerate lists every decision the model allows at this state: any number of
// samples per node, and serve/skip for each pending query. Egress is not part of
// the oracle instance because the harness does not model the twin lane, and
// including it would multiply the branching factor without testing the claim.
func enumerate(cfg Config, st State) ([]Decision, error) {
	// Compute the size before materialising anything: building the product and
	// then checking would allocate gigabytes on a large instance.
	total := 1
	for i := 0; i < cfg.Nodes; i++ {
		total *= st.BacklogSamples(i) + 1
		if total > 20000 {
			return nil, ErrOracleTooLarge
		}
	}
	nq := len(st.JobsByClass(ClassQ))
	if nq > 16 {
		return nil, ErrOracleTooLarge
	}
	total *= 1 << uint(nq)
	if total > 20000 {
		return nil, ErrOracleTooLarge
	}

	xs := [][]int{{}}
	for i := 0; i < cfg.Nodes; i++ {
		avail := st.BacklogSamples(i)
		opts := make([]int, 0, avail+1)
		for x := 0; x <= avail; x++ {
			opts = append(opts, x)
		}
		next := make([][]int, 0, len(xs)*len(opts))
		for _, base := range xs {
			for _, o := range opts {
				row := append(append([]int(nil), base...), o)
				next = append(next, row)
			}
		}
		xs = next
	}
	qopts := [][]int{{}}
	for _, q := range st.JobsByClass(ClassQ) {
		var next [][]int
		for _, base := range qopts {
			next = append(next, append(append([]int(nil), base...), -1))
			next = append(next, append(append([]int(nil), base...), q))
		}
		qopts = next
	}
	out := make([]Decision, 0, total)
	for _, x := range xs {
		for _, q := range qopts {
			d := Decision{
				Quota:    [3]float64{math.Inf(1), math.Inf(1), math.Inf(1)},
				TotalCap: cfg.BOpt(),
				X:        append([]int(nil), x...),
			}
			for _, j := range q {
				if j >= 0 {
					d.ServeQ = append(d.ServeQ, j)
				}
			}
			out = append(out, d)
		}
	}
	return out, nil
}

// rewardOf is the objective increment between two states: utility of jobs that
// reached their success point in this transition (§3.4). A deferred job earns
// nothing, an in-flight job earns nothing, and a lost job earns nothing.
func rewardOf(before, after State) float64 {
	var v float64
	n := len(before.Jobs)
	if len(after.Jobs) < n {
		n = len(after.Jobs)
	}
	for i := 0; i < n; i++ {
		if before.Jobs[i].Outcome != OutcomePending {
			continue
		}
		switch after.Jobs[i].Outcome {
		case OutcomeCommitted, OutcomeAnswered, OutcomeAcked:
			v += before.Jobs[i].Utility
		}
	}
	return v
}

// canon is a canonical string of the state. It must include everything that can
// affect future rewards, or memoisation would merge states that differ.
func canon(st State) string {
	var b strings.Builder
	fmt.Fprintf(&b, "t=%d;L=%d;E=%d;D=%d;", st.T, st.Ledger, st.PendingE, st.NodeDropped)
	for i := range st.Backlog {
		b.WriteString("b")
		for _, c := range st.Backlog[i] {
			fmt.Fprintf(&b, "%d@%d,", c.samples, c.arrival)
		}
		b.WriteString(";")
	}
	for i := range st.Jobs {
		j := &st.Jobs[i]
		fmt.Fprintf(&b, "j%d:%d,%d,%d,%d,%d,%d,%d,%d;",
			i, j.Class, j.Arrival, j.Deadline, j.BytesStored, j.BytesEnqueued,
			j.BytesAcked, j.BytesLost, j.Outcome)
	}
	for _, g := range st.Uplink {
		fmt.Fprintf(&b, "u%d/%d/%d;", g.jobID, g.lane, g.bytes)
	}
	for i, g := range st.InFlight {
		fmt.Fprintf(&b, "f%d/%d/%d@%d;", g.jobID, g.lane, g.bytes, st.AckAt[i])
	}
	fmt.Fprintf(&b, "s%d,%d,%d", st.Starv[0], st.Starv[1], st.Starv[2])
	return b.String()
}

func initialState(cfg Config) State {
	return State{
		Backlog: make([][]chunk, cfg.Nodes),
		Jobs:    make([]Job, 0, 64),
		rng:     newRNG(cfg.Seed),
	}
}
