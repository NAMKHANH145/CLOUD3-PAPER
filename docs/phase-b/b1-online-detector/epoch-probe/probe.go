// Command epoch-probe measures the B1 envelope detector on a read-only copy of
// internal/schedsim. It does not modify Phase A: run.sh copies the package and
// adds only two exports (B1Initial, B1Summarize) in the build directory.
package main

import (
	"encoding/csv"
	"flag"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"strconv"
	"strings"

	"probe/schedsim"
)

const (
	tau      = 0.01
	tauLate  = 0.10
	delta    = 0.05
	pProbe   = 2
	kWin     = 2
	t0       = 10
	gateAt   = t0 + pProbe + kWin // decision readable at end of epoch t0+p+k-1
)

var srcFlag = flag.String("source", "surplus", "surplus|realloc")
var wcFlag = flag.Bool("wc", false, "work-conserving yield policy (exploration only)")
var ruleFlag = flag.String("rule", "registered", "registered|trial")
var pFlag = flag.Int("p", pProbe, "trial probe length in epochs")

type inst struct {
	set  string
	name string
	cfg  schedsim.Config
}

type row struct {
	Epoch   int
	SE      float64
	Pend    float64
	Comm    float64
	Gross   float64
	Coal    float64
	LateNum int
	DoneNum int
	QuotaE  float64
	Probe   bool
}

