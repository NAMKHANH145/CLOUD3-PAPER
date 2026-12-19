// Command eval runs the simulator baselines over the registered workloads and
// sweeps offered load to the point where the system saturates. Everything here
// is M1 (algorithm check on synthetic instances): not field evidence, not M5.
package main

import (
	"encoding/csv"
	"flag"
	"fmt"
	"math/rand"
	"os"
	"path/filepath"
	"strconv"
	"strings"

	"cloud3gateway/internal/schedsim"
)

type workload struct {
	name string
	cfg  schedsim.Config
}

func workloads(seed int64) []workload {
	near := schedsim.DefaultConfig()
	near.Seed = seed
	near.RatePerNode = 150
	near.BurstNodes = 0
	near.QueryEvery = 12
	near.EbytesPerEpoch = 4 << 10

	burst := schedsim.DefaultConfig()
	burst.Seed = seed
	burst.RatePerNode = 250
	burst.BurstNodes = 2
	burst.BurstEpochs = 6
	burst.BurstMult = 4
	burst.QueryCost = 20 * 158.25e-6 // expensive query during the burst
	burst.EbytesPerEpoch = 16 << 10

	outage := schedsim.DefaultConfig()
	outage.Seed = seed
	outage.RatePerNode = 200
	outage.BurstNodes = 0
	outage.OutageStart = 8
	outage.OutageEpochs = 8
	outage.OutageRUpFrac = 0.2
	outage.EbytesPerEpoch = 16 << 10

	sustained := schedsim.DefaultConfig()
	sustained.Seed = seed
	sustained.RatePerNode = 600
	sustained.BurstNodes = 0
	sustained.QueryEvery = 3
	sustained.EbytesPerEpoch = 24 << 10

	return []workload{
		{"near_budget", near}, {"burst", burst},
		{"outage", outage}, {"sustained_overload", sustained},
	}
}

// cpuContended reproduces the four workloads with a CPU budget in the same
// regime as the real gateway: peak demand is ~1.5× P_opt. Without this, every
// policy ties trivially because only ~1% of the 4-core budget is used.
func cpuContended(seed int64) []workload {
	ws := workloads(seed)
	for i := range ws {
		ws[i].cfg.CCpu = 0.03
		ws[i].cfg.RCmd = 0.005
		ws[i].cfg.CCtl = 0.001
		ws[i].name = "cpu_" + ws[i].name
	}
	return ws
}

// heterogeneous is the regime registered in §9.15: four nodes with different
// rates and deadlines, CPU-limited. This is where §6.4 says per-node batching
// and leases can matter; the homogeneous regime already hit a hard ceiling.
func heterogeneous(seed int64) []workload {
	ws := workloads(seed)
	for i := range ws {
		ws[i].cfg.CCpu = 0.03
		ws[i].cfg.RCmd = 0.005
		ws[i].cfg.CCtl = 0.001
		ws[i].cfg.NodeRates = []int{100, 400, 800, 1600}
		ws[i].cfg.NodeDT = []int{4, 8, 12, 16}
		ws[i].cfg.BurstNodes = 0
		ws[i].name = "het_" + ws[i].name
	}
	return ws
}

// esp32NodeConfig uses ONLY numbers measured on the ESP32-S3 by the node
// firmware (params/measured.json -> params/simulated.json): 100 Hz, 4000-sample
// SRAM buffer, beta_max 100, 24-byte sample. Jetson cost constants stay as-is.
func esp32NodeConfig(seed int64) []workload {
	ws := workloads(seed)
	for i := range ws {
		ws[i].cfg.Seed = seed
		ws[i].cfg.RatePerNode = 100
		ws[i].cfg.BNode = 4000
		ws[i].cfg.BetaMax = 100
		ws[i].cfg.BSample = 24
		ws[i].cfg.BurstNodes = 0
		ws[i].name = "esp32_" + ws[i].name
	}
	return ws
}

func esp32CPUContended(seed int64) []workload {
	ws := esp32NodeConfig(seed)
	for i := range ws {
		ws[i].cfg.CCpu = 0.012
		ws[i].cfg.RCmd = 0.001
		ws[i].cfg.CCtl = 0.001
		ws[i].cfg.Nodes = 8
		ws[i].name = "esp32cpu_" + ws[i].name[6:]
	}
	return ws
}

