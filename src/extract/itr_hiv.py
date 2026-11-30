"""TB patients with known HIV status and TB-HIV co-infected patients, by State and data year
(v4 analysis, plan Task 1).

Run: python -I src/extract/itr_hiv.py   (from the repository root)

Known HIV status is the programme's own count (the same reports and the same kind of
column as the diabetes screening count). The co-infected count is the number of TB-HIV
co-infected patients diagnosed, which every edition attributes to the National AIDS
Control Programme's monthly reports (NACO/NACP): ITR 2019 Annexure 1.2 "HIV positive
patients among tested* (%)"; ITR 2020 and TBAR 2022 Annexure 2.1 "TB-HIV co-infected
patients: Diagnosed"; ITR 2023 and ITR 2024 Annexure 2.2 "TB-HIV co-infection (from
NACP)". It is a laboratory-confirmed result reported by a second programme.

Reuses the diabetes extractor's table reader (src/extract/itr_dm.py) and crosswalk: rows
are read by cell position, mapped to the 33 coarsened units and summed. Each column is
compared with its printed India row; a difference is recorded in RECORDED_GAPS, never
corrected. Writes data/extracted/hiv_cells.csv, hiv_panel.csv and hiv_total_checks.csv.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from src.extract import annex, crosswalk, itr_dm  # noqa: E402

EXTRACTED = ROOT / "data" / "extracted"
PANEL_CSV = EXTRACTED / "hiv_panel.csv"
CHECKS_CSV = EXTRACTED / "hiv_total_checks.csv"
CELLS_CSV = EXTRACTED / "hiv_cells.csv"
MEASURES = ("hiv_known", "hiv_positive")
PANEL_COLS = itr_dm.PANEL_COLS
CHECK_COLS = ["year", "measure", "table_key", "table_id", "state_sum", "printed_india", "difference",
              "blank_cells", "status"]

TS, F = itr_dm.TableSpec, itr_dm.Field
SPECS: dict[str, itr_dm.TableSpec] = {s.key: s for s in (
    TS("HIV_ITR2019_A1.2", "ITR 2019", "Annexure 1.2", (169, 170), 11, (
        F("hiv_known", 1, "Total TB patients with known HIV status (%)#: count part"),
        F("hiv_positive", 2, "HIV positive patients among tested* (%): count part"),
    ), "1.2 TB Comorbidities", "HIV positive"),
    TS("HIV_ITR2020_A2.1", "ITR 2020", "Annexure 2.1", (211,), 6, (
        F("hiv_known", 2, "TB patients with known HIV status (%): Total, count part"),
        F("hiv_positive", 3, "TB-HIV co-infected patients: Diagnosed"),
    ), None, "Put on ART"),
    TS("HIV_TBAR2022_A2.1", "TBAR 2022", "Annexure 2.1", (94,), 6, (
        F("hiv_known", 2, "TB patients with known HIV status (%): Total, count part"),
        F("hiv_positive", 3, "TB-HIV co-infected patients: Diagnosed"),
    ), None, "Put on ART", region=(0.0, 0.5)),
    TS("HIV_ITR2023_A2.1", "ITR 2023", "Annexure 2.1", (225,), 3, (
        F("hiv_known", 2, "TB patients with known HIV status, n (%): Total, count part"),
    ), None, "TB patients with known HIV status, n (%)"),
    TS("HIV_ITR2024_A2.1", "ITR 2024", "Annexure 2.1", (199,), 3, (
        F("hiv_known", 2, "TB patients with known HIV status, n (%): Total, count part"),
    ), None, "TB patients with known HIV status, n (%)"),
)}

# data year -> measure -> (table key, (field,), flags)
SOURCES: dict[int, dict[str, itr_dm.Source]] = {
    2018: {"hiv_known": ("HIV_ITR2019_A1.2", ("hiv_known",), ()),
           "hiv_positive": ("HIV_ITR2019_A1.2", ("hiv_positive",), ("source_nacp",))},
    2019: {"hiv_known": ("HIV_ITR2020_A2.1", ("hiv_known",), ()),
           "hiv_positive": ("HIV_ITR2020_A2.1", ("hiv_positive",), ("source_nacp",))},
    2021: {"hiv_known": ("HIV_TBAR2022_A2.1", ("hiv_known",), ()),
           "hiv_positive": ("HIV_TBAR2022_A2.1", ("hiv_positive",), ("source_nacp",))},
    2022: {"hiv_known": ("HIV_ITR2023_A2.1", ("hiv_known",), ())},
    2023: {"hiv_known": ("HIV_ITR2024_A2.1", ("hiv_known",), ())},
}

# 2022 and 2023: the co-infected count is printed in a separate NACP table (Annexure 2.2) that
# uses NACP's own geography: Mumbai apart from Maharashtra, Ladakh and Lakshadweep not printed.
# data year -> (edition, PDF page, table id)
NACP_TABLES: dict[int, tuple[str, int, str]] = {
    2022: ("ITR 2023", 226, "Annexure 2.2"),
    2023: ("ITR 2024", 200, "Annexure 2.2"),
}
NACP_NAMES: dict[str, str] = {
    "andaman & nicobar islands": "Andaman and Nicobar Islands",
    "andaman and nicobar islands": "Andaman and Nicobar Islands",
    "dadar & nagar haveli": "Gujarat", "dadra and nagar haveli": "Gujarat",
    "j&k": "Jammu and Kashmir", "jammu and kashmir": "Jammu and Kashmir",
    "mumbai": "Maharashtra", "pondicherry": "Puducherry",
}
# NACP rows that are separate members of a coarsened unit (flagged).
NACP_EXTRA_MEMBER = {"mumbai": "Maharashtra", "dadar & nagar haveli": "Gujarat",
                     "dadra and nagar haveli": "Gujarat"}
# printed rows of the programme's geography that NACP does not print
NACP_NOT_PRINTED = ("Ladakh", "Lakshadweep")

# (table key, field) -> (sum of printed State/UT rows, printed India value); recorded, not corrected.
RECORDED_GAPS: dict[tuple[str, str], tuple[int, int]] = {
    # ITR 2019 A1.2: as recorded in tb_priority_tool v1.0.1 (itr_state.py), read twice there.
    ("HIV_ITR2019_A1.2", "hiv_known"): (1436841, 1438912),
    # TBAR 2022 A2.1 "Diagnosed": the grid reading and a PyMuPDF block reading (30 Nov 2026)
    # agree cell for cell; the printed State cells sum to one more than the India row.
    ("HIV_TBAR2022_A2.1", "hiv_positive"): (34878, 34877),
}


def read_all() -> dict[str, itr_dm.Table]:
    return {k: itr_dm.read_table(s) for k, s in SPECS.items()}


def _is_count(tok: str) -> bool:
    return bool(re.fullmatch(r"\d{1,3}(,\d{2,3})*|\d+", tok))


def parse_nacp_lines(lines: list[str]) -> tuple[dict[str, int], int]:
    """Lines of an NACP co-infection page -> ({lower-cased printed name: diagnosed}, India).
    A row is: [serial number] name (one or more lines), diagnosed, ART cell, CPT cell."""
    start = next(i for i, l in enumerate(lines) if "cpt" in l.lower()) + 1
    out: dict[str, int] = {}
    name: list[str] = []
    skip = 0
    india = None
    for tok in (l.strip() for l in lines[start:]):
        if not tok:
            continue
        if skip:
            skip -= 1
            continue
        if _is_count(tok):
            if not name:
                continue  # serial number
            key = " ".join(name).lower()
            val = int(tok.replace(",", ""))
            if key == "india":
                india = val
                break
            if key in out:
                raise ValueError(f"NACP row printed twice: {key}")
            out[key] = val
            name, skip = [], 2
        else:
            name.append(tok)
    if india is None:
        raise ValueError("NACP table: no India row")
    return out, india


def nacp_unit(key: str) -> str:
    u = NACP_NAMES.get(key)
    if u is None:
        u = next((x for x in crosswalk.UNITS if x.lower() == key), None)
    if u is None:
        raise KeyError(f"NACP name not in the crosswalk: {key!r}")
    return u


def nacp_rows(year: int, path: Path | None = None) -> tuple[list[dict], dict]:
    import fitz

    edition, page, table_id = NACP_TABLES[year]
    src = itr_dm.FILES[edition]
    doc = fitz.open(path or ROOT / src)
    text = doc[page - 1].get_text()
    if "co-infect" not in text.lower():
        raise ValueError(f"{edition} PDF p. {page}: not the TB-HIV co-infection table")
    vals, india = parse_nacp_lines(text.splitlines())
    by_unit: dict[str, int] = {}
    flags: dict[str, list[str]] = {u: ["source_nacp"] for u in crosswalk.UNITS}
    for key, v in vals.items():
        u = nacp_unit(key)
        by_unit[u] = by_unit.get(u, 0) + v
        if key in NACP_EXTRA_MEMBER:
            flags[u].append(f"nacp_row:{key}")
    for m in NACP_NOT_PRINTED:
        flags[crosswalk.coarsen(m)].append(f"member_not_printed:{m}")
    missing = [u for u in crosswalk.UNITS if u not in by_unit]
    if missing:
        raise KeyError(f"NACP {year}: units not printed: {missing}")
    rows = [{"unit": u, "year": year, "measure": "hiv_positive", "value": by_unit[u],
             "source_file": src, "pdf_page": str(page), "table_id": table_id, "flag": flags[u]}
            for u in crosswalk.UNITS]
    s = sum(vals.values())
    check = {"year": year, "measure": "hiv_positive", "table_key": f"NACP_{edition.replace(' ', '')}_A2.2",
             "table_id": table_id, "state_sum": s, "printed_india": india, "difference": s - india,
             "blank_cells": 0}
    return rows, check


def panel_rows(tables, vals) -> list[dict]:
    out = []
    for year, srcs in SOURCES.items():
        for unit in crosswalk.UNITS:
            mem = crosswalk.members(unit, year)
            for m_name in srcs:
                src = srcs[m_name]
                key, _, extra = src
                t = tables[key]
                flags, total, used = list(extra), 0, 0
                for m in mem:
                    cv = itr_dm.member_value(vals, src, m)
                    if cv.value is None:
                        flags.append(f"member_missing:{m}")
                        continue
                    used += 1
                    total += cv.value
                if len(mem) > 1:
                    flags.append("merged:" + "+".join(mem))
                value = total if used else None
                if not used:
                    flags.append("NA:all_members_missing")
                out.append({"unit": unit, "year": year, "measure": m_name, "value": value,
                            "source_file": t.spec.source_file,
                            "pdf_page": ";".join(str(p) for p in sorted({t.pages[m] for m in mem})),
                            "table_id": t.spec.table_id, "flag": flags})
    for year in NACP_TABLES:
        out += nacp_rows(year)[0]
    out.sort(key=lambda r: (r["year"], r["unit"], MEASURES.index(r["measure"])))
    out = flag_impossible(out)
    for r in out:
        r["flag"] = ";".join(r["flag"]) if isinstance(r["flag"], list) else r["flag"]
    return out


def flag_impossible(rows: list[dict]) -> list[dict]:
    """Flag a co-infected count above the known-status count (kept as printed)."""
    known = {(r["unit"], int(r["year"])): r["value"] for r in rows if r["measure"] == "hiv_known"}
    for r in rows:
        if r["measure"] != "hiv_positive":
            continue
        k = known.get((r["unit"], int(r["year"])))
        if r["value"] is not None and k is not None and int(r["value"]) > int(k):
            fl = r["flag"] if isinstance(r["flag"], list) else [x for x in r["flag"].split(";") if x]
            r["flag"] = fl + ["positive_gt_known"]
            if not isinstance(rows[0]["flag"], list):
                r["flag"] = ";".join(r["flag"])
    return rows


def check_rows(tables, vals) -> list[dict]:
    raw = {(c["table_key"], c["field"]): c for c in itr_dm.total_checks(tables, vals)}
    out = []
    for year, srcs in SOURCES.items():
        for m_name in MEASURES:
            if m_name not in srcs:
                c = nacp_rows(year)[1]
                key = c["table_key"]
                rec = RECORDED_GAPS.get((key, m_name))
                status = ("ok" if c["difference"] == 0 else
                          "recorded" if rec == (c["state_sum"], c["printed_india"]) else "UNRECORDED")
                out.append({**c, "status": status})
                continue
            key = srcs[m_name][0]
            c = raw[(key, m_name)]
            rec = RECORDED_GAPS.get((key, m_name))
            status = ("ok" if c["difference"] == 0 else
                      "recorded" if rec == (c["state_sum"], c["printed"]) else "UNRECORDED")
            out.append({"year": year, "measure": m_name, "table_key": key,
                        "table_id": tables[key].spec.table_id, "state_sum": c["state_sum"],
                        "printed_india": c["printed"], "difference": c["difference"],
                        "blank_cells": c["blank_cells"], "status": status})
    return out


def write_all(out_dir: Path = EXTRACTED) -> dict[str, Path]:
    tables = read_all()
    vals = itr_dm.cell_values(tables)
    annex.write_csv(out_dir / CELLS_CSV.name, itr_dm.CELL_COLS, itr_dm.cell_rows(tables, vals))
    annex.write_csv(out_dir / PANEL_CSV.name, PANEL_COLS, panel_rows(tables, vals))
    annex.write_csv(out_dir / CHECKS_CSV.name, CHECK_COLS, check_rows(tables, vals))
    return {"cells": out_dir / CELLS_CSV.name, "panel": out_dir / PANEL_CSV.name,
            "checks": out_dir / CHECKS_CSV.name}


def _read(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def read_checks(path: Path = CHECKS_CSV) -> list[dict]:
    return _read(path)


def load(path: Path = PANEL_CSV) -> list[dict]:
    rows = _read(path)
    for r in rows:
        r["year"] = int(r["year"])
        r["value"] = None if r["value"] == "" else int(r["value"])
    return rows


def require_units(rows: list[dict], units, years) -> None:
    """Raise KeyError naming every (unit, year, measure) absent from `rows`."""
    have = {(r["unit"], int(r["year"]), r["measure"]) for r in rows}
    missing = [f"{u} {y} {m}" for u in units for y in years for m in MEASURES
               if (u, y, m) not in have]
    if missing:
        raise KeyError("missing in HIV panel: " + ", ".join(missing))


def main() -> int:
    paths = write_all()
    bad = [c for c in read_checks(paths["checks"]) if c["status"] == "UNRECORDED"]
    for c in bad:
        print(f"UNRECORDED {c['year']} {c['measure']} {c['table_key']}: State sum {c['state_sum']} "
              f"vs printed {c['printed_india']}")
    print("wrote", ", ".join(str(p.relative_to(ROOT)) for p in paths.values()))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