func main() {
	set := flag.String("set", "T1", "T1|T2|T3")
	out := flag.String("out", "", "output directory")
	rhoFlag := flag.String("rho", "0.25,0.5,1,2,4,8", "ENV E-load multipliers")
	envSeeds := flag.Int("env-seeds", 5, "ENV seeds per rho")
	ccpuFlag := flag.String("ccpu", "", "ENV comma list of CPU cores")
	envNodes := flag.String("env-nodes", "8", "ENV comma list of node counts")
	fairCoal := flag.Bool("fair-coal", false, "give fair the same coalescing as yield")
	flag.Parse()

	var insts []inst
	switch *set {
	case "T1":
		insts = traceInstances()
	case "T2":
		insts = gate11Instances()
	case "T3":
		insts = gate10Instances()
	case "S1":
		insts = s1Instances()
	case "ENV":
		insts = envInstances(*rhoFlag, *ccpuFlag, *envNodes, *envSeeds)
	default:
		fmt.Fprintf(os.Stderr, "unknown set %q\n", *set)
		os.Exit(2)
	}
	if len(insts) == 0 {
		fmt.Fprintln(os.Stderr, "no instances")
		os.Exit(1)
	}
	if err := os.MkdirAll(*out, 0o755); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}

	ef, err := os.Create(filepath.Join(*out, *set+"-epochs.csv"))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	ew := csv.NewWriter(ef)
	ew.Write([]string{"set", "instance", "epoch", "coalesced_E", "s_E", "pending_E", "committed_E", "late_Q", "quota_E", "probe"})

	f, err := os.Create(filepath.Join(*out, *set+"-instances.csv"))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	w := csv.NewWriter(f)
	w.Write([]string{
		"set", "instance", "delta_x", "fair_x", "yield_x", "s_before", "s_after", "ds_E",
		"pending_before_kb", "pending_after_kb", "dpending_E_kb", "dcommitted_E_kb",
		"late_before", "late_after", "dlate_Q", "probes_run", "enabled", "pred_positive",
		"label", "correct", "gated_x", "gated_minus_fair", "gated_minus_yield",
	})

	correct, enables, falsePos, falseNeg, zeros := 0, 0, 0, 0, 0
	var gatedSum, gatedVsYield float64
	for _, in := range insts {
		fair := schedsim.Quota{NoLease: true, NoFloors: true, CoalesceLatest: *fairCoal}
		yield := schedsim.Quota{YieldWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true, WorkConserving: *wcFlag}

		fr, err := schedsim.Run(in.cfg, fair)
		if err != nil {
			fmt.Fprintf(os.Stderr, "%s %s fair: %v\n", *set, in.name, err)
			os.Exit(1)
		}
		yr, err := schedsim.Run(in.cfg, yield)
		if err != nil {
			fmt.Fprintf(os.Stderr, "%s %s yield: %v\n", *set, in.name, err)
			os.Exit(1)
		}

		rows, pres, probes := runTrace(in.cfg, fair, yield, *ruleFlag == "trial")
		for _, r := range rows {
			qw := ""
			if r.QuotaE >= 0 {
				qw = strconv.FormatFloat(r.QuotaE, 'f', 6, 64)
			}
			ew.Write([]string{*set, in.name, strconv.Itoa(r.Epoch), strconv.FormatFloat(r.Coal, 'f', 0, 64),
				strconv.FormatFloat(r.SE, 'f', 9, 64),
				strconv.FormatFloat(r.Pend, 'f', 3, 64),
				strconv.FormatFloat(r.Comm, 'f', 3, 64),
				lateFrac(r), qw, strconv.FormatBool(r.Probe)})
		}

		var enabled bool
		var sB, sA, ds, pB, pA, dp, dc, lB, lA, dl float64
		var ok bool
		if *ruleFlag == "trial" {
			enabled, sB, sA, ds, pB, pA, dp, dc, lB, lA, dl, ok = decideTrial(rows)
		} else {
			enabled, sB, sA, ds, pB, pA, dp, dc, lB, lA, dl, ok = decide(rows)
		}
		if !ok {
			fmt.Fprintf(os.Stderr, "%s %s: insufficient probe window\n", *set, in.name)
			os.Exit(1)
		}
		dx := yr.XTilde - fr.XTilde
		label := "zero"
		if dx > 1e-9 {
			label = "positive"
		} else if dx < -1e-9 {
			label = "negative"
		}
		predPos := enabled
		good := label != "zero" && (label == "positive") == predPos
		if label == "zero" {
			zeros++
		}
		if good {
			correct++
		}
		if predPos {
			enables++
			if label != "positive" {
				falsePos++
			}
		} else if label == "positive" {
			falseNeg++
		}

		gx := pres.XTilde
		if enabled {
			if *ruleFlag == "trial" {
				g := trialGated{fair: fair, yield: yield, enabled: true, start: t0, n: *pFlag}
				_, gr, _ := runTrace(in.cfg, g, nil, false)
				gx = gr.XTilde
			} else {
				g := gatedPolicy{early: fair, late: yield, switchAt: gateAt}
				_, gr, _ := runTrace(in.cfg, g, nil, true)
				gx = gr.XTilde
			}
		} else if *ruleFlag == "trial" {
			g := trialGated{fair: fair, yield: yield, enabled: false, start: t0, n: *pFlag}
			_, gr, _ := runTrace(in.cfg, g, nil, false)
			gx = gr.XTilde
		}
		gatedSum += gx - fr.XTilde
		gatedVsYield += gx - yr.XTilde

		w.Write([]string{*set, in.name,
			strconv.FormatFloat(dx, 'f', 9, 64),
			strconv.FormatFloat(fr.XTilde, 'f', 9, 64),
			strconv.FormatFloat(yr.XTilde, 'f', 9, 64),
			strconv.FormatFloat(sB, 'f', 9, 64),
			strconv.FormatFloat(sA, 'f', 9, 64),
			strconv.FormatFloat(ds, 'f', 9, 64),
			strconv.FormatFloat(pB/1024, 'f', 3, 64),
			strconv.FormatFloat(pA/1024, 'f', 3, 64),
			strconv.FormatFloat(dp/1024, 'f', 3, 64),
			strconv.FormatFloat(dc/1024, 'f', 3, 64),
			strconv.FormatFloat(lB, 'f', 6, 64),
			strconv.FormatFloat(lA, 'f', 6, 64),
			strconv.FormatFloat(dl, 'f', 6, 64),
			strconv.Itoa(probes),
			strconv.FormatBool(enabled),
			strconv.FormatBool(predPos),
			label,
			strconv.FormatBool(good),
			strconv.FormatFloat(gx, 'f', 9, 64),
			strconv.FormatFloat(gx-fr.XTilde, 'f', 9, 64),
			strconv.FormatFloat(gx-yr.XTilde, 'f', 9, 64),
		})
	}
	w.Flush()
	ew.Flush()

	n := len(insts)
	fmt.Printf("SET=%s n=%d correct=%d/%d enable=%d false_pos=%d false_neg=%d zero=%d mean_gated_minus_fair=%+.6f mean_gated_minus_yield=%+.6f\n",
		*set, n, correct, n, enables, falsePos, falseNeg, zeros, gatedSum/float64(n), gatedVsYield/float64(n))
}

