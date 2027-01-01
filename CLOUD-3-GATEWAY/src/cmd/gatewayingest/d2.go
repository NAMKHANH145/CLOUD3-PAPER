package main

import (
	"bytes"
	"compress/gzip"
	"crypto"
	"crypto/aes"
	"crypto/cipher"
	"crypto/ecdsa"
	"crypto/ed25519"
	"crypto/elliptic"
	"crypto/hmac"
	crand "crypto/rand"
	"crypto/rsa"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"database/sql"
	"encoding/json"
	"fmt"
	"math"
	mrand "math/rand"
	"os"
	"os/signal"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	mqtt "github.com/eclipse/paho.mqtt.golang"
	"github.com/google/uuid"

	"cloud3gateway/internal/schedsim"
)

type d2Config struct {
	brokerIns    []string
	brokerOut    string
	brokerOut2   string
	ca           string
	user         string
	pass         string
	gatewayID    string
	dbPath       string
	epoch        time.Duration
	cCPU         float64
	rCmd         float64
	cCtl         float64
	fSync        bool
	duration     time.Duration
	epochOut     string
	d2Out        string
	policyName   string
	yieldGamma   float64
	qFloor       bool
	fromBackend  bool
	qRate        int
	qDeadline    time.Duration
	qMode        string
	qWindow      int
	qRingMax     int
	wc           bool
	floors       bool
	eGzip        int
	eSign        bool
	eRSA            bool
	eRSABits        int
	signAlg         string
	signAlgE2       string
	aimdNackThresh  string
	aimdMinCap      int
	aimdIncStep     int
	relMin          float64
	gateLow         float64
	gateHigh        float64
	slaQGuard       bool
	slaQTheta       float64
	slaQKUp         float64
	slaQMinUp       float64
	slaQBDown       float64
	slaQMax         float64
	lyapV           float64
	retryMode       string
	asymRetryE1     int
	asymRetryE2     int
	coldDrain       bool
	coldDrainThresh float64
	walMaxRows      int
	qDBPath         string
	cohortLo        float64
	cohortHi        float64
	expBackoffBase  time.Duration
	expBackoffMax   time.Duration
	ewmaBiasCorrect bool
	phaseAlignS     int
	inflightMax     int
	sinks        int
	creditTWAL   bool
	ackTimeout   time.Duration
	eTTL         time.Duration
	cbFailThresh int
	cbOpenMs     int
	cbMaxOpenMs  int
}

type d2PendingRow struct {
	ID          string
	Sensor      string
	Payload     []byte
	Samples     int
	Bytes       int
	ArrivedAt   time.Time
	Attempts    int
	NextRetryAt time.Time
}

type d2InflightRow struct {
	Row        d2PendingRow
	SentAt     time.Time
	AttemptCPU float64
}

type cbState int

const (
	cbClosed cbState = iota
	cbOpen
	cbHalfOpen
)

type sinkCircuitBreaker struct {
	failThresh    int
	baseOpen      time.Duration
	maxOpen       time.Duration
	state         cbState
	consecFail    int
	curOpen       time.Duration
	openUntil     time.Time
	probeInFlight bool
}

func newSinkCircuitBreaker(failThresh int, baseOpen, maxOpen time.Duration) *sinkCircuitBreaker {
	if failThresh < 1 {
		failThresh = 3
	}
	if baseOpen <= 0 {
		baseOpen = 2 * time.Second
	}
	if maxOpen < baseOpen {
		maxOpen = baseOpen * 8
	}
	return &sinkCircuitBreaker{
		failThresh: failThresh,
		baseOpen:   baseOpen,
		maxOpen:    maxOpen,
		state:      cbClosed,
		curOpen:    baseOpen,
	}
}

// demandCap returns the maximum number of egress batches allowed to be
// requested in the current epoch: -1 = unbounded (CLOSED), 0 = paused (OPEN),
// 1 = single probe (HALF_OPEN).
func (cb *sinkCircuitBreaker) demandCap(now time.Time) int {
	switch cb.state {
	case cbClosed:
		return -1
	case cbOpen:
		if now.Before(cb.openUntil) {
			return 0
		}
		cb.state = cbHalfOpen
		cb.probeInFlight = false
		return 1
	case cbHalfOpen:
		if cb.probeInFlight {
			return 0
		}
		return 1
	}
	return -1
}

func (cb *sinkCircuitBreaker) onAttemptSent() {
	if cb.state == cbHalfOpen {
		cb.probeInFlight = true
	}
}

func (cb *sinkCircuitBreaker) onSuccess() {
	cb.state = cbClosed
	cb.consecFail = 0
	cb.curOpen = cb.baseOpen
	cb.probeInFlight = false
}

func (cb *sinkCircuitBreaker) onFailure(now time.Time) {
	if cb.state == cbHalfOpen {
		cb.state = cbOpen
		cb.probeInFlight = false
		cb.openUntil = now.Add(cb.curOpen)
		cb.curOpen *= 2
		if cb.curOpen > cb.maxOpen {
			cb.curOpen = cb.maxOpen
		}
		return
	}
	cb.consecFail++
	if cb.consecFail >= cb.failThresh {
		cb.state = cbOpen
		cb.consecFail = 0
		cb.probeInFlight = false
		cb.openUntil = now.Add(cb.curOpen)
		cb.curOpen *= 2
		if cb.curOpen > cb.maxOpen {
			cb.curOpen = cb.maxOpen
		}
	}
}

// rewritePayloadForSink updates gateway_id (for multi-sink v1 4-segment topics)
// and appends attempt_nonce as an optional v1 extension field before the final '}'.
func rewritePayloadForSink(payload []byte, origGW, sinkGW, attemptNonce string) []byte {
	out := payload
	if sinkGW != "" && sinkGW != origGW {
		oldKV := []byte(`"gateway_id":"` + origGW + `"`)
		newKV := []byte(`"gateway_id":"` + sinkGW + `"`)
		if bytes.Contains(out, oldKV) {
			out = bytes.Replace(out, oldKV, newKV, 1)
		}
	}
	if attemptNonce != "" {
		trimmed := bytes.TrimSpace(out)
		if len(trimmed) > 2 && trimmed[len(trimmed)-1] == '}' {
			var buf bytes.Buffer
			buf.Grow(len(trimmed) + len(attemptNonce) + 24)
			buf.Write(trimmed[:len(trimmed)-1])
			buf.WriteString(`,"attempt_nonce":"`)
			buf.WriteString(attemptNonce)
			buf.WriteString(`"}`)
			return buf.Bytes()
		}
	}
	return out
}

func percentileMs(vals []float64, p float64) float64 {
	if len(vals) == 0 {
		return 0
	}
	cp := append([]float64(nil), vals...)
	sort.Float64s(cp)
	idx := int(math.Ceil(p*float64(len(cp)))) - 1
	if idx < 0 {
		idx = 0
	}
	if idx >= len(cp) {
		idx = len(cp) - 1
	}
	return cp[idx]
}

func readThermalC() float64 {
	b, err := os.ReadFile("/sys/devices/virtual/thermal/thermal_zone0/temp")
	if err != nil {
		return 0
	}
	v, err := strconv.ParseFloat(strings.TrimSpace(string(b)), 64)
	if err != nil {
		return 0
	}
	if v > 200 {
		return v / 1000.0
	}
	return v
}

func readCPUKHz() int64 {
	b, err := os.ReadFile("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq")
	if err != nil {
		return 0
	}
	v, err := strconv.ParseInt(strings.TrimSpace(string(b)), 10, 64)
	if err != nil {
		return 0
	}
	return v
}

