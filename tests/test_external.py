"""Task 2 (v4 plan): pinned copies of the death panel and the programme indicators."""
import pytest

from src.dmgap import external
from src.extract import crosswalk


def test_copies_match_manifest_hash():
    for name in (external.DEATHS_CSV, external.INDICATORS_CSV):
        assert external.manifest_sha(name) == external.file_sha(name)


def test_tampered_copy_is_refused(tmp_path):
    bad = tmp_path / "x.csv"
    bad.write_text("unit\n", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        external.verified_rows(bad, expected="0" * 64)


def test_death_units_cover_dm_units():
    rows = external.load_deaths()
    assert sorted({r["unit"] for r in rows}) == sorted(crosswalk.UNITS)
    with pytest.raises(KeyError, match="Goa"):
        external.require_units([r for r in rows if r["unit"] != "Goa"], crosswalk.UNITS)


def test_death_panel_merges_add_up():
    rows = {(r["unit"], r["cohort"]): r for r in external.load_deaths()}
    raw = {(r["unit"], int(r["cohort"])): r for r in external.verified_rows(external.DEATHS_CSV)}
    g = rows[("Gujarat", 2021)]
    parts = [raw[("Gujarat", 2021)], raw[("Dadra and Nagar Haveli and Daman and Diu", 2021)]]
    assert g["notified"] == sum(int(p["notified"]) for p in parts)
    assert g["prog_died"] == sum(int(p["prog_died"]) for p in parts)


def test_years_aligned():
    rows = external.load_deaths()
    for u in crosswalk.UNITS:
        assert {r["cohort"] for r in rows if r["unit"] == u} >= {2018, 2021, 2022}


def test_indicators_load():
    ind = external.load_indicators()
    assert {r["step"] for r in ind} >= {"S1", "S6"}
    assert all(r["unit"] in crosswalk.UNITS for r in ind)
