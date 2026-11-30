"""Task 9 (v4 plan): policy outputs and robustness helpers (synthetic inputs)."""
import numpy as np
import pytest

from src.dmgap import policy, robust


def test_paf():
    assert policy.paf(0.2, np.array([3.0]))[0] == pytest.approx(0.4 / 1.4)


def test_flags_each_unit_once():
    rows = [{"unit": "A", "C1": 0.95, "p_below_half": 0.99, "C3": 0.9},
            {"unit": "B", "C1": 0.80, "p_below_half": 0.10, "C3": 0.5},
            {"unit": "C", "C1": 0.95, "p_below_half": 0.20, "C3": 0.85},
            {"unit": "D", "C1": 0.95, "p_below_half": 0.90, "C3": 0.85}]
    out = policy.action_flags(rows)
    assert [r["unit"] for r in out] == ["A", "B", "C", "D"]
    assert out[3]["flags"] == "on_track"
    assert out[0]["flags"] == "verify_screening"
    assert out[1]["flags"] == "extend_screening;link_to_care"
    assert out[2]["flags"] == "on_track"


def test_projection_zero_at_target_and_national_sum():
    rr = np.array([1.5, 1.89, 2.2])
    rows = [{"unit": "A", "K": 1000, "D": 300, "I": 280, "e_lo": 0.15, "death_rate": 0.05},
            {"unit": "B", "K": 1000, "D": 50, "I": 20, "e_lo": 0.15, "death_rate": 0.04}]
    st, nat = policy.projections(rows, rr)
    a = {r["unit"]: r for r in st}
    assert a["A"]["extra_recorded"] == 0 and a["A"]["extra_started"] == 0
    assert a["B"]["extra_recorded"] == 100 and a["B"]["extra_started"] == pytest.approx(25.0)
    assert nat["deaths_averted_draws"] == pytest.approx(
        a["A"]["deaths_averted_draws"] + a["B"]["deaths_averted_draws"])


def test_rank_reversal():
    rows = [{"unit": u, "C1": c, "oe": o} for u, c, o in
            (("A", 0.99, 0.2), ("B", 0.90, 1.0), ("C", 0.95, 0.9))]
    out = policy.rank_reversal(rows)
    r = {x["unit"]: x for x in out["rows"]}
    assert r["A"]["rank_reported"] == 1 and r["A"]["rank_checked"] == 3


def test_spec_curve_share():
    res = [{"beta": 0.5, "label": "supported"}, {"beta": 0.6, "label": "supported"},
           {"beta": 1.2, "label": "not supported"}]
    s = robust.agreement(res, main_beta=0.5, main_label="supported", null=1.0)
    assert s["share_sign"] == pytest.approx(2 / 3) and s["share_label"] == pytest.approx(2 / 3)


def test_leave_one_out():
    rows = [{"unit": u, "v": v} for u, v in (("A", 1), ("B", 2), ("C", 3))]
    r = robust.leave_one_out(lambda rs: sum(x["v"] for x in rs), rows)
    assert (r["min"], r["max"]) == (3, 5)


def test_spec_p_scaled_by_main_holm_factor():
    assert robust.scaled_p(0.032, p_raw_main=0.0045, p_holm_main=0.0135) == pytest.approx(0.096)
    assert robust.scaled_p(0.5, p_raw_main=0.01, p_holm_main=0.03) == 1.0