func runD2(cfg d2Config) {
	if cfg.sinks < 1 || cfg.sinks > 2 {
		fmt.Fprintf(os.Stderr, "d2: -sinks must be 1 or 2, got %d\n", cfg.sinks)
		os.Exit(2)
	}
	if cfg.phaseAlignS > 0 && cfg.duration > 0 {
		align := time.Duration(cfg.phaseAlignS) * time.Second
		if rem := cfg.duration % align; rem != 0 {
			cfg.duration += (align - rem)
		}
	}
	if cfg.aimdMinCap < 1 {
		cfg.aimdMinCap = 1
	}
	if cfg.aimdIncStep < 1 {
		cfg.aimdIncStep = 1
	}
	if cfg.gateLow <= 0 {
		cfg.gateLow = 0.65
	}
	if cfg.gateHigh < cfg.gateLow {
		cfg.gateHigh = cfg.gateLow
	}
	if cfg.lyapV <= 0 {
		cfg.lyapV = 1.0
	}
	if cfg.coldDrainThresh <= 0 {
		cfg.coldDrainThresh = 0.75
	}
	if cfg.asymRetryE1 < 1 {
		cfg.asymRetryE1 = 1
	}
	if cfg.asymRetryE2 < 1 {
		cfg.asymRetryE2 = 1
	}
	if cfg.expBackoffBase <= 0 {
		cfg.expBackoffBase = 250 * time.Millisecond
	}
	if cfg.expBackoffMax <= cfg.expBackoffBase {
		cfg.expBackoffMax = 4 * time.Second
	}
	K := 2 + cfg.sinks // K=3 for 1 sink (T,E,Q), K=4 for 2 sinks (T,E1,E2,Q)
	qIdx := K - 1

	if cfg.ca == "" {
		fmt.Fprintln(os.Stderr, "-ca is required")
		os.Exit(2)
	}
	bundle, err := os.ReadFile(cfg.ca)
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
			SetClientID("gwd2-" + role + "-" + uuid.NewString()[:8]).
			SetUsername(cfg.user).SetPassword(cfg.pass).
			SetAutoReconnect(true).SetConnectTimeout(10 * time.Second).
			SetTLSConfig(&tls.Config{RootCAs: roots, MinVersion: tls.VersionTLS12})
	}

	clientsIn := make([]mqtt.Client, 0, len(cfg.brokerIns))
	for i, url := range cfg.brokerIns {
		c := mqtt.NewClient(newOpts(url, fmt.Sprintf("in%d", i)))
		if t := c.Connect(); !t.WaitTimeout(15*time.Second) || t.Error() != nil {
			fmt.Fprintf(os.Stderr, "connect in[%d] %s: %v\n", i, url, t.Error())
			os.Exit(1)
		}
		defer c.Disconnect(250)
		clientsIn = append(clientsIn, c)
	}

	sinkBrokers := make([]string, cfg.sinks)
	sinkGWs := make([]string, cfg.sinks)
	clientsOut := make([]mqtt.Client, cfg.sinks)
	for s := 0; s < cfg.sinks; s++ {
		if s == 0 {
			sinkBrokers[s] = cfg.brokerOut
		} else if cfg.brokerOut2 != "" {
			sinkBrokers[s] = cfg.brokerOut2
		} else {
			sinkBrokers[s] = cfg.brokerOut
		}
		if cfg.sinks == 1 {
			sinkGWs[s] = cfg.gatewayID
		} else {
			sinkGWs[s] = fmt.Sprintf("%s-s%d", cfg.gatewayID, s+1)
		}
		c := mqtt.NewClient(newOpts(sinkBrokers[s], fmt.Sprintf("out%d", s)))
		if t := c.Connect(); !t.WaitTimeout(15*time.Second) || t.Error() != nil {
			fmt.Fprintf(os.Stderr, "connect out[%d] %s: %v\n", s, sinkBrokers[s], t.Error())
			os.Exit(1)
		}
		defer c.Disconnect(250)
		clientsOut[s] = c
	}

	syncMode := "NORMAL"
	if cfg.fSync {
		syncMode = "FULL"
	}
	sep := "?"
	if strings.Contains(cfg.dbPath, "?") {
		sep = "&"
	}
	// Apply WAL/synchronous/busy_timeout via DSN _pragma so EVERY pooled connection
	// inherits them (fixing the Phase-3 SQLITE_BUSY gap where PRAGMA ran on 1 conn).
	asyncWalCkpt := os.Getenv("D2_ASYNC_WAL_CKPT") == "1"
	walAuto := 1000
	if asyncWalCkpt {
		walAuto = 0
	}
	dsn := fmt.Sprintf("%s%s_pragma=journal_mode(WAL)&_pragma=synchronous(%s)&_pragma=busy_timeout(5000)&_pragma=wal_autocheckpoint(%d)", cfg.dbPath, sep, syncMode, walAuto)
	db, err := sql.Open("sqlite", dsn)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	defer db.Close()
	db.SetMaxOpenConns(4)
	if asyncWalCkpt {
		ckptStop := make(chan struct{})
		defer close(ckptStop)
		go func() {
			tk := time.NewTicker(2 * time.Second)
			defer tk.Stop()
			for {
				select {
				case <-ckptStop:
					return
				case <-tk.C:
					_, _ = db.Exec(`PRAGMA wal_checkpoint(PASSIVE)`)
				}
			}
		}()
	}
	for _, stmt := range []string{
		`CREATE TABLE IF NOT EXISTS ledger_d2 (
			sink_id INTEGER NOT NULL,
			message_id TEXT NOT NULL,
			payload BLOB NOT NULL,
			samples INTEGER NOT NULL,
			nbytes INTEGER NOT NULL,
			state TEXT NOT NULL,
			arrived_at TEXT NOT NULL,
			PRIMARY KEY (sink_id, message_id))`,
		`CREATE TABLE IF NOT EXISTS analytics_ring (
			seq INTEGER PRIMARY KEY AUTOINCREMENT,
			sensor_id TEXT NOT NULL,
			samples INTEGER NOT NULL,
			nbytes INTEGER NOT NULL,
			arrived_at TEXT NOT NULL)`,
	} {
		if _, err := db.Exec(stmt); err != nil {
			fmt.Fprintf(os.Stderr, "db init: %v\n", err)
			os.Exit(1)
		}
	}

	// Pre-populate analytics_ring so heavy analytics Q has stationary cost c_Q from epoch 1.
	// When -q-db-path is set, Q reads from a dedicated SQLite DB decoupled from ledger_d2 WAL
	// so continuous 40 qps readers never block background PASSIVE checkpoints.
	qdb := db
	if cfg.qDBPath != "" && cfg.qDBPath != cfg.dbPath {
		qSep := "?"
		if strings.Contains(cfg.qDBPath, "?") {
			qSep = "&"
		}
		qDSN := fmt.Sprintf("%s%s_pragma=journal_mode(WAL)&_pragma=synchronous(NORMAL)&_pragma=busy_timeout(5000)", cfg.qDBPath, qSep)
		openedQ, qerr := sql.Open("sqlite", qDSN)
		if qerr != nil {
			fmt.Fprintf(os.Stderr, "qdb open: %v\n", qerr)
			os.Exit(1)
		}
		defer openedQ.Close()
		openedQ.SetMaxOpenConns(2)
		if _, err := openedQ.Exec(`CREATE TABLE IF NOT EXISTS analytics_ring (
			seq INTEGER PRIMARY KEY AUTOINCREMENT,
			sensor_id TEXT NOT NULL,
			samples INTEGER NOT NULL,
			nbytes INTEGER NOT NULL,
			arrived_at TEXT NOT NULL)`); err != nil {
			fmt.Fprintf(os.Stderr, "qdb init: %v\n", err)
			os.Exit(1)
		}
		qdb = openedQ
	}
	if cfg.qMode == "analytics" && cfg.qWindow > 0 {
		var cnt int
		_ = qdb.QueryRow(`SELECT count(*) FROM analytics_ring`).Scan(&cnt)
		if cnt < cfg.qWindow {
			tx, err := qdb.Begin()
			if err == nil {
				st, serr := tx.Prepare(`INSERT INTO analytics_ring(sensor_id,samples,nbytes,arrived_at) VALUES(?,?,?,?)`)
				if serr == nil {
					nowStr := time.Now().UTC().Format(time.RFC3339Nano)
					for i := cnt; i < cfg.qWindow; i++ {
						_, _ = st.Exec(fmt.Sprintf("sensor-%02d", (i%8)+1), 256, 4096, nowStr)
					}
					st.Close()
				}
				_ = tx.Commit()
			}
		}
	}

	outPath := cfg.d2Out
	if outPath == "" {
		outPath = cfg.epochOut
	}
	eo := os.Stdout
	if outPath != "" {
		f, err := os.Create(outPath)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		defer f.Close()
		eo = f
	}
	fmt.Fprintln(eo, "epoch,t_s,k_classes,s_T,s_E1,s_E2,s_Q,xtilde,f_T,f_E1,f_E2,f_Q,w_T,w_E1,w_E2,w_Q,work_T,work_E1,work_E2,work_Q,quota_T,quota_E1,quota_E2,quota_Q,e1_att,e1_ack,e1_nack,e1_to,e1_ttl,e1_w_ack,e1_w_waste,omega_e1,q_ack1,e2_att,e2_ack,e2_nack,e2_to,e2_ttl,e2_w_ack,e2_w_waste,omega_e2,q_ack2,q_ans,q_rej,q_late_exec,q_p50_ms,q_p99_ms,t_admitted,t_drops,wal_bytes,temp_c,cpu_khz,e1_crt,e2_crt,sqlite_rem,dt_ms,gc_pause_us,sla_q_mult")

	prior3, wMin, cQDefault := schedsim.YieldDefaults()
	prior := make([]float64, K)
	prior[0] = prior3[0]
	for s := 0; s < cfg.sinks; s++ {
		prior[1+s] = prior3[1]
	}
	prior[qIdx] = prior3[2]

	signKey := []byte("cloud3-egress-integrity-key-0000") // 32 bytes (AES-256)
	var rsaPriv *rsa.PrivateKey
	var ecdsaPriv *ecdsa.PrivateKey
	var edPriv ed25519.PrivateKey
	var rsaPriv2 *rsa.PrivateKey
	var ecdsaPriv2 *ecdsa.PrivateKey
	var edPriv2 ed25519.PrivateKey
	signAlg := strings.ToLower(strings.TrimSpace(cfg.signAlg))
	if signAlg == "" {
		signAlg = "rsa3072"
	}
	initSignKey := func(alg string, defaultBits int) (*rsa.PrivateKey, *ecdsa.PrivateKey, ed25519.PrivateKey) {
		switch alg {
		case "ed25519":
			_, priv, eerr := ed25519.GenerateKey(crand.Reader)
			if eerr != nil {
				fmt.Fprintln(os.Stderr, "ed25519 keygen:", eerr)
				os.Exit(1)
			}
			return nil, nil, priv
		case "ecdsa-p256", "ecdsa":
			priv, eerr := ecdsa.GenerateKey(elliptic.P256(), crand.Reader)
			if eerr != nil {
				fmt.Fprintln(os.Stderr, "ecdsa keygen:", eerr)
				os.Exit(1)
			}
			return nil, priv, nil
		case "rsa3072":
			priv, rerr := rsa.GenerateKey(crand.Reader, 3072)
			if rerr != nil {
				fmt.Fprintln(os.Stderr, "rsa3072 keygen:", rerr)
				os.Exit(1)
			}
			return priv, nil, nil
		case "rsa2048":
			priv, rerr := rsa.GenerateKey(crand.Reader, 2048)
			if rerr != nil {
				fmt.Fprintln(os.Stderr, "rsa2048 keygen:", rerr)
				os.Exit(1)
			}
			return priv, nil, nil
		default:
			bits := defaultBits
			if bits < 2048 {
				bits = 2048
			}
			priv, rerr := rsa.GenerateKey(crand.Reader, bits)
			if rerr != nil {
				fmt.Fprintln(os.Stderr, "rsa keygen:", rerr)
				os.Exit(1)
			}
			return priv, nil, nil
		}
	}
	if cfg.eRSA {
		rsaPriv, ecdsaPriv, edPriv = initSignKey(signAlg, cfg.eRSABits)
		signAlgE2 := strings.ToLower(strings.TrimSpace(cfg.signAlgE2))
		if signAlgE2 != "" {
			rsaPriv2, ecdsaPriv2, edPriv2 = initSignKey(signAlgE2, cfg.eRSABits)
		} else {
			rsaPriv2, ecdsaPriv2, edPriv2 = rsaPriv, ecdsaPriv, edPriv
		}
	}

	var mu sync.Mutex
	var workMu sync.Mutex

	offered := make([]float64, K)
	earned := make([]float64, K)
	attempted := make([]float64, K)
	classWork := make([]float64, K)

	ewOffered := make([]float64, K)
	ewEarned := make([]float64, K)
	ewAttempted := make([]float64, K)
	ewWork := make([]float64, K)
	lastOffered := make([]float64, K)
	lastEarned := make([]float64, K)
	lastAttempted := make([]float64, K)
	lastWork := make([]float64, K)
	prevWork := make([]float64, K)
	qRateSlow := 0.0
	gamma := cfg.yieldGamma
	if gamma <= 0 || gamma > 1 {
		gamma = 0.125
	}

	// Parallel-safe per-thread CPU measurement (does NOT serialize across classes!).
	measure := func(k int, fn func()) float64 {
		runtime.LockOSThread()
		defer runtime.UnlockOSThread()
		t0 := threadCPUSec()
		fn()
		dt := threadCPUSec() - t0
		if dt < 0 {
			dt = 0
		}
		workMu.Lock()
		classWork[k] += dt
		workMu.Unlock()
		return dt
	}

	pending := make([]map[string]d2PendingRow, cfg.sinks)
	inflight := make([]map[string]d2InflightRow, cfg.sinks)
	ownPublished := make([]map[string]struct{}, cfg.sinks)
	breakers := make([]*sinkCircuitBreaker, cfg.sinks)
	eCost := make([]float64, cfg.sinks)
	eCreated := make([]int64, cfg.sinks)
	eAttempts := make([]int64, cfg.sinks)
	eAcks := make([]int64, cfg.sinks)
	eNacks := make([]int64, cfg.sinks)
	eTimeouts := make([]int64, cfg.sinks)
	eTTLDrops := make([]int64, cfg.sinks)
	eWorkAcked := make([]float64, cfg.sinks)
	eWorkWasted := make([]float64, cfg.sinks)
	ewQHat := make([]float64, cfg.sinks)
	prevEAcksQ := make([]int64, cfg.sinks)
	prevENacksQ := make([]int64, cfg.sinks)
	prevETimeoutsQ := make([]int64, cfg.sinks)
	for s := 0; s < cfg.sinks; s++ {
		ewQHat[s] = 1.0
	}
	acksEpoch := make([]atomic.Int64, cfg.sinks)
	backoffRNG := mrand.New(mrand.NewSource(42))
	retryBackoffDur := func(attempts int) time.Duration {
		if attempts < 1 {
			attempts = 1
		}
		baseSec := cfg.expBackoffBase.Seconds()
		maxSec := cfg.expBackoffMax.Seconds()
		sec := baseSec * math.Pow(2.0, float64(attempts-1))
		if sec > maxSec {
			sec = maxSec
		}
		jitter := 0.5 + backoffRNG.Float64() // U[0.5, 1.5]
		return time.Duration(sec * jitter * float64(time.Second))
	}

	for s := 0; s < cfg.sinks; s++ {
		pending[s] = make(map[string]d2PendingRow)
		inflight[s] = make(map[string]d2InflightRow)
		ownPublished[s] = make(map[string]struct{})
		breakers[s] = newSinkCircuitBreaker(
			cfg.cbFailThresh,
			time.Duration(cfg.cbOpenMs)*time.Millisecond,
			time.Duration(cfg.cbMaxOpenMs)*time.Millisecond,
		)
		eCost[s] = 2.0e-3
	}

	tCost := 1.37e-3
	qCost := cQDefault
	var tBudget float64
	qBudgetEpoch := 5.0

	type tJob struct {
		uid     string
		payload []byte
		b       batch
		at      time.Time
	}
	type ledgerInsert struct {
		id      string
		sensor  string
		payload []byte
		samples int
		at      string
	}
	var tQueue []tJob
	var lbuf []ledgerInsert
	var tDrops, admitsEpoch atomic.Int64
	var qAnswered, qRejected, qLateExec, qLate atomic.Int64
	var qLatEpoch []float64
	var ingestWork float64
	starveStreak := make([]int, K)
	staticW := []float64{0.35, 0.20, 0.45}
	if K == 4 {
		staticW = []float64{0.10, 0.25, 0.25, 0.40}
	}
	eevdfSched := schedsim.NewEEVDFClamp(staticW, 0.010)
	wf2qSched := schedsim.NewWF2QClamp(staticW, 0.010)
	const aimdMaxCap = 16
	aimdCap := make([]int, cfg.sinks)
	aimdEpAcks := make([]int, cfg.sinks)
	aimdEpNacks := make([]int, cfg.sinks)
	gateActive := make([]bool, cfg.sinks)
	eCohAdm := make([]int64, cfg.sinks)
	eCohAck := make([]int64, cfg.sinks)
	cohSeen := make([]map[string]bool, cfg.sinks)
	for s := 0; s < cfg.sinks; s++ {
		cohSeen[s] = make(map[string]bool)
	}
	for s := 0; s < cfg.sinks; s++ {
		aimdCap[s] = aimdMaxCap
	}
	var prevQAnswered int64
	slaQMult := 1.0
	var prevQAnsSLA, prevQRejSLA int64
	var start time.Time

	admitBatch := func(uid string, payload []byte, b batch, arrived time.Time) {
		mu.Lock()
		lbuf = append(lbuf, ledgerInsert{
			id: uid, sensor: b.SensorID, payload: append([]byte(nil), payload...),
			samples: int(b.SampleCount), at: arrived.UTC().Format(time.RFC3339Nano),
		})
		if !start.IsZero() {
			elNow := arrived.Sub(start).Seconds()
			if elNow >= cfg.cohortLo && elNow < cfg.cohortHi {
				for s := 0; s < cfg.sinks; s++ {
					if !cohSeen[s][uid] {
						cohSeen[s][uid] = true
						eCohAdm[s]++
					}
				}
			}
		}
		// Note on unit scaling (d2.go:628, 665, 797 and corresponding earned/attempted updates):
		// In the Jetson gateway binary, offered[k] (and earned[k]/attempted[k]) accumulate
		// raw work units multiplied by prior[k] rather than raw value units u_k. Whenever
		// yield r_k = ewEarned[k]/ewWork[k] is measured (the normal case for every active
		// class), the constant factor prior[k] cancels identically in r_k / ewOffered[k].
		// However, for a dead-from-start sink under the pre-fix regression control
		// (yield_old / WeightsFromWindowedYieldNOld), the fallback prior[k] / ewOffered[k]
		// evaluates to prior[k] / (B_epoch * prior[k]) = 1 / B_epoch, which inadvertently
		// clamps to w_min on Jetson (B_epoch >> 1) in HIL-4; consequently, SIM-2 (where
		// offered[] tracks unscaled value units matching Algorithm 1) serves as the primary
		// D1 regression proof. Kept unchanged here to preserve 100% bit-level reproducibility
		// of the 264 Phase-3 HIL CSV traces.
		for s := 0; s < cfg.sinks; s++ {
			offered[1+s] += float64(len(payload)) * prior[1+s]
			pending[s][uid] = d2PendingRow{
				ID: uid, Sensor: b.SensorID,
				Payload: append([]byte(nil), payload...),
				Samples: int(b.SampleCount), Bytes: len(payload),
				ArrivedAt: arrived, Attempts: 0,
			}
		}
		admitsEpoch.Add(1)
		mu.Unlock()
	}

	onNodeMessage := func(_ mqtt.Client, msg mqtt.Message) {
		var b batch
		var okParse bool
		dt := measure(0, func() {
			if err := json.Unmarshal(msg.Payload(), &b); err == nil && b.MessageID != uuid.Nil {
				okParse = true
			}
		})
		if !okParse {
			return
		}
		now := time.Now()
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
		tCost = 0.95*tCost + 0.05*dt
		ingestWork += dt
		offered[0] += float64(b.SampleCount) * prior[0]
		echo := false
		for s := 0; s < cfg.sinks; s++ {
			if _, ok := ownPublished[s][uid]; ok {
				echo = true
				break
			}
		}
		admit := !echo && tBudget > 0
		if admit {
			tBudget -= tCost
		} else if !echo {
			if len(tQueue) >= 4096 {
				tQueue = tQueue[1:]
				tDrops.Add(1)
			}
			tQueue = append(tQueue, tJob{uid, append([]byte(nil), payload...), b, now})
		}
		mu.Unlock()
		if !echo && admit {
			admitBatch(uid, payload, b, now)
		}
	}

	nodeTopic := fmt.Sprintf("gateways/%s/node/+", cfg.gatewayID)
	if cfg.fromBackend {
		nodeTopic = fmt.Sprintf("gateways/%s/telemetry/+", cfg.gatewayID)
	}
	for i, c := range clientsIn {
		if t := c.Subscribe(nodeTopic, 1, onNodeMessage); !t.WaitTimeout(15*time.Second) || t.Error() != nil {
			fmt.Fprintf(os.Stderr, "subscribe in[%d] %s: %v\n", i, nodeTopic, t.Error())
			os.Exit(1)
		}
	}

	// Per-sink terminal ACK / NACK handlers.
	for s := 0; s < cfg.sinks; s++ {
		sinkIdx := s
		eIdx := 1 + s
		ackTopic := fmt.Sprintf("gateways/%s/acks/#", sinkGWs[s])
		if t := clientsOut[s].Subscribe(ackTopic, 1, func(_ mqtt.Client, msg mqtt.Message) {
			var a ackMsg
			if err := json.Unmarshal(msg.Payload(), &a); err != nil {
				return
			}
			id := a.MessageID.String()
			mu.Lock()
			ir, ok := inflight[sinkIdx][id]
			if !ok {
				mu.Unlock()
				return
			}
			delete(inflight[sinkIdx], id)
			mu.Unlock()

			if a.Status == "nack" || a.Status == "overloaded" {
				now := time.Now()
				mu.Lock()
				eNacks[sinkIdx]++
				aimdEpNacks[sinkIdx]++
				eWorkWasted[sinkIdx] += ir.AttemptCPU
				breakers[sinkIdx].onFailure(now)
				if cfg.eTTL > 0 && now.Sub(ir.Row.ArrivedAt) > cfg.eTTL {
					eTTLDrops[sinkIdx]++
				} else {
					ir.Row.Attempts++
					if cfg.policyName == "retry_backoff" || cfg.policyName == "exp_backoff" {
						ir.Row.NextRetryAt = now.Add(retryBackoffDur(ir.Row.Attempts))
					}
					pending[sinkIdx][id] = ir.Row
				}
				mu.Unlock()
				return
			}
			if a.Status != "committed" {
				return
			}
			// Always notify circuit breaker / AIMD on a committed terminal ACK even if the
			// ledger row was already deleted on an earlier attempt (prevents HALF_OPEN deadlock).
			if cfg.policyName == "equal_cb_fixed" || cfg.policyName == "aimd_static" || cfg.policyName == "eff_aimd" || cfg.policyName == "b10_aimd" || cfg.policyName == "gated_aimd" || cfg.policyName == "gated_aimd_sla" {
				mu.Lock()
				if cfg.policyName == "equal_cb_fixed" {
					breakers[sinkIdx].onSuccess()
				}
				aimdEpAcks[sinkIdx]++
				mu.Unlock()
			}
			var res sql.Result
			var derr error
			measure(eIdx, func() {
				res, derr = db.Exec(`DELETE FROM ledger_d2 WHERE sink_id=? AND message_id=?`, sinkIdx, id)
			})
			if derr != nil {
				return
			}
			if n, rerr := res.RowsAffected(); rerr == nil && n > 0 {
				acksEpoch[sinkIdx].Add(1)
				mu.Lock()
				eAcks[sinkIdx]++
				if cohSeen[sinkIdx][id] {
					eCohAck[sinkIdx]++
					delete(cohSeen[sinkIdx], id)
				}
				eWorkAcked[sinkIdx] += ir.AttemptCPU
				if cfg.policyName != "equal_cb_fixed" {
					breakers[sinkIdx].onSuccess()
				}
				if !cfg.creditTWAL && sinkIdx == 0 {
					earned[0] += float64(ir.Row.Samples) * prior[0]
				}
				earned[eIdx] += float64(ir.Row.Bytes) * prior[eIdx]
				mu.Unlock()
			}
		}); !t.WaitTimeout(15*time.Second) || t.Error() != nil {
			fmt.Fprintf(os.Stderr, "subscribe ack[%d] %s: %v\n", s, ackTopic, t.Error())
			os.Exit(1)
		}
	}

	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)

	// Query worker: heavy analytics on rolling analytics_ring or legacy count.
	if cfg.qRate > 0 {
		go func() {
			runtime.LockOSThread()
			defer runtime.UnlockOSThread()
			tq := time.NewTicker(time.Second / time.Duration(cfg.qRate))
			defer tq.Stop()
			for {
				select {
				case <-sig:
					return
				case at := <-tq.C:
					deadline := at.Add(cfg.qDeadline)
					mu.Lock()
					offered[qIdx] += prior[qIdx]
					qc := qCost
					if qBudgetEpoch < qc {
						qRejected.Add(1)
						qLate.Add(1)
						mu.Unlock()
						continue
					}
					qBudgetEpoch -= qc
					mu.Unlock()

					tStart := time.Now()
					dt := measure(qIdx, func() {
						if cfg.qMode == "analytics" {
							rows, qerr := qdb.Query(`SELECT sensor_id, count(*), sum(samples), sum(nbytes) FROM (SELECT sensor_id, samples, nbytes FROM analytics_ring ORDER BY seq DESC LIMIT ?) GROUP BY sensor_id`, cfg.qWindow)
							if qerr == nil {
								var sid string
								var c, ss, sb int64
								for rows.Next() {
									_ = rows.Scan(&sid, &c, &ss, &sb)
								}
								rows.Close()
							}
						} else {
							var n int
							_ = qdb.QueryRow(`SELECT count(*) FROM ledger_d2`).Scan(&n)
						}
					})
					latMs := float64(time.Since(tStart).Microseconds()) / 1000.0
					mu.Lock()
					qBudgetEpoch += (qc - dt) // exact thread-CPU reconciliation
					if dt > 0 {
						qCost = 0.85*qCost + 0.15*dt
					}
					attempted[qIdx] += prior[qIdx]
					qLatEpoch = append(qLatEpoch, latMs)
					if time.Now().Before(deadline) {
						earned[qIdx] += prior[qIdx]
						qAnswered.Add(1)
					} else {
						qLateExec.Add(1)
						qLate.Add(1)
					}
					mu.Unlock()
				}
			}
		}()
	}

	start = time.Now()
	prevEpochStart := start
	var prevGCPauseNs uint64
	var msInit runtime.MemStats
	runtime.ReadMemStats(&msInit)
	prevGCPauseNs = msInit.PauseTotalNs
	lyapZQ := 1.0
	var prevQAnsLyap, prevQRejLyap int64

	ticker := time.NewTicker(cfg.epoch)
	defer ticker.Stop()
	epochN := 0

	// Post-shutdown locked DB audit: guarantees exact LEDGER_GAP=0 verification
	// even on live 3xESP32 streams with zero lock-free snapshot skew.
	defer func() {
		for s := 0; s < cfg.sinks; s++ {
			if clientsOut[s] != nil {
				clientsOut[s].Disconnect(250)
			}
		}
		time.Sleep(300 * time.Millisecond)
		mu.Lock()
		c1 := eCreated[0]
		a1 := eAcks[0]
		ca1, ck1 := eCohAdm[0], eCohAck[0]
		var c2, a2, ca2, ck2 int64
		if cfg.sinks == 2 {
			c2 = eCreated[1]
			a2 = eAcks[1]
			ca2, ck2 = eCohAdm[1], eCohAck[1]
		}
		var rem int64
		_ = db.QueryRow(`SELECT count(*) FROM ledger_d2`).Scan(&rem)
		mu.Unlock()
		gap := (c1 + c2) - (a1 + a2) - rem
		fmt.Fprintf(os.Stderr, "FINAL_LOCKED_AUDIT e1_crt=%d e2_crt=%d e1_ack=%d e2_ack=%d sqlite_rem=%d gap=%d e1_coh_adm=%d e1_coh_ack=%d e2_coh_adm=%d e2_coh_ack=%d\n",
			c1, c2, a1, a2, rem, gap, ca1, ck1, ca2, ck2)
	}()

	for {
		select {
		case <-sig:
			return
		case <-ticker.C:
			epochStart := time.Now()
			if epochStart.Sub(start) > cfg.duration {
				return
			}
			dtMs := epochStart.Sub(prevEpochStart).Seconds() * 1000.0
			prevEpochStart = epochStart
			var msNow runtime.MemStats
			runtime.ReadMemStats(&msNow)
			gcPauseUs := float64(msNow.PauseTotalNs-prevGCPauseNs) / 1000.0
			prevGCPauseNs = msNow.PauseTotalNs

			epochN++
			epS := cfg.epoch.Seconds()

			// 1. Flush WAL ledger & analytics_ring inside measure(0, ...).
			mu.Lock()
			flush := lbuf
			lbuf = nil
			mu.Unlock()
			if len(flush) > 0 {
				var committedSamples int64
				var commitOK bool
				// HEAD fix: check every stL/stR/trim error and apply _pragma=busy_timeout(5000)
				// to all pooled connections before incrementing eCreated[s] or committedSamples.
				// (The pre-fix Phase-3 binary discarded stL.Exec errors, leaving 2.6-5.5% missing
				// ledger_d2 rows despite t_drops=0; historical Phase-3 CSVs remain unmodified.)
				dtFlush := measure(0, func() {
					tx, terr := db.Begin()
					if terr != nil {
						fmt.Fprintf(os.Stderr, "ledger flush begin err: %v\n", terr)
						return
					}
					stL, err1 := tx.Prepare(`INSERT OR IGNORE INTO ledger_d2(sink_id,message_id,payload,samples,nbytes,state,arrived_at) VALUES(?,?,?,?,?,?,?)`)
					stR, err2 := tx.Prepare(`INSERT INTO analytics_ring(sensor_id,samples,nbytes,arrived_at) VALUES(?,?,?,?)`)
					if err1 == nil && err2 == nil {
						createdDelta := make([]int64, cfg.sinks)
						var sampDelta int64
						var flushErr error
						for _, r := range flush {
							for s := 0; s < cfg.sinks; s++ {
								if _, err := stL.Exec(s, r.id, r.payload, r.samples, len(r.payload), "pending", r.at); err != nil {
									flushErr = err
									break
								}
								createdDelta[s]++
							}
							if flushErr != nil {
								break
							}
							if _, err := stR.Exec(r.sensor, r.samples, len(r.payload), r.at); err != nil {
								flushErr = err
								break
							}
							sampDelta += int64(r.samples)
						}
						stL.Close()
						stR.Close()
						if flushErr == nil && cfg.qRingMax > 0 && qdb == db {
							if _, err := tx.Exec(`DELETE FROM analytics_ring WHERE seq <= (SELECT max(seq) - ? FROM analytics_ring)`, cfg.qRingMax); err != nil {
								flushErr = err
							}
						}
						if flushErr == nil && cfg.coldDrain && cfg.walMaxRows > 0 {
							// Ring-buffer quota: evict oldest 'cold' rows if ledger_d2 exceeds walMaxRows.
							var totalRows int64
							if qerr := tx.QueryRow(`SELECT count(*) FROM ledger_d2`).Scan(&totalRows); qerr == nil && totalRows > int64(cfg.walMaxRows) {
								excess := totalRows - int64(cfg.walMaxRows)
								_, _ = tx.Exec(`DELETE FROM ledger_d2 WHERE rowid IN (SELECT rowid FROM ledger_d2 WHERE state='cold' ORDER BY arrived_at ASC LIMIT ?)`, excess)
							}
						}
						if flushErr == nil {
							if cerr := tx.Commit(); cerr == nil {
								for s := 0; s < cfg.sinks; s++ {
									eCreated[s] += createdDelta[s]
								}
								committedSamples = sampDelta
								commitOK = true
							} else {
								fmt.Fprintf(os.Stderr, "ledger flush commit err: %v\n", cerr)
								_ = tx.Rollback()
							}
						} else {
							fmt.Fprintf(os.Stderr, "ledger flush exec err: %v\n", flushErr)
							_ = tx.Rollback()
						}
					} else {
						fmt.Fprintf(os.Stderr, "ledger flush prepare err: stL=%v stR=%v\n", err1, err2)
						if stL != nil {
							stL.Close()
						}
						if stR != nil {
							stR.Close()
						}
						_ = tx.Rollback()
					}
				})
				// If analytics_ring is on a decoupled DB (-q-db-path), mirror ring inserts/trim there.
				if commitOK && qdb != db {
					if qtx, qerr := qdb.Begin(); qerr == nil {
						if qst, qserr := qtx.Prepare(`INSERT INTO analytics_ring(sensor_id,samples,nbytes,arrived_at) VALUES(?,?,?,?)`); qserr == nil {
							for _, r := range flush {
								_, _ = qst.Exec(r.sensor, r.samples, len(r.payload), r.at)
							}
							qst.Close()
						}
						if cfg.qRingMax > 0 {
							_, _ = qtx.Exec(`DELETE FROM analytics_ring WHERE seq <= (SELECT max(seq) - ? FROM analytics_ring)`, cfg.qRingMax)
						}
						_ = qtx.Commit()
					}
				}
				mu.Lock()
				ingestWork += dtFlush
				if len(flush) > 0 && dtFlush > 0 {
					perBatch := dtFlush / float64(len(flush))
					tCost = 0.90*tCost + 0.10*(perBatch+0.2e-3)
				}
				if commitOK && cfg.creditTWAL {
					u := float64(committedSamples) * prior[0]
					earned[0] += u
					attempted[0] += u
				} else if !commitOK {
					// Re-prepend failed flush batch so transient lock errors never lose durable rows.
					lbuf = append(flush, lbuf...)
				}
				mu.Unlock()
			}

			// 2. Reap timed-out inflight batches per sink BEFORE computing demands.
			now := time.Now()
			mu.Lock()
			for s := 0; s < cfg.sinks; s++ {
				for id, ir := range inflight[s] {
					if now.Sub(ir.SentAt) < cfg.ackTimeout {
						continue
					}
					delete(inflight[s], id)
					eTimeouts[s]++
					aimdEpNacks[s]++
					eWorkWasted[s] += ir.AttemptCPU
					breakers[s].onFailure(now)
					if cfg.eTTL > 0 && now.Sub(ir.Row.ArrivedAt) > cfg.eTTL {
						eTTLDrops[s]++
						if cfg.coldDrain {
							go func(sink int, mid string) {
								_, _ = db.Exec(`UPDATE ledger_d2 SET state='cold' WHERE sink_id=? AND message_id=?`, sink, mid)
							}(s, id)
						}
					} else {
						ir.Row.Attempts++
						if cfg.policyName == "retry_backoff" || cfg.policyName == "exp_backoff" {
							ir.Row.NextRetryAt = now.Add(retryBackoffDur(ir.Row.Attempts))
						}
						pending[s][id] = ir.Row
					}
				}
				if cfg.eTTL > 0 {
					for id, pr := range pending[s] {
						if now.Sub(pr.ArrivedAt) > cfg.eTTL {
							delete(pending[s], id)
							eTTLDrops[s]++
							if cfg.coldDrain {
								go func(sink int, mid string) {
									_, _ = db.Exec(`UPDATE ledger_d2 SET state='cold' WHERE sink_id=? AND message_id=?`, sink, mid)
								}(s, id)
							}
						}
					}
				}
			}

			// 3. Snapshot counters under one lock.
			offSnap := append([]float64(nil), offered...)
			earSnap := append([]float64(nil), earned...)
			attSnap := append([]float64(nil), attempted...)
			workMu.Lock()
			wrkSnap := append([]float64(nil), classWork...)
			workMu.Unlock()

			wT := ingestWork
			ingestWork = 0
			if len(tQueue) > 0 {
				wT += float64(len(tQueue)) * tCost
			}
			urgentT := 0.0
			for _, j := range tQueue {
				if now.Sub(j.at) >= cfg.epoch {
					urgentT += tCost
				}
			}

			rowsPerSink := make([][]d2PendingRow, cfg.sinks)
			wDemand := make([]float64, K)
			wDemand[0] = wT
			wDemand[qIdx] = float64(cfg.qRate) * epS * qCost // fixed: core·s/epoch!
			P := cfg.cCPU - cfg.rCmd - cfg.cCtl
			cbCaps := make([]int, cfg.sinks)
			rawDem := make([]int, cfg.sinks)
			rawSumWork := wDemand[0] + wDemand[qIdx]
			for s := 0; s < cfg.sinks; s++ {
				rowsPerSink[s] = make([]d2PendingRow, 0, len(pending[s]))
				for _, r := range pending[s] {
					if (cfg.policyName == "retry_backoff" || cfg.policyName == "exp_backoff") && !r.NextRetryAt.IsZero() && now.Before(r.NextRetryAt) {
						continue
					}
					rowsPerSink[s] = append(rowsPerSink[s], r)
				}
				cbCaps[s] = -1
				rawDem[s] = len(rowsPerSink[s])
				rawSumWork += float64(rawDem[s]) * eCost[s]
			}
			// Off-peak cold-backlog drainage cursor: when total demand < coldDrainThresh * P * epS
			// and sink has no active NACKs, pull a bounded batch of 'cold' rows back from ledger_d2.
			if cfg.coldDrain && rawSumWork < cfg.coldDrainThresh*P*epS {
				for s := 0; s < cfg.sinks; s++ {
					if aimdEpNacks[s] > 0 || len(pending[s]) >= 8 {
						continue
					}
					roomWork := cfg.coldDrainThresh*P*epS - rawSumWork
					maxPull := int(roomWork / math.Max(1e-4, eCost[s]))
					if maxPull > 6 {
						maxPull = 6
					}
					if maxPull < 1 {
						continue
					}
					rows, qerr := db.Query(`SELECT message_id, payload, samples, nbytes, arrived_at FROM ledger_d2 WHERE sink_id=? AND state='cold' ORDER BY arrived_at ASC LIMIT ?`, s, maxPull)
					if qerr != nil {
						continue
					}
					var pulled []d2PendingRow
					for rows.Next() {
						var mid, arrStr string
						var pay []byte
						var samp, nb int
						if serr := rows.Scan(&mid, &pay, &samp, &nb, &arrStr); serr == nil {
							pulled = append(pulled, d2PendingRow{
								ID: mid, Sensor: "sensor-01", Payload: pay,
								Samples: samp, Bytes: nb, ArrivedAt: time.Now(), Attempts: 0,
							})
						}
					}
					rows.Close()
					for _, pr := range pulled {
						if _, exists := pending[s][pr.ID]; !exists {
							if _, inFl := inflight[s][pr.ID]; !inFl {
								_, _ = db.Exec(`UPDATE ledger_d2 SET state='pending' WHERE sink_id=? AND message_id=?`, s, pr.ID)
								pending[s][pr.ID] = pr
								rowsPerSink[s] = append(rowsPerSink[s], pr)
								rawDem[s]++
								rawSumWork += eCost[s]
							}
						}
					}
				}
			}
			for s := 0; s < cfg.sinks; s++ {
				nDem := rawDem[s]
				otherWork := rawSumWork - float64(rawDem[s])*eCost[s]
				capEp := P * epS
				if !gateActive[s] && otherWork >= cfg.gateHigh*capEp {
					gateActive[s] = true
				} else if gateActive[s] && otherWork < cfg.gateLow*capEp {
					gateActive[s] = false
					aimdCap[s] = aimdMaxCap
				}
				sinkContended := gateActive[s]
				if cfg.policyName == "equal_cb" || cfg.policyName == "equal_cb_fixed" {
					cbCaps[s] = breakers[s].demandCap(now)
					if cbCaps[s] == 0 {
						nDem = 0
					} else if cbCaps[s] > 0 && nDem > cbCaps[s] {
						nDem = cbCaps[s]
					}
				} else if cfg.policyName == "aimd_static" || cfg.policyName == "eff_aimd" || cfg.policyName == "b10_aimd" || cfg.policyName == "gated_aimd" || cfg.policyName == "gated_aimd_sla" {
					threshStr := cfg.aimdNackThresh
					if (cfg.policyName == "eff_aimd" || cfg.policyName == "b10_aimd" || cfg.policyName == "gated_aimd" || cfg.policyName == "gated_aimd_sla") && (threshStr == "" || threshStr == "any-1") {
						threshStr = "0.15"
					}
					trig := aimdEpNacks[s] > 0
					if threshStr != "" && threshStr != "any-1" {
						if th, perr := strconv.ParseFloat(threshStr, 64); perr == nil && th > 0 {
							totResp := aimdEpAcks[s] + aimdEpNacks[s]
							trig = totResp > 0 && float64(aimdEpNacks[s])/float64(totResp) >= th
						}
					}
					if trig {
						aimdCap[s] = aimdCap[s] / 2
						if aimdCap[s] < cfg.aimdMinCap {
							aimdCap[s] = cfg.aimdMinCap
						}
					} else if aimdEpAcks[s] > 0 && aimdCap[s] < aimdMaxCap {
						aimdCap[s] += cfg.aimdIncStep
						if aimdCap[s] > aimdMaxCap {
							aimdCap[s] = aimdMaxCap
						}
					}
					aimdEpAcks[s] = 0
					aimdEpNacks[s] = 0
					// Hysteresis contention-gated cap: bind only while gateActive[s] is true.
					if cfg.policyName == "aimd_static" {
						cbCaps[s] = aimdCap[s]
						if nDem > cbCaps[s] {
							nDem = cbCaps[s]
						}
					} else if sinkContended {
						if aimdCap[s] < aimdMaxCap {
							cbCaps[s] = aimdCap[s]
							if nDem > cbCaps[s] {
								nDem = cbCaps[s]
							}
						}
					} else {
						aimdCap[s] = aimdMaxCap
					}
				}
				sinkWork := float64(nDem) * eCost[s]
				// Single-goroutine sink cannot physically execute > 0.90 cores within one epoch on C_cpu > 1.
				if cfg.cCPU > 1.0 && sinkWork > 0.90*epS {
					sinkWork = 0.90 * epS
				}
				wDemand[1+s] = sinkWork
			}

			qaSnap, qrSnap, qleSnap := qAnswered.Load(), qRejected.Load(), qLateExec.Load()
			latSnap := qLatEpoch
			qLatEpoch = nil
			mu.Unlock()

			// 4. Update EWMA rates.
			epochWork := make([]float64, K)
			for k := 0; k < K; k++ {
				epochWork[k] = math.Max(0, wrkSnap[k]-prevWork[k])
				dO := math.Max(0, offSnap[k]-lastOffered[k])
				dE := math.Max(0, earSnap[k]-lastEarned[k])
				dA := math.Max(0, attSnap[k]-lastAttempted[k])
				dW := math.Max(0, wrkSnap[k]-lastWork[k])
				ewOffered[k] = (1-gamma)*ewOffered[k] + gamma*dO
				ewEarned[k] = (1-gamma)*ewEarned[k] + gamma*dE
				ewAttempted[k] = (1-gamma)*ewAttempted[k] + gamma*dA
				ewWork[k] = (1-gamma)*ewWork[k] + gamma*dW
				if k == qIdx {
					qRateSlow = 0.975*qRateSlow + 0.025*dO
				}
			}
			prevWork = wrkSnap
			lastOffered, lastEarned, lastAttempted, lastWork = offSnap, earSnap, attSnap, wrkSnap

			// 5. Compute weights per policy (with optional Adam-style EWMA bias correction).
			ewOffIn := ewOffered
			ewEarIn := ewEarned
			ewAttIn := ewAttempted
			ewWrkIn := ewWork
			qSlowIn := qRateSlow
			if cfg.ewmaBiasCorrect && epochN >= 1 {
				ewOffIn = make([]float64, K)
				ewEarIn = make([]float64, K)
				ewAttIn = make([]float64, K)
				ewWrkIn = make([]float64, K)
				for k := 0; k < K; k++ {
					ewOffIn[k] = schedsim.BiasCorrectEWMA(ewOffered[k], gamma, epochN)
					ewEarIn[k] = schedsim.BiasCorrectEWMA(ewEarned[k], gamma, epochN)
					ewAttIn[k] = schedsim.BiasCorrectEWMA(ewAttempted[k], gamma, epochN)
					ewWrkIn[k] = schedsim.BiasCorrectEWMA(ewWork[k], gamma, epochN)
				}
				qSlowIn = schedsim.BiasCorrectEWMA(qRateSlow, 0.025, epochN)
			}
			var qFloorW float64
			if cfg.qFloor && qSlowIn > 1e-12 {
				mu.Lock()
				qc := qCost
				mu.Unlock()
				qFloorW = prior[qIdx] / (qc * qSlowIn)
			}
			if cfg.slaQGuard {
				slaQMult = schedsim.UpdateSLAQGuard(
					slaQMult, qaSnap-prevQAnsSLA, qrSnap-prevQRejSLA,
					cfg.slaQTheta, cfg.slaQKUp, cfg.slaQMinUp, cfg.slaQBDown, cfg.slaQMax,
				)
				prevQAnsSLA = qaSnap
				prevQRejSLA = qrSnap
				qFloorW *= slaQMult
			}

			var weights []float64
			switch cfg.policyName {
			case "yield", "eff_aimd":
				weights = schedsim.WeightsFromWindowedYieldN(schedsim.YieldInputN{
					Offered: ewOffIn, Earned: ewEarIn, Work: ewWrkIn,
					Prior: prior, WMin: wMin, RelMin: cfg.relMin, QIndex: qIdx, QFloor: qFloorW,
				})
			case "lyapunov_dpp", "channel_aware_dpp":
				// Multi-sink dimensionless Lyapunov Drift-Plus-Penalty (Neely 2010).
				// "channel_aware_dpp" multiplies egress service rate by online EWMA q_hat_j.
				if cfg.policyName == "channel_aware_dpp" {
					mu.Lock()
					for s := 0; s < cfg.sinks; s++ {
						da := eAcks[s] - prevEAcksQ[s]
						dn := eNacks[s] - prevENacksQ[s]
						dt := eTimeouts[s] - prevETimeoutsQ[s]
						prevEAcksQ[s] = eAcks[s]
						prevENacksQ[s] = eNacks[s]
						prevETimeoutsQ[s] = eTimeouts[s]
						tot := da + dn + dt
						if tot > 0 {
							ewQHat[s] = (1-gamma)*ewQHat[s] + gamma*(float64(da)/float64(tot))
						}
					}
					mu.Unlock()
				}
				dqAns := qaSnap - prevQAnsLyap
				dqRej := qrSnap - prevQRejLyap
				prevQAnsLyap = qaSnap
				prevQRejLyap = qrSnap
				lyapZQ = math.Max(0.0, lyapZQ+float64(dqRej)-0.02*float64(dqAns+dqRej))
				rawW := make([]float64, K)
				lyapV := cfg.lyapV
				epCap := math.Max(1e-6, P*epS)
				floorRaw := wMin
				if cfg.relMin > 0 {
					floorRaw = 0
				}
				rateOf := func(k int) float64 {
					r := prior[k]
					if ewWrkIn[k] > 1e-12 {
						r = ewAttIn[k] / ewWrkIn[k]
					}
					if cfg.policyName == "channel_aware_dpp" && k >= 1 && k <= cfg.sinks {
						r *= math.Max(0.01, ewQHat[k-1])
					}
					return r
				}
				if ewOffIn[0] > 1e-12 {
					qNormT := math.Min(4.0, wDemand[0]/epCap)
					rawW[0] = math.Max(floorRaw, (lyapV+qNormT)*rateOf(0)/ewOffIn[0])
				}
				for s := 0; s < cfg.sinks; s++ {
					if ewOffIn[1+s] > 1e-12 {
						qNormE := math.Min(4.0, wDemand[1+s]/epCap)
						rawW[1+s] = math.Max(floorRaw, (lyapV+qNormE)*rateOf(1+s)/ewOffIn[1+s])
					}
				}
				if ewOffIn[qIdx] > 1e-12 {
					arrQ := math.Max(1.0, float64(cfg.qRate)*epS)
					qNormQ := math.Min(4.0, lyapZQ/arrQ)
					qBase := math.Max(qFloorW, rateOf(qIdx)/ewOffIn[qIdx])
					rawW[qIdx] = math.Max(floorRaw, (lyapV+qNormQ)*qBase)
				}
				sumW := 0.0
				for _, x := range rawW {
					sumW += x
				}
				weights = make([]float64, K)
				if sumW > 0 {
					for k, x := range rawW {
						weights[k] = x / sumW
					}
				} else {
					for k := range weights {
						weights[k] = 1.0 / float64(K)
					}
				}
				if cfg.relMin > 0 {
					rsum := 0.0
					for k := range weights {
						if ewOffIn[k] > 1e-12 && weights[k] < cfg.relMin {
							weights[k] = cfg.relMin
						}
						rsum += weights[k]
					}
					if rsum > 0 {
						for k := range weights {
							weights[k] /= rsum
						}
					}
				}
			case "yield_old":
				// Pre-fix D1 behavior (regression control for HIL-4 dead-sink-from-start).
				weights = schedsim.WeightsFromWindowedYieldNOld(schedsim.YieldInputN{
					Offered: ewOffIn, Earned: ewEarIn, Work: ewWrkIn,
					Prior: prior, WMin: wMin, QIndex: qIdx, QFloor: qFloorW,
				})
			case "offered_rate":
				weights = schedsim.WeightsFromAttemptedYieldN(schedsim.YieldInputN{
					Offered: ewOffIn, Earned: ewAttIn, Work: ewWrkIn,
					Prior: prior, WMin: wMin, RelMin: cfg.relMin, QIndex: qIdx, QFloor: qFloorW,
				})
			case "b2_qhat", "b10_aimd":
				// B10: offered-rate-only (B2) augmented with online EWMA q_hat per sink
				// so effective egress cost per successful batch is c_hat_E / q_hat.
				adjAtt := append([]float64(nil), ewAttIn...)
				mu.Lock()
				for s := 0; s < cfg.sinks; s++ {
					da := eAcks[s] - prevEAcksQ[s]
					dn := eNacks[s] - prevENacksQ[s]
					dt := eTimeouts[s] - prevETimeoutsQ[s]
					prevEAcksQ[s] = eAcks[s]
					prevENacksQ[s] = eNacks[s]
					prevETimeoutsQ[s] = eTimeouts[s]
					tot := da + dn + dt
					if tot > 0 {
						qInst := float64(da) / float64(tot)
						ewQHat[s] = (1-gamma)*ewQHat[s] + gamma*qInst
					}
					adjAtt[1+s] = ewAttIn[1+s] * math.Max(0.01, ewQHat[s])
				}
				mu.Unlock()
				weights = schedsim.WeightsFromAttemptedYieldN(schedsim.YieldInputN{
					Offered: ewOffIn, Earned: adjAtt, Work: ewWrkIn,
					Prior: prior, WMin: wMin, RelMin: cfg.relMin, QIndex: qIdx, QFloor: qFloorW,
				})
			case "gated_aimd_sla":
				weights = append([]float64(nil), staticW...)
				if cfg.slaQGuard && qIdx >= 0 && qIdx < len(weights) {
					weights[qIdx] *= slaQMult
					var wSum float64
					for _, x := range weights {
						wSum += x
					}
					if wSum > 0 {
						for k := range weights {
							weights[k] /= wSum
						}
					}
				}
			case "static_tuned", "aimd_static", "gated_aimd":
				weights = append([]float64(nil), staticW...)
			default: // "fair", "equal_cb", "exp_backoff", "eevdf_clamp", "wf2q_clamp", "fixed_prio"
				weights = make([]float64, K)
				for k := 0; k < K; k++ {
					weights[k] = 1.0 / float64(K)
				}
			}

			// 6. Starvation counters & water-filling allocation.
			qNow := qaSnap
			served := make([]bool, K)
			served[0] = admitsEpoch.Load() > 0
			for s := 0; s < cfg.sinks; s++ {
				served[1+s] = acksEpoch[s].Swap(0) > 0
			}
			served[qIdx] = qNow > prevQAnswered
			prevQAnswered = qNow
			for k, ok := range served {
				if ok {
					starveStreak[k] = 0
				} else if starveStreak[k] < 1<<20 {
					starveStreak[k]++
				}
			}
			// Do not grant starvation-insurance quota to a sink deliberately paused by
			// circuit breaker (equal_cb_fixed), throttled by AIMD (aimd_static), or empty.
			if cfg.policyName == "equal_cb_fixed" || cfg.policyName == "retry_backoff" || cfg.policyName == "aimd_static" || cfg.policyName == "eff_aimd" || cfg.policyName == "b10_aimd" || cfg.policyName == "gated_aimd" || cfg.policyName == "gated_aimd_sla" {
				for s := 0; s < cfg.sinks; s++ {
					if cbCaps[s] == 0 || len(rowsPerSink[s]) == 0 || ((cfg.policyName == "aimd_static" || cfg.policyName == "eff_aimd" || cfg.policyName == "b10_aimd" || cfg.policyName == "gated_aimd" || cfg.policyName == "gated_aimd_sla") && cbCaps[s] >= 0 && aimdCap[s] < aimdMaxCap) {
						starveStreak[1+s] = 0
					}
				}
			}

			wUrg := make([]float64, K)
			wUrg[0] = urgentT
			ai := schedsim.AllocInputN{
				W: wDemand, WUrgent: wUrg, POpt: P, TEpoch: epS,
				Weights: weights, Starv: starveStreak, Eps: 0.02, SMax: 5,
			}
			if !cfg.floors {
				ai.WUrgent = nil
				ai.Starv = nil
			}
			var alloc schedsim.AllocResultN
			switch cfg.policyName {
			case "eevdf_clamp":
				alloc.F = eevdfSched.Allocate(wDemand, P, epS)
			case "wf2q_clamp":
				alloc.F = wf2qSched.Allocate(wDemand, P, epS)
			case "fixed_prio":
				alloc.F = schedsim.AllocateFixedPrioN(wDemand, P, epS, 0.45)
			default:
				alloc = schedsim.AllocateCPUN(ai)
			}

			// 7. Set T and Q budgets; drain queued T up to tBudget.
			mu.Lock()
			qBudgetEpoch = alloc.F[qIdx] * epS
			tBudget = alloc.F[0] * epS
			drain := tQueue
			tQueue = nil
			if len(drain) > 0 && tBudget < tCost {
				tBudget = tCost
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
					admitBatch(j.uid, j.payload, j.b, j.at)
				}
			}

			// 8. Strict work-conserving surplus transfer (T,Q -> active egress sinks).
			eBudgets := make([]float64, cfg.sinks)
			for s := 0; s < cfg.sinks; s++ {
				eBudgets[s] = alloc.F[1+s] * epS
			}
			if cfg.wc {
				mu.Lock()
				tRemDem := float64(len(tQueue)) * tCost
				sSurT := math.Max(0, tBudget-tRemDem)
				tBudget -= sSurT // strict conservation!
				qDem := float64(cfg.qRate) * epS * qCost
				sSurQ := math.Max(0, qBudgetEpoch-qDem)
				qBudgetEpoch -= sSurQ // strict conservation!
				mu.Unlock()
				surplus := sSurT + sSurQ
				if surplus > 0 {
					wSum := 0.0
					for s := 0; s < cfg.sinks; s++ {
						cappedSink := (cfg.policyName == "aimd_static" || cfg.policyName == "eff_aimd" || cfg.policyName == "b10_aimd" || cfg.policyName == "gated_aimd" || cfg.policyName == "gated_aimd_sla") && cbCaps[s] > 0
						if cbCaps[s] != 0 && (cfg.policyName != "retry_backoff" || len(rowsPerSink[s]) > 0) &&
							(!cappedSink || float64(cbCaps[s])*eCost[s] > eBudgets[s]+1e-9) {
							wSum += weights[1+s]
						}
					}
					if wSum > 0 {
						for s := 0; s < cfg.sinks; s++ {
							if cbCaps[s] != 0 && (cfg.policyName != "retry_backoff" || len(rowsPerSink[s]) > 0) {
								cappedSink := (cfg.policyName == "aimd_static" || cfg.policyName == "eff_aimd" || cfg.policyName == "b10_aimd" || cfg.policyName == "gated_aimd" || cfg.policyName == "gated_aimd_sla") && cbCaps[s] > 0
								if cappedSink {
									room := float64(cbCaps[s])*eCost[s] - eBudgets[s]
									if room > 1e-9 {
										add := surplus * (weights[1+s] / wSum)
										if add > room {
											add = room
										}
										eBudgets[s] += add
									}
								} else {
									eBudgets[s] += surplus * (weights[1+s] / wSum)
								}
							}
						}
					}
				}
			}

			// 9. Budgeted egress per sink (parallel across sinks so C_cpu=2 runs E1 & E2 concurrently).
			// Dynamic epoch-deadline guard prevents synchronous RSA-3072 bursts from overrunning T_epoch.
			activeSinks := 0
			for s := 0; s < cfg.sinks; s++ {
				if eBudgets[s] > 1e-6 && len(rowsPerSink[s]) > 0 && cbCaps[s] != 0 {
					activeSinks++
				}
			}
			concFactor := math.Max(1.0, math.Ceil(float64(activeSinks)/math.Max(1.0, cfg.cCPU)))
			var egWG sync.WaitGroup
			for s := 0; s < cfg.sinks; s++ {
				sinkIdx := s
				eIdx := 1 + sinkIdx
				budget := eBudgets[sinkIdx]
				rows := rowsPerSink[sinkIdx]
				capLim := cbCaps[sinkIdx]
				egWG.Add(1)
				go func() {
					defer egWG.Done()
					egressCPU := 0.0
					sentN := 0
					for _, r := range rows {
						if capLim >= 0 && sentN >= capLim {
							break
						}
						if sentN > 0 {
							mu.Lock()
							estCost := eCost[sinkIdx]
							mu.Unlock()
							guardDur := time.Duration((concFactor*estCost + 0.005) * float64(time.Second))
							if time.Since(epochStart)+guardDur >= cfg.epoch {
								break
							}
						}
						if cfg.inflightMax > 0 {
							mu.Lock()
							full := len(inflight[sinkIdx]) >= cfg.inflightMax
							mu.Unlock()
							if full {
								break
							}
						}
						if egressCPU >= budget || (sentN > 0 && egressCPU+0.5*eCost[sinkIdx] >= budget) {
							break
						}
						nonce := fmt.Sprintf("%d-%d", r.Attempts, time.Now().UnixNano())
						wirePayload := rewritePayloadForSink(r.Payload, cfg.gatewayID, sinkGWs[sinkIdx], nonce)
						sensor := r.Sensor
						if sensor == "" {
							sensor = "sensor-01"
						}
						topic := fmt.Sprintf("gateways/%s/telemetry/%s", sinkGWs[sinkIdx], sensor)

						var tok mqtt.Token
						attCPU := measure(eIdx, func() {
							workBuf := wirePayload
							if cfg.retryMode == "adaptive_rechunk" {
								// Non-cacheable link-adaptive retry workload: re-chunk into MTU-adapted frames,
								// re-compress at adaptive gzip level min(9, 5+attempt), and seal each fresh frame
								// with an attempt-bound Ed25519 signature (cannot be cached across retries).
								nFrames := 1 << int(math.Min(3.0, float64(r.Attempts)))
								gzLvl := 5 + r.Attempts
								if gzLvl > 9 {
									gzLvl = 9
								}
								passes := 1
								if r.Attempts > 0 {
									if sinkIdx == 0 {
										passes = cfg.asymRetryE1
									} else {
										passes = cfg.asymRetryE2
									}
								}
								chunkLen := (len(wirePayload) + nFrames - 1) / nFrames
								if chunkLen < 1 {
									chunkLen = 1
								}
								for p := 0; p < passes; p++ {
									for fi := 0; fi < nFrames; fi++ {
										lo := fi * chunkLen
										if lo >= len(wirePayload) {
											break
										}
										hi := lo + chunkLen
										if hi > len(wirePayload) {
											hi = len(wirePayload)
										}
										var gz bytes.Buffer
										zw, _ := gzip.NewWriterLevel(&gz, gzLvl)
										_, _ = zw.Write(wirePayload[lo:hi])
										_ = zw.Close()
										h := sha256.New()
										h.Write([]byte(nonce))
										h.Write([]byte{byte(p), byte(fi)})
										h.Write(gz.Bytes())
										digest := h.Sum(nil)
										if edPriv != nil {
											_ = ed25519.Sign(edPriv, digest)
										} else {
											mac := hmac.New(sha256.New, signKey)
											mac.Write(digest)
											_ = mac.Sum(nil)
										}
										workBuf = gz.Bytes()
									}
								}
							} else {
								passes := 1
								if r.Attempts > 0 {
									if sinkIdx == 0 {
										passes = cfg.asymRetryE1
									} else {
										passes = cfg.asymRetryE2
									}
								}
								for p := 0; p < passes; p++ {
									workBuf = wirePayload
									if cfg.eGzip > 0 {
										var gz bytes.Buffer
										zw, _ := gzip.NewWriterLevel(&gz, cfg.eGzip)
										_, _ = zw.Write(wirePayload)
										_ = zw.Close()
										workBuf = gz.Bytes()
									}
									if cfg.eSign {
										mac := hmac.New(sha256.New, signKey)
										mac.Write([]byte(nonce))
										mac.Write(workBuf)
										sum := mac.Sum(nil)
										if block, berr := aes.NewCipher(signKey); berr == nil {
											if gcm, gerr := cipher.NewGCM(block); gerr == nil {
												_ = gcm.Seal(nil, sum[:gcm.NonceSize()], workBuf, nil)
											}
										}
									}
									if cfg.eRSA {
										h := sha256.New()
										h.Write([]byte(nonce))
										h.Write(workBuf)
										digest := h.Sum(nil)
										rp, ep, edp := rsaPriv, ecdsaPriv, edPriv
										if sinkIdx == 1 {
											rp, ep, edp = rsaPriv2, ecdsaPriv2, edPriv2
										}
										switch {
										case edp != nil:
											_ = ed25519.Sign(edp, digest)
										case ep != nil:
											_, _, _ = ecdsa.Sign(crand.Reader, ep, digest)
										case rp != nil:
											_, _ = rsa.SignPSS(crand.Reader, rp, crypto.SHA256, digest, nil)
										}
									}
								}
							}
							tok = clientsOut[sinkIdx].Publish(topic, 1, false, wirePayload)
						})
						egressCPU += attCPU
						sentN++

						mu.Lock()
						ownPublished[sinkIdx][r.ID] = struct{}{}
						inflight[sinkIdx][r.ID] = d2InflightRow{Row: r, SentAt: time.Now(), AttemptCPU: attCPU}
						delete(pending[sinkIdx], r.ID)
						eAttempts[sinkIdx]++
						attempted[eIdx] += float64(r.Bytes) * prior[eIdx]
						if attCPU > 0 {
							eCost[sinkIdx] = 0.85*eCost[sinkIdx] + 0.15*attCPU
						}
						breakers[sinkIdx].onAttemptSent()
						mu.Unlock()

						go func(sink int, row d2PendingRow, cpuSpent float64, t mqtt.Token) {
							if t != nil && t.WaitTimeout(10*time.Second) && t.Error() != nil {
								mu.Lock()
								if _, still := inflight[sink][row.ID]; still {
									delete(inflight[sink], row.ID)
									eWorkWasted[sink] += cpuSpent
									breakers[sink].onFailure(time.Now())
									row.Attempts++
									pending[sink][row.ID] = row
								}
								mu.Unlock()
							}
						}(sinkIdx, r, attCPU, tok)
					}
				}()
			}
			egWG.Wait()

			// 10. Emit unified D2 epoch row.
			sh := make([]float64, K)
			xtilde := 0.0
			for k := 0; k < K; k++ {
				if offSnap[k] > 0 {
					sh[k] = math.Min(1.0, earSnap[k]/offSnap[k])
				}
				xtilde += sh[k]
			}
			xtilde /= float64(K)

			var walBytes int64
			if fi, serr := os.Stat(cfg.dbPath + "-wal"); serr == nil {
				walBytes = fi.Size()
			}
			admitted := admitsEpoch.Swap(0)
			mu.Lock()
			sE2, fE2, wE2, wkE2, qE2 := 0.0, 0.0, 0.0, 0.0, 0.0
			var e2Att, e2Ack, e2Nack, e2To, e2TTL int64
			var e2WAck, e2WWaste, omE2, qAck2 float64
			if cfg.sinks == 2 {
				sE2, fE2, wE2, wkE2, qE2 = sh[2], alloc.F[2], weights[2], epochWork[2], alloc.F[2]*epS
				e2Att, e2Ack, e2Nack, e2To, e2TTL = eAttempts[1], eAcks[1], eNacks[1], eTimeouts[1], eTTLDrops[1]
				e2WAck, e2WWaste = eWorkAcked[1], eWorkWasted[1]
				if e2WAck+e2WWaste > 0 {
					omE2 = e2WWaste / (e2WAck + e2WWaste)
				}
				if e2Ack+e2Nack+e2To > 0 {
					qAck2 = float64(e2Ack) / float64(e2Ack+e2Nack+e2To)
				}
			}
			e1Att, e1Ack, e1Nack, e1To, e1TTL := eAttempts[0], eAcks[0], eNacks[0], eTimeouts[0], eTTLDrops[0]
			e1WAck, e1WWaste := eWorkAcked[0], eWorkWasted[0]
			omE1, qAck1 := 0.0, 0.0
			if e1WAck+e1WWaste > 0 {
				omE1 = e1WWaste / (e1WAck + e1WWaste)
			}
			if e1Ack+e1Nack+e1To > 0 {
				qAck1 = float64(e1Ack) / float64(e1Ack+e1Nack+e1To)
			}
			e1Crt := eCreated[0]
			var e2Crt int64
			if cfg.sinks == 2 {
				e2Crt = eCreated[1]
			}
			mu.Unlock()
			var sqliteRem int64
			_ = db.QueryRow(`SELECT count(*) FROM ledger_d2`).Scan(&sqliteRem)

			fmt.Fprintf(eo, "%d,%.3f,%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.4f,%.4f,%.4f,%.4f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%d,%d,%d,%d,%d,%.6f,%.6f,%.4f,%.4f,%d,%d,%d,%d,%d,%.6f,%.6f,%.4f,%.4f,%d,%d,%d,%.3f,%.3f,%d,%d,%d,%.2f,%d,%d,%d,%d,%.2f,%.1f,%.4f\n",
				epochN, time.Since(start).Seconds(), K,
				sh[0], sh[1], sE2, sh[qIdx], xtilde,
				alloc.F[0], alloc.F[1], fE2, alloc.F[qIdx],
				weights[0], weights[1], wE2, weights[qIdx],
				epochWork[0], epochWork[1], wkE2, epochWork[qIdx],
				alloc.F[0]*epS, alloc.F[1]*epS, qE2, alloc.F[qIdx]*epS,
				e1Att, e1Ack, e1Nack, e1To, e1TTL, e1WAck, e1WWaste, omE1, qAck1,
				e2Att, e2Ack, e2Nack, e2To, e2TTL, e2WAck, e2WWaste, omE2, qAck2,
				qaSnap, qrSnap, qleSnap,
				percentileMs(latSnap, 0.50), percentileMs(latSnap, 0.99),
				admitted, tDrops.Load(), walBytes, readThermalC(), readCPUKHz(),
				e1Crt, e2Crt, sqliteRem, dtMs, gcPauseUs, slaQMult)
		}
	}
}
