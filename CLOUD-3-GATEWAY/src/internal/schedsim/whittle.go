package schedsim

import (
	"math"
	"sync"
)

// WhittleQueue is a finite-state Whittle index baseline for a stochastic
// relaxation of the epoch problem. The arm is a single-class queue with
// Bernoulli arrivals, a geometric deadline, and a service attempt that succeeds
// with probability mu (the egress/CPU success probability). For T, one active
// attempt serves a batch of up to four jobs; for E and Q it serves one.
//
// The index is solved numerically by relative value iteration for this arm MDP.
// It is not an index for the deterministic simulator; the paper must say so.
type WhittleQueue struct{}

func (WhittleQueue) Name() string { return "whittle_queue" }

const whittleQMax = 8

type whittleKey struct {
	lambda [3]float64
	theta  [3]float64
	mu     [3]float64
	reward [3]float64
	batch  [3]int
}

type whittleSpec struct {
	key whittleKey
}

type whittleTable struct {
	idx [3][]float64 // T,E,Q; index by queue state
}

var whittleCache sync.Map

func (WhittleQueue) Decide(cfg Config, st State) Decision {
	tab := whittleFor(cfg)
	return greedyBy(cfg, st, func(c cand) float64 {
		q := 0
		class := 0
		switch c.class {
		case ClassT:
			class = 0
			q = int(math.Ceil(c.qlen / whittleJobSamples(cfg)))
		case ClassE:
			class = 1
			q = int(math.Ceil(c.qlen / float64(whittleMaxInt(1, int(cfg.EbytesPerEpoch)))))
		case ClassQ:
			class = 2
			q = int(c.qlen)
		}
		if q < 0 {
			q = 0
		}
		if q > whittleQMax {
			q = whittleQMax
		}
		idx := tab.idx[class][q]
		if math.IsInf(idx, -1) {
			return 1e18
		}
		// greedyBy sorts ascending: higher index first.
		return -idx
	})
}

func whittleJobSamples(cfg Config) float64 {
	total := 0.0
	for i := 0; i < cfg.Nodes; i++ {
		total += float64(cfg.nodeRatePerEpoch(i, 0))
	}
	if total <= 0 {
		return 1
	}
	// Keep the Bernoulli arrival probability below one while retaining load.
	return math.Max(1, math.Ceil(total/0.8))
}

func whittleFor(cfg Config) whittleTable {
	spec := whittleSpecFor(cfg)
	if v, ok := whittleCache.Load(spec.key); ok {
		return v.(whittleTable)
	}
	tab := spec.build()
	whittleCache.Store(spec.key, tab)
	return tab
}

func whittleSpecFor(cfg Config) whittleSpec {
	jobT := whittleJobSamples(cfg)
	rateT := 0.0
	for i := 0; i < cfg.Nodes; i++ {
		rateT += float64(cfg.nodeRatePerEpoch(i, 0))
	}
	lambdaT := clamp01(rateT / jobT)
	lambdaE := 0.0
	jobE := float64(whittleMaxInt(1, int(cfg.EbytesPerEpoch)))
	if cfg.EbytesPerEpoch > 0 {
		lambdaE = 0.95
	}
	lambdaQ := 0.0
	if cfg.QueryEvery > 0 {
		lambdaQ = clamp01(1 / float64(cfg.QueryEvery))
	}
	muT := 1.0
	if jobT > 0 && cfg.BSample > 0 {
		capSamples := cfg.RUp * cfg.TEpoch / float64(cfg.BSample)
		muT = clamp01(capSamples / jobT)
	}
	muE := 1.0
	if jobE > 0 {
		muE = clamp01(cfg.RUp * cfg.TEpoch / jobE)
	}
	muQ := 1.0
	thetaT := 1.0 / math.Max(1, float64(cfg.DT))
	thetaE := 1.0 / math.Max(1, float64(cfg.DE))
	thetaQ := 1.0 / math.Max(1, float64(cfg.DQ))
	rewardT := jobT * cfg.UTelemetry
	rewardE := jobE * cfg.UHistory
	rewardQ := cfg.UQuery
	norm := math.Max(rewardT, math.Max(rewardE, rewardQ))
	if norm <= 0 {
		norm = 1
	}
	return whittleSpec{key: whittleKey{
		lambda: [3]float64{lambdaT, lambdaE, lambdaQ},
		theta:  [3]float64{thetaT, thetaE, thetaQ},
		mu:     [3]float64{muT, muE, muQ},
		reward: [3]float64{rewardT / norm, rewardE / norm, rewardQ / norm},
		batch:  [3]int{4, 1, 1},
	}}
}

