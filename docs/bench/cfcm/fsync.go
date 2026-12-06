package main

import (
	"database/sql"
	"fmt"
	"os"
	"sort"
	"time"
)

// fsyncBench đo writer occupancy: một group commit với synchronous=FULL.
// Quét B để tách s_f (cố định mỗi commit) và s_m (mỗi mẫu) bằng hồi quy,
// vì một điểm đo duy nhất không tách được hai đại lượng.
func fsyncBench() {
	bs := []int{10, 25, 50, 100, 200, 400}
	const rounds = 120

	fmt.Println("phase,sync,B,rounds,p50_ms,p95_ms,p99_ms,mean_ms")

	type pt struct {
		b    int
		mean float64
	}
	pts := make([]pt, 0, len(bs))

	for _, B := range bs {
		os.Remove("/tmp/cfcm_fsync_go.db")
		os.Remove("/tmp/cfcm_fsync_go.db-wal")
		os.Remove("/tmp/cfcm_fsync_go.db-shm")

		db, err := openDBFull("/tmp/cfcm_fsync_go.db")
		if err != nil {
			fmt.Fprintln(os.Stderr, "db:", err)
			os.Exit(1)
		}

		lat := make([]float64, 0, rounds)
		blob := make([]byte, sampleBytes)
		for r := 0; r < rounds; r++ {
			tx, err := db.Begin()
			if err != nil {
				fmt.Fprintln(os.Stderr, "begin:", err)
				os.Exit(1)
			}
			st, err := tx.Prepare(`INSERT INTO samples(ts,seq,v,q,blob) VALUES(?,?,?,?,?)`)
			if err != nil {
				fmt.Fprintln(os.Stderr, "prepare:", err)
				os.Exit(1)
			}
			t0 := time.Now()
			for i := 0; i < B; i++ {
				if _, err := st.Exec(1700000000+r*1000+i, i, 20.0, 192, blob); err != nil {
					fmt.Fprintln(os.Stderr, "exec:", err)
					os.Exit(1)
				}
			}
			if err := tx.Commit(); err != nil {
				fmt.Fprintln(os.Stderr, "commit:", err)
				os.Exit(1)
			}
			lat = append(lat, float64(time.Since(t0).Microseconds())/1000.0)
			st.Close()
		}
		db.Close()

		sort.Float64s(lat)
		var sum float64
		for _, v := range lat {
			sum += v
		}
		mean := sum / float64(len(lat))
		p := func(q float64) float64 { return lat[int(q*float64(len(lat)-1))] }
		fmt.Printf("fsync,FULL,%d,%d,%.3f,%.3f,%.3f,%.3f\n",
			B, len(lat), p(0.50), p(0.95), p(0.99), mean)
		pts = append(pts, pt{B, mean})
	}

	// hồi quy mean = s_f + B*s_m  (ms)
	var sx, sy, sxy, sxx float64
	n := float64(len(pts))
	for _, q := range pts {
		x, y := float64(q.b), q.mean
		sx += x
		sy += y
		sxy += x * y
		sxx += x * x
	}
	mx, my := sx/n, sy/n
	sM := (sxy - n*mx*my) / (sxx - n*mx*mx)
	sF := my - sM*mx
	fmt.Printf("\nfit: s_f=%.3f ms  s_m=%.4f ms (%.2f us)\n", sF, sM, sM*1000)
}

func openDBFull(path string) (*sql.DB, error) {
	db, err := sql.Open("sqlite3", path+"?_journal_mode=WAL&_synchronous=FULL&_busy_timeout=5000")
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(1)
	for _, q := range []string{
		`CREATE TABLE IF NOT EXISTS samples(id INTEGER PRIMARY KEY, ts INTEGER, seq INTEGER, v REAL, q INTEGER, blob BLOB)`,
		`CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY, first_seq INTEGER, cnt INTEGER, bytes INTEGER)`,
	} {
		if _, err := db.Exec(q); err != nil {
			return nil, err
		}
	}
	return db, nil
}
