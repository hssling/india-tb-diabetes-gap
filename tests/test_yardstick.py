"""Task 7 (v4 plan): external yardstick with partial pooling (synthetic inputs)."""
import numpy as np
import pytest

from src.dmgap import yardstick


def test_calibrated_equals_m_at_national_prevalence():
    m = np.array([0.18, 0.20, 0.25])
    assert yardstick.expected_calibrated(0.15, 0.15, m) == pytest.approx(m)


def test_calibrated_rises_with_prevalence():
    m = np.array([0.20])
    assert yardstick.expected_calibrated(0.25, 0.15, m)[0] > 0.20 > yardstick.expected_calibrated(0.10, 0.15, m)[0]


def test_rr_formula():
    assert yardstick.expected_rr(0.2, np.array([3.0]))[0] == pytest.approx(0.6 / 1.4)


def test_small_state_pooled_more():
    prior = (8.0, 92.0)  # mean 0.08
    e = np.full(4000, 0.2)
    small = yardstick.oe_posterior(4, 20, e, prior, seed=1)     # raw yield 0.20
    large = yardstick.oe_posterior(400, 2000, e, prior, seed=1)  # raw yield 0.20
    assert small["median"] < large["median"]
    assert large["median"] == pytest.approx(1.0, abs=0.05)


def test_p_below_half_monotone():
    prior, e = (8.0, 92.0), np.full(4000, 0.2)
    ps = [yardstick.oe_posterior(d, 1000, e, prior, seed=2)["p_below_half"] for d in (50, 100, 150)]
    assert all(0 <= p <= 1 for p in ps) and ps[0] >= ps[1] >= ps[2]


def test_draws_reproducible():
    a = yardstick.prior_draws(0.20, 0.15, 0.27, 1000, seed=3)
    b = yardstick.prior_draws(0.20, 0.15, 0.27, 1000, seed=3)
    assert np.array_equal(a, b) and abs(np.median(a) - 0.20) < 0.01
