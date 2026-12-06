// Command costbench measures the two missing component costs from PROPOSAL
// §7.2: representative query cost (ĉ_q) and the empty scheduler loop (c_ctl).
// CPU is read with getrusage, never wall-clock. All work runs on the target
// device; the binary is pure Go so it cross-compiles to arm64.
package main

import (
	"database/sql"
	"flag"
	"fmt"
	"math/rand"
	"os"
	"sort"
	"time"

	"cloud3gateway/internal/schedsim"
	_ "modernc.org/sqlite"
)

func cpuSec() float64 {
	// syscall.Getrusage is wrapped here to keep the benchmark body readable.
	return cpuSeconds()
}

func pct(xs []float64, q float64) float64 {
	if len(xs) == 0 {
		return 0
	}
	s := append([]float64(nil), xs...)
	sort.Float64s(s)
	i := float64(len(s)-1) * q
	lo, hi := int(i), int(i)+1
	if hi >= len(s) {
		return s[lo]
	}
	return s[lo] + (s[hi]-s[lo])*(i-float64(lo))
}

func stats(xs []float64) string {
	var sum float64
	for _, x := range xs {
		sum += x
	}
	return fmt.Sprintf("mean=%.3f p50=%.3f p95=%.3f p99=%.3f",
		sum/float64(len(xs)), pct(xs, 0.5), pct(xs, 0.95), pct(xs, 0.99))
}

func main() {
	mode := flag.String("mode", "query", "query|control")
	dbPath := flag.String("db", "/tmp/costbench.db", "SQLite path (query mode)")
	rows := flag.Int("rows", 100000, "rows to seed in query mode")
	rounds := flag.Int("rounds", 5, "runs per query shape")
	inner := flag.Int("inner", 200, "repetitions per run (getrusage resolution is ~4 ms)")
	flag.Parse()

	if *mode == "control" {
		// One empty epoch: no jobs, no I/O, only the allocation call.
		in := schedsim.AllocInput{
			W: [3]float64{0, 0, 0}, POpt: 3.895, TEpoch: 0.5,
			Weights: [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3}, Eps: 0.02, SMax: 5,
		}
		const n = 5000000
		c0 := cpuSec()
		for i := 0; i < n; i++ {
			_ = schedsim.AllocateCPU(in)
		}
		c1 := cpuSec()
		perCall := (c1 - c0) / n
		fmt.Println("mode,rows_or_calls,mean_us_per_call")
		fmt.Printf("control,%d,%.3f\n", n, perCall*1e6)
		return
	}

	db, err := sql.Open("sqlite", *dbPath)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	defer db.Close()
	db.Exec(`PRAGMA journal_mode=WAL`)
	db.Exec(`PRAGMA synchronous=NORMAL`)
	db.Exec(`DROP TABLE IF EXISTS samples`)
	db.Exec(`CREATE TABLE samples(ts INTEGER, sensor TEXT, v REAL)`)
	db.Exec(`CREATE INDEX IF NOT EXISTS idx_samples_ts ON samples(ts)`)
	db.Exec(`CREATE INDEX IF NOT EXISTS idx_samples_sensor ON samples(sensor,ts)`)
	var count int
	db.QueryRow(`SELECT COUNT(*) FROM samples`).Scan(&count)
	if count < *rows {
		tx, _ := db.Begin()
		st, _ := tx.Prepare(`INSERT INTO samples VALUES(?,?,?)`)
		rng := rand.New(rand.NewSource(7))
		for i := count; i < *rows; i++ {
			st.Exec(int64(1700000000+i), fmt.Sprintf("s%d", i%8), rng.Float64()*100)
		}
		st.Close()
		tx.Commit()
	}

	// Three representative shapes from PROPOSAL §3.1 / §6.3.
	shapes := []struct {
		name string
		sql  string
		args []any
	}{
		{"recent_rows", `SELECT ts,v FROM samples ORDER BY ts DESC LIMIT 20`, nil},
		{"range_scan", `SELECT COUNT(*),AVG(v) FROM samples WHERE ts BETWEEN ? AND ?`, []any{int64(1700000000 + *rows/2), int64(1700000000 + *rows/2 + 10000)}},
		{"aggregate", `SELECT sensor,COUNT(*),SUM(v) FROM samples GROUP BY sensor`, nil},
	}

	fmt.Println("mode,shape,rows,rounds,mean_us,p50_us,p95_us,p99_us")
	for _, s := range shapes {
		all := make([]float64, 0, *rounds)
		for r := 0; r < *rounds; r++ {
			c0 := cpuSec()
			for rep := 0; rep < *inner; rep++ {
				q, err := db.Query(s.sql, s.args...)
				if err != nil {
					fmt.Fprintln(os.Stderr, err)
					os.Exit(1)
				}
				for q.Next() {
					var a, b any
					switch s.name {
					case "recent_rows":
						var ts int64
						var v float64
						if err := q.Scan(&ts, &v); err == nil {
							a, b = ts, v
						}
					case "range_scan":
						var n int
						var avg float64
						if err := q.Scan(&n, &avg); err == nil {
							a, b = n, avg
						}
					default:
						var sensor string
						var n int
						var sum float64
						if err := q.Scan(&sensor, &n, &sum); err == nil {
							a, b = sensor, sum
						}
					}
					_ = a
					_ = b
				}
				q.Close()
			}
			all = append(all, (cpuSec()-c0)*1e6/float64(*inner))
		}
		fmt.Printf("query,%s,%d,%d,%.3f,%.3f,%.3f,%.3f\n",
			s.name, *rows, *rounds, mean(all), pct(all, 0.5), pct(all, 0.95), pct(all, 0.99))
	}
	_ = time.Now // keep time import used for future timing extensions
}

func mean(xs []float64) float64 {
	var s float64
	for _, x := range xs {
		s += x
	}
	return s / float64(len(xs))
}
