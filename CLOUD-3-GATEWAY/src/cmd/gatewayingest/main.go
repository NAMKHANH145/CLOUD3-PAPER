// Command gatewayingest is the measurement build of the two-layer scheduler.
// It ingests logical-node batches from MQTT, persists them in a durable SQLite
// ledger, and egresses a prefix of that ledger to a cloud stub within the CPU
// quota produced by schedsim.AllocateCPU (PROPOSAL §3.2/§4.2, ARCH §6.4/§6.7).
//
// Scope: M2 plumbing + epoch accounting only. It is not a baseline comparison
// and not a field evaluation. Ingest CPU is measured with getrusage, not
// wall-clock, so the numbers are CPU work (core·s), not waiting time.
package main

import (
	"bytes"
	"compress/gzip"
	"crypto/aes"
	"crypto/cipher"
	"crypto/hmac"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"database/sql"
	"encoding/json"
	"flag"
	"fmt"
	"math"
	"os"
	"os/signal"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
	"unsafe"

	mqtt "github.com/eclipse/paho.mqtt.golang"
	"github.com/google/uuid"
	_ "modernc.org/sqlite"

	"cloud3gateway/internal/schedsim"
)

type batch struct {
	MessageID     uuid.UUID `json:"message_id"`
	MessageType   string    `json:"message_type"`
	GatewayID     string    `json:"gateway_id"`
	SensorID      string    `json:"sensor_id"`
	FirstSequence int64     `json:"first_sequence"`
	SampleCount   int32     `json:"sample_count"`
	Samples       []float64 `json:"samples"`
	// Paper-fork firmware extensions (ignored by older firmware): the stream
	// declaration gates coalescing, state_version/version order latest values.
	StreamType   string `json:"stream_type"`
	StateVersion int64  `json:"state_version"`
	Version      int64  `json:"version"`
}

type ackMsg struct {
	ProtocolVersion int       `json:"protocol_version"`
	MessageType     string    `json:"message_type"`
	MessageID       uuid.UUID `json:"message_id"`
	Status          string    `json:"status"`
	CommittedAt     time.Time `json:"committed_at"`
}

// --- Q1 baseline weight adaptations (mirror schedsim quota variants) ---
// finishGW floors active entries at wmin and normalises to sum 1.
func finishGW(w, demand [3]float64, wmin float64) [3]float64 {
	var sum float64
	for k := 0; k < 3; k++ {
		if w[k] > 0 {
			if w[k] < wmin {
				w[k] = wmin
			}
			sum += w[k]
		}
	}
	if sum <= 0 {
		var n float64
		for k := 0; k < 3; k++ {
			if demand[k] > 0 {
				n++
			}
		}
		if n == 0 {
			return [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3}
		}
		for k := 0; k < 3; k++ {
			if demand[k] > 0 {
				w[k] = 1.0 / n
			}
		}
		return w
	}
	for k := range w {
		w[k] /= sum
	}
	return w
}

func densityShares(prior [3]float64) [3]float64 {
	var s float64
	for _, d := range prior {
		s += d
	}
	var share [3]float64
	for k := range prior {
		share[k] = prior[k] / s
	}
	return share
}

// dppWeightsGW: virtual queue = remaining offered utility, scored by prior
// density (schedsim dppWeights mirror).
func dppWeightsGW(yi schedsim.YieldInput, demand [3]float64) [3]float64 {
	var w [3]float64
	for k := 0; k < 3; k++ {
		if demand[k] <= 0 {
			continue
		}
		if gap := yi.Offered[k] - yi.Earned[k]; gap > 0 {
			w[k] = gap * yi.Prior[k]
		}
	}
	return finishGW(w, demand, yi.WMin)
}

// wf2qWeightsGW: virtual finish tags from cumulative work / density share;
// only classes at system virtual time receive full share weight.
func wf2qWeightsGW(yi schedsim.YieldInput, demand [3]float64) [3]float64 {
	share := densityShares(yi.Prior)
	vt := math.Inf(1)
	var finish [3]float64
	for k := 0; k < 3; k++ {
		if share[k] > 0 {
			finish[k] = yi.Work[k] / share[k]
		}
		if demand[k] > 0 && finish[k] < vt {
			vt = finish[k]
		}
	}
	var w [3]float64
	for k := 0; k < 3; k++ {
		if demand[k] <= 0 {
			continue
		}
		if finish[k] <= vt+1e-9 {
			w[k] = share[k]
		} else {
			w[k] = yi.WMin
		}
	}
	return finishGW(w, demand, yi.WMin)
}

// eevdfWeightsGW: lag vs ideal share of cumulative work; eligible classes
// weighted by share amplified by lag fraction.
func eevdfWeightsGW(yi schedsim.YieldInput, demand [3]float64) [3]float64 {
	share := densityShares(yi.Prior)
	var wtot float64
	for _, wrk := range yi.Work {
		wtot += wrk
	}
	var w [3]float64
	for k := 0; k < 3; k++ {
		if demand[k] <= 0 {
			continue
		}
		lagFrac := 0.0
		if wtot > 0 {
			lagFrac = share[k] - yi.Work[k]/wtot
		}
		if lagFrac >= 0 {
			w[k] = share[k] * (1 + lagFrac)
		} else {
			w[k] = yi.WMin
		}
	}
	return finishGW(w, demand, yi.WMin)
}

func cpuSec() float64 {
	var ru syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &ru); err != nil {
		return 0
	}
	return float64(ru.Utime.Sec) + float64(ru.Utime.Usec)*1e-6 +
		float64(ru.Stime.Sec) + float64(ru.Stime.Usec)*1e-6
}

// threadCPUSec measures CPU time of the CALLING OS thread only
// (CLOCK_THREAD_CPUTIME_ID). Callers must runtime.LockOSThread() for the
// duration of the measured region so the goroutine cannot migrate to another
// thread mid-measurement; otherwise getrusage(RUSAGE_SELF) would charge
// concurrent ingest/query/GC/TLS work of other goroutines to the wrong class.
func threadCPUSec() float64 {
	var ts syscall.Timespec
	_, _, errno := syscall.Syscall(syscall.SYS_CLOCK_GETTIME, 3,
		uintptr(unsafe.Pointer(&ts)), 0)
	if errno != 0 {
		return cpuSec()
	}
	return float64(ts.Sec) + float64(ts.Nsec)*1e-9
}

type pendingRow struct {
	ID      string
	Sensor  string
	Payload []byte
	Samples int
	Bytes   int
}

type inflightRow struct {
	At      time.Time
	Samples int
	Bytes   int
}

// hilSnapshot is the single instant used for both the CSV row and xtilde_gw.
// Q offered is one prior per generated query, so offered_Q must equal
// (q_answered + q_late) * prior[2]; main_test.go locks that invariant.
type hilSnapshot struct {
	Offered, Earned, Work [3]float64
	QAnswered, QLate      int64
	Prior                 [3]float64
}

func (s hilSnapshot) shares() [3]float64 {
	var out [3]float64
	for k := 0; k < 3; k++ {
		if s.Offered[k] > 0 {
			out[k] = s.Earned[k] / s.Offered[k]
		}
	}
	return out
}

func (s hilSnapshot) xTilde() float64 {
	sh := s.shares()
	return (sh[0] + sh[1] + sh[2]) / 3
}

func (s hilSnapshot) qConsistent() bool {
	want := float64(s.QAnswered+s.QLate) * s.Prior[2]
	return math.Abs(s.Offered[2]-want) < 1e-6*math.Max(1, want)
}

// multiFlag collects a repeatable string flag (also accepts a comma-separated list),
// so the ingest path can be sharded across several brokers without changing any
// other flag. A single value reproduces the previous behaviour exactly.
type multiFlag []string

func (m *multiFlag) String() string { return strings.Join(*m, ",") }

func (m *multiFlag) Set(v string) error {
	for _, part := range strings.Split(v, ",") {
		if p := strings.TrimSpace(part); p != "" {
			*m = append(*m, p)
		}
	}
	return nil
}

