package schedsim

import "math"

// EEVDFClamp implements standard EEVDF with 10ms quantum lag clamping in [-slice, +slice] (B3).
type EEVDFClamp struct {
	K      int
	W      []float64
	QSlice float64
	Lag    []float64
}

func NewEEVDFClamp(weights []float64, qSlice float64) *EEVDFClamp {
	K := len(weights)
	w := make([]float64, K)
	sum := 0.0
	for k, v := range weights {
		if v > 0 {
			w[k] = v
			sum += v
		}
	}
	if sum <= 0 {
		for k := range w {
			w[k] = 1.0 / float64(K)
		}
	} else {
		for k := range w {
			w[k] /= sum
		}
	}
	if qSlice <= 0 {
		qSlice = 0.010
	}
	return &EEVDFClamp{K: K, W: w, QSlice: qSlice, Lag: make([]float64, K)}
}

func (e *EEVDFClamp) Allocate(wDemand []float64, pOpt, tEpoch float64) []float64 {
	remD := make([]float64, e.K)
	for k := 0; k < e.K; k++ {
		if k < len(wDemand) && wDemand[k] > 0 {
			remD[k] = wDemand[k]
		} else {
			e.Lag[k] = 0
		}
	}
	remB := pOpt * tEpoch
	alloc := make([]float64, e.K)
	for remB > 1e-12 {
		active := make([]int, 0, e.K)
		wsum := 0.0
		for k := 0; k < e.K; k++ {
			if remD[k] > 1e-12 {
				active = append(active, k)
				wsum += e.W[k]
			}
		}
		if len(active) == 0 {
			break
		}
		elig := make([]int, 0, len(active))
		maxLag := -math.MaxFloat64
		for _, k := range active {
			if e.Lag[k] > maxLag {
				maxLag = e.Lag[k]
			}
			if e.Lag[k] >= -1e-12 {
				elig = append(elig, k)
			}
		}
		if len(elig) == 0 {
			for _, k := range active {
				if e.Lag[k] >= maxLag-1e-12 {
					elig = append(elig, k)
				}
			}
		}
		pick := elig[0]
		bestVD := (-e.Lag[pick] + e.QSlice) / e.W[pick]
		for _, k := range elig[1:] {
			vd := (-e.Lag[k] + e.QSlice) / e.W[k]
			if vd < bestVD {
				bestVD = vd
				pick = k
			}
		}
		q := e.QSlice
		if remD[pick] < q {
			q = remD[pick]
		}
		if remB < q {
			q = remB
		}
		alloc[pick] += q
		remD[pick] -= q
		remB -= q
		for _, k := range active {
			dLag := q * (e.W[k] / wsum)
			if k == pick {
				dLag -= q
			}
			e.Lag[k] += dLag
			if e.Lag[k] > e.QSlice {
				e.Lag[k] = e.QSlice
			} else if e.Lag[k] < -e.QSlice {
				e.Lag[k] = -e.QSlice
			}
		}
		if remD[pick] <= 1e-12 {
			e.Lag[pick] = 0
		}
	}
	f := make([]float64, e.K)
	for k := 0; k < e.K; k++ {
		f[k] = alloc[k] / tEpoch
	}
	return f
}

// WF2QClamp implements standard WF2Q+ with virtual-time idle reset and lag clamping (B4).
type WF2QClamp struct {
	K         int
	W         []float64
	QSlice    float64
	V         float64
	S         []float64
	F         []float64
	WasActive []bool
}

func NewWF2QClamp(weights []float64, qSlice float64) *WF2QClamp {
	K := len(weights)
	w := make([]float64, K)
	sum := 0.0
	for k, v := range weights {
		if v > 0 {
			w[k] = v
			sum += v
		}
	}
	if sum <= 0 {
		for k := range w {
			w[k] = 1.0 / float64(K)
		}
	} else {
		for k := range w {
			w[k] /= sum
		}
	}
	if qSlice <= 0 {
		qSlice = 0.010
	}
	f := make([]float64, K)
	for k := range f {
		f[k] = qSlice / w[k]
	}
	return &WF2QClamp{K: K, W: w, QSlice: qSlice, S: make([]float64, K), F: f, WasActive: make([]bool, K)}
}

