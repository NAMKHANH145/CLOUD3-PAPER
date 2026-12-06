package schedsim

import "math"

// ClassOrder is the execution order of §7.3, sorted by reversibility:
// command cannot be deferred, query makes a user wait, telemetry can be deferred
// at the source, egress can be deferred one epoch at almost no cost.
var ClassOrder = [3]Class{ClassQ, ClassT, ClassE}

func classIndex(c Class) int {
	switch c {
	case ClassT:
		return 0
	case ClassE:
		return 1
	case ClassQ:
		return 2
	}
	return -1
}

// AllocInput is exactly the argument list of allocate_cpu() in §6.7, including
// T_epoch: the function must not read the epoch length from anywhere else, or it
// stops being pure and the harness cannot test it with a different epoch.
type AllocInput struct {
	W       [3]float64 // core·s per epoch, demand of T/E/Q
	WUrgent [3]float64 // core·s per epoch that will certainly miss if not served now
	POpt    float64    // core
	TEpoch  float64    // s
	Weights [3]float64 // sum to 1
	Starv   [3]int     // consecutive epochs with zero service
	Eps     float64
	SMax    int
}

// AllocResult mirrors the return of allocate_cpu(): a power vector and a flag.
type AllocResult struct {
	F          [3]float64 // core
	Infeasible bool
	// FloorScaled is true when the deadline floors alone exceeded P_opt and the
	// result was scaled down proportionally. §6.4 calls this
	// INFEASIBLE_DEADLINE.
	FloorScaled bool
}

// AllocateCPU is a direct transcription of §6.7. It is pure: same input, same
// output, no state, no clock, no globals.
func AllocateCPU(in AllocInput) AllocResult {
	var out AllocResult

	// A class with no demand must not hold a share. Otherwise its weight leaves
	// that fraction of P_opt idle, which is what made a three-class allocator lose
	// 2/3 of the CPU on a one-class workload. Renormalise over classes that ask.
	var wsum float64
	for k := 0; k < 3; k++ {
		if in.W[k] > 0 {
			wsum += in.Weights[k]
		}
	}
	if wsum > 0 && wsum < 1-1e-12 {
		for k := 0; k < 3; k++ {
			if in.W[k] > 0 {
				in.Weights[k] /= wsum
			} else {
				in.Weights[k] = 0
			}
		}
	}

	// Step 1: demand fits, hand out exactly what is asked.
	sum := in.W[0] + in.W[1] + in.W[2]
	if sum/in.TEpoch <= in.POpt+1e-12 {
		for k := 0; k < 3; k++ {
			out.F[k] = in.W[k] / in.TEpoch
		}
		return out
	}

	// Step 2: weighted max-min water filling.
	demand := [3]float64{in.W[0] / in.TEpoch, in.W[1] / in.TEpoch, in.W[2] / in.TEpoch}
	f, _ := weightedMaxMin(demand, in.Weights, in.POpt)

	// Step 3: deadline floor, funded only from classes above their own floor.
	var floor [3]float64
	for k := 0; k < 3; k++ {
		floor[k] = in.WUrgent[k] / in.TEpoch
	}
	raiseToFloors(&f, floor)
	for k := 0; k < 3; k++ {
		if f[k] < floor[k]-1e-9 {
			// The transfer could not fund the floor. Report it instead of
			// pretending the class got its deadline guarantee.
			out.Infeasible = true
		}
	}

	// Step 4: the floors themselves do not fit. Scale them, report infeasible.
	var floorSum float64
	for k := 0; k < 3; k++ {
		floorSum += floor[k]
	}
	if floorSum > in.POpt+1e-12 {
		scale := in.POpt / floorSum
		for k := 0; k < 3; k++ {
			f[k] = floor[k] * scale
		}
		out.F = f
		out.Infeasible = true
		out.FloorScaled = true
		return out
	}

	// Step 5: starvation insurance, funded from the class with the most surplus.
	for k := 0; k < 3; k++ {
		if in.SMax <= 0 || in.Starv[k] < in.SMax {
			continue
		}
		want := in.Eps * in.POpt
		if f[k] >= want {
			continue
		}
		need := want - f[k]
		donor := -1
		var best float64
		for j := 0; j < 3; j++ {
			if j == k {
				continue
			}
			if surplus := f[j] - floor[j]; surplus > best {
				best, donor = surplus, j
			}
		}
		if donor < 0 || best <= 0 {
			out.Infeasible = true
			continue
		}
		take := math.Min(need, best)
		f[donor] -= take
		f[k] += take
		if take < need {
			out.Infeasible = true
		}
	}

	// Redistribute any remaining slack to classes that still need CPU, capped by
	// their own demand so no class is over-granted.
	if slack := in.POpt - (f[0] + f[1] + f[2]); slack > 1e-12 {
		var need [3]float64
		var total float64
		for k := 0; k < 3; k++ {
			need[k] = math.Max(0, in.W[k]/in.TEpoch-f[k])
			total += need[k]
		}
		if total > 0 {
			give := math.Min(slack, total)
			for k := 0; k < 3; k++ {
				f[k] += give * need[k] / total
			}
		}
	}

	out.F = f
	return out
}

// weightedMaxMin distributes capacity across classes by weight, freezing any
// class whose demand is below its share and re-spreading the remainder.
func weightedMaxMin(demand, weights [3]float64, capacity float64) ([3]float64, bool) {
	var f [3]float64
	var active [3]bool
	remaining := capacity
	var wsum float64
	for k := 0; k < 3; k++ {
		active[k] = true
		w := weights[k]
		if w < 0 {
			w = 0
		}
		wsum += w
	}
	if wsum <= 0 {
		for k := 0; k < 3; k++ {
			weights[k] = 1.0 / 3.0
		}
		wsum = 1
	}

	frozen := false
	for iter := 0; iter < 4; iter++ {
		if remaining <= 1e-15 {
			for k := 0; k < 3; k++ {
				if active[k] {
					f[k] = 0
				}
			}
			break
		}
		var asum float64
		for k := 0; k < 3; k++ {
			if active[k] {
				asum += weights[k]
			}
		}
		if asum <= 0 {
			break
		}
		for k := 0; k < 3; k++ {
			if active[k] {
				f[k] = weights[k] * remaining / asum
			}
		}
		// Freeze every class that cannot use its share, in fixed order so the
		// result does not depend on map iteration.
		anyFrozen := false
		for k := 0; k < 3; k++ {
			if !active[k] {
				continue
			}
			if demand[k] < f[k]-1e-15 {
				f[k] = math.Max(0, demand[k])
				remaining -= f[k]
				active[k] = false
				anyFrozen = true
				frozen = true
			}
		}
		if !anyFrozen {
			break
		}
	}
	// Classes still active keep their last share; classes frozen keep demand.
	return f, frozen
}

// raiseToFloors lifts any class below its floor, taking the difference only from
// classes that are above their own floor. If the surplus runs out, the caller
// detects it in step 4 because the floors then exceed capacity.
func raiseToFloors(f *[3]float64, floor [3]float64) {
	for k := 0; k < 3; k++ {
		if f[k] >= floor[k] {
			continue
		}
		need := floor[k] - f[k]
		// Take from the class with the largest surplus, then the next, so the
		// result is deterministic.
		for need > 1e-15 {
			donor := -1
			var best float64
			for j := 0; j < 3; j++ {
				if j == k {
					continue
				}
				if s := f[j] - floor[j]; s > best+1e-15 {
					best, donor = s, j
				}
			}
			if donor < 0 {
				break
			}
			take := math.Min(need, best)
			f[donor] -= take
			f[k] += take
			need -= take
		}
	}
}