func lateFrac(r row) string {
	if r.DoneNum == 0 {
		return "0"
	}
	return strconv.FormatFloat(float64(r.LateNum)/float64(r.DoneNum), 'f', 6, 64)
}

type gatedPolicy struct {
	early    schedsim.Policy
	late     schedsim.Policy
	switchAt int
}

func (g gatedPolicy) Name() string { return "gated_fair_then_yield" }

func (g gatedPolicy) Decide(cfg schedsim.Config, st schedsim.State) schedsim.Decision {
	if st.T < g.switchAt {
		return g.early.Decide(cfg, st)
	}
	return g.late.Decide(cfg, st)
}

func runTrace(cfg schedsim.Config, pol, trialPol schedsim.Policy, probe bool) ([]row, schedsim.Result, int) {
	st := schedsim.B1Initial(cfg)
	last := cfg.Horizon + cfg.Drain
	rows := make([]row, 0, cfg.Horizon)
	var prev [3]float64
	probes := 0
	for t := 0; t < last; t++ {
		b := schedsim.BeginEpoch(cfg, st)
		dec := pol.Decide(cfg, b)
		probing := false
		if probe && trialPol != nil && t >= t0 && t < t0+*pFlag {
			dec = trialPol.Decide(cfg, b)
			probing = true
			probes++
		}
		if probe && trialPol == nil && t >= t0 && t < t0+*pFlag {
			var ok bool
			dec, _, ok = perturb(cfg, dec, prev)
			if ok {
				probes++
				probing = true
			}
		}
		st = schedsim.ApplyEpoch(cfg, b, dec)
		prev = st.ServedWork
		if t < cfg.Horizon {
			rows = append(rows, metrics(st, dec, probing))
		}
	}
	return rows, schedsim.B1Summarize(cfg, pol.Name(), st), probes
}

func metrics(st schedsim.State, dec schedsim.Decision, probing bool) row {
	var stored, comm, pend, gross, coal float64
	for i := range st.Jobs {
		j := &st.Jobs[i]
		if j.Class != schedsim.ClassE {
			continue
		}
		stored += float64(j.BytesStored - j.CoalescedBytes)
		comm += float64(j.BytesAcked)
		pend += float64(j.BytesStored - j.BytesAcked - j.BytesLost - j.CoalescedBytes)
		gross += float64(j.BytesStored)
		coal += float64(j.CoalescedBytes)
	}
	se := 1.0
	if stored > 0 {
		se = comm / stored
	}
	laten, donen := 0, 0
	for i := range st.Jobs {
		j := &st.Jobs[i]
		if j.Class != schedsim.ClassQ || j.OutcomeAt != st.T-1 {
			continue
		}
		if j.Outcome != schedsim.OutcomeAnswered && j.Outcome != schedsim.OutcomeExpired {
			continue
		}
		donen++
		if j.OutcomeAt > j.Deadline {
			laten++
		}
	}
	qe := -1.0
	if !math.IsInf(dec.Quota[1], 0) {
		qe = dec.Quota[1]
	}
	return row{Epoch: st.T - 1, SE: se, Pend: pend, Comm: comm, Gross: gross, Coal: coal, LateNum: laten, DoneNum: donen, QuotaE: qe, Probe: probing}
}

