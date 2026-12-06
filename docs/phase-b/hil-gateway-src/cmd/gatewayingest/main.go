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
	"crypto/tls"
	"crypto/x509"
	"database/sql"
	"encoding/json"
	"flag"
	"fmt"
	"math"
	"os"
	"os/signal"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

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
}

type ackMsg struct {
	ProtocolVersion int       `json:"protocol_version"`
	MessageType     string    `json:"message_type"`
	MessageID       uuid.UUID `json:"message_id"`
	Status          string    `json:"status"`
	CommittedAt     time.Time `json:"committed_at"`
}

func cpuSec() float64 {
	var ru syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &ru); err != nil {
		return 0
	}
	return float64(ru.Utime.Sec) + float64(ru.Utime.Usec)*1e-6 +
		float64(ru.Stime.Sec) + float64(ru.Stime.Usec)*1e-6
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

func main() {
	brokerIn := flag.String("broker-in", "ssl://localhost:8883", "MQTT broker for node -> gateway path")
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
	policyName := flag.String("policy", "fair", "fair|backlog|semantic|both|yield (hardware policy comparison)")
	fromBackendTopic := flag.Bool("backend-topic", false, "subscribe to gateways/<gw>/telemetry/+ (real ESP32 path)")
	qRate := flag.Int("q-rate", 0, "synthetic queries/s at the gateway (0 disables Q load)")
	qDeadline := flag.Duration("q-deadline", 200*time.Millisecond, "per-query deadline")
probeAt := flag.Int("probe-at", 0, "first epoch of the E probe (0=off)")
probeDelta := flag.Float64("probe-delta", 0.05, "cores shifted to E during the probe")
probeEpochs := flag.Int("probe-epochs", 2, "probe length in epochs")
	flag.Parse()

	// semantic/both coalesce unsent batches per sensor. This is only a valid
	// LATEST comparison if the stream is LATEST; the current firmware emits
	// HISTORY windows, so on this testbed it measures data loss, not the
	// §5.3/§9.29 semantic contribution. backlog/both use demand-proportional
	// class weights. `yield` uses the SAME pure rule as the simulator, fed by
	// the gateway's own offered/earned/work counters (HIL contribution 2).
	coalesce := *policyName == "semantic" || *policyName == "both"
	useDemandWeights := *policyName == "backlog" || *policyName == "both"
	useYieldWeights := *policyName == "yield"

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
	clientIn := mqtt.NewClient(newOpts(*brokerIn, "in"))
	if t := clientIn.Connect(); !t.WaitTimeout(15*time.Second) || t.Error() != nil {
		fmt.Fprintf(os.Stderr, "connect in: %v\n", t.Error())
		os.Exit(1)
	}
	defer clientIn.Disconnect(250)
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
	fmt.Fprintln(eo, "epoch,t,ingest_cpu,bytes_pending,f_T,f_E,f_Q,X_cpu,egress_batches,egress_cpuBudget,egress_cpuMeasured,pending,inflight,committed,infeasible,b_C,offered_T,offered_E,offered_Q,earned_T,earned_E,earned_Q,work_T,work_E,work_Q,w_T,w_E,w_Q,xtilde_gw,q_answered,q_late,probe")

	prior, wMin, cQ := schedsim.YieldDefaults()
	var mu sync.Mutex
	pending := make(map[string]pendingRow)
	latest := make(map[string]string) // sensor -> message_id of newest unsent LATEST value
	inflight := make(map[string]inflightRow)
	// Cumulative per-class counters feeding the realised-yield rule. T/E come
	// from the three physical boards, Q from the synthetic gateway load.
	var offered, earned, classWork [3]float64
	var qAnswered, qLate atomic.Int64
	var workMu sync.Mutex // serialises getrusage deltas so classes do not overlap
	measure := func(k int, fn func()) float64 {
		workMu.Lock()
		t0 := cpuSec()
		fn()
		dt := cpuSec() - t0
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
	var ingested atomic.Int64
	var ingestWork float64

	// Node-side ingest.
	nodeTopic := fmt.Sprintf("gateways/%s/node/+", *gatewayID)
	if *fromBackendTopic {
		nodeTopic = fmt.Sprintf("gateways/%s/telemetry/+", *gatewayID)
	}
	clientIn.Subscribe(nodeTopic, 0, func(_ mqtt.Client, msg mqtt.Message) {
		var b batch
		if err := json.Unmarshal(msg.Payload(), &b); err != nil || b.MessageID == uuid.Nil {
			return
		}
		// The ESP32 firmware derives message_id from a per-boot random value
		// only, so every batch in a boot shares the same UUID. Both this
		// ledger (PRIMARY KEY message_id) and the backend
		// (ON CONFLICT (gateway_id,message_id)) would then drop all but the
		// first batch. Make the id unique per (boot, first_sequence) without
		// touching the firmware: keep the first 24 characters and put the
		// sequence in the last 12 hex digits. The backend echoes this id in
		// its ACK, so the in-flight map stays consistent.
		orig := b.MessageID.String()
		uid := orig
		if b.SampleCount > 0 {
			uid = fmt.Sprintf("%s%012x", orig[:24], uint64(b.FirstSequence)&0xFFFFFFFFFFFF)
		}
		payload := msg.Payload()
		if uid != orig {
			payload = bytes.Replace(payload, []byte(orig), []byte(uid), 1)
		}
		// Drop the echo of our own egress (see ownPublished). Done before the
		// ledger insert so a re-ingested copy neither costs an fsync nor
		// re-enters the pending map.
		mu.Lock()
		_, echo := ownPublished[uid]
		mu.Unlock()
		if echo {
			return
		}
		var execErr error
		work := measure(0, func() {
			_, execErr = db.Exec(`INSERT OR IGNORE INTO ledger
				(message_id,payload,samples,nbytes,state,arrived_at)
				VALUES(?,?,?,?,?,?)`, uid, payload,
				b.SampleCount, len(payload), "pending", time.Now().UTC().Format(time.RFC3339Nano))
		})
		if execErr != nil {
			return
		}
		mu.Lock()
		offered[0] += float64(b.SampleCount) * prior[0]
		// E jobs exist as soon as a batch waits in the durable ledger, not
		// only once egressed. Mirrors the simulator's E job creation; without
		// this the yield rule sees offered_E=0 and never grants E any CPU.
		offered[1] += float64(len(payload)) * prior[1]
		ingestWork += work
		ingested.Add(1)
		id := uid
		if coalesce && b.SensorID != "" {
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
		if coalesce && b.SensorID != "" {
			latest[b.SensorID] = id
		}
		mu.Unlock()
	})

	// Cloud ACK: the ONLY point that frees an in-flight row.
	ackTopic := fmt.Sprintf("gateways/%s/acks/#", *gatewayID)
	clientOut.Subscribe(ackTopic, 1, func(_ mqtt.Client, msg mqtt.Message) {
		var a ackMsg
		if err := json.Unmarshal(msg.Payload(), &a); err != nil || a.Status != "committed" {
			return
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
			mu.Lock()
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
	borrow.Store(true)
	var reclaimArrival atomic.Int64 // unix ns of the pending command, 0 = none
	if *commandAt > 0 {
		go func() {
			time.Sleep(*commandAt)
			reclaimArrival.Store(time.Now().UnixNano())
		}()
	}

	start := time.Now()
	ticker := time.NewTicker(*epoch)
	defer ticker.Stop()
	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
	// Synthetic Q load at the gateway: a real SQLite read per query with a
	// registered deadline. It is NOT node hardware traffic; the runbook says so.
	if *qRate > 0 {
		go func() {
			tq := time.NewTicker(time.Second / time.Duration(*qRate))
			defer tq.Stop()
			for {
				select {
				case <-sig:
					return
				case at := <-tq.C:
					deadline := at.Add(*qDeadline)
					measure(2, func() {
						var n int
						_ = db.QueryRow(`SELECT count(*) FROM ledger`).Scan(&n)
					})
					mu.Lock()
					offered[2] += prior[2]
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
			mu.Lock()
			wT := ingestWork
			ingestWork = 0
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
			wE := float64(len(rows)) * *cE // one egress batch costs c_E core·s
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
			if useYieldWeights {
				weights = schedsim.WeightsFromYield(yi)
			}
			snap := hilSnapshot{Offered: yi.Offered, Earned: yi.Earned,
				Work: yi.Work, QAnswered: qaSnap, QLate: qlSnap, Prior: prior}
			xtGW := snap.xTilde()
			wQ := float64(*qRate) * cQ
			in := schedsim.AllocInput{
				W: [3]float64{wT, wE, wQ}, POpt: P, TEpoch: (*epoch).Seconds(),
				Weights: weights,
				Eps:     0.02, SMax: 5,
			}
			x0 := cpuSec()
			alloc := schedsim.AllocateCPU(in)
			probe := 0
			if *probeAt > 0 && epochN >= *probeAt && epochN < *probeAt+*probeEpochs {
				d := *probeDelta
				if alloc.F[0] >= d {
					alloc.F[0] -= d
				} else if alloc.F[2] >= d {
					alloc.F[2] -= d
				} else {
					d = 0
				}
				alloc.F[1] += d
				probe = 1
			}
			budget := alloc.F[1] * (*epoch).Seconds()
			egressN, egressCPU := 0, 0.0
			egStart := cpuSec()
			for _, r := range rows {
				if egressCPU+*cE > budget {
					break
				}
				egressCPU += *cE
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
				var t mqtt.Token
				measure(1, func() {
					t = clientOut.Publish(topic, 1, false, r.Payload)
					t.WaitTimeout(5 * time.Second)
				})
				if t.Error() == nil {
					egressN++
					mu.Lock()
					delete(pending, r.ID)
					mu.Unlock()
				} else {
					mu.Lock()
					delete(inflight, r.ID)
					delete(ownPublished, r.ID)
					mu.Unlock()
				}
			}
			egMeasured := cpuSec() - egStart
			xCPU := cpuSec() - x0
			fmt.Fprintf(eo, "%d,%s,%.6f,%d,%.4f,%.4f,%.4f,%.6f,%d,%.6f,%.6f,%d,%d,%d,%v,%.3f,"+
				"%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%d,%d,%d\n",
				epochN, time.Since(start).Round(time.Millisecond), wT, bytesPending,
				alloc.F[0], alloc.F[1], alloc.F[2], xCPU, egressN, egressCPU, egMeasured,
				len(pending), inflightN, committed.Load(), alloc.Infeasible, bC,
				yi.Offered[0], yi.Offered[1], yi.Offered[2],
				yi.Earned[0], yi.Earned[1], yi.Earned[2],
				yi.Work[0], yi.Work[1], yi.Work[2],
				weights[0], weights[1], weights[2], xtGW, qaSnap, qlSnap, probe)
		}
	}
}
