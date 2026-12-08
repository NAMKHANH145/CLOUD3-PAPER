package schedsim

// CanonicalWeights is the backlog branch of the regime selector, in the form given in
// the paper (Eq. 4): w_k = lambda_k c_k / sum_j lambda_j c_j, over telemetry (T),
// egress (E) and queries (Q). lambda_E is the *offered* egress rate, i.e. one egress
// batch per accepted telemetry batch, so a starved egress stage cannot lower its own
// weight. There is no second multiplication by a cost and no completion-rate term.
func CanonicalWeights(lamT, cT, cE, lamQ, cQ float64) [3]float64 {
	dT := lamT * cT
	dE := lamT * cE // one egress batch is offered per accepted telemetry batch
	dQ := lamQ * cQ
	if sum := dT + dE + dQ; sum > 0 {
		return [3]float64{dT / sum, dE / sum, dQ / sum}
	}
	return [3]float64{1.0 / 3, 1.0 / 3, 1.0 / 3}
}