func perturb(cfg schedsim.Config, dec schedsim.Decision, prev [3]float64) (schedsim.Decision, string, bool) {
	if math.IsInf(dec.Quota[0], 0) || math.IsInf(dec.Quota[2], 0) {
		return dec, "", false
	}
	src := -1
	if *srcFlag == "realloc" {
		// Bounded reallocation from the class that holds the largest finite
		// quota; T first so the Q deadline guard is not spent on the probe.
		if dec.Quota[0] >= delta {
			src = 0
		} else if dec.Quota[2] >= delta {
			src = 2
		}
	} else {
		sq := dec.Quota[2] - prev[2]/cfg.TEpoch
		stq := dec.Quota[0] - prev[0]/cfg.TEpoch
		src = 2
		surplus := sq
		if stq > sq {
			src = 0
			surplus = stq
		}
		if surplus < delta {
			src = -1
		}
	}
	if src < 0 || dec.Quota[src] < delta {
		return dec, "", false
	}
	dec.Quota[1] += delta
	dec.Quota[src] -= delta
	if src == 2 {
		return dec, "Q", true
	}
	return dec, "T", true
}

func decide(rows []row) (bool, float64, float64, float64, float64, float64, float64, float64, float64, float64, float64, bool) {
	lo := t0 - kWin
	hi := t0 + pProbe + kWin - 1
	if lo < 0 || hi >= len(rows) {
		return false, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, false
	}
	before := rows[lo : t0]
	after := rows[t0+pProbe : hi+1]
	sB, sA := meanSE(before), meanSE(after)
	pB, pA := meanPend(before), meanPend(after)
	cB, cA := meanComm(before), meanComm(after)
	lB, lA := lateRatio(before), lateRatio(after)
	ds := sA - sB
	dp := pA - pB
	dc := cA - cB
	dl := lA - lB
	enabled := ds >= tau && dp < 0 && dl <= tauLate
	return enabled, sB, sA, ds, pB, pA, dp, dc, lB, lA, dl, true
}

// decideTrial reads the B1-R2 trial probe: two epochs of the full yield
// mechanism, then compare E throughput and Q lateness with the two epochs
// before the trial. Sign-only: the probe magnitude is the mechanism itself.
func decideTrial(rows []row) (bool, float64, float64, float64, float64, float64, float64, float64, float64, float64, float64, bool) {
	lo := t0 - kWin
	hi := t0 + *pFlag
	if lo < 0 || hi > len(rows) {
		return false, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, false
	}
	before := rows[lo:t0]
	probe := rows[t0:hi]
	sB, sA := meanSE(before), meanSE(probe)
	pB, pA := meanPend(before), meanPend(probe)
	cB, cA := meanComm(before), meanComm(probe)
	lB, lA := lateRatio(before), lateRatio(probe)
	ds := sA - sB
	dp := pA - pB
	dc := cA - cB
	dl := lA - lB
	df := coalFrac(rows[t0+*pFlag-1]) - coalFrac(rows[t0-1])
	enabled := ds >= 0 && dc >= 0 && dl <= tauLate && df <= 0
	return enabled, sB, sA, ds, pB, pA, dp, dc, lB, lA, dl, true
}

type trialGated struct {
	fair    schedsim.Policy
	yield   schedsim.Policy
	enabled bool
	start   int
	n       int
}

func (g trialGated) Name() string {
	if g.enabled {
		return "b1r2_trial_enabled"
	}
	return "b1r2_trial_declined"
}

func (g trialGated) Decide(cfg schedsim.Config, st schedsim.State) schedsim.Decision {
	if st.T >= g.start && (g.enabled || st.T < g.start+g.n) {
		return g.yield.Decide(cfg, st)
	}
	return g.fair.Decide(cfg, st)
}

func coalFrac(r row) float64 {
	if r.Gross <= 0 {
		return 0
	}
	return r.Coal / r.Gross
}

func meanSE(rs []row) float64 {
	if len(rs) == 0 {
		return 0
	}
	v := 0.0
	for _, r := range rs {
		v += r.SE
	}
	return v / float64(len(rs))
}

func meanPend(rs []row) float64 {
	if len(rs) == 0 {
		return 0
	}
	v := 0.0
	for _, r := range rs {
		v += r.Pend
	}
	return v / float64(len(rs))
}