// realNodeConfig uses parameters measured on the actual ESP32-S3 run:
// 71.89 samples/s, beta=10, 381 B/batch -> 38 B/sample, 4000-sample buffer.
func realNodeConfig(seed int64, nodes int) []workload {
	ws := workloads(seed)
	for i := range ws {
		ws[i].cfg.Seed = seed
		ws[i].cfg.Nodes = nodes
		ws[i].cfg.RatePerNode = 72
		ws[i].cfg.BetaMax = 10
		ws[i].cfg.BSample = 38
		ws[i].cfg.BNode = 4000
		ws[i].cfg.BurstNodes = 0
		ws[i].name = "realnode" + strconv.Itoa(nodes) + "_" + ws[i].name
	}
	return ws
}

func realNodeFastCPU(seed int64) []workload {
	ws := realNodeConfig(seed, 8)
	for i := range ws {
		ws[i].cfg.RatePerNode = 537
		ws[i].cfg.BetaMax = 100
		ws[i].cfg.BSample = 9
		ws[i].cfg.CCpu = 0.03
		ws[i].cfg.RCmd = 0.005
		ws[i].cfg.CCtl = 0.001
		ws[i].name = "fastcpu_" + ws[i].name
	}
	return ws
}

func coalesceWorkloads(seed int64) []workload {
	ws := cpuContended(seed)
	for i := range ws {
		ws[i].cfg.ELatestFrac = 0.5
		ws[i].cfg.EbytesPerEpoch = 2 << 20 // E-dominant: ~0.084 core.s/epoch
		ws[i].name = "coalesce_" + ws[i].name
	}
	return ws
}

// hwlikeWorkloads is the contamination-controlled mirror of the deployed
// pipeline (EVIDENCE S15.1 ablation): E load is endogenous (generated only
// by T completions, EbytesPerEpoch=0), egress cost is fixed-dominated
// (CEF 8ms, CEM=0, matching measured gzip+HMAC per-batch cost), and ACK
// feedback is delayed (AckDelay=4 epochs). Everything else follows
// cpuContended. Added after the sim-vs-hardware gap audit; the frozen
// q1/coalesce modes above are unchanged.
func hwlikeWorkloads(seed int64) []workload {
	ws := cpuContended(seed)
	for i := range ws {
		ws[i].cfg.EbytesPerEpoch = 0
		ws[i].cfg.CEF = 0.008
		ws[i].cfg.CEM = 0
		ws[i].cfg.AckDelay = 4
		ws[i].name = "hwlike_" + ws[i].name
	}
	return ws
}

// traceParams are measured on the real ESP32-S3 (measurements/esp32-trace-20261126).
// dtMS includes serial logging and MQTT reconnect overhead, so RatePerNode is a
// conservative offered rate, not the configured sample generator rate.
type traceParams struct {
	name  string
	beta  int
	bytes float64
	dtMS  float64
}

func loadTraceParams(dir, split string) []traceParams {
	f, err := os.Open(filepath.Join(dir, "esp32-trace-summary.csv"))
	if err != nil {
		fmt.Fprintf(os.Stderr, "load trace params: %v\n", err)
		os.Exit(1)
	}
	defer f.Close()
	rows, err := csv.NewReader(f).ReadAll()
	if err != nil {
		fmt.Fprintf(os.Stderr, "parse trace params: %v\n", err)
		os.Exit(1)
	}
	var out []traceParams
	for _, row := range rows[1:] {
		calibration := strings.Contains(row[0], "rate100-int100") ||
			strings.Contains(row[0], "rate200-int50") ||
			strings.Contains(row[0], "rate500-int100")
		// holdout2/holdout3 are fresh corpora: every trace there is held out.
		if split != "holdout2" && split != "holdout3" && (split == "calibration") != calibration {
			continue
		}
		beta, _ := strconv.Atoi(row[2])
		bytes, _ := strconv.ParseFloat(row[4], 64)
		dt, _ := strconv.ParseFloat(row[11], 64)
		if beta > 0 && bytes > 0 && dt > 0 {
			out = append(out, traceParams{name: row[0], beta: beta, bytes: bytes, dtMS: dt})
		}
	}
	if len(out) == 0 {
		fmt.Fprintf(os.Stderr, "no trace params for split %s in %s\n", split, dir)
		os.Exit(1)
	}
	return out
}