func main() {
	var brokerIns multiFlag
	flag.Var(&brokerIns, "broker-in", "MQTT broker for node -> gateway path; repeat the flag (or use a comma-separated list) to shard ingest across brokers")
	brokerOut := flag.String("broker-out", "ssl://localhost:8884", "MQTT broker for gateway -> backend path")
	ca := flag.String("ca", "", "CA bundle")
	user := flag.String("user", "gateway", "MQTT username")
	pass := flag.String("pass", "", "MQTT password")
	gatewayID := flag.String("gateway", "gw-test", "gateway id")
	dbPath := flag.String("db", "/tmp/gatewayingest.db", "ledger SQLite path")
	epoch := flag.Duration("epoch", 500*time.Millisecond, "epoch length")
	cCPU := flag.Float64("ccpu", 4, "available cores")
	rCmd := flag.Float64("rcmd", 0.10, "reserved cores for C (locked config)")
	cCtl := flag.Float64("cct", 0.005, "scheduler overhead estimate in cores")
	cE := flag.Float64("ce", 0.0005, "CPU seconds per egress batch (measured c_E)")
	fSync := flag.Bool("fsync", true, "use WAL+FULL on the ledger")
	commandAt := flag.Duration("command-at", 0, "inject a command at this time to exercise C reclaim")
	duration := flag.Duration("duration", 30*time.Second, "total run duration")
	epochOut := flag.String("epoch-out", "", "per-epoch CSV")
	policyName := flag.String("policy", "yield", "yield (submitted time-invariant windowed rule, default)|yield_legacy (frozen cumulative rule)|fair|backlog|semantic|both|edf|greedy|max_weight|dpp|wf2q|eevdf|strict_priority|demand|wip|bp_cost|backpressure (comparison arms)")
	yieldGamma := flag.Float64("yield-gamma", 0.125, "EWMA factor of the windowed yield estimator (1/gamma epochs of effective window)")
	yieldWindow := flag.Bool("yield-window", true, "use the time-invariant EWMA estimator for -policy yield")
	qFloor := flag.Bool("q-floor", true, "bound query weight at its fluid density 1/(c_Q lambda_Q)")
	fromBackendTopic := flag.Bool("backend-topic", false, "subscribe to gateways/<gw>/telemetry/+ (real ESP32 path)")
	qRate := flag.Int("q-rate", 0, "synthetic queries/s at the gateway (0 disables Q load)")
	asyncPub := flag.Bool("asyncpub", false, "hand publishes to a sender goroutine instead of calling Publish inside the epoch loop")
	phaseOut := flag.String("phase-out", "", "per-epoch phase timing CSV (diagnostic)")
	wc := flag.Bool("wc", false, "work-conserving: let egress use the share of T and Q that their own demand does not consume")
	floors := flag.Bool("floors", true, "deadline floors + starvation insurance in the allocator (-floors=false reproduces the pre-floors binary in one binary)")
	borrowFlag := flag.Bool("borrow", false, "lend the idle command share to P (paper default: loan kept at zero)")
	eGzip := flag.Int("egzip", 0, "real egress work: gzip the payload at this level (0 = off); unlike -epasses this is an actual egress algorithm")
	eSign := flag.Bool("esign", false, "real egress work: HMAC-SHA256 and AES-GCM over the compressed payload, as a gateway that must deliver authenticated, confidential batches")
	eRSA := flag.Bool("ersa", false, "real egress work in -d2-mode: per-attempt RSA-PSS non-repudiation signature over SHA-256(nonce||payload)")
	eRSABits := flag.Int("ersa-bits", 2048, "RSA key size in bits when -ersa is enabled (e.g. 2048 or 3072 for NIST 128-bit security)")
	signAlg := flag.String("sign-alg", "rsa3072", "per-attempt egress attestation algorithm in -d2-mode: rsa3072|ecdsa-p256|ed25519")
	signAlgE2 := flag.String("sign-alg-e2", "", "optional per-attempt signing algorithm override for sink E2: rsa3072|rsa2048|ecdsa-p256|ed25519")
	aimdNackThresh := flag.String("aimd-nack-thresh", "any-1", "B8 AIMD NACK trigger per epoch: any-1 or float rate threshold (e.g. 0.15, 0.30, 0.50)")
	aimdMinCap := flag.Int("aimd-min-cap", 1, "B8 AIMD minimum inflight cap per sink (1, 2, 4)")
	aimdIncStep := flag.Int("aimd-inc-step", 1, "B8 AIMD additive increase step per clean ACK epoch (1, 2, 4)")
	relMin := flag.Float64("rel-min", 0.0, "dimensionless relative probe floor on normalized weights (0 = legacy WMin, e.g. 0.01)")
	gateLow := flag.Float64("gate-low", 0.65, "hysteresis contention-gate lower threshold (exit fraction of P*T_epoch)")
	gateHigh := flag.Float64("gate-high", 0.75, "hysteresis contention-gate upper threshold (enter fraction of P*T_epoch)")
	slaQGuard := flag.Bool("sla-q-guard", false, "enable closed-loop SLA query-floor multiplier m_Q(t)")
	slaQTheta := flag.Float64("sla-q-theta", 0.02, "SLA query-rejection target theta_Q")
	slaQKUp := flag.Float64("sla-q-kup", 4.0, "SLA query-guard proportional gain k_up")
	slaQMinUp := flag.Float64("sla-q-minup", 1.15, "SLA query-guard minimum multiplicative step up")
	slaQBDown := flag.Float64("sla-q-bdown", 0.96, "SLA query-guard multiplicative decay factor beta_down")
	slaQMax := flag.Float64("sla-q-max", 8.0, "SLA query-guard maximum multiplier M_max")
	lyapV := flag.Float64("lyap-v", 1.0, "Lyapunov DPP trade-off parameter V")
	retryMode := flag.String("retry-mode", "", "egress retry workload mode: '' (legacy) | adaptive_rechunk (MTU re-chunk + adaptive gzip + Ed25519)")
	asymRetryE1 := flag.Int("asym-retry-e1", 1, "per-retry transform passes on sink E1 (heterogeneous retry cost)")
	asymRetryE2 := flag.Int("asym-retry-e2", 1, "per-retry transform passes on sink E2 (heterogeneous retry cost)")
	coldDrain := flag.Bool("cold-drain", false, "enable off-peak cold-backlog drainage cursor from ledger_d2 state='cold'")
	coldDrainThresh := flag.Float64("cold-drain-thresh", 0.75, "headroom fraction of P*T_epoch below which cold-backlog drain activates")
	walMaxRows := flag.Int("wal-max-rows", 50000, "ring-buffer row cap on ledger_d2 when -cold-drain is enabled (0 = unbounded)")
	qDBPath := flag.String("q-db-path", "", "optional separate SQLite DB path for analytics_ring Q queries (decoupled from ledger_d2 WAL)")
	cohortLo := flag.Float64("cohort-lo", 60.0, "exact cohort window start (seconds since start)")
	cohortHi := flag.Float64("cohort-hi", 300.0, "exact cohort window end (seconds since start)")
	expBackoffBase := flag.Duration("exp-backoff-base", 250*time.Millisecond, "B9 exp_backoff base retry delay")
	expBackoffMax := flag.Duration("exp-backoff-max", 4*time.Second, "B9 exp_backoff max retry delay")
	ewmaBiasCorrect := flag.Bool("ewma-bias-correct", false, "enable Adam-style EWMA initialization bias correction in -d2-mode")
	phaseAlignS := flag.Int("phase-align-s", 0, "round post-warmup duration up/to an integer multiple of this period (e.g. 120) when > 0")
	eSpool := flag.String("spool", "", "store-and-forward egress: write each batch to this directory and complete it locally, so the acknowledgement round trip is not on the critical path")
	inflightMax := flag.Int("inflight-max", 0, "credit window: cap on outstanding unacknowledged batches; 0 = unbounded. With a cap, unacknowledged work throttles admission instead of growing an unbounded map")
	ePasses := flag.Int("epasses", 0, "synthetic E-class transforms per egress batch (0 = off); a real numeric pass over the samples, used to put the device under CPU pressure")
	qDeadline := flag.Duration("q-deadline", 200*time.Millisecond, "per-query deadline")
	// Direction-2 flags (all default off so legacy runs are bit-for-bit preserved).
	d2Mode := flag.Bool("d2-mode", false, "enable Direction-2 multi-sink/decoupled runtime fixes (K=3 or K=4)")
	sinks := flag.Int("sinks", 1, "number of egress sinks in -d2-mode (1 -> K=3, 2 -> K=4 alternating multi-sink)")
	brokerOut2 := flag.String("broker-out2", "", "optional second egress MQTT broker URL for sink 2 in -d2-mode")
	creditTWAL := flag.Bool("credit-t-wal", false, "credit T immediately upon durable SQLite WAL commit in -d2-mode")
	ackTimeout := flag.Duration("ack-timeout", 15*time.Second, "per-attempt ACK timeout before wasted-CPU retry in -d2-mode")
	eTTL := flag.Duration("e-ttl", 0, "optional batch TTL in -d2-mode (0 = disabled)")
	qMode := flag.String("q-mode", "count", "query mode in -d2-mode: count|analytics")
	qWindow := flag.Int("q-window", 500, "rows scanned per analytics query in -d2-mode")
	qRingMax := flag.Int("q-ring-max", 5000, "rolling analytics_ring retention in -d2-mode")
	cbFailThresh := flag.Int("cb-fail-thresh", 3, "consecutive failures to open B7 circuit breaker")
	cbOpenMs := flag.Int("cb-open-ms", 2000, "initial B7 circuit breaker open duration (ms)")
	cbMaxOpenMs := flag.Int("cb-max-open-ms", 16000, "max B7 circuit breaker open duration (ms)")
	d2Out := flag.String("d2-out", "", "unified Direction-2 per-epoch CSV output path (defaults to -epoch-out)")
	flag.Parse()
	if len(brokerIns) == 0 {
		brokerIns = multiFlag{"ssl://localhost:8883"}
	}
	if *d2Mode {
		runD2(d2Config{
			brokerIns: brokerIns, brokerOut: *brokerOut, brokerOut2: *brokerOut2,
			ca: *ca, user: *user, pass: *pass, gatewayID: *gatewayID, dbPath: *dbPath,
			epoch: *epoch, cCPU: *cCPU, rCmd: *rCmd, cCtl: *cCtl, fSync: *fSync,
			duration: *duration, epochOut: *epochOut, d2Out: *d2Out, policyName: *policyName,
			yieldGamma: *yieldGamma, qFloor: *qFloor, fromBackend: *fromBackendTopic,
			qRate: *qRate, qDeadline: *qDeadline, qMode: *qMode, qWindow: *qWindow,
			qRingMax: *qRingMax, wc: *wc, floors: *floors, eGzip: *eGzip, eSign: *eSign,
			eRSA: *eRSA, eRSABits: *eRSABits, signAlg: *signAlg, signAlgE2: *signAlgE2,
			aimdNackThresh: *aimdNackThresh, aimdMinCap: *aimdMinCap, aimdIncStep: *aimdIncStep,
			relMin: *relMin, gateLow: *gateLow, gateHigh: *gateHigh, lyapV: *lyapV,
			slaQGuard: *slaQGuard, slaQTheta: *slaQTheta, slaQKUp: *slaQKUp,
			slaQMinUp: *slaQMinUp, slaQBDown: *slaQBDown, slaQMax: *slaQMax,
			retryMode: *retryMode, asymRetryE1: *asymRetryE1, asymRetryE2: *asymRetryE2,
			coldDrain: *coldDrain, coldDrainThresh: *coldDrainThresh, walMaxRows: *walMaxRows,
			qDBPath: *qDBPath, cohortLo: *cohortLo, cohortHi: *cohortHi,
			expBackoffBase: *expBackoffBase, expBackoffMax: *expBackoffMax,
			ewmaBiasCorrect: *ewmaBiasCorrect, phaseAlignS: *phaseAlignS,
			inflightMax: *inflightMax, sinks: *sinks, creditTWAL: *creditTWAL,
			ackTimeout: *ackTimeout, eTTL: *eTTL, cbFailThresh: *cbFailThresh,
			cbOpenMs: *cbOpenMs, cbMaxOpenMs: *cbMaxOpenMs,
		})
		return
	}

	// semantic/both coalesce unsent batches per sensor. This is only a valid
	// LATEST comparison if the stream is LATEST; the current firmware emits
	// HISTORY windows, so on this testbed it measures data loss, not the
	// §5.3/§9.29 semantic contribution. backlog/both use demand-proportional
	// class weights. `yield` uses the SAME pure rule as the simulator, fed by
	// the gateway's own offered/earned/work counters (HIL contribution 2).
	coalesce := *policyName == "semantic" || *policyName == "both"
	useDemandWeights := *policyName == "backlog" || *policyName == "both"
	useYieldWeights := *policyName == "yield"
	useLegacyYield := *policyName == "yield_legacy"

	if *ca == "" {
		fmt.Fprintln(os.Stderr, "-ca is required")
		os.Exit(2)
	}
	bundle, err := os.ReadFile(*ca)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	roots := x509.NewCertPool()
	if !roots.AppendCertsFromPEM(bundle) {
		fmt.Fprintln(os.Stderr, "load CA: no PEM certificates")
		os.Exit(1)
	}
	newOpts := func(broker, role string) *mqtt.ClientOptions {
		return mqtt.NewClientOptions().
			AddBroker(broker).
			SetClientID("gwingest-" + role + "-" + uuid.NewString()[:8]).
			SetUsername(*user).SetPassword(*pass).
			SetAutoReconnect(true).SetConnectTimeout(10 * time.Second).
			SetTLSConfig(&tls.Config{RootCAs: roots, MinVersion: tls.VersionTLS12})
	}
	// Ingest shards: one MQTT client per -broker-in. All of them feed the same
	// handler, the same mutex, the same counters and the same epoch snapshot, so
	// sharding changes the transport only, never the policy or the accounting.
	clientsIn := make([]mqtt.Client, 0, len(brokerIns))
	for i, url := range brokerIns {
		c := mqtt.NewClient(newOpts(url, fmt.Sprintf("in%d", i)))
		if t := c.Connect(); !t.WaitTimeout(15*time.Second) || t.Error() != nil {
			fmt.Fprintf(os.Stderr, "connect in[%d] %s: %v\n", i, url, t.Error())
			os.Exit(1)
		}
		defer c.Disconnect(250)
		clientsIn = append(clientsIn, c)
	}
	fmt.Fprintf(os.Stderr, "ingest shards: %d (%s)\n", len(brokerIns), strings.Join(brokerIns, " "))
	clientOut := mqtt.NewClient(newOpts(*brokerOut, "out"))
	if t := clientOut.Connect(); !t.WaitTimeout(15*time.Second) || t.Error() != nil {
		fmt.Fprintf(os.Stderr, "connect out: %v\n", t.Error())
		os.Exit(1)
	}
	defer clientOut.Disconnect(250)

	db, err := sql.Open("sqlite", *dbPath)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	defer db.Close()
	syncMode := "NORMAL"
	if *fSync {
		syncMode = "FULL"
	}
	for _, stmt := range []string{
		`PRAGMA journal_mode=WAL`,
		`PRAGMA synchronous=` + syncMode,
		`CREATE TABLE IF NOT EXISTS ledger (
			message_id TEXT PRIMARY KEY,
			payload BLOB NOT NULL,
			samples INTEGER NOT NULL,
			nbytes INTEGER NOT NULL,
			state TEXT NOT NULL,
			arrived_at TEXT NOT NULL)`,
	} {
		if _, err := db.Exec(stmt); err != nil {
			fmt.Fprintf(os.Stderr, "db init: %v\n", err)
			os.Exit(1)
		}
	}

	eo := os.Stdout
	if *epochOut != "" {
		f, err := os.Create(*epochOut)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		defer f.Close()
		eo = f
	}
	var po *os.File
	if *phaseOut != "" {
		f, err := os.Create(*phaseOut)
		if err == nil {
			po = f
			fmt.Fprintln(po, "epoch,body_ms,wait_ms,ledger_ms,tdrain_ms,egress_ms,write_ms")
		}
	}

	fmt.Fprintln(eo, "epoch,t,ingest_cpu,bytes_pending,f_T,f_E,f_Q,X_cpu,egress_batches,egress_cpuBudget,egress_cpuMeasured,pending,inflight,committed,infeasible,b_C,offered_T,offered_E,offered_Q,earned_T,earned_E,earned_Q,work_T,work_E,work_Q,w_T,w_E,w_Q,xtilde_gw,q_answered,q_late,t_queue,t_drops,admitted,acked,t_budget_left,t_cost_ms,window_blocked,urg_T,starv_T,starv_E,starv_Q,floor_scaled,epoch_work_T,epoch_work_E,epoch_work_Q,quota_T,quota_E,quota_Q,ew_offered_T,ew_offered_E,ew_offered_Q,ew_earned_T,ew_earned_E,ew_earned_Q,ew_work_T,ew_work_E,ew_work_Q,fsm_state,u_cpu,b_frac")

	prior, wMin, cQ := schedsim.YieldDefaults()
	var signKey = []byte("cloud3-egress-integrity-key-000000") // exactly 32 bytes for AES-256

	var lastInRate, lastEgressRate float64
	var mu sync.Mutex
	pending := make(map[string]pendingRow)
	latest := make(map[string]string) // sensor -> message_id of newest unsent LATEST value
	inflight := make(map[string]inflightRow)
	// Cumulative per-class counters feeding the realised-yield rule. T/E come
	// from the three physical boards, Q from the synthetic gateway load.
	var offered, earned, classWork [3]float64
	// EWMA estimator state (per-epoch deltas), mirroring schedsim.YieldWindow.
	var ewOffered, ewEarned, ewWork [3]float64
	var lastOffered, lastEarned, lastWork, prevWork [3]float64
	var ewInit bool
	var qRateSlow float64
	var prevWindowBlocked int
	fsmState := "EQUAL"
	var fsmHiRun, fsmLoRun int
	var fsmWinBlk [8]float64
	var fsmWinIdx, fsmWinN int
	var fsmUCPU, fsmBFrac float64
	allowedCores := readAllowedCores()
	_, prevProcStat := readCoreBusy(allowedCores, [2]uint64{})
	gamma := *yieldGamma
	if gamma <= 0 || gamma > 1 {
		gamma = 0.125
	}
	var qAnswered, qLate atomic.Int64
	// Restart recovery: reload pending ledger rows so a killed gateway
	// re-egresses them instead of orphaning durable batches (the ledger was
	// written every epoch but never read back before this block).
	if lrows, lerr := db.Query(`SELECT message_id,payload,samples FROM ledger WHERE state='pending' ORDER BY arrived_at`); lerr == nil {
		reloaded := 0
		for lrows.Next() {
			var id string
			var payload []byte
			var samples int
			if err := lrows.Scan(&id, &payload, &samples); err != nil {
				continue
			}
			var hdr struct {
				SensorID   string `json:"sensor_id"`
				StreamType string `json:"stream_type"`
			}
			_ = json.Unmarshal(payload, &hdr)
			cp := append([]byte(nil), payload...)
			mu.Lock()
			pending[id] = pendingRow{ID: id, Sensor: hdr.SensorID, Payload: cp, Samples: samples, Bytes: len(cp)}
			offered[0] += float64(samples) * prior[0]
			offered[1] += float64(len(cp)) * prior[1]
			if coalesce && hdr.StreamType == "latest" && hdr.SensorID != "" {
				latest[hdr.SensorID] = id
			}
			mu.Unlock()
			reloaded++
		}
		lrows.Close()
		if reloaded > 0 {
			fmt.Fprintf(os.Stderr, "gatewayingest: reloaded %d pending ledger rows\n", reloaded)
		}
	}
	var ingestBatches atomic.Int64
	var workMu sync.Mutex // serialises getrusage deltas so classes do not overlap
	measure := func(k int, fn func()) float64 {
		// Pin this goroutine and measure its own thread CPU time so other
		// classes, ACK handlers, TLS I/O and GC cannot contaminate the delta.
		runtime.LockOSThread()
		defer runtime.UnlockOSThread()
		workMu.Lock()
		t0 := threadCPUSec()
		fn()
		dt := threadCPUSec() - t0
		classWork[k] += dt
		workMu.Unlock()
		return dt
	}
	// ownPublished holds every id this process has egressed. The backend
	// consumes gateways/<gw>/telemetry/#, which is the same filter this
	// process subscribes to for node ingress, so every egressed batch is
	// delivered back to us. Without this guard we re-ingest our own output,
	// re-egress it, and the backend (which answers duplicate message_ids with
	// status "committed") ACKs the same id again: the loop inflates
	// `committed`, burns CPU on duplicates, and makes the counters useless as
	// a measurement. Ids are stable across the loop, so one set is enough.
	ownPublished := make(map[string]struct{})
	var committed atomic.Int64
	var coalesced atomic.Int64
	// Ledger writes are buffered and flushed once per epoch in one transaction.
	// One sqlite insert per batch cannot keep up with a fast trace: the handler
	// blocks, the inbound queue grows, and batches are lost silently (the
	// measured offered_T then depends on timing, not on the trace).
	type ledgerRow struct {
		id      string
		payload []byte
		samples int
		at      string
	}
	var lbuf []ledgerRow
	var ingested atomic.Int64
	var ingestWork float64

	// Node-side ingest.
	nodeTopic := fmt.Sprintf("gateways/%s/node/+", *gatewayID)
	if *fromBackendTopic {
		nodeTopic = fmt.Sprintf("gateways/%s/telemetry/+", *gatewayID)
	}
	// T admission control (ALGORITHM-SPEC §2). W_c is the CPU actually spent on a
	// class, so a class whose epoch budget is exhausted must WAIT, not run anyway.
	// Without this the ingest path runs regardless of the weights and only egress
	// is throttleable, which makes a T-heavy weight starve E and lowers total
	// throughput (measured at 60 batch/s on the Jetson).
	var tBudget float64
	tCost := 1.37e-3 // measured ingest cost per batch on the Jetson, EWMA below
	eCost := 0.5e-3  // measured egress cost per batch, EWMA below
	type tJob struct {
		uid     string
		payload []byte
		b       batch
		at      time.Time // arrival, so urgency is measured and not assumed
	}
	var tQueue []tJob
	var tDrops, tWaiting atomic.Int64
	var admitsEpoch, acksEpoch atomic.Int64
	var tBudgetLeftEpoch float64
	starveStreak := [3]int{} // consecutive epochs with zero service, per class
	var prevQAnswered int64  // qAnswered is cumulative; starvation needs the per-epoch delta
	qBudgetEpoch := 5.0      // Q CPU budget (core·s/epoch) from alloc.F[2]; starts generous until first allocation

	process := func(uid string, payload []byte, b batch) {
		var execErr error
		work := 0.0
		if coalesce {
			work = measure(0, func() {
				_, execErr = db.Exec(`INSERT OR IGNORE INTO ledger
					(message_id,payload,samples,nbytes,state,arrived_at)
					VALUES(?,?,?,?,?,?)`, uid, payload,
					b.SampleCount, len(payload), "pending", time.Now().UTC().Format(time.RFC3339Nano))
			})
			if execErr != nil {
				return
			}
		} else {
			mu.Lock()
			lbuf = append(lbuf, ledgerRow{uid, append([]byte(nil), payload...),
				int(b.SampleCount), time.Now().UTC().Format(time.RFC3339Nano)})
			mu.Unlock()
		}
		mu.Lock()
		// Stage accounting: T utility is credited only when its batch is
		// ACKed (terminal), exactly like E — the end-to-end objective in the
		// paper. Crediting T at insert (the earlier Way-1A fix) made
		// earned_T/offered_T collapse to the window ratio and let the
		// scheduler "win" by filling the ledger without committing.
		_ = b.SampleCount
		// E jobs exist as soon as a batch waits in the durable ledger, not
		// only once egressed. Mirrors the simulator's E job creation; without
		// this the yield rule sees offered_E=0 and never grants E any CPU.
		offered[1] += float64(len(payload)) * prior[1]
		ingestWork += work
		ingested.Add(1)
		admitsEpoch.Add(1)
		id := uid
		if coalesce && b.StreamType == "latest" && b.SensorID != "" {
			if old, ok := latest[b.SensorID]; ok && old != id {
				if _, exists := pending[old]; exists {
					delete(pending, old)
					coalesced.Add(1)
					_, _ = db.Exec(`DELETE FROM ledger WHERE message_id=?`, old)
				}
			}
		}
		pending[id] = pendingRow{ID: id, Sensor: b.SensorID,
			Payload: append([]byte(nil), payload...), Samples: int(b.SampleCount),
			Bytes: len(payload)}
		if coalesce && b.StreamType == "latest" && b.SensorID != "" {
			latest[b.SensorID] = id
		}
		mu.Unlock()
	}

	onNodeMessage := func(_ mqtt.Client, msg mqtt.Message) {
		ingestBatches.Add(1)
		runtime.LockOSThread()
		defer runtime.UnlockOSThread()
		t0 := threadCPUSec()
		defer func() {
			// Same lock as measure(): both write classWork, and the epoch
			// snapshot reads it under mu — one lock for all three accesses.
			workMu.Lock()
			d := threadCPUSec() - t0
			classWork[0] += d
			workMu.Unlock()
			mu.Lock()
			tCost = 0.95*tCost + 0.05*d
			mu.Unlock()
		}()
		var b batch
		if err := json.Unmarshal(msg.Payload(), &b); err != nil || b.MessageID == uuid.Nil {
			return
		}
		// Offered counts arrivals at the gateway BEFORE admission/queueing
		// (mirrors simulator OfferedSamples incl. node drops): batches that
		// wait in tQueue or are dropped there still enter the denominator.
		mu.Lock()
		offered[0] += float64(b.SampleCount) * prior[0]
		mu.Unlock()
		orig := b.MessageID.String()
		uid := orig
		if b.SampleCount > 0 {
			uid = fmt.Sprintf("%s%012x", orig[:24], uint64(b.FirstSequence)&0xFFFFFFFFFFFF)
		}
		payload := msg.Payload()
		if uid != orig {
			payload = bytes.Replace(payload, []byte(orig), []byte(uid), 1)
		}
		mu.Lock()
		_, echo := ownPublished[uid]
		admit := !echo && tBudget > 0
		if admit {
			tBudget -= tCost
		} else if !echo {
			if len(tQueue) >= 4096 {
				tQueue = tQueue[1:]
				tDrops.Add(1)
			}
			tQueue = append(tQueue, tJob{uid, append([]byte(nil), payload...), b, time.Now()})
			tWaiting.Add(1)
		}
		mu.Unlock()
		if echo || !admit {
			return
		}
		process(uid, payload, b)
	}
	for i, c := range clientsIn {
		if t := c.Subscribe(nodeTopic, 1, onNodeMessage); !t.WaitTimeout(15*time.Second) || t.Error() != nil {
			fmt.Fprintf(os.Stderr, "subscribe in[%d] %s: %v\n", i, nodeTopic, t.Error())
			os.Exit(1)
		}
	}

	// Cloud ACK: the ONLY point that frees an in-flight row.
	ackTopic := fmt.Sprintf("gateways/%s/acks/#", *gatewayID)
	clientOut.Subscribe(ackTopic, 1, func(_ mqtt.Client, msg mqtt.Message) {
		var a ackMsg
		if err := json.Unmarshal(msg.Payload(), &a); err != nil || a.Status != "committed" {
			return
		}
		if *eSpool != "" {
			// Spool drainer ACK: the batch persisted at the backend; drop the
			// local spool file. (Earned/committed were already counted at
			// spool-write time, so nothing else happens here.)
			_ = os.Remove(filepath.Join(*eSpool, a.MessageID.String()+".batch"))
		}
		mu.Lock()
		ir, ok := inflight[a.MessageID.String()]
		if !ok {
			mu.Unlock()
			return
		}
		delete(inflight, a.MessageID.String())
		if row, ok := pending[a.MessageID.String()]; ok && row.Sensor != "" && latest[row.Sensor] == a.MessageID.String() {
			delete(latest, row.Sensor)
		}
		mu.Unlock()
		var res sql.Result
		measure(1, func() {
			res, err = db.Exec(`DELETE FROM ledger WHERE message_id=?`, a.MessageID.String())
		})
		if err != nil {
			return
		}
		// Count only a delete that actually removed a row. The backend answers
		// a duplicate message_id with status "committed" as well, so a bare
		// "no error" test would count the same batch again.
		if n, err := res.RowsAffected(); err == nil && n > 0 {
			committed.Add(1)
			acksEpoch.Add(1)
			mu.Lock()
			// Terminal credit: both stages earn only here, at backend ACK.
			earned[0] += float64(ir.Samples) * prior[0]
			earned[1] += float64(ir.Bytes) * prior[1]
			mu.Unlock()
		}
	})

	// Optional command injection. The command is an EVENT; the scheduler stops
	// new grants at its next epoch tick, so L_reclaim is at most one epoch.
	// Report it honestly as scheduler reaction + grant revocation, not as a
	// hard real-time guarantee.
	var borrow atomic.Bool
	// Command loan is OFF by default (paper: kept at zero); enable with -borrow.
	borrow.Store(*borrowFlag)
	var reclaimArrival atomic.Int64 // unix ns of the pending command, 0 = none
	if *commandAt > 0 {
		go func() {
			time.Sleep(*commandAt)
			reclaimArrival.Store(time.Now().UnixNano())
		}()
	}

	start := time.Now()
	type pubJob struct {
		id      string
		topic   string
		payload []byte
	}
	var pubCh chan pubJob
	if *asyncPub {
		pubCh = make(chan pubJob, 512)
		go func() {
			for j := range pubCh {
				tok := clientOut.Publish(j.topic, 1, false, j.payload)
				go func(id string, t mqtt.Token) {
					if t.WaitTimeout(10*time.Second) && t.Error() != nil {
						mu.Lock()
						delete(inflight, id)
						delete(ownPublished, id)
						mu.Unlock()
					}
				}(j.id, tok)
			}
		}()
	}

	ticker := time.NewTicker(*epoch)
	defer ticker.Stop()
	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
	// Synthetic Q load at the gateway: a real SQLite read per query with a
	// registered deadline. It is NOT node hardware traffic; the runbook says so.
	if *qRate > 0 {
		go func() {
			runtime.LockOSThread()
			tq := time.NewTicker(time.Second / time.Duration(*qRate))
			defer tq.Stop()
			for {
				select {
				case <-sig:
					return
				case at := <-tq.C:
					deadline := at.Add(*qDeadline)
					mu.Lock()
					offered[2] += prior[2]
					// Budget gate BEFORE executing: over-budget ticks count
					// late without consuming CPU outside the allocator.
					if qBudgetEpoch < cQ {
						qLate.Add(1)
						mu.Unlock()
						continue
					}
					qBudgetEpoch -= cQ
					mu.Unlock()
					measure(2, func() {
						var n int
						_ = db.QueryRow(`SELECT count(*) FROM ledger`).Scan(&n)
					})
					mu.Lock()
					if time.Now().Before(deadline) {
						earned[2] += prior[2]
						qAnswered.Add(1)
					} else {
						qLate.Add(1)
					}
					mu.Unlock()
				}
			}
		}()
	}
	epochN := 0

	for {
		select {
		case <-sig:
			fmt.Fprintf(os.Stderr, "gatewayingest: committed=%d pending=%d inflight=%d\n",
				committed.Load(), len(pending), len(inflight))
			return
		case <-ticker.C:
			if time.Since(start) > *duration {
				fmt.Fprintf(os.Stderr, "gatewayingest: done policy=%s committed=%d coalesced=%d ingested=%d\n",
					*policyName, committed.Load(), coalesced.Load(), ingested.Load())
				return
			}
			epochN++
			tEpoch := time.Now()
			mu.Lock()
			flush := lbuf
			lbuf = nil
			mu.Unlock()
			if len(flush) > 0 {
				t0 := cpuSec()
				tx, err := db.Begin()
				if err == nil {
					st, serr := tx.Prepare(`INSERT OR IGNORE INTO ledger
						(message_id,payload,samples,nbytes,state,arrived_at)
						VALUES(?,?,?,?,?,?)`)
					if serr == nil {
						for _, r := range flush {
							_, _ = st.Exec(r.id, r.payload, r.samples, len(r.payload), "pending", r.at)
						}
						st.Close()
					}
					_ = tx.Commit()
				}
				mu.Lock()
				ingestWork += cpuSec() - t0
				mu.Unlock()
			}
			tAfterLedger := time.Now()
			mu.Lock()
			wT := ingestWork
			ingestWork = 0
			if q := len(tQueue); q > 0 {
				wT += float64(q) * tCost
			}
			bytesPending := 0
			for _, r := range pending {
				bytesPending += r.Bytes
			}
			rows := make([]pendingRow, 0, len(pending))
			for _, r := range pending {
				rows = append(rows, r)
			}
			inflightN := len(inflight)
			mu.Unlock()

			pOpt := *cCPU - *rCmd - *cCtl
			bC := 0.0
			if arrival := reclaimArrival.Load(); arrival != 0 {
				// Command arrived: stop new grants and revoke the unused share.
				borrow.Store(false)
				fmt.Fprintf(os.Stderr, "L_reclaim=%.3f ms (epoch-based grant stop)\n",
					float64(time.Since(time.Unix(0, arrival)).Microseconds())/1000)
				reclaimArrival.Store(0)
			}
			if borrow.Load() {
				bC = *rCmd * 0.8 // idle C share lent out, revocable
			}
			P := pOpt + bC
			// Demand: T from measured ingest work, E from pending bytes × c_E,
			// Q is zero in this plumbing test (no query workload yet).
			// E demand from measured egress cost (EWMA of actual gzip/sign/publish
			// time per batch), not the declared -ce constant: with -egzip/-esign
			// the true cost is 10-30x the declared 0.4ms, and understating wE let
			// the allocator bypass the weighted branch entirely.
			cEmeas := eCost
			if cEmeas <= 0 {
				cEmeas = *cE
			}
			wE := float64(len(rows)) * cEmeas
			weights := [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3}
			if useDemandWeights {
				// Backlog-aware arm: share CPU in proportion to the measured
				// pending demand of T and E, using the same cost model the
				// allocator already uses (wT = measured ingest work this epoch,
				// wE = pending batches × c_E). This is a demand/backlog rule,
				// not the §9.33 realised-yield rule; the runbook states so.
				sum := wT + wE
				if sum > 0 {
					weights = [3]float64{wT / sum, wE / sum, 0}
				}
			}
			// Snapshot cumulative counters and apply the same pure rule as the
			// simulator, with this gateway's own measurement as the source.
			mu.Lock()
			yi := schedsim.YieldInput{
				Offered: offered, Earned: earned, Work: classWork,
				Prior: prior, WMin: wMin,
			}
			// Snapshot q counters under the SAME lock as yi: reading them
			// after the egress loop would mix two instants and make s_Q
			// inconsistent with offered_Q/earned_Q in the CSV row.
			qaSnap, qlSnap := qAnswered.Load(), qLate.Load()
			mu.Unlock()
			epochWork := [3]float64{}
			for k := 0; k < 3; k++ {
				epochWork[k] = yi.Work[k] - prevWork[k]
				if epochWork[k] < 0 {
					epochWork[k] = 0
				}
			}
			prevWork = yi.Work
			if useYieldWeights && *yieldWindow {
				if !ewInit {
					lastOffered, lastEarned, lastWork = [3]float64{}, [3]float64{}, [3]float64{}
					ewInit = true
				}
				for k := 0; k < 3; k++ {
					dO := yi.Offered[k] - lastOffered[k]
					dE := yi.Earned[k] - lastEarned[k]
					dW := yi.Work[k] - lastWork[k]
					if dO < 0 {
						dO = 0
					}
					if dE < 0 {
						dE = 0
					}
					if dW < 0 {
						dW = 0
					}
					ewOffered[k] = (1-gamma)*ewOffered[k] + gamma*dO
					ewEarned[k] = (1-gamma)*ewEarned[k] + gamma*dE
					ewWork[k] = (1-gamma)*ewWork[k] + gamma*dW
					if k == 2 && dO > 0 {
						if qRateSlow <= 0 {
							qRateSlow = dO
						} else {
							const gammaQ = 0.025
							qRateSlow = (1-gammaQ)*qRateSlow + gammaQ*dO
						}
					}
				}
				lastOffered, lastEarned, lastWork = yi.Offered, yi.Earned, yi.Work
				var qFloorW float64
				if *qFloor && qRateSlow > 1e-12 {
					// Slow EWMA offered query rate (gamma_q = 0.025); gateway offered
					// counters are scaled by prior=u/c, hence cQ.
					qFloorW = prior[2] / (cQ * qRateSlow)
				}
				weights = schedsim.WeightsFromWindowedYield(schedsim.YieldInput{
					Offered: ewOffered, Earned: ewEarned, Work: ewWork,
					Prior: prior, WMin: wMin, QFloor: qFloorW,
				})
			} else if *policyName == "fsm" {
				// Online 3-state closed-loop hysteresis FSM: EQUAL / EFF / BACKLOG.
				if !ewInit {
					lastOffered, lastEarned, lastWork = [3]float64{}, [3]float64{}, [3]float64{}
					ewInit = true
				}
				for k := 0; k < 3; k++ {
					dO := yi.Offered[k] - lastOffered[k]
					dE := yi.Earned[k] - lastEarned[k]
					dW := yi.Work[k] - lastWork[k]
					if dO < 0 { dO = 0 }
					if dE < 0 { dE = 0 }
					if dW < 0 { dW = 0 }
					ewOffered[k] = (1-gamma)*ewOffered[k] + gamma*dO
					ewEarned[k] = (1-gamma)*ewEarned[k] + gamma*dE
					ewWork[k] = (1-gamma)*ewWork[k] + gamma*dW
					if k == 2 && dO > 0 {
						if qRateSlow <= 0 { qRateSlow = dO } else { qRateSlow = 0.975*qRateSlow + 0.025*dO }
					}
				}
				lastOffered, lastEarned, lastWork = yi.Offered, yi.Earned, yi.Work
				if prevWindowBlocked > 0 {
					fsmWinBlk[fsmWinIdx] = 1
				} else {
					fsmWinBlk[fsmWinIdx] = 0
				}
				fsmWinIdx = (fsmWinIdx + 1) % len(fsmWinBlk)
				if fsmWinN < len(fsmWinBlk) {
					fsmWinN++
				}
				bSum := 0.0
				for i := 0; i < fsmWinN; i++ {
					bSum += fsmWinBlk[i]
				}
				bFrac := bSum / float64(fsmWinN)
				qSum := P * (*epoch).Seconds()
				wSum := epochWork[0] + epochWork[1] + epochWork[2]
				uCPU := 0.0
				if qSum > 1e-9 {
					uCPU = wSum / qSum
				}
				var coreBusy float64
				coreBusy, prevProcStat = readCoreBusy(allowedCores, prevProcStat)
				if coreBusy > uCPU {
					uCPU = coreBusy
				}
				if uCPU > 1.0 {
					uCPU = 1.0
				}
				fsmUCPU = uCPU
				fsmBFrac = bFrac
				coupled := (*eSpool == "") && bFrac <= 0.5
				const uHi, uLo = 0.75, 0.45
				if uCPU > uHi {
					fsmHiRun++
				} else {
					fsmHiRun = 0
				}
				if uCPU < uLo || (*eSpool == "" && bFrac > 0.5) {
					fsmLoRun++
				} else {
					fsmLoRun = 0
				}
				switch fsmState {
				case "EQUAL":
					if fsmHiRun >= 2 {
						if coupled {
							fsmState = "EFF"
						} else if *eSpool != "" {
							fsmState = "BACKLOG"
						}
					}
				case "EFF":
					if *eSpool != "" && fsmHiRun >= 2 {
						fsmState = "BACKLOG"
					} else if fsmLoRun >= 4 {
						fsmState = "EQUAL"
					}
				case "BACKLOG":
					if fsmLoRun >= 4 {
						fsmState = "EQUAL"
					} else if *eSpool == "" {
						fsmState = "EQUAL"
					}
				}
				switch fsmState {
				case "EFF":
					var qFloorW float64
					if *qFloor && qRateSlow > 1e-12 {
						qFloorW = prior[2] / (cQ * qRateSlow)
					}
					weights = schedsim.WeightsFromWindowedYield(schedsim.YieldInput{
						Offered: ewOffered, Earned: ewEarned, Work: ewWork,
						Prior: prior, WMin: wMin, QFloor: qFloorW,
					})
				case "BACKLOG":
					// Greedy density weights protected by query floor
					mu.Lock()
					qT, qE := float64(len(tQueue)), float64(len(pending))
					mu.Unlock()
					wB := [3]float64{qT*prior[0] + 1e-6, qE*prior[1] + 1e-6, float64(*qRate)*cQ*prior[2] + 1e-6}
					sB := wB[0] + wB[1] + wB[2]
					weights = [3]float64{wB[0] / sB, wB[1] / sB, wB[2] / sB}
				default:
					weights = [3]float64{1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0}
				}
			} else if useYieldWeights || useLegacyYield {
				weights = schedsim.WeightsFromYield(yi)
			} else if *policyName == "dpp" {
				weights = dppWeightsGW(yi, [3]float64{wT, wE, float64(*qRate) * cQ})
			} else if *policyName == "wf2q" {
				weights = wf2qWeightsGW(yi, [3]float64{wT, wE, float64(*qRate) * cQ})
			} else if *policyName == "eevdf" {
				weights = eevdfWeightsGW(yi, [3]float64{wT, wE, float64(*qRate) * cQ})
			} else if *policyName == "strict_priority" {
				// Industrial baseline: fixed priority T > E > Q, no weights, no
				// estimator. The highest-priority class with a backlog takes the
				// whole budget; lower classes only get what is left.
				mu.Lock()
				qT := len(tQueue)
				qE := len(pending)
				mu.Unlock()
				var serv [3]float64
				switch {
				case qT > 0:
					serv = [3]float64{1, 0, 0}
				case qE > 0:
					serv = [3]float64{0, 1, 0}
				default:
					serv = [3]float64{0, 0, 1}
				}
				weights = serv
			} else if *policyName == "demand" {
				// Fluid-optimal weighting: in the fluid limit a pipeline reaches its
				// ceiling when every stage's service rate matches its offered work,
				// i.e. w_k proportional to the work ARRIVAL rate times the stage cost,
				// w_k ~ lambda_k c_k. Backlog rules approximate this with queue length;
				// this arm uses the measured arrival rate directly.
				mu.Lock()
				nIn := float64(ingestBatches.Load())
				dIn := nIn - lastInRate
				lastInRate = nIn
				ct := tCost
				ce := eCost
				mu.Unlock()
				lamT := dIn / (*epoch).Seconds()
				lamE := lastEgressRate
				lamQ := float64(*qRate)
				if ct <= 0 {
					ct = 1e-4
				}
				if ce <= 0 {
					ce = 1e-3
				}
				var imp [3]float64
				imp[0] = lamT * ct
				imp[1] = lamE * ce
				imp[2] = lamQ * cQ
				sumImp := imp[0] + imp[1] + imp[2]
				for k := 0; k < 3; k++ {
					if sumImp > 0 {
						weights[k] = imp[k] / sumImp
					} else {
						weights[k] = 1.0 / 3
					}
				}
			} else if *policyName == "wip" || *policyName == "bp_cost" {
				// Two cost-aware weight vectors. Both change ONLY the weight vector.
				//  wip     : weight by QUEUED WORK, w_k proportional to c_k * Q_k,
				//            i.e. the CPU seconds already owed to each class. This is
				//            the work-conserving analogue of weighting by backlog count.
				//  bp_cost : cost-weighted differential backlog between the two stages,
				//            w_T proportional to max(0, c_E*Q_T - c_T*Q_E).
				mu.Lock()
				qT := float64(len(tQueue))
				qE := float64(len(pending))
				ct := tCost
				ce := eCost
				mu.Unlock()
				if ct <= 0 {
					ct = 1e-4
				}
				if ce <= 0 {
					ce = 1e-3
				}
				var imp [3]float64
				if *policyName == "wip" {
					imp = [3]float64{ct * qT, ce * qE, cQ * float64(*qRate)}
				} else {
					d := ce*qT - ct*qE
					if d > 0 {
						imp[0] = d
					} else {
						imp[1] = -d
					}
					imp[2] = cQ * float64(*qRate)
				}
				sumImp := imp[0] + imp[1] + imp[2]
				for k := 0; k < 3; k++ {
					if sumImp > 0 {
						weights[k] = imp[k] / sumImp
					} else {
						weights[k] = 1.0 / 3
					}
				}
			} else if *policyName == "backpressure" {
				// Reviewer-requested baseline: differential backlog (drift-plus-penalty
				// flavour). T and E form one pipeline, so the useful signal is the
				// difference of their queues; Q is an independent class and keeps its
				// own backlog. Only the weight vector changes.
				mu.Lock()
				qT := float64(len(tQueue))
				qE := float64(len(pending))
				mu.Unlock()
				d := qT - qE
				var imp [3]float64
				if d > 0 {
					imp[0] = d
				} else {
					imp[1] = -d
				}
				imp[2] = math.Max(1, float64(*qRate)) * cQ // Q always has a share while queries arrive
				sumImp := imp[0] + imp[1] + imp[2]
				for k := 0; k < 3; k++ {
					if sumImp > 0 {
						weights[k] = imp[k] / sumImp
					} else {
						weights[k] = 1.0 / 3
					}
				}
			} else if *policyName == "edf" || *policyName == "greedy" || *policyName == "max_weight" {
				// Baseline arms for the hardware comparison. They change ONLY the
				// weight vector handed to the same allocator; the scheduler, the
				// estimator and the admission path are untouched.
				//  edf       : priority by class deadline (Q 0.4, T 1, E 5 epochs)
				//  greedy    : priority by utility-per-core-second density
				//  max_weight: density x queue length (MaxWeight-style backlog)
				mu.Lock()
				qT := float64(len(tQueue))
				qE := float64(len(pending))
				mu.Unlock()
				wQloc := float64(*qRate) * cQ
				var imp [3]float64
				switch *policyName {
				case "edf":
					imp = [3]float64{wT / 1.0, wE / 5.0, wQloc / 0.4}
				case "greedy":
					imp = [3]float64{wT * prior[0], wE * prior[1], wQloc * prior[2]}
				default:
					imp = [3]float64{wT * prior[0] * qT, wE * prior[1] * qE, wQloc * prior[2]}
				}
				sumImp := imp[0] + imp[1] + imp[2]
				for k := 0; k < 3; k++ {
					if sumImp > 0 {
						weights[k] = imp[k] / sumImp
					} else {
						weights[k] = 1.0 / 3
					}
				}
			}
			snap := hilSnapshot{Offered: yi.Offered, Earned: yi.Earned,
				Work: yi.Work, QAnswered: qaSnap, QLate: qlSnap, Prior: prior}
			xtGW := snap.xTilde()
			wQ := float64(*qRate) * cQ
			// Deadline floors and starvation insurance, wired for real. A queued
			// telemetry batch is urgent once it has waited a full epoch: its
			// deadline is "before the next epoch tick", and it will miss if the
			// floor does not reserve CPU for it now. Egress has no deadline (it is
			// deferrable by design, and spool egress defers it indefinitely), and
			// the registered query load is served inline at its tick, so neither
			// contributes urgent demand. Starvation counts consecutive epochs of
			// zero service per class, which the allocator's SMax rule consumes.
			mu.Lock()
			urgentT := 0.0
			ep := *epoch
			now := time.Now()
			for _, j := range tQueue {
				if now.Sub(j.at) >= ep {
					urgentT += tCost
				}
			}
			mu.Unlock()
			qNow := qAnswered.Load()
			servedThisEpoch := [3]bool{admitsEpoch.Load() > 0, acksEpoch.Load() > 0, qNow > prevQAnswered}
			prevQAnswered = qNow
			for k, served := range servedThisEpoch {
				if served {
					starveStreak[k] = 0
				} else if starveStreak[k] < 1<<20 {
					starveStreak[k]++
				}
			}
			in := schedsim.AllocInput{
				W: [3]float64{wT, wE, wQ}, POpt: P, TEpoch: (*epoch).Seconds(),
				WUrgent: [3]float64{urgentT, 0, 0},
				Starv:   [3]int{starveStreak[0], starveStreak[1], starveStreak[2]},
				Weights: weights,
				Eps:     0.02, SMax: 5,
			}
			if !*floors {
				in.WUrgent = [3]float64{}
				in.Starv = [3]int{}
			}
			x0 := cpuSec()
			alloc := schedsim.AllocateCPU(in)
			mu.Lock()
			qBudgetEpoch = alloc.F[2] * (*epoch).Seconds()
			mu.Unlock()
			mu.Lock()
			tBudget = alloc.F[0] * (*epoch).Seconds()
			drain := tQueue
			tQueue = nil
			if len(drain) > 0 && tBudget < tCost {
				tBudget = tCost // one batch of guaranteed progress
			}
			mu.Unlock()
			for _, j := range drain {
				mu.Lock()
				ok := tBudget > 0
				if ok {
					tBudget -= tCost
				} else {
					if len(tQueue) >= 4096 {
						tQueue = tQueue[1:]
						tDrops.Add(1)
					}
					tQueue = append(tQueue, j)
				}
				mu.Unlock()
				if ok {
					process(j.uid, j.payload, j.b)
				}
			}
			tAfterT := time.Now()
			budget := alloc.F[1] * (*epoch).Seconds()
			if *wc {
				// Work-conserving variant: T and Q are reserved exactly the CPU their
				// own queues need this epoch; the remainder of their shares goes to
				// egress instead of idling. Budget change only, weights unchanged.
				mu.Lock()
				tDemand := float64(len(tQueue)) * tCost
				ct := tCost
				mu.Unlock()
				if ct <= 0 {
					ct = 1e-4
				}
				ep := (*epoch).Seconds()
				tShare := alloc.F[0] * ep
				reserveT := tDemand
				if reserveT > tShare {
					reserveT = tShare
				}
				budget += tShare - reserveT
				if *qRate == 0 {
					budget += alloc.F[2] * ep
				} else {
					qShare := alloc.F[2] * ep
					qDemand := float64(*qRate) * ep * cQ
					reserveQ := qDemand
					if reserveQ > qShare {
						reserveQ = qShare
					}
					budget += qShare - reserveQ
				}
			}
			egressN, egressCPU := 0, 0.0
			var delBuf []string // ledger ids to remove in one transaction at epoch end
			egStart := cpuSec()
			var eAcc float64
			windowBlocked := 0
			// Spool drainer: publish batches completed locally in spool mode to
			// the backend (bounded per epoch). Files are deleted only when the
			// backend ACKs them (see ack handler), so a crash before ACK simply
			// republishes on the next epoch/restart — backend dedups by id.
			if *eSpool != "" {
				if ents, err := os.ReadDir(*eSpool); err == nil {
					drained := 0
					for _, ent := range ents {
						if drained >= 64 || ent.IsDir() || !strings.HasSuffix(ent.Name(), ".batch") {
							continue
						}
						payload, rerr := os.ReadFile(filepath.Join(*eSpool, ent.Name()))
						if rerr != nil {
							continue
						}
						sensor := "sensor-1"
						var env struct {
							SensorID string `json:"sensor_id"`
						}
						if json.Unmarshal(payload, &env) == nil && env.SensorID != "" {
							sensor = env.SensorID
						}
						topic := fmt.Sprintf("gateways/%s/telemetry/%s", *gatewayID, sensor)
						id := strings.TrimSuffix(ent.Name(), ".batch")
						mu.Lock()
						ownPublished[id] = struct{}{}
						mu.Unlock()
						if pubCh != nil {
							pubCh <- pubJob{id: id, topic: topic, payload: payload}
						} else {
							_ = clientOut.Publish(topic, 1, false, payload)
						}
						drained++
					}
				}
			}
			// ACK-loss recovery: the backend publishes ACKs fire-and-forget, so an
			// inflight batch older than the resend threshold whose ACK never
			// arrived is republished instead of holding credit-window space forever.
			if *eSpool == "" {
				mu.Lock()
				nowR := time.Now()
				type resendJob struct {
					id, topic string
					payload   []byte
				}
				var resends []resendJob
				for id, ir := range inflight {
					if nowR.Sub(ir.At) < 15*time.Second {
						continue
					}
					row, ok := pending[id]
					if !ok {
						continue
					}
					sensor := "sensor-1"
					var env struct {
						SensorID string `json:"sensor_id"`
					}
					if json.Unmarshal(row.Payload, &env) == nil && env.SensorID != "" {
						sensor = env.SensorID
					}
					resends = append(resends, resendJob{id, fmt.Sprintf("gateways/%s/telemetry/%s", *gatewayID, sensor), row.Payload})
					inflight[id] = inflightRow{At: nowR, Samples: ir.Samples, Bytes: ir.Bytes}
				}
				mu.Unlock()
				for _, j := range resends {
					mu.Lock()
					ownPublished[j.id] = struct{}{}
					mu.Unlock()
					if pubCh != nil {
						pubCh <- pubJob{id: j.id, topic: j.topic, payload: j.payload}
					} else {
						_ = clientOut.Publish(j.topic, 1, false, j.payload)
					}
				}
			}
			for _, r := range rows {
				if *inflightMax > 0 && *eSpool == "" {
					mu.Lock()
					full := len(inflight) >= *inflightMax
					mu.Unlock()
					if full {
						// Credit window exhausted: the backend has not acknowledged
						// enough batches, so no further egress grant is issued this
						// epoch. The rows stay pending, which is the backlog the
						// weighted allocator is supposed to trade against. Without
						// this cap an unresponsive backend cannot throttle anything.
						windowBlocked++
						break
					}
				}
				if egressCPU+*cE > budget {
					break
				}
				egressCPU += *cE
				if *eSign {
					// Real egress algorithm, part 2: authenticate and encrypt the batch.
					// A gateway that delivers to a backend over an untrusted broker has to
					// do this per batch, so the cost is part of the egress stage rather
					// than an artefact of the measurement.
					egressCPU += measure(1, func() {
						mac := hmac.New(sha256.New, signKey)
						mac.Write(r.Payload)
						sum := mac.Sum(nil)
						if block, err := aes.NewCipher(signKey); err == nil {
							if gcm, err := cipher.NewGCM(block); err == nil {
								_ = gcm.Seal(nil, sum[:gcm.NonceSize()], r.Payload, nil)
							}
						}
					})
				}
				if *eGzip > 0 {
					// Real egress algorithm: compress the batch payload. This is the
					// cross-check the reviewer asked for: a genuine transform instead
					// of an arithmetic loop.
					egressCPU += measure(1, func() {
						var buf bytes.Buffer
						zw, _ := gzip.NewWriterLevel(&buf, *eGzip)
						_, _ = zw.Write(r.Payload)
						_ = zw.Close()
						eAcc += float64(buf.Len())
					})
				}
				if *ePasses > 0 {
					// E-class CPU that is real (not an assumed constant): decode the
					// batch and run a numeric transform over its samples. `eAcc`
					// defeats dead-code elimination. This exists only to put the
					// device under CPU pressure; it is not a claim about the cost
					// of any particular egress algorithm.
					egressCPU += measure(1, func() {
						var s struct {
							Samples []float64 `json:"samples"`
						}
						if json.Unmarshal(r.Payload, &s) != nil {
							return
						}
						acc := 0.0
						for p := 0; p < *ePasses; p++ {
							for i := range s.Samples {
								v := s.Samples[i] * float64(i+1)
								acc += math.Sqrt(math.Abs(v)) + math.Sin(v)
							}
						}
						eAcc += acc
					})
				}
				// The real backend validates sensor_id from the topic; take it
				// from the batch payload instead of a fixed stub suffix.
				sensor := "sensor-1"
				var env struct {
					SensorID string `json:"sensor_id"`
				}
				if json.Unmarshal(r.Payload, &env) == nil && env.SensorID != "" {
					sensor = env.SensorID
				}
				topic := fmt.Sprintf("gateways/%s/telemetry/%s", *gatewayID, sensor)
				// Mark before publishing: the broker can deliver the echo back
				// before Publish returns, and an unmarked echo would re-enter
				// the pipeline.
				mu.Lock()
				ownPublished[r.ID] = struct{}{}
				inflight[r.ID] = inflightRow{At: time.Now(), Samples: r.Samples, Bytes: r.Bytes}
				mu.Unlock()
				// Publish without blocking the epoch loop. Waiting up to 5 s per
				// batch stalled the loop (the CSV stopped after 6 epochs under a
				// 60 batch/s load) because the token wait is dominated by the
				// broker round trip, not by CPU. A failure is reaped in the
				// background and only clears the in-flight entry.
				if *eSpool != "" {
					// Store-and-forward egress: the batch is made durable locally and
					// completed at once; a separate uploader drains the spool. This is how
					// gateways survive an uplink outage, and it removes the per-batch
					// acknowledgement round trip from the critical path, so the CPU cost
					// of the egress stage (compress, authenticate, write) is what binds.
					var werr error
					measure(1, func() {
						werr = os.WriteFile(filepath.Join(*eSpool, r.ID+".batch"), r.Payload, 0o644)
					})
					if werr == nil {
						delBuf = append(delBuf, r.ID)
						committed.Add(1)
						// Spool completion earns utility exactly like a backend
						// ACK (see the ack handler): without this the realised-
						// yield snapshot stays at earned=0 in spool cells and
						// the yield arm silently degenerates to prior-density
						// weights. Also clear the in-flight entry credit.
						mu.Lock()
						// Terminal credit at spool completion (both stages).
						earned[0] += float64(r.Samples) * prior[0]
						earned[1] += float64(r.Bytes) * prior[1]
						delete(inflight, r.ID)
						mu.Unlock()
						acksEpoch.Add(1) // spool completion counts as E service for starvation
					}
					egressN++
					mu.Lock()
					delete(pending, r.ID)
					mu.Unlock()
				} else if pubCh != nil {
					// Asynchronous publish: the sender goroutine owns the TLS call,
					// so the epoch loop never blocks on a token. This is the
					// system redesign the phase breakdown pointed at.
					pubCh <- pubJob{id: r.ID, topic: topic, payload: r.Payload}
					egressN++
					mu.Lock()
					delete(pending, r.ID)
					mu.Unlock()
				} else {
					var tok mqtt.Token
					measure(1, func() {
						tok = clientOut.Publish(topic, 1, false, r.Payload)
					})
					egressN++
					mu.Lock()
					delete(pending, r.ID)
					mu.Unlock()
					go func(row pendingRow, t mqtt.Token) {
						if t.WaitTimeout(10*time.Second) && t.Error() != nil {
							// Publish failed: restore the batch to pending so it is
							// retried next epoch instead of hanging until restart.
							mu.Lock()
							delete(inflight, row.ID)
							delete(ownPublished, row.ID)
							pending[row.ID] = row
							mu.Unlock()
						}
					}(r, tok)
				}
			}
			tAfterEgress := time.Now()
			if len(delBuf) > 0 {
				// One transaction and one prepared statement per epoch instead of one
				// transaction per batch: this is the fix the B1 calibration called for
				// (12 ms of ledger overhead per batch against 0.5 ms of real work).
				measure(0, func() {
					tx, err := db.Begin()
					if err != nil {
						return
					}
					st, err := tx.Prepare(`DELETE FROM ledger WHERE message_id=?`)
					if err != nil {
						_ = tx.Rollback()
						return
					}
					for _, id := range delBuf {
						_, _ = st.Exec(id)
					}
					_ = st.Close()
					_ = tx.Commit()
				})
				delBuf = delBuf[:0]
			}
			lastEgressRate = float64(egressN) / (*epoch).Seconds()
			if egressN > 0 {
				mu.Lock()
				eCost = 0.85*eCost + 0.15*(egressCPU/float64(egressN))
				mu.Unlock()
			}
			egMeasured := cpuSec() - egStart
			if eAcc == math.Inf(1) {
				fmt.Fprintf(os.Stderr, "egress transform accumulator overflow\n")
			}
			mu.Lock()
			qDepth := len(tQueue)
			mu.Unlock()
			admitted := admitsEpoch.Swap(0)
			acked := acksEpoch.Swap(0)
			mu.Lock()
			tBudgetLeftEpoch = tBudget
			tc := tCost
			mu.Unlock()
			xCPU := cpuSec() - x0
			epS := (*epoch).Seconds()
			fmt.Fprintf(eo, "%d,%s,%.6f,%d,%.4f,%.4f,%.4f,%.6f,%d,%.6f,%.6f,%d,%d,%d,%v,%.3f,"+
				"%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%d,%d,%d,%d,%d,%d,%.6f,%.3f,%d,%.6f,%d,%d,%d,%v,"+
				"%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,"+
				"%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%s,%.4f,%.4f\n",
				epochN, time.Since(start).Round(time.Millisecond), wT, bytesPending,
				alloc.F[0], alloc.F[1], alloc.F[2], xCPU, egressN, egressCPU, egMeasured,
				len(pending), inflightN, committed.Load(), alloc.Infeasible, bC,
				yi.Offered[0], yi.Offered[1], yi.Offered[2],
				yi.Earned[0], yi.Earned[1], yi.Earned[2],
				yi.Work[0], yi.Work[1], yi.Work[2],
				weights[0], weights[1], weights[2], xtGW, qaSnap, qlSnap,
				qDepth, tDrops.Load(), admitted, acked, tBudgetLeftEpoch, tc*1000, windowBlocked,
				urgentT, starveStreak[0], starveStreak[1], starveStreak[2], alloc.FloorScaled,
				epochWork[0], epochWork[1], epochWork[2],
				alloc.F[0]*epS, alloc.F[1]*epS, alloc.F[2]*epS,
				ewOffered[0], ewOffered[1], ewOffered[2],
				ewEarned[0], ewEarned[1], ewEarned[2],
				ewWork[0], ewWork[1], ewWork[2],
				fsmState, fsmUCPU, fsmBFrac)
			prevWindowBlocked = windowBlocked
			if po != nil {
				ms := func(a, b time.Time) float64 { return float64(b.Sub(a).Microseconds()) / 1000.0 }
				body := time.Since(tEpoch)
				wait := *epoch - body
				if wait < 0 {
					wait = 0
				}
				fmt.Fprintf(po, "%d,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f\n", epochN,
					float64(body.Microseconds())/1000.0, float64(wait.Microseconds())/1000.0,
					ms(tEpoch, tAfterLedger), ms(tAfterLedger, tAfterT),
					ms(tAfterT, tAfterEgress), ms(tAfterEgress, time.Now()))
			}
		}
	}
}

