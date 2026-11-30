"""Post hoc helpers (outputs/v4/posthoc_v4.json): bands, long difference, permutation reference."""
import math

import pytest

from src import posthoc_v4 as ph


def test_band_edges():
    assert ph.band(0.0) == "<50%" and ph.band(0.4999) == "<50%"
    assert ph.band(0.5) == "50-89%" and ph.band(0.8999) == "50-89%"
    assert ph.band(0.9) == ">=90%" and ph.band(1.0) == ">=90%"


def test_long_difference_recovers_slope():
    rows = []
    for i, u in enumerate(ph.crosswalk.UNITS):
        k0, g = 1000 + 50 * i, 1 + 0.05 * i
        rows += [{"unit": u, "year": 2019, "K": k0, "D": round(0.1 * k0)},
                 {"unit": u, "year": 2023, "K": round(k0 * g), "D": round(0.1 * k0 * g ** 0.5)}]
    r = ph.long_difference(rows)
    assert r["slope"] == pytest.approx(0.5, abs=0.05) and r["n_states"] == 33


def test_permutation_reference_deterministic():
    a = ph.permutation_reference(33, 23, n_sim=2000)
    b = ph.permutation_reference(33, 23, n_sim=2000)
    assert a == b and 20 < a["expected_moved_5plus"] < 29
