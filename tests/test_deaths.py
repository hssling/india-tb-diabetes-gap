"""Task 8 (v4 plan): P3 deaths model, negative control, power, PCA (synthetic data)."""
import math

import numpy as np
import pytest
from scipy.stats import t as t_dist

from src.dmgap import deaths, pca


def _rows(effect=-0.1, seed=0, n_units=30):
    rng = np.random.default_rng(seed)
    out = []
    for u in range(n_units):
        a = rng.normal(-3.3, 0.3)
        for c in (2018, 2021, 2022):
            n = int(rng.uniform(20000, 80000))
            link = rng.uniform(0.0, 0.08)
            q = rng.uniform(0.85, 0.99)
            mu = n * math.exp(a + effect * link * 10 + 0.2 * q)
            out.append({"unit": f"U{u:02d}", "cohort": c, "notified": n, "linked_share": link,
                        "identified_share": link / rng.uniform(0.5, 0.9), "hiv_test_cov": q,
                        "ltfu_rate": rng.uniform(0.02, 0.05),
                        "prog_died": int(rng.poisson(mu)), "prog_died_dr": int(rng.poisson(n * 0.002))})
    return out


def test_p3_recovers_effect():
    r = deaths.p3(_rows(-0.1), adjust=["identified", "prog_quality"])
    assert r["ci95"][0] < -0.1 < r["ci95"][1]
    assert r["beta"] < 0


def test_negative_control_null():
    r = deaths.negative_control(_rows(-0.1), adjust=["identified", "prog_quality"])
    assert r["ci95"][0] < 0 < r["ci95"][1]


def test_mde():
    assert deaths.mde(0.02, 29) == pytest.approx((t_dist.ppf(0.95, 29) + t_dist.ppf(0.80, 29)) * 0.02)


def test_plausible_effect():
    assert deaths.plausible_log_effect(1.89) == pytest.approx(math.log(1 - 0.10 * 0.89 * 0.5))


def test_unknown_adjustment_node_raises():
    with pytest.raises(KeyError):
        deaths.p3(_rows(), adjust=["urbanisation"])


def test_pca_perfect_correlation():
    x = np.arange(10.0)
    r = pca.fit(np.column_stack([x, 2 * x + 1]), ["a", "b"])
    assert r["explained"][0] == pytest.approx(1.0)


def test_pca_rejects_constant_column():
    with pytest.raises(ValueError, match="b"):
        pca.fit(np.column_stack([np.arange(5.0), np.ones(5)]), ["a", "b"])


def test_collinear_adjustment_flagged_not_estimable():
    rows = _rows(-0.1)
    for r in rows:
        r["identified_share"] = 1.5 * r["linked_share"]
    r = deaths.p3(rows, adjust=["identified"])
    assert r["estimable"] is False
