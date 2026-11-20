package schedsim

// rng is a small deterministic generator so that tests do not depend on
// math/rand's global state or on the Go version's default seed behaviour.
// Same seed, same sequence, on every platform.
type rng struct{ s uint64 }

func newRNG(seed int64) *rng {
	s := uint64(seed)
	if s == 0 {
		s = 0x9e3779b97f4a7c15
	}
	return &rng{s: s}
}

func (r *rng) next() uint64 {
	// splitmix64
	r.s += 0x9e3779b97f4a7c15
	z := r.s
	z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9
	z = (z ^ (z >> 27)) * 0x94d049bb133111eb
	return z ^ (z >> 31)
}

// float returns a value in [lo, hi).
func (r *rng) float(lo, hi float64) float64 {
	u := float64(r.next()>>11) / float64(1<<53)
	return lo + u*(hi-lo)
}

// intn returns a value in [0, n).
func (r *rng) intn(n int) int {
	if n <= 0 {
		return 0
	}
	return int(r.next() % uint64(n))
}
