// Command acksvc stands in for the IoT backend: it subscribes to the gateway's telemetry
// topic and acknowledges every batch as committed (or injects deterministic periodic
// NACK/drop faults when -fault-q < 1.0 for controlled HIL calibration).
package main

import (
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"math/rand"
	"os"
	"os/signal"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	mqtt "github.com/eclipse/paho.mqtt.golang"
)

func main() {
	broker := flag.String("broker", "ssl://127.0.0.1:8883", "broker URL")
	caFile := flag.String("ca", "/tmp/x3ca/ca.crt", "CA bundle")
	gw := flag.String("gateway", "gw-test", "gateway id")
	workers := flag.Int("workers", 4, "parallel ack publishers (each own client)")
	qos := flag.Int("ack-qos", 0, "QoS for the acknowledgement (0 removes the ack round trip)")
	faultSeed := flag.Int64("fault-seed", 1, "deterministic RNG seed for fault injection")
	faultPeriod := flag.Duration("fault-period", 120*time.Second, "fault cycle period")
	faultPhaseOffset := flag.Duration("fault-phase-offset", 0, "phase offset into fault cycle (e.g. 60s for sink 2)")
	faultDegraded := flag.Duration("fault-degraded", 60*time.Second, "degraded window duration per cycle")
	faultQ := flag.Float64("fault-q", 1.0, "ACK probability during degraded window (1.0 = healthy)")
	faultMode := flag.String("fault-mode", "nack", "fault mode during degraded window: nack|drop")
	ackDelayMs := flag.Int("ack-delay-ms", 0, "optional artificial RTT delay before ACK/NACK (ms)")
	flag.Parse()

	ca, err := os.ReadFile(*caFile)
	if err != nil {
		log.Fatal(err)
	}
	pool := x509.NewCertPool()
	pool.AppendCertsFromPEM(ca)
	opts := mqtt.NewClientOptions().AddBroker(*broker).
		SetTLSConfig(&tls.Config{RootCAs: pool, ServerName: "localhost", InsecureSkipVerify: false}).
		SetClientID(fmt.Sprintf("acksvc-%s-%d", *gw, os.Getpid())).SetAutoReconnect(true).SetMaxResumePubInFlight(1000)
	c := mqtt.NewClient(opts)
	if t := c.Connect(); t.Wait() && t.Error() != nil {
		log.Fatal(t.Error())
	}
	pubs := make([]mqtt.Client, *workers)
	for i := range pubs {
		o := mqtt.NewClientOptions().AddBroker(*broker).
			SetTLSConfig(&tls.Config{RootCAs: pool, ServerName: "localhost"}).
			SetClientID(fmt.Sprintf("acksvc-%s-pub%d-%d", *gw, i, os.Getpid())).SetAutoReconnect(true)
		pc := mqtt.NewClient(o)
		if t := pc.Connect(); t.Wait() && t.Error() != nil {
			log.Fatal(t.Error())
		}
		pubs[i] = pc
	}

	var mu sync.Mutex
	rng := rand.New(rand.NewSource(*faultSeed))
	startAt := time.Now()
	var nAck, nNack, nDrop int64

	in := fmt.Sprintf("gateways/%s/telemetry/#", *gw)
	t := c.Subscribe(in, 1, func(_ mqtt.Client, m mqtt.Message) {
		var env struct {
			MessageID string `json:"message_id"`
		}
		if json.Unmarshal(m.Payload(), &env) != nil || env.MessageID == "" {
			return
		}
		status := "committed"
		drop := false
		if *faultQ < 1.0 && *faultPeriod > 0 && *faultDegraded > 0 {
			elapsed := time.Since(startAt) + *faultPhaseOffset
			if elapsed%(*faultPeriod) < *faultDegraded {
				mu.Lock()
				u := rng.Float64()
				mu.Unlock()
				if u >= *faultQ {
					if *faultMode == "drop" {
						drop = true
					} else {
						status = "nack"
					}
				}
			}
		}
		if drop {
			atomic.AddInt64(&nDrop, 1)
			return
		}
		send := func() {
			out, _ := json.Marshal(map[string]string{"message_id": env.MessageID, "status": status})
			var idx int64
			if status == "committed" {
				idx = atomic.AddInt64(&nAck, 1)
			} else {
				idx = atomic.AddInt64(&nNack, 1)
			}
			k := int(idx) % len(pubs)
			pubs[k].Publish(fmt.Sprintf("gateways/%s/acks/%s", *gw, env.MessageID), byte(*qos), false, out)
		}
		if *ackDelayMs > 0 {
			go func() {
				time.Sleep(time.Duration(*ackDelayMs) * time.Millisecond)
				send()
			}()
		} else {
			send()
		}
	})
	if t.Wait() && t.Error() != nil {
		log.Fatal(t.Error())
	}
	log.Printf("acksvc up: %s (fault_q=%.2f mode=%s period=%s degraded=%s offset=%s)",
		in, *faultQ, *faultMode, *faultPeriod, *faultDegraded, *faultPhaseOffset)
	go func() {
		for range time.Tick(10 * time.Second) {
			log.Printf("gw=%s acked=%d nacked=%d dropped=%d", *gw,
				atomic.LoadInt64(&nAck), atomic.LoadInt64(&nNack), atomic.LoadInt64(&nDrop))
		}
	}()
	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
	<-sig
}
