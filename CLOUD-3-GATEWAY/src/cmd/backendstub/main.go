// Command backendstub is the cloud stand-in for the CLOUD-1/-2 measurement
// pipeline. It mirrors the commit-before-ACK contract of the upstream backend
// (TVTIT/project1_iot_server, internal/telemetry/ack.go): an ACK is published
// only after a durable SQLite COMMIT, never before and never unconditionally.
//
// It is NOT the production backend (no Postgres, auth or digital twin). It
// exists so M2/M5 runs can prove the gateway deletes an outbox row only after
// the remote side confirmed a commit.
package main

import (
	"crypto/tls"
	"crypto/x509"
	"database/sql"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"sync/atomic"
	"syscall"
	"time"

	mqtt "github.com/eclipse/paho.mqtt.golang"
	"github.com/google/uuid"
	_ "modernc.org/sqlite"
)

type envelope struct {
	ProtocolVersion  int64     `json:"protocol_version"`
	MessageID        uuid.UUID `json:"message_id"`
	MessageType      string    `json:"message_type"`
	GatewayID        string    `json:"gateway_id"`
	SensorID         string    `json:"sensor_id"`
	BootID           uuid.UUID `json:"boot_id"`
	FirstSequence    int64     `json:"first_sequence"`
	SampleCount      int32     `json:"sample_count"`
	MeasuredAt       string    `json:"measured_at"`
	SampleIntervalUS int64     `json:"sample_interval_us"`
	Samples          []float64 `json:"samples"`
}

type commitACK struct {
	ProtocolVersion int       `json:"protocol_version"`
	MessageType     string    `json:"message_type"`
	MessageID       uuid.UUID `json:"message_id"`
	Status          string    `json:"status"`
	CommittedAt     time.Time `json:"committed_at"`
}

