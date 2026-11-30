"""Pinned external inputs for the v4 analysis (plan Task 2).

- data/external/death_panel_same.csv: hssling/tb-death-recording v1.0.0, data/panel_same.csv
  (programme deaths among patients notified in each cohort, by State; 35 units).
- data/external/priority_state_panel.csv: hssling/india-tb-priority-tool v1.0.1,
  data/extracted/state_panel.csv (programme steps S1-S6 by State and year; 33 units).

Both are byte copies whose SHA-256 is recorded in data/external/MANIFEST.csv and checked on
every read. The death panel is mapped to this study's 33 units by the crosswalk's merges
(Dadra and Nagar Haveli and Daman and Diu -> Gujarat, Lakshadweep -> Kerala, Jammu and
Kashmir (incl. Ladakh) -> Jammu and Kashmir); counts are summed, coverage is recomputed from
the summed registered and certified deaths.
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path

from src.extract import crosswalk

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "data" / "external"
DEATHS_CSV = EXT / "death_panel_same.csv"
INDICATORS_CSV = EXT / "priority_state_panel.csv"
MANIFEST = EXT / "MANIFEST.csv"
LITERATURE_CSV = EXT / "literature_inputs.csv"

DEATH_UNIT = {"Jammu and Kashmir (incl. Ladakh)": "Jammu and Kashmir",
              **crosswalk.MERGED_INTO}
SUMMED = ("certified", "prog_died_ds", "prog_died_dr", "prog_died", "notified", "ltfu",
          "registered", "certified_all")


def file_sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def manifest_sha(path: Path) -> str:
    rel = Path(path).resolve().relative_to(ROOT).as_posix()
    with open(MANIFEST, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["path"] == rel:
                return r["sha256"]
    raise KeyError(f"{rel} not in {MANIFEST.name}")


def verified_rows(path: Path, expected: str | None = None) -> list[dict]:
    exp = expected if expected is not None else manifest_sha(path)
    got = file_sha(path)
    if got != exp:
        raise ValueError(f"{Path(path).name}: SHA-256 {got} does not match the manifest ({exp})")
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _num(v: str) -> float | None:
    return None if v in ("", None) else float(v)


def load_deaths(path: Path = DEATHS_CSV) -> list[dict]:
    """One row per (unit, cohort) on the 33 units. Counts are ints (None if every member is
    blank); `flag` lists members that were blank."""
    acc: dict[tuple[str, int], dict] = {}
    for r in verified_rows(path):
        u = DEATH_UNIT.get(r["unit"], r["unit"])
        if u not in crosswalk.UNITS:
            raise KeyError(f"death panel unit not in the crosswalk: {r['unit']!r}")
        key = (u, int(r["cohort"]))
        a = acc.setdefault(key, {"unit": u, "cohort": int(r["cohort"]), "members": [],
                                 **{f: None for f in SUMMED}, "flag": []})
        a["members"].append(r["unit"])
        for f in SUMMED:
            v = _num(r[f])
            if v is None:
                a["flag"].append(f"blank:{f}@{r['unit']}")
            else:
                a[f] = (a[f] or 0) + int(v)
    out = []
    for a in acc.values():
        reg, cert = a["registered"], a["certified_all"]
        a["coverage_pct"] = None if not reg or cert is None else 100.0 * cert / reg
        a["flag"] = ";".join(a["flag"])
        a["members"] = "+".join(a["members"])
        out.append(a)
    return sorted(out, key=lambda r: (r["unit"], r["cohort"]))


def load_indicators(path: Path = INDICATORS_CSV) -> list[dict]:
    rows = verified_rows(path)
    for r in rows:
        if r["unit"] not in crosswalk.UNITS:
            raise KeyError(f"indicator unit not in the crosswalk: {r['unit']!r}")
        r["year"] = int(r["year"])
        r["numerator"] = None if r["numerator"] == "" else int(r["numerator"])
        r["denominator"] = None if r["denominator"] == "" else int(r["denominator"])
    return rows


def require_units(rows: list[dict], units) -> None:
    have = {r["unit"] for r in rows}
    missing = [u for u in units if u not in have]
    if missing:
        raise KeyError("units missing: " + ", ".join(missing))


def literature_inputs(path: Path = LITERATURE_CSV) -> dict[str, dict]:
    """Published inputs verified against their sources (docs/inputs_v4.md)."""
    with open(path, encoding="utf-8", newline="") as f:
        out = {}
        for r in csv.DictReader(f):
            for k in ("value", "lo", "hi"):
                r[k] = float(r[k])
            out[r["key"]] = r
    return out
