"""Post hoc v5 helpers (outputs/v4/posthoc_v5.json): care cascade of expected cases, loss step, concentration."""
import pytest

from src import posthoc_v5 as ph


def test_cascade_steps_and_losses():
    r = {"unit": "A", "K": 800, "D": 80, "C1": 0.8, "C3": 0.5, "e": 0.2}
    c = ph.cascade_row(r)
    assert c["notified"] == pytest.approx(1000)
    assert c["expected_all"] == pytest.approx(200)
    assert c["expected_known"] == pytest.approx(160)
    assert c["recorded"] == 80 and c["started"] == pytest.approx(40)
    assert c["loss_unscreened"] == pytest.approx(40)
    assert c["loss_yield"] == pytest.approx(80)
    assert c["loss_linkage"] == pytest.approx(40)
    assert c["largest_loss"] == "yield"


def test_yield_loss_floored_at_zero():
    c = ph.cascade_row({"unit": "B", "K": 100, "D": 30, "C1": 1.0, "C3": 1.0, "e": 0.2})
    assert c["loss_yield"] == 0.0 and c["largest_loss"] in {"unscreened", "linkage", "none"}


def test_concentration_top_k():
    vals = {"a": 50.0, "b": 30.0, "c": 10.0, "d": 10.0}
    r = ph.concentration(vals, 2)
    assert r["top"] == ["a", "b"] and r["share"] == pytest.approx(0.8)
    assert ph.states_for_share(vals, 0.5) == 1 and ph.states_for_share(vals, 0.8) == 2
