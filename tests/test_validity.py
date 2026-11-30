"""Task 6 (v4 plan): P1 elasticity, HIV control, selection bound, labels (synthetic data only)."""
import math

import numpy as np
import pytest

from src.dmgap import fe, validity

YEARS = (2018, 2019, 2021, 2022, 2023)


def _panel(d_of, n_units=20, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for u in range(n_units):
        base, g = rng.uniform(1000, 5000), rng.uniform(0.0, 0.5)
        for i, y in enumerate(YEARS):
            k = int(base * (1 + g * i))
            rows.append({"unit": f"U{u:02d}", "year": y, "K": k, "D": d_of(u, k)})
    return rows


def test_proportional_yield_gives_beta_one():
    r = validity.p1(_panel(lambda u, k: round(0.1 * k)), n_boot=199)
    assert abs(r["beta"] - 1) < 0.02


def test_fixed_count_gives_beta_zero():
    r = validity.p1(_panel(lambda u, k: 100 + 10 * u), n_boot=199)
    assert abs(r["beta"]) < 0.02


def test_zero_screened_row_excluded_with_reason():
    rows = _panel(lambda u, k: round(0.1 * k))
    rows[0]["K"] = 0
    r = validity.p1(rows, n_boot=199)
    assert any("K=0" in x["reason"] and x["unit"] == rows[0]["unit"] for x in r["excluded"])
    assert r["n_rows"] == len(rows) - 1


def test_single_year_unit_counted():
    rows = _panel(lambda u, k: round(0.1 * k))
    rows = [x for x in rows if not (x["unit"] == "U00" and x["year"] != 2023)]
    r = validity.p1(rows, n_boot=199)
    assert r["n_excluded_singletons"] == 1
    assert r["n_units"] == 19


def test_difference_in_elasticities():
    dm = _panel(lambda u, k: 100 + 10 * u, seed=2)
    hiv = _panel(lambda u, k: round(0.02 * k), seed=3)
    r = validity.diff_elasticity(dm, hiv, n_boot=99, seed=1)
    assert r["diff"] == pytest.approx(-1.0, abs=0.05)
    assert r["ci95"][1] < 0


def test_selection_bound():
    assert validity.selection_bound(0.08, 0.18) == pytest.approx(2.25)
    assert validity.selection_bound(0, 0.18) is None
    assert validity.selection_bound(None, 0.18) is None
    assert validity.selection_bound(0.08, 0.18, floor=0.5) == pytest.approx(1.125)


def test_labels():
    assert validity.label(0.01, 0.5, 0.9, 1.0, "less") == "supported"
    assert validity.label(0.40, 1.05, 1.6, 1.0, "less") == "not supported"
    assert validity.label(0.20, 0.7, 1.2, 1.0, "less") == "inconclusive"
    # P3 style: plausible effect -0.05; CI rules it out
    assert validity.label(0.30, -0.01, 0.04, 0.0, "less", plausible=-0.05) == "not supported"
    assert validity.label(0.30, -0.09, 0.04, 0.0, "less", plausible=-0.05) == "inconclusive"


def test_holm():
    assert fe.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])


def test_wild_cluster_p_detects_slope():
    rng = np.random.default_rng(0)
    g = np.repeat(np.arange(15), 6)
    x = rng.normal(size=g.size)
    X = np.column_stack([np.ones(g.size), x])
    y = 0.8 * x + rng.normal(size=g.size)
    assert fe.wild_cluster_p(y, X, 1, g, n_boot=199, direction="greater") < 0.05
    assert fe.wild_cluster_p(y, X, 1, g, n_boot=199, direction="less") > 0.5
    assert not math.isnan(fe.ols_cluster(y, X, g)[1][1])


def test_p1_tests_against_one():
    r = validity.p1(_panel(lambda u, k: 100 + 10 * u), n_boot=0)
    assert r["null"] == 1.0 and r["p_one_sided"] < 0.01


def test_diff_se_invariant_to_row_order():
    dm = _panel(lambda u, k: 100 + 10 * u, seed=2)
    hiv = _panel(lambda u, k: round(0.02 * k), seed=3)
    a = validity.diff_elasticity(dm, hiv, n_boot=0)
    b = validity.diff_elasticity(dm[::-1], hiv[::-1], n_boot=0)
    assert a["se"] == pytest.approx(b["se"], rel=1e-6)
    assert a["design_full_rank"] is True


def test_poisson_fe_refuses_rank_deficient_design():
    rows = _panel(lambda u, k: round(0.1 * k))
    lk = np.log([r["K"] for r in rows])
    with pytest.raises(ValueError, match="rank"):
        fe.poisson_fe([r["D"] for r in rows], lk, [r["unit"] for r in rows], [r["year"] for r in rows],
                      covars=lk.reshape(-1, 1))