func meanComm(rs []row) float64 {
	if len(rs) == 0 {
		return 0
	}
	v := 0.0
	for _, r := range rs {
		v += r.Comm
	}
	return v / float64(len(rs))
}

func lateRatio(rs []row) float64 {
	n, d := 0, 0
	for _, r := range rs {
		n += r.LateNum
		d += r.DoneNum
	}
	if d == 0 {
		return 0
	}
	return float64(n) / float64(d)
}

// --- instance builders, mirroring cmd/eval so the sets match Gate 10/11/12 ---

func workloads(seed int64) []inst {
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
	burst.QueryCost = 20 * 158.25e-6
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

	return []inst{
		{name: "near_budget", cfg: near},
		{name: "burst", cfg: burst},
		{name: "outage", cfg: outage},
		{name: "sustained_overload", cfg: sustained},
	}
}

func coalesceWorkloads(seed int64) []inst {
	ws := cpuContended(seed)
	for i := range ws {
		ws[i].cfg.ELatestFrac = 0.5
		ws[i].cfg.EbytesPerEpoch = 2 << 20
		ws[i].name = "coalesce_" + ws[i].name
	}
	return ws
}

func cpuContended(seed int64) []inst {
	ws := workloads(seed)
	for i := range ws {
		ws[i].cfg.CCpu = 0.03
		ws[i].cfg.RCmd = 0.005
		ws[i].cfg.CCtl = 0.001
	}
	return ws
}

func gate11Instances() []inst {
	var out []inst
	for _, rm := range []float64{0.85, 1.15} {
		for _, em := range []float64{0.75, 1.5} {
			ws := coalesceWorkloads(7)
			for i := range ws {
				ws[i].cfg.Nodes = 8
				ws[i].cfg.RatePerNode = int(float64(ws[i].cfg.RatePerNode) * rm)
				ws[i].cfg.EbytesPerEpoch = int64(float64(ws[i].cfg.EbytesPerEpoch) * em)
				ws[i].name = fmt.Sprintf("%s_n%d_r%d_e%d", ws[i].name, 8, int(rm*1000), int(em*100))
				out = append(out, ws[i])
			}
		}
	}
	for _, n := range []int{1000, 1600} {
		for _, rm := range []float64{0.006, 0.01} {
			ws := coalesceWorkloads(7)
			for i := range ws {
				ws[i].cfg.Nodes = n
				ws[i].cfg.RatePerNode = int(float64(ws[i].cfg.RatePerNode) * rm)
				ws[i].name = fmt.Sprintf("%s_n%d_r%d_e%d", ws[i].name, n, int(rm*1000), 100)
				out = append(out, ws[i])
			}
		}
	}
	return out
}

func gate10Instances() []inst {
	var out []inst
	for _, n := range []int{1200, 1600, 2400, 3200} {
		ws := coalesceWorkloads(7)
		for i := range ws {
			ws[i].cfg.Nodes = n
			ws[i].cfg.RatePerNode = int(float64(ws[i].cfg.RatePerNode) * 0.006)
			ws[i].name = fmt.Sprintf("%s_n%d_r%d_e%d", ws[i].name, n, 6, 100)
			out = append(out, ws[i])
		}
	}
	return out
}

// s1Instances is a scale-valid synthetic family registered in
// PREREG-AMENDMENT-2.md: CCpu = 4.0 core, so the registered delta = +0.05 core
// is 1.3 % of P_opt and the probe is executable. It is M1 simulation only and
// is not T1/T2/T3 and not field evidence.
func s1Instances() []inst {
	var out []inst
	for _, rate := range []int{30000, 45000, 60000, 80000} {
		for _, eb := range []int64{2 << 20, 64 << 20} {
			cfg := schedsim.DefaultConfig()
			cfg.Seed = 7
			cfg.Nodes = 8
			cfg.RatePerNode = rate
			cfg.BurstNodes = 0
			cfg.CCpu = 4.0
			cfg.RCmd = 0.16
			cfg.CCtl = 0.01
			cfg.WMin = 0.02
			cfg.ELatestFrac = 0.5
			cfg.EbytesPerEpoch = eb
			cfg.QueryEvery = 12
			out = append(out, inst{name: fmt.Sprintf("s1_r%d_e%d", rate, eb>>20), cfg: cfg})
		}
	}
	return out
}

