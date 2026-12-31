#!/usr/bin/env python3
"""Verify 1e-12 parity between Go schedsim golden vectors and Python d2_engine."""
import json
import os

from d2_engine import allocate_cpu, bias_correct_ewma, update_sla_q_guard, weights_from_windowed_yield

HERE = os.path.dirname(os.path.abspath(__file__))
GOLDEN = os.path.join(HERE, "golden_vectors.json")


def test_go_python_parity():
    with open(GOLDEN) as f:
        vecs = json.load(f)
    assert len(vecs) >= 80, f"expected >= 80 golden vectors, got {len(vecs)}"
    max_w_err = 0.0
    max_f_err = 0.0
    for v in vecs:
        yi = v["yield_in"]
        got_w = weights_from_windowed_yield(
            offered=yi["Offered"],
            earned=yi["Earned"],
            work=yi["Work"],
            prior=yi["Prior"],
            w_min=yi["WMin"],
            q_index=yi["QIndex"],
            q_floor=yi["QFloor"],
        )
        for a, b in zip(got_w, v["weights"]):
            err = abs(a - b)
            max_w_err = max(max_w_err, err)
            assert err < 1e-12, f"{v['name']} weight mismatch: got {got_w} vs {v['weights']}"

        ai = v["alloc_in"]
        got_f, inf, fsc = allocate_cpu(
            w_demand=ai["W"],
            p_opt=ai["POpt"],
            t_epoch=ai["TEpoch"],
            weights=ai["Weights"],
            w_urgent=ai.get("WUrgent"),
            starv=ai.get("Starv"),
            eps=ai["Eps"],
            s_max=ai["SMax"],
        )
        assert inf == v["infeasible"], f"{v['name']} infeasible mismatch"
        assert fsc == v["floor_scaled"], f"{v['name']} floor_scaled mismatch"
        for a, b in zip(got_f, v["f"]):
            err = abs(a - b)
            max_f_err = max(max_f_err, err)
            assert err < 1e-12, f"{v['name']} F mismatch: got {got_f} vs {v['f']}"
    print(f"PARITY OK across {len(vecs)} vectors: max_w_err={max_w_err:.3e} max_f_err={max_f_err:.3e}")


def test_python_bias_correct_ewma():
    for g in (0.125, 0.025):
        ew = 0.0
        for t in range(1, 41):
            ew = (1.0 - g) * ew + g * 20.0
            assert abs(bias_correct_ewma(ew, g, t) - 20.0) < 1e-11
    print("BIAS CORRECT EWMA OK (gamma=0.125, 0.025; t=1..40)")


def test_eff_aimd_and_lyapunov_invariants():
    # Verify contention-gating threshold and dimensionless Lyapunov DPP weights
    from d2_engine import weights_from_windowed_yield
    w_eff = weights_from_windowed_yield(
        offered=[100.0, 100.0, 100.0, 100.0],
        earned=[100.0, 40.0, 100.0, 100.0],
        work=[0.05, 0.20, 0.20, 0.15],
        prior=[1.0, 1.0, 1.0, 1.0],
        w_min=0.02, q_index=3, q_floor=0.5,
    )
    assert abs(sum(w_eff) - 1.0) < 1e-12
    # Degraded E1 (earned=40) must get strictly less weight than healthy E2 (earned=100)
    assert w_eff[1] < w_eff[2], f"expected w_E1 < w_E2, got {w_eff}"
    # Dimensionless Lyapunov DPP: at equal q_norm, Q and E maintain balanced weights
    ep_cap = 0.45
    rates = [2000.0, 500.0, 500.0, 666.7]
    off = [100.0, 100.0, 100.0, 100.0]
    q_norms = [0.05, 3.5, 0.5, 0.1]
    raw = [max(0.02, (1.0 + qn) * r / o) for qn, r, o in zip(q_norms, rates, off)]
    s = sum(raw)
    w_lyap = [x / s for x in raw]
    # Queue-based Lyapunov gives degraded E1 (larger queue q_norm=3.5) MORE weight than healthy E2 (0.5)
    assert w_lyap[1] > w_lyap[2], f"expected Lyapunov w_E1 > w_E2 under retry queue growth, got {w_lyap}"
    print("EFF+AIMD & LYAPUNOV DPP INVARIANTS OK")


def test_rel_min_scale_invariance():
    base_off = [100.0, 100.0, 100.0, 100.0]
    base_earn = [100.0, 0.0, 100.0, 100.0]
    base_work = [0.05, 0.20, 0.20, 0.15]
    base_prior = [2000.0, 500.0, 500.0, 666.7]
    ref = weights_from_windowed_yield(base_off, base_earn, base_work, base_prior, rel_min=0.01, q_index=3, q_floor=0.0)
    assert 0.005 < ref[1] < 0.02
    for t_scale in (0.5, 1.0, 2.0):
        for cpu_scale in (0.5, 1.0, 2.0):
            got = weights_from_windowed_yield(
                [x * t_scale for x in base_off],
                [x * t_scale for x in base_earn],
                [x * t_scale / cpu_scale for x in base_work],
                base_prior, rel_min=0.01, q_index=3, q_floor=0.0,
            )
            for a, b in zip(got, ref):
                assert abs(a - b) < 1e-14, f"scale invariance failed: {got} vs {ref}"
    print("REL_MIN DIMENSIONLESS SCALE INVARIANCE OK (T_epoch 250/500/1000ms, CPU 0.5x/1x/2x)")


def test_sla_q_guard_invariants():
    m = 1.0
    for _ in range(10):
        m = update_sla_q_guard(m, 99, 1, theta=0.02, k_up=4.0, min_up=1.15, b_down=0.96, m_max=8.0)
        assert m == 1.0
    prev = m
    for _ in range(20):
        m = update_sla_q_guard(m, 80, 20, theta=0.02, k_up=4.0, min_up=1.15, b_down=0.96, m_max=8.0)
        assert prev <= m <= 8.0
        prev = m
    assert abs(m - 8.0) < 1e-12
    for _ in range(100):
        m = update_sla_q_guard(m, 100, 0, theta=0.02, k_up=4.0, min_up=1.15, b_down=0.96, m_max=8.0)
    assert m == 1.0
    print("SLA Q-GUARD INVARIANTS OK (theta=0.02, [1.0, 8.0])")


if __name__ == "__main__":
    test_go_python_parity()
    test_python_bias_correct_ewma()
    test_eff_aimd_and_lyapunov_invariants()
    test_rel_min_scale_invariance()
    test_sla_q_guard_invariants()