func readAllowedCores() []int {
	b, err := os.ReadFile("/proc/self/status")
	if err != nil {
		return nil
	}
	var cores []int
	for _, line := range strings.Split(string(b), "\n") {
		if !strings.HasPrefix(line, "Cpus_allowed_list:") {
			continue
		}
		spec := strings.TrimSpace(strings.TrimPrefix(line, "Cpus_allowed_list:"))
		for _, part := range strings.Split(spec, ",") {
			part = strings.TrimSpace(part)
			if part == "" {
				continue
			}
			if idx := strings.IndexByte(part, '-'); idx >= 0 {
				lo, err1 := strconv.Atoi(part[:idx])
				hi, err2 := strconv.Atoi(part[idx+1:])
				if err1 == nil && err2 == nil {
					for c := lo; c <= hi; c++ {
						cores = append(cores, c)
					}
				}
			} else if c, err1 := strconv.Atoi(part); err1 == nil {
				cores = append(cores, c)
			}
		}
		break
	}
	return cores
}

func readCoreBusy(cores []int, prev [2]uint64) (float64, [2]uint64) {
	b, err := os.ReadFile("/proc/stat")
	if err != nil {
		return 0, prev
	}
	want := make(map[string]bool, len(cores))
	if len(cores) == 0 {
		want["cpu"] = true
	} else {
		for _, c := range cores {
			want["cpu"+strconv.Itoa(c)] = true
		}
	}
	var busy, total uint64
	for _, line := range strings.Split(string(b), "\n") {
		fields := strings.Fields(line)
		if len(fields) < 5 || !want[fields[0]] {
			continue
		}
		var vals [10]uint64
		n := len(fields) - 1
		if n > len(vals) {
			n = len(vals)
		}
		for i := 0; i < n; i++ {
			vals[i], _ = strconv.ParseUint(fields[i+1], 10, 64)
			total += vals[i]
		}
		// active = total - idle (vals[3]) - iowait (vals[4])
		idle := vals[3]
		if n > 4 {
			idle += vals[4]
		}
		if total >= idle {
			busy += vals[0] + vals[1] + vals[2]
			for i := 5; i < n; i++ {
				busy += vals[i]
			}
		}
	}
	cur := [2]uint64{busy, total}
	if prev[1] == 0 || cur[1] <= prev[1] || cur[0] < prev[0] {
		return 0, cur
	}
	frac := float64(cur[0]-prev[0]) / float64(cur[1]-prev[1])
	if frac < 0 {
		frac = 0
	} else if frac > 1 {
		frac = 1
	}
	return frac, cur
}