func (s whittleSpec) build() whittleTable {
	tab := whittleTable{}
	for c := 0; c < 3; c++ {
		tab.idx[c] = whittleIndexTable(s.key.lambda[c], s.key.theta[c], s.key.mu[c], s.key.reward[c], s.key.batch[c])
	}
	return tab
}

func whittleMaxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}

func clamp01(x float64) float64 {
	if x < 0 {
		return 0
	}
	if x > 0.95 {
		return 0.95
	}
	return x
}

// whittleIndexTable returns, for each queue state q>0, minus the subsidy at
// which active and passive are indifferent. The sign makes larger values more
// attractive under greedyBy's ascending order. State zero has no index.
func whittleIndexTable(lambda, theta, mu, reward float64, batch int) []float64 {
	p0, p1 := whittleTransitions(lambda, theta, mu, batch)
	out := make([]float64, whittleQMax+1)
	out[0] = math.Inf(-1)
	for q := 1; q <= whittleQMax; q++ {
		lo, hi := -2*reward-1, 2*reward+1
		for it := 0; it < 60; it++ {
			mid := (lo + hi) / 2
			d := whittleAdvantage(p0, p1, mu, reward, mid, q, batch)
			if d > 0 {
				hi = mid
			} else {
				lo = mid
			}
		}
		out[q] = -(lo + hi) / 2
	}
	return out
}

// whittleAdvantage solves the average-reward arm MDP at subsidy m and returns
// active-minus-passive advantage at state q.
func whittleAdvantage(p0, p1 [][]float64, mu, reward, m float64, q, batch int) float64 {
	v := make([]float64, whittleQMax+1)
	for it := 0; it < 5000; it++ {
		nv := make([]float64, whittleQMax+1)
		for s := 0; s <= whittleQMax; s++ {
			q0 := whittleQ(p0[s], v)
			q1 := q0
			if s > 0 {
				k := minInt(batch, s)
				q1 = mu*float64(k)*reward + m + whittleQ(p1[s], v)
			}
			if q1 > q0 {
				nv[s] = q1
			} else {
				nv[s] = q0
			}
		}
		g := nv[0]
		diff := 0.0
		for s := range nv {
			nv[s] -= g
			if d := math.Abs(nv[s] - v[s]); d > diff {
				diff = d
			}
		}
		v = nv
		if diff < 1e-10 {
			break
		}
	}
	q0 := whittleQ(p0[q], v)
	q1 := q0
	if q > 0 {
		k := minInt(batch, q)
		q1 = mu*float64(k)*reward + m + whittleQ(p1[q], v)
	}
	return q1 - q0
}

func whittleQ(p []float64, v []float64) float64 {
	sum := 0.0
	for s, pr := range p {
		if pr != 0 {
			sum += pr * v[s]
		}
	}
	return sum
}

func whittleTransitions(lambda, theta, mu float64, batch int) ([][]float64, [][]float64) {
	n := whittleQMax + 1
	p0 := make([][]float64, n)
	p1 := make([][]float64, n)
	for q := 0; q < n; q++ {
		p0[q] = make([]float64, n)
		p1[q] = make([]float64, n)
		addArrival := func(dst []float64, weight float64, active bool) {
			for _, a := range []struct {
				q int
				p float64
			}{{minInt(n-1, q+1), lambda}, {q, 1 - lambda}} {
				if a.p == 0 {
					continue
				}
				if a.q == 0 {
					dst[0] += weight * a.p
					continue
				}
				for surv := 0; surv <= a.q; surv++ {
					ps := binomProb(a.q, 1-theta, surv)
					if ps == 0 {
						continue
					}
					if active && surv > 0 {
						k := minInt(batch, surv)
						dst[surv-k] += weight * a.p * ps * mu
						dst[surv] += weight * a.p * ps * (1 - mu)
					} else {
						dst[surv] += weight * a.p * ps
					}
				}
			}
		}
		addArrival(p0[q], 1, false)
		addArrival(p1[q], 1, true)
	}
	return p0, p1
}

func binomProb(n int, p float64, k int) float64 {
	if k < 0 || k > n {
		return 0
	}
	if p <= 0 {
		if k == 0 {
			return 1
		}
		return 0
	}
	if p >= 1 {
		if k == n {
			return 1
		}
		return 0
	}
	c := 1.0
	for i := 0; i < k; i++ {
		c = c * float64(n-i) / float64(i+1)
	}
	return c * math.Pow(p, float64(k)) * math.Pow(1-p, float64(n-k))
}
