package schedsim

import "fmt"

// CheckInvariants verifies the structural properties that must hold after every
// epoch, independent of which policy ran. It is used by the tests and can be
// called by the CLI with -check.
//
// These are the properties a reviewer would ask about, so they are checked
// mechanically rather than argued in prose:
//
//	ledger            == sum of pending bytes over all jobs
//	B_i               <= B_node
//	Q_ledger          <= Q_ledger^max
//	per lane:         Q_i >= U_i + F_i
//	per job:          acked + lost <= stored, enqueued <= stored
//	no job:           acked > enqueued          (ack cannot precede transmission)
//	no job:           committed without every stored byte acked
func CheckInvariants(cfg Config, st State) error {
	var pending int64
	for i := range st.Jobs {
		j := &st.Jobs[i]
		if j.BytesAcked < 0 || j.BytesLost < 0 || j.BytesEnqueued < 0 || j.BytesStored < 0 {
			return fmt.Errorf("epoch %d job %d: negative byte counter", st.T, j.ID)
		}
		if j.BytesAcked+j.BytesLost > j.BytesStored {
			return fmt.Errorf("epoch %d job %d: acked(%d)+lost(%d) > stored(%d)",
				st.T, j.ID, j.BytesAcked, j.BytesLost, j.BytesStored)
		}
		if j.BytesEnqueued > j.BytesStored {
			return fmt.Errorf("epoch %d job %d: enqueued(%d) > stored(%d)",
				st.T, j.ID, j.BytesEnqueued, j.BytesStored)
		}
		if j.BytesAcked > j.BytesEnqueued {
			return fmt.Errorf("epoch %d job %d: acked(%d) > enqueued(%d) — ack before transmit",
				st.T, j.ID, j.BytesAcked, j.BytesEnqueued)
		}
		if j.Outcome == OutcomeCommitted && !j.Committed() {
			return fmt.Errorf("epoch %d job %d: committed with %d/%d bytes acked",
				st.T, j.ID, j.BytesAcked, j.BytesStored)
		}
		pending += j.PendingBytes()
	}
	if pending != st.Ledger {
		return fmt.Errorf("epoch %d: ledger=%d but sum of pending job bytes=%d",
			st.T, st.Ledger, pending)
	}
	if st.Ledger < 0 {
		return fmt.Errorf("epoch %d: negative ledger %d", st.T, st.Ledger)
	}
	if st.Ledger > cfg.QLedgerMax {
		return fmt.Errorf("epoch %d: ledger %d > Q_ledger^max %d", st.T, st.Ledger, cfg.QLedgerMax)
	}
	for i := range st.Backlog {
		if n := st.BacklogSamples(i); n > cfg.BNode {
			return fmt.Errorf("epoch %d node %d: backlog %d > B_node %d", st.T, i, n, cfg.BNode)
		}
	}
	var up int64
	for _, g := range st.Uplink {
		up += g.bytes
	}
	if up > cfg.QUpMax {
		return fmt.Errorf("epoch %d: uplink queue %d > Q_up^max %d", st.T, up, cfg.QUpMax)
	}
	// Per-lane subset relation Q_i >= U_i + F_i, checked over the lanes that
	// actually carry bytes.
	lanes := map[int]bool{}
	for _, g := range st.Uplink {
		lanes[g.lane] = true
	}
	for _, g := range st.InFlight {
		lanes[g.lane] = true
	}
	for lane := range lanes {
		q := st.LaneStored(lane)
		uf := st.LaneQueue(lane) + st.LaneInFlight(lane)
		if q < uf {
			return fmt.Errorf("epoch %d lane %d: Q=%d < U+F=%d — bytes in flight without ledger",
				st.T, lane, q, uf)
		}
	}
	return nil
}

// CheckRunInvariants replays a run epoch by epoch and checks the invariants
// after every transition. Tests use it; the CLI exposes it behind -check.
func CheckRunInvariants(cfg Config, p Policy) error {
	if err := cfg.Validate(); err != nil {
		return err
	}
	st := initialState(cfg)
	for t := 0; t < cfg.Horizon+cfg.Drain; t++ {
		b := BeginEpoch(cfg, st)
		dec := p.Decide(cfg, b)
		st = ApplyEpoch(cfg, b, dec)
		if err := CheckInvariants(cfg, st); err != nil {
			return err
		}
	}
	return nil
}
