// cfcm_go — đo c_f/c_m của đường ingest bằng Go + SQLite, đúng stack của paper.
//
// Cùng phương pháp với bản C: producer là process con (exec lại chính binary)
// để RUSAGE_SELF của cha chỉ tính consumer. CPU time lấy từ getrusage, không
// dùng wall-clock, vì c_f/c_m là CPU work chứ không phải thời gian chờ I/O.

package main

import (
	"database/sql"
	"encoding/binary"
	"fmt"
	"net"
	"os"
	"os/exec"
	"strconv"
	"syscall"

	_ "github.com/mattn/go-sqlite3"
)

const (
	sampleBytes = 24
	topic       = "telemetry/gw-01/sensor-07"
	authExpect  = "client-7f3a9c"
)

var authBuf = []byte("client-7f3a9c")

// ---------- producer ----------

func produce(port int, B, packets int) {
	conn, err := net.Dial("tcp", fmt.Sprintf("127.0.0.1:%d", port))
	if err != nil {
		os.Exit(1)
	}
	defer conn.Close()
	conn.(*net.TCPConn).SetNoDelay(true)

	body := 2 + len(topic) + 2 + B*sampleBytes

	// remaining length varint
	rl := make([]byte, 0, 4)
	v := body
	for {
		b := byte(v % 128)
		v /= 128
		if v > 0 {
			b |= 0x80
		}
		rl = append(rl, b)
		if v == 0 {
			break
		}
	}

	hdr := make([]byte, 0, 1+len(rl)+2+len(topic)+2)
	hdr = append(hdr, 0x30)
	hdr = append(hdr, rl...)
	hdr = append(hdr, byte(len(topic)>>8), byte(len(topic)&0xff))
	hdr = append(hdr, topic...)
	hdr = append(hdr, 0x00, 0x01)

	buf := make([]byte, 0, 1+len(rl)+body)
	for k := 0; k < packets; k++ {
		buf = buf[:0]
		buf = append(buf, hdr...)
		for i := 0; i < B; i++ {
			var s [sampleBytes]byte
			binary.LittleEndian.PutUint32(s[0:], uint32(1700000000+k*1000+i))
			binary.LittleEndian.PutUint32(s[4:], uint32(i))
			binary.LittleEndian.PutUint32(s[8:], uint32(0x41a00000)) // float 20.0
			binary.LittleEndian.PutUint32(s[12:], 192)
			binary.LittleEndian.PutUint32(s[16:], uint32(k)*7919+1)
			buf = append(buf, s[:]...)
		}
		if _, err := conn.Write(buf); err != nil {
			os.Exit(1)
		}
	}
	os.Exit(0)
}

// ---------- consumer ----------

type ingest struct {
	db  *sql.DB
	ins *sql.Stmt
}

func openDB(path string) (*ingest, error) {
	db, err := sql.Open("sqlite3", path+"?_journal_mode=WAL&_synchronous=OFF&_busy_timeout=5000")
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
	st, err := db.Prepare(`INSERT INTO samples(ts,seq,v,q,blob) VALUES(?,?,?,?,?)`)
	if err != nil {
		return nil, err
	}
	return &ingest{db: db, ins: st}, nil
}

func (g *ingest) consume(conn net.Conn, B int) int {
	var hdr [1]byte
	if _, err := ioReadFull(conn, hdr[:]); err != nil {
		return -1
	}
	if hdr[0]&0xf0 != 0x30 {
		return -1
	}
	var rem, mult, n int
	mult = 1
	for {
		var b [1]byte
		if _, err := ioReadFull(conn, b[:]); err != nil {
			return -1
		}
		rem += int(b[0]&0x7f) * mult
		mult *= 128
		if b[0]&0x80 == 0 {
			break
		}
		n++
		if n >= 4 {
			return -1
		}
	}
	if rem <= 0 {
		return -1
	}
	buf := make([]byte, rem)
	if _, err := ioReadFull(conn, buf); err != nil {
		return -1
	}

	// c_f: parse topic, auth, dedup, cấp phát frame
	tlen := int(buf[0])<<8 | int(buf[1])
	if tlen != len(topic) || string(buf[2:2+tlen]) != topic {
		return -1
	}
	if string(authBuf) != authExpect {
		return -1
	}
	payload := rem - 2 - tlen - 2
	if payload != B*sampleBytes {
		return -1
	}
	frame := make([]byte, payload)
	copy(frame, buf[2+tlen+2:])

	msgid := binary.LittleEndian.Uint32(frame[16:])
	if dedupSeen(msgid) {
		return -1
	}

	// c_m: decode + validate + encode
	tx, err := g.db.Begin()
	if err != nil {
		return -1
	}
	st := tx.Stmt(g.ins)
	var prevTs uint32
	for i := 0; i < B; i++ {
		s := frame[i*sampleBytes : (i+1)*sampleBytes]
		ts := binary.LittleEndian.Uint32(s[0:])
		seq := binary.LittleEndian.Uint32(s[4:])
		q := binary.LittleEndian.Uint32(s[12:])
		if q > 1000 || (i > 0 && ts < prevTs) {
			return -1
		}
		prevTs = ts
		if _, err := st.Exec(ts, seq, 0.0, q, s); err != nil {
			return -1
		}
	}
	if err := tx.Commit(); err != nil { // group commit
		return -1
	}
	return B
}

