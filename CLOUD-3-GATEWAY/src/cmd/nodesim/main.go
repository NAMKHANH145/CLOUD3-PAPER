// Command nodesim is a LOGICAL node load generator. It is not an ESP32 and has
// no SRAM or radio limits; every node is a goroutine with an unbounded queue.
// It exists for M1/M2/M4 only. Do not interpret its node count as physical
// nodes supported (PROPOSAL.md §6.5 M4).
package main

import (
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	mqtt "github.com/eclipse/paho.mqtt.golang"
	"github.com/google/uuid"
)

type batch struct {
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

func main() {
	broker := flag.String("broker", "ssl://localhost:8883", "MQTT TLS broker URL")
	ca := flag.String("ca", "", "CA bundle")
	user := flag.String("user", "gateway", "MQTT username")
	pass := flag.String("pass", "", "MQTT password")
	gatewayID := flag.String("gateway", "gw-test", "gateway id")
	sensorID := flag.String("sensor", "", "sensor id override (empty = sensor-NN)")
	nodes := flag.Int("nodes", 8, "number of logical nodes")
	rate := flag.Int("rate", 20, "samples/s per node at baseline")
	batchSize := flag.Int("batch", 10, "samples per batch")
	burstRate := flag.Int("burst-rate", 0, "samples/s per node during burst (0 = no burst)")
	burstStart := flag.Duration("burst-start", 5*time.Second, "burst start after run begin")
	burstLen := flag.Duration("burst-length", 10*time.Second, "burst duration")
	outageStart := flag.Duration("outage-start", 0, "uplink outage start (0 = none)")
	outageLen := flag.Duration("outage-length", 0, "uplink outage duration")
	duration := flag.Duration("duration", 30*time.Second, "total run duration")
	out := flag.String("out", "", "CSV log path")
	flag.Parse()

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
	opts := mqtt.NewClientOptions().
		AddBroker(*broker).
		SetClientID("nodesim-" + uuid.NewString()[:8]).
		SetUsername(*user).SetPassword(*pass).
		SetAutoReconnect(false).SetConnectTimeout(10 * time.Second).
		SetTLSConfig(&tls.Config{RootCAs: roots, MinVersion: tls.VersionTLS12})
	client := mqtt.NewClient(opts)
	tok := client.Connect()
	if !tok.WaitTimeout(15*time.Second) || tok.Error() != nil {
		fmt.Fprintf(os.Stderr, "connect: %v\n", tok.Error())
		os.Exit(1)
	}
	defer client.Disconnect(250)

	logWriter := os.Stdout
	if *out != "" {
		f, err := os.Create(*out)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		defer f.Close()
		logWriter = f
	}
	fmt.Fprintln(logWriter, "ts,node,samples,seq,batch_size,mode")

	start := time.Now()
	bootID := uuid.New()
	var published, dropped atomic.Int64
	var stopped atomic.Bool
	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
	go func() {
		<-sig
		stopped.Store(true)
	}()

	var wg sync.WaitGroup
	for n := 0; n < *nodes; n++ {
		wg.Add(1)
		go func(idx int) {
			defer wg.Done()
			sensor := fmt.Sprintf("sensor-%02d", idx)
			if *sensorID != "" {
				sensor = *sensorID
			}
			topic := fmt.Sprintf("gateways/%s/node/%s", *gatewayID, sensor)
			seq := int64(0)
			acc := 0.0
			last := start
			for !stopped.Load() && time.Since(start) < *duration {
				now := time.Now()
				elapsed := now.Sub(start)
				mode := "baseline"
				rateNow := *rate
				if *burstRate > 0 && elapsed >= *burstStart && elapsed < *burstStart+*burstLen {
					mode = "burst"
					rateNow = *burstRate
				}
				// Simulated uplink outage: drop instead of publish.
				if *outageLen > 0 && elapsed >= *outageStart && elapsed < *outageStart+*outageLen {
					mode = "outage"
				}

				dt := now.Sub(last)
				last = now
				acc += float64(rateNow) * dt.Seconds()
				for acc >= float64(*batchSize) {
					acc -= float64(*batchSize)
					id, err := uuid.NewV7()
					if err != nil {
						continue
					}
					samples := make([]float64, *batchSize)
					for i := range samples {
						samples[i] = float64(seq+int64(i)) / 1000.0
					}
					b := batch{ProtocolVersion: 1, MessageID: id, MessageType: "telemetry_batch",
						GatewayID: *gatewayID, SensorID: sensor, BootID: bootID,
						FirstSequence: seq, SampleCount: int32(*batchSize),
						// Backend validator accepts at most 6 fractional digits.
					MeasuredAt: now.UTC().Format("2006-01-02T15:04:05.000000Z"),
						SampleIntervalUS: int64(1e6 / float64(rateNow)), Samples: samples}
					seq += int64(*batchSize)
					payload, _ := json.Marshal(b)
					if mode == "outage" {
						dropped.Add(int64(*batchSize))
					} else {
						t := client.Publish(topic, 0, false, payload)
						if t.WaitTimeout(5*time.Second) && t.Error() == nil {
							published.Add(int64(*batchSize))
							fmt.Fprintf(logWriter, "%s,%s,%d,%d,%d,%s\n",
								now.UTC().Format(time.RFC3339Nano), sensor, *batchSize,
								b.FirstSequence, *batchSize, mode)
						}
					}
				}
				time.Sleep(20 * time.Millisecond)
			}
		}(n)
	}
	wg.Wait()
	fmt.Fprintf(os.Stderr, "nodesim: published=%d dropped(outage)=%d\n", published.Load(), dropped.Load())
}
