"""Task 9 (v4 plan): the v4 pipeline (plan gate, determinism, coverage of units, Holm set)."""
import json

import pytest

from src import run_v4
from src.extract import crosswalk


def test_refuses_tampered_plan(tmp_path):
    plan = tmp_path / "plan.md"
    plan.write_text(run_v4.PLAN.read_text(encoding="utf-8") + "\nedited\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="plan changed"):
        run_v4.check_plan(plan, run_v4.PLAN_SHA)


@pytest.fixture(scope="module")
def two_runs(tmp_path_factory):
    a, b = tmp_path_factory.mktemp("a"), tmp_path_factory.mktemp("b")
    run_v4.main(["--fast", "--out", str(a)])
    run_v4.main(["--fast", "--out", str(b)])
    return a, b


def test_byte_identical(two_runs):
    a, b = two_runs
    names = sorted(p.name for p in a.iterdir())
    assert names == sorted(p.name for p in b.iterdir()) and "results_v4.json" in names
    for n in names:
        assert (a / n).read_bytes() == (b / n).read_bytes(), n


def test_every_unit_once_in_action_flags(two_runs):
    import csv
    with open(two_runs[0] / "action_flags_2023.csv", encoding="utf-8") as f:
        units = [r["unit"] for r in csv.DictReader(f)]
    assert sorted(units) == sorted(crosswalk.UNITS) and len(units) == len(set(units))


def test_holm_over_three(two_runs):
    res = json.loads((two_runs[0] / "results_v4.json").read_text(encoding="utf-8"))
    assert res["holm"]["tests"] == ["P1", "H", "P3"] and len(res["holm"]["p_holm"]) == 3


def test_priority_steps_oriented_as_performance():
    assert run_v4.performance("S1", 0.9) == 0.9          # achievement against target
    assert run_v4.performance("S6", 0.036) == pytest.approx(0.964)  # HIV status not known -> known
    assert run_v4.performance("S2", 0.2) == pytest.approx(0.8)
    assert run_v4.performance("S5", 0.3) == pytest.approx(0.7)


def test_p3_uses_one_denominator():
    dm = run_v4.load_dm()
    hiv = run_v4.hiv_rows()
    from src.dmgap import external
    dth = external.load_deaths()
    rows = run_v4.p3_rows(dm, hiv, dth)
    r = next(x for x in rows if x["unit"] == "Delhi" and x["cohort"] == 2018)
    assert r["linked_share"] == pytest.approx(dm[("Delhi", 2018)]["initiated"] / r["notified"])
    assert r["identified_share"] == pytest.approx(dm[("Delhi", 2018)]["diabetic"] / r["notified"])
