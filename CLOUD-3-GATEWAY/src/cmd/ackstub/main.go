// Command ackstub is a minimal cloud stand-in for integration testing.
//
// It subscribes to gateways/<gateway>/telemetry/+ and, for every batch it
// receives, publishes the v1 commit ACK on gateways/<gateway>/acks/<message_id>.
// That is the entire contract the gateway needs from the cloud side: no
// database, no HTTP API, no user management.
//
// This binary exists so the gateway pipeline can be exercised end to end on a
// developer machine or on the gateway device itself. It is NOT a backend and
// must never be deployed as one: it acknowledges unconditionally, without
// persisting anything.
package main

import (
	"crypto/tls"
	"crypto/x509"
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
)

type envelope struct {
	MessageID uuid.UUID `json:"message_id"`
	GatewayID string    `json:"gateway_id"`
}

type ack struct {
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
	count := flag.Int("count", 0, "exit after this many ACKs (0 = until interrupted)")
	timeout := flag.Duration("timeout", 60*time.Second, "overall run budget")
	flag.Parse()

	if *ca == "" {
		fmt.Fprintln(os.Stderr, "-ca is required")
		os.Exit(2)
	}

	opts := mqtt.NewClientOptions().
		AddBroker(*broker).
		SetClientID("ackstub-" + uuid.NewString()[:8]).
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

	var served atomic.Int64
	done := make(chan struct{})

	handler := func(_ mqtt.Client, msg mqtt.Message) {
		var env envelope
		if err := json.Unmarshal(msg.Payload(), &env); err != nil || env.MessageID == uuid.Nil {
			fmt.Fprintf(os.Stderr, "skip unparseable batch on %s\n", msg.Topic())
			return
		}
		body, err := json.Marshal(ack{
			ProtocolVersion: 1,
			MessageType:     "telemetry_ack",
			MessageID:       env.MessageID,
			Status:          "committed",
			CommittedAt:     time.Now().UTC(),
		})
		if err != nil {
			return
		}
		topic := fmt.Sprintf("gateways/%s/acks/%s", *gatewayID, env.MessageID)
		if tok := client.Publish(topic, 1, false, body); !tok.WaitTimeout(5*time.Second) || tok.Error() != nil {
			fmt.Fprintf(os.Stderr, "publish ack: %v\n", tok.Error())
			return
		}
		n := served.Add(1)
		fmt.Printf("acked %s\n", env.MessageID)
		if *count > 0 && n >= int64(*count) {
			select {
			case <-done:
			default:
				close(done)
			}
		}
	}

	filter := fmt.Sprintf("gateways/%s/telemetry/+", *gatewayID)
	if tok := client.Subscribe(filter, 1, handler); !tok.WaitTimeout(10*time.Second) || tok.Error() != nil {
		fmt.Fprintf(os.Stderr, "subscribe: %v\n", tok.Error())
		os.Exit(1)
	}
	fmt.Printf("subscribed %s\n", filter)

	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
	budget := time.NewTimer(*timeout)
	defer budget.Stop()

	select {
	case <-done:
	case <-sig:
	case <-budget.C:
		fmt.Fprintf(os.Stderr, "timeout after %s\n", *timeout)
	}
	fmt.Printf("served %d acks\n", served.Load())
}