// ---------- dedup ----------

const dedupSlots = 1 << 18

var dedupTab [dedupSlots]uint32

func mix32(x uint32) uint32 {
	x ^= x >> 16
	x *= 0x7feb352d
	x ^= x >> 15
	x *= 0x846ca68b
	x ^= x >> 16
	return x
}

func dedupSeen(id uint32) bool {
	i := mix32(id) & (dedupSlots - 1)
	for p := 0; p < 8; p++ {
		if dedupTab[i] == id {
			return true
		}
		if dedupTab[i] == 0 {
			dedupTab[i] = id
			return false
		}
		i = (i + 1) & (dedupSlots - 1)
	}
	return false
}

// ---------- helpers ----------

func ioReadFull(c net.Conn, p []byte) (int, error) {
	got := 0
	for got < len(p) {
		n, err := c.Read(p[got:])
		if err != nil {
			return got, err
		}
		got += n
	}
	return got, nil
}

func cpuSeconds() float64 {
	var ru syscall.Rusage
	syscall.Getrusage(syscall.RUSAGE_SELF, &ru)
	return float64(ru.Utime.Sec) + float64(ru.Utime.Usec)/1e6 +
		float64(ru.Stime.Sec) + float64(ru.Stime.Usec)/1e6
}

func main() {
	if len(os.Args) >= 5 && os.Args[1] == "produce" {
		port, _ := strconv.Atoi(os.Args[2])
		B, _ := strconv.Atoi(os.Args[3])
		n, _ := strconv.Atoi(os.Args[4])
		produce(port, B, n)
		return
	}

	if len(os.Args) >= 2 && os.Args[1] == "fsync" {
		fsyncBench()
		return
	}

	bs := []int{1, 5, 20, 100, 500}
	const samplesTarget = 30000

	fmt.Println("phase,B,packets,samples,cpu_us_total,cpu_us_per_batch,cpu_ns_per_sample")
	for _, B := range bs {
		packets := samplesTarget / B
		if packets < 100 {
			packets = 100
		}

		for i := range dedupTab {
			dedupTab[i] = 0
		}
		os.Remove("/tmp/cfcm_go.db")
		os.Remove("/tmp/cfcm_go.db-wal")
		os.Remove("/tmp/cfcm_go.db-shm")
		g, err := openDB("/tmp/cfcm_go.db")
		if err != nil {
			fmt.Fprintln(os.Stderr, "db:", err)
			os.Exit(1)
		}

		ln, err := net.Listen("tcp", "127.0.0.1:0")
		if err != nil {
			fmt.Fprintln(os.Stderr, "listen:", err)
			os.Exit(1)
		}
		port := ln.Addr().(*net.TCPAddr).Port

		cmd := exec.Command(os.Args[0], "produce",
			strconv.Itoa(port), strconv.Itoa(B), strconv.Itoa(packets))
		cmd.Stderr = os.Stderr
		if err := cmd.Start(); err != nil {
			fmt.Fprintln(os.Stderr, "spawn:", err)
			os.Exit(1)
		}

		conn, err := ln.Accept()
		if err != nil {
			fmt.Fprintln(os.Stderr, "accept:", err)
			os.Exit(1)
		}
		conn.(*net.TCPConn).SetNoDelay(true)

		for k := 0; k < 20 && k < packets; k++ {
			if g.consume(conn, B) < 0 {
				break
			}
		}

		c0 := cpuSeconds()
		done, total := 0, 0
		for k := 0; k < packets; k++ {
			got := g.consume(conn, B)
			if got < 0 {
				break
			}
			done++
			total += got
		}
		c1 := cpuSeconds()

		conn.Close()
		cmd.Process.Kill()
		cmd.Wait()
		g.ins.Close()
		g.db.Close()

		if done > 0 {
			tot := (c1 - c0) * 1e6
			fmt.Printf("cpu,%d,%d,%d,%.1f,%.3f,%.2f\n",
				B, done, total, tot, tot/float64(done), tot*1000/float64(total))
		} else {
			fmt.Fprintf(os.Stderr, "B=%d: no batches\n", B)
		}
	}
}
