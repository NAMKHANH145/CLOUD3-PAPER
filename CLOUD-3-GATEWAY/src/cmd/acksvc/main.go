// Command acksvc stands in for the IoT backend: it subscribes to the gateway's telemetry
// topic and acknowledges every batch as committed. It exists so the hardware comparison can
// run against a local broker with realistic payload sizes; it parses nothing, so its own cost
// is close to the broker round trip.
package main

import (
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
	"os/signal"
	"sync/atomic"
	"syscall"
	"time"

	mqtt "github.com/eclipse/paho.mqtt.golang"
)

func main() {
	broker := flag.String("broker", "ssl://127.0.0.1:8883", "broker URL")
	caFile := flag.String("ca", "/tmp/x3ca/ca.crt", "CA bundle")
	gw := flag.String("gateway", "gw-test", "gateway id")
	flag.Parse()

	ca, err := os.ReadFile(*caFile)
	if err != nil {
		log.Fatal(err)
	}
	pool := x509.NewCertPool()
	pool.AppendCertsFromPEM(ca)
	opts := mqtt.NewClientOptions().AddBroker(*broker).
		SetTLSConfig(&tls.Config{RootCAs: pool, ServerName: "localhost"}).
		SetClientID("acksvc").SetAutoReconnect(true).SetMaxResumePubInFlight(1000)
	c := mqtt.NewClient(opts)
	if t := c.Connect(); t.Wait() && t.Error() != nil {
		log.Fatal(t.Error())
	}
	var n int64
	in := fmt.Sprintf("gateways/%s/telemetry/#", *gw)
	t := c.Subscribe(in, 1, func(_ mqtt.Client, m mqtt.Message) {
		var env struct {
			MessageID string `json:"message_id"`
		}
		if json.Unmarshal(m.Payload(), &env) != nil || env.MessageID == "" {
			return
		}
		out, _ := json.Marshal(map[string]string{"message_id": env.MessageID, "status": "committed"})
		c.Publish(fmt.Sprintf("gateways/%s/acks/%s", *gw, env.MessageID), 1, false, out)
		atomic.AddInt64(&n, 1)
	})
	if t.Wait() && t.Error() != nil {
		log.Fatal(t.Error())
	}
	log.Printf("acksvc up: %s", in)
	go func() {
		for range time.Tick(10 * time.Second) {
			log.Printf("acked=%d", atomic.LoadInt64(&n))
		}
	}()
	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
	<-sig
}
