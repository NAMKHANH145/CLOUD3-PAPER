#!/usr/bin/env python3
"""Verify 1e-12 parity between Go schedsim golden vectors and Python d2_engine."""
import json
import os

from d2_engine import allocate_cpu, weights_from_windowed_yield

HERE = os.path.dirname(os.path.abspath(__file__))
GOLDEN = os.path.join(HERE, "golden_vectors.json")


def test_go_python_parity():
    with open(GOLDEN) as f:
        vecs = json.load(f)
    assert len(vecs) == 60, f"expected 60 golden vectors, got {len(vecs)}"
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


if __name__ == "__main__":
    test_go_python_parity()