// traceWorkloads turns one measured node profile into a CPU-limited,
// E-dominant workload. BSample is derived from the real JSON wire size.
func traceWorkloads(seed int64, dir, split string, nodes int, wmin float64) []workload {
	var ws []workload
	for _, p := range loadTraceParams(dir, split) {
		cfg := schedsim.DefaultConfig()
		cfg.Seed = seed
		cfg.Nodes = nodes
		cfg.RatePerNode = int(float64(p.beta) * 1000.0 / p.dtMS)
		cfg.BetaMax = p.beta
		cfg.BSample = int64(p.bytes / float64(p.beta))
		cfg.BNode = 4000
		cfg.BurstNodes = 0
		cfg.CCpu = 0.03
		cfg.RCmd = 0.005
		cfg.CCtl = 0.001
		cfg.WMin = wmin
		cfg.ELatestFrac = 0.5
		cfg.EbytesPerEpoch = 2 << 20
		cfg.QueryEvery = 12
		ws = append(ws, workload{name: split + "_" + p.name, cfg: cfg})
	}
	return ws
}

// traceWorkloadsV2 derives E traffic from the measured node traffic instead of
// the synthetic 2 MiB/epoch used by the coalesce suite. One epoch is 1 s, so
// escale=1 means egress carries exactly what the nodes produced; >1 accounts
// for re-encoding and ACK metadata observed on the real path.
func traceWorkloadsV2(seed int64, dir, split string, nodes int, wmin, escale float64) []workload {
	var ws []workload
	for _, p := range loadTraceParams(dir, split) {
		cfg := schedsim.DefaultConfig()
		rate := int(float64(p.beta) * 1000.0 / p.dtMS)
		bsample := int64(p.bytes / float64(p.beta))
		cfg.Seed = seed
		cfg.Nodes = nodes
		cfg.RatePerNode = rate
		cfg.BetaMax = p.beta
		cfg.BSample = bsample
		cfg.BNode = 4000
		cfg.BurstNodes = 0
		cfg.CCpu = 0.03
		cfg.RCmd = 0.005
		cfg.CCtl = 0.001
		cfg.WMin = wmin
		cfg.ELatestFrac = 0.5
		cfg.EbytesPerEpoch = int64(float64(nodes*rate*int(bsample)) * escale)
		cfg.QueryEvery = 12
		ws = append(ws, workload{name: split + "_" + p.name, cfg: cfg})
	}
	return ws
}

// jitterWorkloads makes the seed actually matter: each seed draws an independent
// workload instance within +/-20% of the registered rate and egress volume.
// This is a randomised ensemble, not 20 repeats of the same deterministic trace.
func jitterWorkloads(seed int64) []workload {
	ws := coalesceWorkloads(seed)
	rng := rand.New(rand.NewSource(seed))
	for i := range ws {
		ws[i].cfg.RatePerNode = int(float64(ws[i].cfg.RatePerNode) * (0.8 + 0.4*rng.Float64()))
		ws[i].cfg.EbytesPerEpoch = int64(float64(ws[i].cfg.EbytesPerEpoch) * (0.8 + 0.4*rng.Float64()))
		ws[i].name = fmt.Sprintf("%s_j%d", ws[i].name, seed)
	}
	return ws
}

// applyMetricSensitivity applies the registered gate 13 metric variants to a
// workload set. Ratios are multipliers on the default utility constants; they
// do not change the workload or the policy, only how X̃ scores the outcome.
func applyMetricSensitivity(wls []workload, horizonMult float64, ratio string) {
	parts := strings.Split(ratio, ":")
	mult := [3]float64{1, 1, 1}
	if len(parts) == 3 {
		for i := range parts {
			if v, err := strconv.ParseFloat(parts[i], 64); err == nil && v > 0 {
				mult[i] = v
			}
		}
	}
	for i := range wls {
		wls[i].cfg.Horizon = int(float64(wls[i].cfg.Horizon) * horizonMult)
		wls[i].cfg.UTelemetry *= mult[0]
		wls[i].cfg.UHistory *= mult[1]
		wls[i].cfg.UQuery *= mult[2]
		wls[i].name = fmt.Sprintf("%s_h%d_u%s", wls[i].name, wls[i].cfg.Horizon, strings.ReplaceAll(ratio, ":", "-"))
	}
}