func main() {
	broker := flag.String("broker", "ssl://localhost:8883", "MQTT TLS broker URL")
	ca := flag.String("ca", "", "CA bundle used to verify the broker")
	user := flag.String("user", "gateway", "MQTT username")
	pass := flag.String("pass", "", "MQTT password")
	gatewayID := flag.String("gateway", "gw-test", "gateway identifier to serve")
	dbPath := flag.String("db", "/tmp/backendstub.db", "SQLite path for the durable commit log")
	count := flag.Int("count", 0, "exit after this many ACKs (0 = until interrupted)")
	timeout := flag.Duration("timeout", 120*time.Second, "overall run budget")
	out := flag.String("out", "", "CSV log path (empty = stdout)")
	flag.Parse()

	if *ca == "" {
		fmt.Fprintln(os.Stderr, "-ca is required")
		os.Exit(2)
	}

	// Durable commit log. WAL + FULL makes COMMIT a real fsync on the SD card,
	// exactly the cost the paper charges to class E on the backend side.
	db, err := sql.Open("sqlite", *dbPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "db open: %v\n", err)
		os.Exit(1)
	}
	defer db.Close()
	for _, stmt := range []string{
		`PRAGMA journal_mode=WAL`,
		`PRAGMA synchronous=FULL`,
		`CREATE TABLE IF NOT EXISTS commit_log (
			message_id TEXT PRIMARY KEY,
			gateway_id TEXT NOT NULL,
			sensor_id TEXT NOT NULL,
			sample_count INTEGER NOT NULL,
			committed_at TEXT NOT NULL)`,
	} {
		if _, err := db.Exec(stmt); err != nil {
			fmt.Fprintf(os.Stderr, "db init %q: %v\n", stmt, err)
			os.Exit(1)
		}
	}

	logWriter := os.Stdout
	if *out != "" {
		f, err := os.Create(*out)
		if err != nil {
			fmt.Fprintf(os.Stderr, "log open: %v\n", err)
			os.Exit(1)
		}
		defer f.Close()
		logWriter = f
	}
	fmt.Fprintln(logWriter, "ts,message_id,gateway_id,sensor_id,samples,commit_ms,ack_ms,status")

	opts := mqtt.NewClientOptions().
		AddBroker(*broker).
		SetClientID("backendstub-" + uuid.NewString()[:8]).
		SetUsername(*user).
		SetPassword(*pass).
		SetAutoReconnect(true).
		SetConnectTimeout(10 * time.Second)
	bundle, err := os.ReadFile(*ca)
	if err != nil {
		fmt.Fprintf(os.Stderr, "load CA: %v\n", err)
		os.Exit(1)
	}
	roots := x509.NewCertPool()
	if !roots.AppendCertsFromPEM(bundle) {
		fmt.Fprintln(os.Stderr, "load CA: no PEM certificates")
		os.Exit(1)
	}
	opts.SetTLSConfig(&tls.Config{RootCAs: roots, MinVersion: tls.VersionTLS12})

	client := mqtt.NewClient(opts)
	if tok := client.Connect(); !tok.WaitTimeout(15*time.Second) || tok.Error() != nil {
		fmt.Fprintf(os.Stderr, "connect: %v\n", tok.Error())
		os.Exit(1)
	}
	defer client.Disconnect(250)

	// ACKs go through a SECOND client: publishing from inside a Paho subscribe
	// callback on the same client deadlocks its dispatcher.
	pubOpts := *opts
	pubOpts.SetClientID("backendstub-pub-" + uuid.NewString()[:8])
	pubOpts.SetAutoReconnect(false)
	pub := mqtt.NewClient(&pubOpts)
	if tok := pub.Connect(); !tok.WaitTimeout(15*time.Second) || tok.Error() != nil {
		fmt.Fprintf(os.Stderr, "pub connect: %v\n", tok.Error())
		os.Exit(1)
	}
	defer pub.Disconnect(250)

	var served atomic.Int64
	done := make(chan struct{})
	var once atomic.Bool

	handler := func(c mqtt.Client, msg mqtt.Message) {
		var env envelope
		if err := json.Unmarshal(msg.Payload(), &env); err != nil || env.MessageID == uuid.Nil {
			fmt.Fprintf(os.Stderr, "skip unparseable batch on %s\n", msg.Topic())
			return
		}

		// Commit FIRST. No ACK is published on any failure path.
		t0 := time.Now()
		tx, err := db.Begin()
		if err != nil {
			fmt.Fprintf(os.Stderr, "begin: %v\n", err)
			return
		}
		res, err := tx.Exec(`INSERT OR IGNORE INTO commit_log
			(message_id,gateway_id,sensor_id,sample_count,committed_at)
			VALUES(?,?,?,?,?)`, env.MessageID.String(), env.GatewayID,
			env.SensorID, env.SampleCount, time.Now().UTC().Format(time.RFC3339Nano))
		if err != nil {
			_ = tx.Rollback()
			fmt.Fprintf(os.Stderr, "insert: %v\n", err)
			return
		}
		if err := tx.Commit(); err != nil { // durable commit; no ACK without it
			fmt.Fprintf(os.Stderr, "commit: %v\n", err)
			return
		}
		commitMS := float64(time.Since(t0).Microseconds()) / 1000

		affected, _ := res.RowsAffected()
		status := "committed"
		if affected == 0 { // duplicate of an already committed message
			status = "duplicate_committed"
		}

		committedAt := time.Now().UTC()
		ack := commitACK{ProtocolVersion: 1, MessageType: "telemetry_ack",
			MessageID: env.MessageID, Status: "committed", CommittedAt: committedAt}
		payload, err := json.Marshal(ack)
		if err != nil {
			return
		}
		topic := fmt.Sprintf("gateways/%s/acks/%s", env.GatewayID, env.MessageID)
		t1 := time.Now()
		tok := pub.Publish(topic, 1, false, payload)
		if !tok.WaitTimeout(5*time.Second) {
			fmt.Fprintln(os.Stderr, "ack publish: timeout")
			return
		}
		if tok.Error() != nil {
			fmt.Fprintf(os.Stderr, "ack publish: %v\n", tok.Error())
			return
		}
		ackMS := float64(time.Since(t1).Microseconds()) / 1000

		fmt.Fprintf(logWriter, "%s,%s,%s,%s,%d,%.3f,%.3f,%s\n",
			committedAt.Format(time.RFC3339Nano), env.MessageID, env.GatewayID,
			env.SensorID, env.SampleCount, commitMS, ackMS, status)
		n := served.Add(1)
		if *count > 0 && n >= int64(*count) && once.CompareAndSwap(false, true) {
			close(done)
		}
	}

	topic := fmt.Sprintf("gateways/%s/telemetry/+", *gatewayID)
	sub := client.Subscribe(topic, 1, handler)
	if !sub.WaitTimeout(10*time.Second) || sub.Error() != nil {
		fmt.Fprintf(os.Stderr, "subscribe: %v\n", sub.Error())
		os.Exit(1)
	}
	fmt.Fprintf(os.Stderr, "backendstub: subscribed %s, db=%s\n", topic, *dbPath)

	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
	select {
	case <-done:
	case <-sig:
	case <-time.After(*timeout):
		fmt.Fprintln(os.Stderr, "backendstub: timeout")
	}
	fmt.Fprintf(os.Stderr, "backendstub: ACKed %d batches\n", served.Load())
}