func (q *WF2QClamp) Allocate(wDemand []float64, pOpt, tEpoch float64) []float64 {
	remD := make([]float64, q.K)
	for k := 0; k < q.K; k++ {
		if k < len(wDemand) && wDemand[k] > 0 {
			remD[k] = wDemand[k]
		}
		if remD[k] > 1e-12 && !q.WasActive[k] {
			q.S[k] = q.V
			q.F[k] = q.S[k] + q.QSlice/q.W[k]
			q.WasActive[k] = true
		} else if remD[k] <= 1e-12 {
			q.WasActive[k] = false
		}
	}
	remB := pOpt * tEpoch
	alloc := make([]float64, q.K)
	for remB > 1e-12 {
		active := make([]int, 0, q.K)
		minS := math.MaxFloat64
		wsum := 0.0
		for k := 0; k < q.K; k++ {
			if remD[k] > 1e-12 {
				active = append(active, k)
				wsum += q.W[k]
				if q.S[k] < minS {
					minS = q.S[k]
				}
			}
		}
		if len(active) == 0 {
			break
		}
		if minS > q.V {
			q.V = minS
		}
		elig := make([]int, 0, len(active))
		for _, k := range active {
			if q.S[k] <= q.V+1e-12 {
				elig = append(elig, k)
			}
		}
		if len(elig) == 0 {
			best := active[0]
			for _, k := range active[1:] {
				if q.S[k] < q.S[best] {
					best = k
				}
			}
			elig = append(elig, best)
		}
		pick := elig[0]
		for _, k := range elig[1:] {
			if q.F[k] < q.F[pick] {
				pick = k
			}
		}
		qu := q.QSlice
		if remD[pick] < qu {
			qu = remD[pick]
		}
		if remB < qu {
			qu = remB
		}
		alloc[pick] += qu
		remD[pick] -= qu
		remB -= qu
		q.V += qu / wsum
		q.S[pick] = q.F[pick]
		maxDrift := q.QSlice / q.W[pick]
		if q.S[pick] < q.V-maxDrift {
			q.S[pick] = q.V - maxDrift
		} else if q.S[pick] > q.V+maxDrift {
			q.S[pick] = q.V + maxDrift
		}
		q.F[pick] = q.S[pick] + q.QSlice/q.W[pick]
		if remD[pick] <= 1e-12 {
			q.WasActive[pick] = false
		}
	}
	f := make([]float64, q.K)
	for k := 0; k < q.K; k++ {
		f[k] = alloc[k] / tEpoch
	}
	return f
}

// AllocateFixedPrioN implements Fixed Priority Q > T > E with Q-reservation (B5, work-conserving).
// Assumes index 0 = T, indices 1..K-2 = E sinks, index K-1 = Q.
func AllocateFixedPrioN(wDemand []float64, pOpt, tEpoch, qReserve float64) []float64 {
	K := len(wDemand)
	if K == 0 {
		return nil
	}
	remD := make([]float64, K)
	for k := 0; k < K; k++ {
		if wDemand[k] > 0 {
			remD[k] = wDemand[k]
		}
	}
	remB := pOpt * tEpoch
	alloc := make([]float64, K)
	qIdx := K - 1
	// 1. Q up to qReserve * P
	takeQ := math.Min(remD[qIdx], math.Min(qReserve*pOpt*tEpoch, remB))
	alloc[qIdx] += takeQ
	remD[qIdx] -= takeQ
	remB -= takeQ
	// 2. T up to demand
	if K > 1 && remB > 1e-12 {
		takeT := math.Min(remD[0], remB)
		alloc[0] += takeT
		remD[0] -= takeT
		remB -= takeT
	}
	// 3. E sinks equally (work-conserving)
	nE := K - 2
	if nE > 0 && remB > 1e-12 {
		eDem := make([]float64, nE)
		eW := make([]float64, nE)
		for s := 0; s < nE; s++ {
			eDem[s] = remD[1+s] / tEpoch
			eW[s] = 1.0 / float64(nE)
		}
		eF, _ := weightedMaxMinN(eDem, eW, remB/tEpoch)
		for s := 0; s < nE; s++ {
			take := math.Min(remD[1+s], eF[s]*tEpoch)
			alloc[1+s] += take
			remD[1+s] -= take
			remB -= take
		}
	}
	// 4. Leftover back to Q
	if remB > 1e-12 && remD[qIdx] > 1e-12 {
		take := math.Min(remD[qIdx], remB)
		alloc[qIdx] += take
		remD[qIdx] -= take
		remB -= take
	}
	f := make([]float64, K)
	for k := 0; k < K; k++ {
		f[k] = alloc[k] / tEpoch
	}
	return f
}