type traceParams struct {
	name string
	beta int
	bytes float64
	dtMS float64
}

func loadTraceParams(dir, split string) []traceParams {
	b, err := os.ReadFile(filepath.Join(dir, "esp32-trace-summary.csv"))
	if err != nil {
		fmt.Fprintf(os.Stderr, "load trace params: %v\n", err)
		os.Exit(1)
	}
	rows, err := csv.NewReader(strings.NewReader(string(b))).ReadAll()
	if err != nil {
		fmt.Fprintf(os.Stderr, "parse trace params: %v\n", err)
		os.Exit(1)
	}
	var out []traceParams
	for _, row := range rows[1:] {
		calibration := strings.Contains(row[0], "rate100-int100") ||
			strings.Contains(row[0], "rate200-int50") ||
			strings.Contains(row[0], "rate500-int100")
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
	return out
}

func envInstances(rhos, ccpus, nodess string, seeds int) []inst {
	var out []inst
	nodeList := []int{8}
	if nodess != "" {
		nodeList = nil
		for _, ns := range strings.Split(nodess, ",") {
			if v, err := strconv.Atoi(strings.TrimSpace(ns)); err == nil && v > 0 {
				nodeList = append(nodeList, v)
			}
		}
	}
	cores := []float64{4.0}
	if ccpus != "" {
		cores = nil
		for _, cs := range strings.Split(ccpus, ",") {
			if v, err := strconv.ParseFloat(strings.TrimSpace(cs), 64); err == nil {
				cores = append(cores, v)
			}
		}
	}
	for _, rs := range strings.Split(rhos, ",") {
		rho, err := strconv.ParseFloat(strings.TrimSpace(rs), 64)
		if err != nil {
			continue
		}
		for _, nn := range nodeList {
		for _, cc := range cores {
			for s := 1; s <= seeds; s++ {
			cfg := schedsim.DefaultConfig()
			cfg.Seed = int64(s)
			cfg.Nodes = nn
			cfg.RatePerNode = 45000
			cfg.BurstNodes = 0
			cfg.CCpu = cc
			cfg.RCmd = 0.16
			cfg.CCtl = 0.01
			cfg.WMin = 0.02
			cfg.ELatestFrac = 0.5
			cfg.EbytesPerEpoch = int64(rho * float64(8<<20))
			cfg.QueryEvery = 12
			out = append(out, inst{name: fmt.Sprintf("env_r%.2f_n%d_c%.2f_s%d", rho, nn, cc, s), cfg: cfg})
			}
		}
		}
	}
	return out
}

func traceInstances() []inst {
	base := "/home/namkhanh/VirtualBox VMs/CLOUD-3/CLOUD-3-GATEWAY/measurements"
	specs := [][2]string{
		{"esp32-trace-20261126", "calibration"},
		{"esp32-trace-20261126", "holdout"},
		{"esp32-trace-20261126-corpus2", "holdout2"},
		{"esp32-trace-20261126-corpus3", "holdout3"},
	}
	var out []inst
	for _, sp := range specs {
		for _, p := range loadTraceParams(filepath.Join(base, sp[0]), sp[1]) {
			cfg := schedsim.DefaultConfig()
			cfg.Seed = 7
			cfg.Nodes = 8
			cfg.RatePerNode = int(float64(p.beta) * 1000.0 / p.dtMS)
			cfg.BetaMax = p.beta
			cfg.BSample = int64(p.bytes / float64(p.beta))
			cfg.BNode = 4000
			cfg.BurstNodes = 0
			cfg.CCpu = 0.03
			cfg.RCmd = 0.005
			cfg.CCtl = 0.001
			cfg.WMin = 0.02
			cfg.ELatestFrac = 0.5
			cfg.EbytesPerEpoch = 2 << 20
			cfg.QueryEvery = 12
			out = append(out, inst{name: sp[1] + "_" + p.name, cfg: cfg})
		}
	}
	return out
}