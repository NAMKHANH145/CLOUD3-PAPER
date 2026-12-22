// Command loadgen publishes telemetry_batch messages at a fixed rate over one
// persistent MQTT connection. It exists so the gateway can be driven to its real
// capacity from the device itself: publishing from another machine adds a TLS
// handshake per batch and caps the achievable rate well below the device limit.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"math"
	"math/rand"
	"os"
	"os/signal"
	"sync"
	"syscall"
	"time"

	mqtt "github.com/eclipse/paho.mqtt.golang"
	"github.com/google/uuid"
)

func main() {
	broker := flag.String("broker", "ssl://127.0.0.1:8883", "broker URL")
	ca := flag.String("ca", "", "CA bundle")
	gateway := flag.String("gateway", "gw-test", "gateway id")
	sensor := flag.String("sensor", "loadgen-01", "sensor id")
	rate := flag.Float64("rate", 50, "batches per second")
	samples := flag.Int("samples", 40, "samples per batch")
	interval := flag.Int("interval-us", 20000, "sample interval in microseconds")
	duration := flag.Duration("duration", 30*time.Second, "run duration")
	window := flag.Int("window", 200, "max in-flight publishes")
	noisy := flag.Bool("noisy", false, "generate realistic noisy float64 sensor readings instead of repeating i%11")
	flag.Parse()

	opts := mqtt.NewClientOptions().AddBroker(*broker).SetClientID("c3loadgen-" + uuid.NewString()[:8])
	if *ca != "" {
		opts.SetTLSConfig(tlsConfig(*ca))
	}
	opts.SetAutoReconnect(true)
	c := mqtt.NewClient(opts)
	if t := c.Connect(); t.Wait() && t.Error() != nil {
		fmt.Fprintln(os.Stderr, "connect:", t.Error())
		os.Exit(1)
	}
	defer c.Disconnect(200)

	topic := fmt.Sprintf("gateways/%s/node/%s", *gateway, *sensor)
	boot := uuid.NewString()
	values := make([]float64, *samples)
	if *noisy {
		rng := rand.New(rand.NewSource(42))
		for i := range values {
			v := 20.0 + 5.0*math.Sin(float64(i)*0.17) + rng.NormFloat64()*1.5
			values[i] = math.Round(v*1000) / 1000
		}
	} else {
		for i := range values {
			values[i] = 20 + float64(i%11)
		}
	}

	sem := make(chan struct{}, *window)
	var wg sync.WaitGroup
	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
	deadline := time.Now().Add(*duration)
	tick := time.NewTicker(time.Duration(float64(time.Second) / *rate))
	defer tick.Stop()
	sent := 0
	start := time.Now()
	// A fresh sequence range per run: the backend rejects ranges that overlap an
	// earlier batch for the same (gateway, sensor).
	seqBase := (time.Now().UnixNano() % 1_000_000_000) * 1000
	for i := 0; ; i++ {
		select {
		case <-sig:
			deadline = time.Now()
		case <-tick.C:
		}
		if time.Now().After(deadline) {
			break
		}
		payload, _ := json.Marshal(map[string]any{
			"protocol_version":   1,
			"message_id":         uuid.NewString(),
			"message_type":       "telemetry_batch",
			"gateway_id":         *gateway,
			"sensor_id":          *sensor,
			"boot_id":            boot,
			"first_sequence":     seqBase + int64(i)*int64(*samples),
			"sample_count":       *samples,
			"measured_at":        time.Now().UTC().Format(time.RFC3339),
			"sample_interval_us": *interval,
			"samples":            values,
		})
		sem <- struct{}{}
		wg.Add(1)
		t := c.Publish(topic, 1, false, payload)
		go func() { defer wg.Done(); t.Wait(); <-sem }()
		sent++
		if sent%(*window) == 0 {
			time.Sleep(0)
		}
	}
	wg.Wait()
	el := time.Since(start).Seconds()
	fmt.Printf("sent=%d rate=%.1f/s samples=%d elapsed=%.1fs\n",
		sent, float64(sent)/el, *samples, el)
}
