"""Task 1 (v4 plan): TB patients with known HIV status and TB-HIV co-infected, by State and year."""
import csv
from pathlib import Path

import pytest

from src.extract import itr_hiv

ROOT = Path(__file__).resolve().parents[1]
YEARS = (2018, 2019, 2021, 2022, 2023)


def _dm_units():
    with open(ROOT / "data" / "extracted" / "dm_panel.csv", encoding="utf-8") as f:
        return sorted({r["unit"] for r in csv.DictReader(f)})


def test_hiv_india_totals_match_print():
    checks = itr_hiv.read_checks()
    k2018 = [c for c in checks if c["year"] == "2018" and c["measure"] == "hiv_known"]
    assert len(k2018) == 1 and int(k2018[0]["printed_india"]) == 1438912
    assert {(c["year"], c["measure"]) for c in checks} == {
        (str(y), m) for y in YEARS for m in itr_hiv.MEASURES}
    bad = [c for c in checks if c["status"] not in ("ok", "recorded")]
    assert not bad, bad


def test_hiv_every_unit_every_year():
    rows = itr_hiv.load()
    units = _dm_units()
    itr_hiv.require_units(rows, units, YEARS)  # does not raise
    gone = units[5]
    with pytest.raises(KeyError, match=gone):
        itr_hiv.require_units([r for r in rows if r["unit"] != gone], units, YEARS)


def test_positive_above_known_is_flagged():
    rows = [{"unit": "X", "year": 2021, "measure": "hiv_known", "value": 10, "flag": ""},
            {"unit": "X", "year": 2021, "measure": "hiv_positive", "value": 12, "flag": ""}]
    out = itr_hiv.flag_impossible(rows)
    pos = next(r for r in out if r["measure"] == "hiv_positive")
    assert "positive_gt_known" in pos["flag"] and pos["value"] == 12