func policies() []schedsim.Policy {
	return []schedsim.Policy{
		schedsim.FIFO{},
		schedsim.FixedPriority{},
		schedsim.EDF{},
		schedsim.StaticBatch{Beta: 1, Label: "static_batch_1"},
		schedsim.StaticBatch{Beta: 20, Label: "static_batch_20"},
		schedsim.StaticBatch{Beta: 100, Label: "static_batch_100"},
		schedsim.AdaptiveBatch{},
		schedsim.BatchIT{},
		schedsim.Backpressure{},
		schedsim.GreedyDensity{},
		schedsim.MaxWeight{},
		schedsim.WhittleQueue{},
		schedsim.StarvationGuard{},
		schedsim.FairQueue{},
		schedsim.Quota{},
		schedsim.Quota{WorkConserving: true},
		schedsim.Quota{LegacyLease: true},
		schedsim.Quota{TotalBasis: true},
		schedsim.Quota{EqualWeights: true},
		schedsim.Quota{GapWeights: true, NoFloors: true, NoLease: true},
		schedsim.Quota{SelectiveLease: true},
		schedsim.Quota{GapWeights: true, SelectiveLease: true},
		schedsim.Quota{NoLease: true},
		schedsim.Quota{CoalesceLatest: true},
		schedsim.Quota{CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{GapWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{GapWeights: true, DropAwareGaps: true, NoLease: true, NoFloors: true},
		schedsim.Quota{GapWeights: true, DropAwareGaps: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{GapWeights: true, HybridWeights: true, NoLease: true, NoFloors: true},
		schedsim.Quota{GapWeights: true, HybridWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{GapWeights: true, HybridWeights: true, DropAwareGaps: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{EGapWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{TCap: 0.4, YieldWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{TCap: 0.5, YieldWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{TMatch: true, YieldWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{TMatch: true, TMatchK: 1.5, YieldWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{TMatch: true, TMatchK: 2.0, YieldWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{TCap: 0.6, YieldWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{YieldWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{YieldWeights: true, NoLease: true, NoFloors: true},
		schedsim.Quota{AdaptiveGap: true, AdaptDropFrac: 0.2, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{AdaptiveGap: true, AdaptDropFrac: 0.4, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{AdaptiveGap: true, AdaptDropFrac: 0.6, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{AdaptiveGap: true, AdaptDropFrac: 0.8, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{GapWeights: true, DropAwareGaps: true, GapFloor: true, FloorRatio: 0.25, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{GapWeights: true, DropAwareGaps: true, GapFloor: true, FloorRatio: 0.5, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{GapWeights: true, DropAwareGaps: true, GapFloor: true, FloorRatio: 0.75, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{GapWeights: true, DropAwareGaps: true, GapFloor: true, FloorRatio: 1.0, CoalesceLatest: true, NoLease: true, NoFloors: true},
		schedsim.Quota{WindowedYield: true, QFloor: true, NoLease: true, NoFloors: true},
		schedsim.Quota{WindowedYield: true, QFloor: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
	}
}

// q1Policies is the frozen confrontation subset of
// docs/PATH-B/Q1-BASELINES-PREREG.md (Amendment 2: mode "q1" only; the
// default policies() registry and every existing gate are unchanged).
func q1Policies() []schedsim.Policy {
	return []schedsim.Policy{
		schedsim.FairQueue{},
		schedsim.Quota{YieldWeights: true, NoLease: true, NoFloors: true},
		schedsim.Quota{DPPWeights: true, NoLease: true, NoFloors: true},
		schedsim.Quota{WF2QWeights: true, NoLease: true, NoFloors: true},
		schedsim.Quota{EEVDFWeights: true, NoLease: true, NoFloors: true},
		schedsim.WhittleQueue{},
		schedsim.MaxWeight{},
		schedsim.Quota{WindowedYield: true, QFloor: true, NoLease: true, NoFloors: true},
		schedsim.Quota{WindowedYield: true, QFloor: true, CoalesceLatest: true, NoLease: true, NoFloors: true},
	}
}

var betaHeader = func() []string {
	h := make([]string, 0, len(header)+1)
	h = append(h, header[:4]...)
	h = append(h, "beta_max")
	h = append(h, header[4:]...)
	return h
}()

func betaSweep(seed int64) [][]string {
	out := [][]string{betaHeader}
	for _, beta := range []int{20, 50, 100, 200, 500} {
		for _, wl := range heterogeneous(seed) {
			wl.cfg.BetaMax = beta
			for _, p := range policies() {
				r, err := schedsim.Run(wl.cfg, p)
				if err != nil {
					fmt.Fprintf(os.Stderr, "beta=%d %s/%s: %v\n", beta, wl.name, p.Name(), err)
					os.Exit(1)
				}
				rec := row("betasweep", wl.name, seed, wl.cfg.RatePerNode, p, r)
				with := make([]string, 0, len(rec)+1)
				with = append(with, rec[:4]...)
				with = append(with, strconv.Itoa(beta))
				with = append(with, rec[4:]...)
				out = append(out, with)
			}
		}
	}
	return out
}

var ceilingHeader = []string{
	"policy", "zero_drop_max_rate", "xtilde95_max_rate", "ontime95_max_rate",
	"xtilde_at_last_rate", "node_dropped_at_last_rate", "max_rate_tested",
}

func ceilings(seed int64) [][]string {
	out := [][]string{ceilingHeader}
	base := schedsim.DefaultConfig()
	base.Seed = seed
	base.BurstNodes = 0
	base.QueryEvery = 7
	const maxRate = 12000
	for _, p := range policies() {
		zeroDrop, xt95, ot95 := 0, 0, 0
		var last schedsim.Result
		for rate := 100; rate <= maxRate; rate += 200 {
			base.RatePerNode = rate
			r, err := schedsim.Run(base, p)
			if err != nil {
				fmt.Fprintf(os.Stderr, "%s rate=%d: %v\n", p.Name(), rate, err)
				os.Exit(1)
			}
			last = r
			if r.NodeDropped == 0 {
				zeroDrop = rate
			}
			if r.XTilde >= 0.95 {
				xt95 = rate
			}
			ok := true
			for _, k := range []string{"T", "E", "Q"} {
				c := r.PerClass[k]
				if c.Offered == 0 || float64(c.CompletedOnTime)/float64(c.Offered) < 0.95 {
					ok = false
				}
			}
			if ok {
				ot95 = rate
			}
		}
		out = append(out, []string{
			p.Name(), strconv.Itoa(zeroDrop), strconv.Itoa(xt95), strconv.Itoa(ot95),
			strconv.FormatFloat(last.XTilde, 'f', 6, 64),
			strconv.Itoa(last.NodeDropped), strconv.Itoa(maxRate),
		})
	}
	return out
}

var header = []string{
	"mode", "workload", "seed", "rate", "policy", "X_tilde", "s_T", "s_E", "s_Q", "X_legacy",
	"completed", "on_time_T", "on_time_E", "on_time_Q",
	"completion_T", "completion_E", "completion_Q",
	"latp50_T", "latp99_T", "latp50_E", "latp99_E", "latp50_Q", "latp99_Q",
	"node_dropped", "ledger_end", "uplink_end", "inflight_end",
	"pending", "cpu_work", "violations",
}

func sRatio(r schedsim.Result, k string) float64 {
	c := r.PerClass[k]
	if c.OfferedUtility <= 0 {
		return 0
	}
	return c.Utility / c.OfferedUtility
}

func row(mode, name string, seed int64, rate int, p schedsim.Policy, r schedsim.Result) []string {
	f := func(v float64) string { return strconv.FormatFloat(v, 'f', 6, 64) }
	i := func(v int) string { return strconv.Itoa(v) }
	cr := func(k string) schedsim.ClassResult { return r.PerClass[k] }
	onTime := func(k string) string {
		c := cr(k)
		if c.Offered == 0 {
			return "0"
		}
		return f(float64(c.CompletedOnTime) / float64(c.Offered))
	}
	completion := func(k string) string {
		c := cr(k)
		if c.Offered == 0 {
			return "0"
		}
		return f(float64(c.Completed) / float64(c.Offered))
	}
	return []string{
		mode, name, strconv.FormatInt(seed, 10), i(rate), p.Name(),
		f(r.XTilde),
		f(sRatio(r, "T")), f(sRatio(r, "E")), f(sRatio(r, "Q")),
		f(r.X), i(r.Completed),
		onTime("T"), onTime("E"), onTime("Q"),
		completion("T"), completion("E"), completion("Q"),
		f(cr("T").LatP50), f(cr("T").LatP99),
		f(cr("E").LatP50), f(cr("E").LatP99),
		f(cr("Q").LatP50), f(cr("Q").LatP99),
		i(r.NodeDropped), strconv.FormatInt(r.LedgerEnd, 10),
		strconv.FormatInt(r.UplinkEnd, 10), strconv.FormatInt(r.InflightEnd, 10),
		i(r.PendingEnd), f(r.TotalCPUTime), i(len(r.Violations)),
	}
}

func main() {
	noise := flag.Float64("noise", 0, "service-time jitter level for hwlike/noise-studies (0 = deterministic frozen behaviour)")
	mode := flag.String("mode", "suite", "suite|cpu|het|esp32|esp32cpu|realnode|realnode8|fastcpu|coalesce|jitter|trace|trace2|betasweep|limit|ceilings|q1|q1het|hwlike")
	out := flag.String("out", "", "CSV path (default stdout)")
	seed := flag.Int64("seed", 7, "seed recorded with every run")
	traceDir := flag.String("trace-dir", "", "directory holding esp32-trace-summary.csv")
	split := flag.String("split", "calibration", "calibration|holdout (trace mode)")
	nodes := flag.Int("nodes", 8, "logical nodes in trace mode")
	wmin := flag.Float64("wmin", 0.02, "gap-weight floor WMin (trace mode)")
	escale := flag.Float64("escale", 1, "egress bytes per epoch / measured node bytes (trace2 mode)")
	egress := flag.Float64("egress", 1, "extra egress-capacity multiplier on top of escale")
	rateMult := flag.Float64("rate-mult", 1, "sensitivity: multiply RatePerNode")
	minRate := flag.Int("min-rate", 0, "minimum RatePerNode after rate-mult scaling (1 fixes integer truncation)")
	dt := flag.Int("dt", 0, "override telemetry deadline in epochs (0 keeps config)")
	ebMult := flag.Float64("ebytes-mult", 1, "sensitivity: multiply EbytesPerEpoch")
	horizonMult := flag.Float64("horizon-mult", 1, "metric sensitivity (gate 13): multiply Horizon")
	uRatio := flag.String("u-ratio", "1:1:1", "metric sensitivity (gate 13): multipliers U_T:U_E:U_Q")
	pilotEpochs := flag.Int("pilot-epochs", 8, "pilot window in epochs (pilot mode)")
	ycPolicy := flag.String("yc-policy", "quota_yield_coalesce", "yield policy for pilot mode")
	flag.Parse()

	if *mode == "betasweep" {
		rows := betaSweep(*seed)
		var cw *csv.Writer
		if *out != "" {
			f, err := os.Create(*out)
			if err != nil {
				fmt.Fprintln(os.Stderr, err)
				os.Exit(1)
			}
			cw = csv.NewWriter(f)
			defer f.Close()
		} else {
			cw = csv.NewWriter(os.Stdout)
		}
		cw.WriteAll(rows)
		cw.Flush()
		return
	}

	if *mode == "ceilings" {
		rows := ceilings(*seed)
		if *out != "" {
			f, err := os.Create(*out)
			if err != nil {
				fmt.Fprintln(os.Stderr, err)
				os.Exit(1)
			}
			cw := csv.NewWriter(f)
			cw.WriteAll(rows)
			cw.Flush()
			f.Close()
		} else {
			cw := csv.NewWriter(os.Stdout)
			cw.WriteAll(rows)
			cw.Flush()
		}
		return
	}

	if *mode == "pilot" || *mode == "pilot2" {
		if *traceDir == "" {
			fmt.Fprintln(os.Stderr, "pilot mode requires -trace-dir")
			os.Exit(1)
		}
		var wls []workload
		if *mode == "pilot2" {
			wls = traceWorkloadsV2(*seed, *traceDir, *split, *nodes, *wmin, *escale)
		} else {
			wls = traceWorkloads(*seed, *traceDir, *split, *nodes, *wmin)
		}
		if *egress != 1 {
			for i := range wls {
				wls[i].cfg.EbytesPerEpoch = int64(float64(wls[i].cfg.EbytesPerEpoch) * *egress)
			}
		}
		var fc, yc schedsim.Policy
		if *dt > 0 {
			for i := range wls {
				wls[i].cfg.DT = *dt
			}
		}
		for _, p := range policies() {
			switch p.Name() {
			case "fair_coalesce":
				fc = p
			case *ycPolicy:
				yc = p
			}
		}
		if fc == nil || yc == nil {
			fmt.Fprintln(os.Stderr, "pilot mode: policies missing")
			os.Exit(1)
		}
		var cw *csv.Writer
		if *out != "" {
			f, err := os.Create(*out)
			if err != nil {
				fmt.Fprintln(os.Stderr, err)
				os.Exit(1)
			}
			cw = csv.NewWriter(f)
			defer f.Close()
		} else {
			cw = csv.NewWriter(os.Stdout)
		}
		cw.Write([]string{"instance", "x_fc", "x_yc", "pilot_fc", "pilot_yc", "decision", "x", "escale", "seed", "rho_t", "rho_e", "rho_q", "s_t_fc", "pi_t", "pi_e", "pi_q", "pred"})
		f := func(v float64) string { return fmt.Sprintf("%.6f", v) }
		for _, wl := range wls {
			rfc, err := schedsim.Run(wl.cfg, fc)
			if err != nil {
				fmt.Fprintf(os.Stderr, "%s/%s: %v\n", wl.name, fc.Name(), err)
				os.Exit(1)
			}
			ryc, err := schedsim.Run(wl.cfg, yc)
			if err != nil {
				fmt.Fprintf(os.Stderr, "%s/%s: %v\n", wl.name, yc.Name(), err)
				os.Exit(1)
			}
			pfc, err := schedsim.RunPrefix(wl.cfg, fc, *pilotEpochs)
			if err != nil {
				fmt.Fprintf(os.Stderr, "%s/%s: %v\n", wl.name, fc.Name(), err)
				os.Exit(1)
			}
			pyc, err := schedsim.RunPrefix(wl.cfg, yc, *pilotEpochs)
			if err != nil {
				fmt.Fprintf(os.Stderr, "%s/%s: %v\n", wl.name, yc.Name(), err)
				os.Exit(1)
			}
			dec := 0
			x := rfc.XTilde
			if pyc.XTilde > pfc.XTilde {
				dec = 1
				x = ryc.XTilde
			}
			rho := func(k string) float64 {
				cr := rfc.PerClass[k]
				if cr.Work <= 0 {
					return 0
				}
				return cr.OfferedUtility / cr.Work
			}
			st := 0.0
			if cr := rfc.PerClass["T"]; cr.OfferedUtility > 0 {
				st = cr.Utility / cr.OfferedUtility
			}
			pi := func(k string) float64 {
				cr := rfc.PerClass[k]
				if cr.Offered <= 0 {
					return 0
				}
				return float64(cr.CompletedOnTime) / float64(cr.Offered)
			}
			rhoP := func(ps schedsim.PilotStats, k int) float64 {
				if ps.Work[k] <= 0 {
					return 0
				}
				s := 0.0
				if ps.Offered[k] > 0 {
					s = ps.Util[k] / ps.Offered[k]
				}
				if s >= 1 {
					return 0
				}
				if k == 0 && ps.ST == 0 && ps.NodeDropped > 0 {
					return 0
				}
				return ps.Util[k] / ps.Work[k]
			}
			pred := 0.0
			for k := 0; k < 3; k++ {
				pred += rhoP(pfc, k) * (pyc.Work[k] - pfc.Work[k])
			}
			pred /= 3
			cw.Write([]string{wl.name, f(rfc.XTilde), f(ryc.XTilde), f(pfc.XTilde), f(pyc.XTilde), fmt.Sprint(dec), f(x), fmt.Sprintf("%g", *escale), fmt.Sprint(*seed), f(rho("T")), f(rho("E")), f(rho("Q")), f(st), f(pi("T")), f(pi("E")), f(pi("Q")), f(pred)})
		}
		cw.Flush()
		return
	}
	var w *csv.Writer
	if *out != "" {
		f, err := os.Create(*out)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		defer f.Close()
		w = csv.NewWriter(f)
	} else {
		w = csv.NewWriter(os.Stdout)
	}
	defer w.Flush()
	w.Write(header)

	ps := policies()
	if *mode == "q1" || *mode == "q1het" || *mode == "hwlike" {
		ps = q1Policies()
	}
	switch *mode {
	case "jitter":
		wls := jitterWorkloads(*seed)
		for _, wl := range wls {
			for _, p := range ps {
				r, err := schedsim.Run(wl.cfg, p)
				if err != nil {
					fmt.Fprintf(os.Stderr, "%s/%s: %v\n", wl.name, p.Name(), err)
					os.Exit(1)
				}
				w.Write(row("jitter", wl.name, *seed, wl.cfg.RatePerNode, p, r))
			}
		}
	case "trace2":
		if *traceDir == "" {
			fmt.Fprintln(os.Stderr, "trace2 mode requires -trace-dir")
			os.Exit(1)
		}
		wls := traceWorkloadsV2(*seed, *traceDir, *split, *nodes, *wmin, *escale)
		if *egress != 1 {
			for i := range wls {
				wls[i].cfg.EbytesPerEpoch = int64(float64(wls[i].cfg.EbytesPerEpoch) * *egress)
			}
		}
		if *dt > 0 {
			for i := range wls {
				wls[i].cfg.DT = *dt
			}
		}
		for _, wl := range wls {
			for _, p := range ps {
				r, err := schedsim.Run(wl.cfg, p)
				if err != nil {
					fmt.Fprintf(os.Stderr, "%s/%s: %v\n", wl.name, p.Name(), err)
					os.Exit(1)
				}
				w.Write(row("trace2_"+*split, wl.name, *seed, wl.cfg.RatePerNode, p, r))
			}
		}
	case "trace":
		if *traceDir == "" {
			fmt.Fprintln(os.Stderr, "trace mode requires -trace-dir")
			os.Exit(1)
		}
		wls := traceWorkloads(*seed, *traceDir, *split, *nodes, *wmin)
		for _, wl := range wls {
			for _, p := range ps {
				r, err := schedsim.Run(wl.cfg, p)
				if err != nil {
					fmt.Fprintf(os.Stderr, "%s/%s: %v\n", wl.name, p.Name(), err)
					os.Exit(1)
				}
				w.Write(row("trace_"+*split, wl.name, *seed, wl.cfg.RatePerNode, p, r))
			}
		}
	case "suite", "cpu", "het", "esp32", "esp32cpu", "realnode", "realnode8", "fastcpu", "coalesce", "q1", "q1het", "hwlike":
		wls := workloads(*seed)
		label := "suite"
		if *mode == "q1" {
			wls = append(cpuContended(*seed), coalesceWorkloads(*seed)...)
			label = "q1"
		}
		if *mode == "q1het" {
			wls = heterogeneous(*seed)
			label = "q1het"
		}
		if *mode == "hwlike" {
			wls = hwlikeWorkloads(*seed)
			label = "hwlike"
		}
		if *mode == "cpu" {
			wls = cpuContended(*seed)
			label = "cpu_suite"
		}
		if *mode == "het" {
			wls = heterogeneous(*seed)
			label = "het_suite"
		}
		if *mode == "esp32" {
			wls = esp32NodeConfig(*seed)
			label = "esp32_suite"
		}
		if *mode == "esp32cpu" {
			wls = esp32CPUContended(*seed)
			label = "esp32cpu_suite"
		}
		if *mode == "realnode" {
			wls = realNodeConfig(*seed, 1)
			label = "realnode_suite"
		}
		if *mode == "realnode8" {
			wls = realNodeConfig(*seed, 8)
			label = "realnode8_suite"
		}
		if *mode == "fastcpu" {
			wls = realNodeFastCPU(*seed)
			label = "fastcpu_suite"
		}
		if *mode == "coalesce" {
			wls = coalesceWorkloads(*seed)
			label = "coalesce_suite"
			for i := range wls {
				wls[i].cfg.RatePerNode = int(float64(wls[i].cfg.RatePerNode) * *rateMult)
				if *minRate > 0 && wls[i].cfg.RatePerNode < *minRate {
					wls[i].cfg.RatePerNode = *minRate
				}
				wls[i].cfg.EbytesPerEpoch = int64(float64(wls[i].cfg.EbytesPerEpoch) * *ebMult)
				wls[i].name = fmt.Sprintf("%s_n%d_r%d_e%d", wls[i].name, *nodes, int(*rateMult*1000), int(*ebMult*100))
			}
		}
		if *nodes != 8 {
			for i := range wls {
				wls[i].cfg.Nodes = *nodes
			}
		}
		if *noise != 0 {
			for i := range wls {
				wls[i].cfg.Noise = *noise
			}
		}
		if *horizonMult != 1 || *uRatio != "1:1:1" {
			applyMetricSensitivity(wls, *horizonMult, *uRatio)
		}
		for _, wl := range wls {
			for _, p := range ps {
				r, err := schedsim.Run(wl.cfg, p)
				if err != nil {
					fmt.Fprintf(os.Stderr, "%s/%s: %v\n", wl.name, p.Name(), err)
					os.Exit(1)
				}
				w.Write(row(label, wl.name, *seed, wl.cfg.RatePerNode, p, r))
			}
		}
	case "limit":
		base := schedsim.DefaultConfig()
		base.Seed = *seed
		base.BurstNodes = 0
		base.QueryEvery = 7
		for rate := 100; rate <= 8000; rate += 200 {
			base.RatePerNode = rate
			for _, p := range ps {
				r, err := schedsim.Run(base, p)
				if err != nil {
					fmt.Fprintf(os.Stderr, "limit rate=%d %s: %v\n", rate, p.Name(), err)
					os.Exit(1)
				}
				w.Write(row("limit", "sustained", *seed, rate, p, r))
			}
		}
	default:
		fmt.Fprintf(os.Stderr, "unknown mode %q\n", *mode)
		os.Exit(2)
	}
}
