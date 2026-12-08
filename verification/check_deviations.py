# Adapted from hssling/india-tb-priority-tool v1.0.1 (MIT), verification/check_deviations.py
# (itself adapted from hssling/india-tb-acf-campaign and hssling/india-state-tb-score).
# Changes: the files scanned are this repository's outputs/, README.md and data/extracted/
# (whose flag column carries plan_12.1 references); the messages name "plan 12".
"""Check that every deviation, post hoc or exploratory label, and every reference to a
section 12 entry, in the outputs, the README and the extracted data is covered by a dated
entry of section 12 of docs/analysis_plan.md (plan sections 9.3 and 10.4).

Run as: python -I verification/check_deviations.py [--root DIR]

Files scanned: every file under outputs/ (outputs/README.md included), README.md and
data/extracted/*.csv (whose ``flag`` column carries references such as
``plan_12.1_registered_basis``).

1. Every section 12 entry is a bold paragraph beginning "**12.N (<day> <Month> <year>)";
   an entry without a date is a failure.
2. A reference to a specific entry ("§12.N", "section 12.N", "plan 12.N", "plan_12.N")
   must name an entry that exists.
3. A line labelled "post hoc" or "exploratory" must name, in the same line, an entry whose
   text carries the same label.
4. A line labelled "deviation" must name, in the same line, an entry whose text says
   "deviation", or point to section 12 as a whole ("§12", "section 12", "plan 12" with no
   entry number) when it is a general pointer (no "post hoc" or "exploratory" label).

The v4 analysis (docs/analysis_plan_v4.md) logs its corrections and post hoc analyses in
DEVIATIONS_v4.md instead. Each paragraph under a "## " heading of that log is an entry and
must carry a date ("8 December 2026" or "1 Dec 2026"); an undated one is a failure and
covers nothing. A label not covered by rules 3-4 is also covered when:

5. ("post hoc", "exploratory") the line names a file path, or sits in a file whose path,
   that a dated entry names in backticks, and the entry's section (heading and text)
   carries the label;
6. ("deviation") the line names DEVIATIONS_v4.md, the dated log as a whole. Naming the
   log never covers "post hoc" or "exploratory" by itself.

Nothing is edited; a label without a covering entry is a failure.
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = Path("docs") / "analysis_plan.md"
HEADING = "## 12. Deviations (dated)"
# Entries logged so far; extend this set when a new dated entry is added.
REQUIRED_ENTRIES = {"1", "2", "3", "4"}
ENTRY = re.compile(r"^\*\*12\.(\d+)\s*(\(([^)]*)\))?")
DATE = re.compile(r"^\d{1,2} (January|February|March|April|May|June|July|August|September|"
                  r"October|November|December) \d{4}$")
# A reference to one entry: §12.1, § 12.1, section 12.1, plan 12.1, plan_12.1.
REF = re.compile(r"(?:§\s?|section\s|plan[\s_])12\.(\d+)", re.I)
# A pointer to the section as a whole (no entry number).
WHOLE = re.compile(r"(?:§\s?|section\s|plan[\s_])12(?![.\d])", re.I)
LABELS = {"post hoc": re.compile(r"post[\s-]hoc", re.I),
          "exploratory": re.compile(r"exploratory", re.I),
          "deviation": re.compile(r"deviation", re.I)}
LOG_V4 = "DEVIATIONS_v4.md"
DATE_V4 = re.compile(r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* "
                     r"\d{4}\b")
# A file path in backticks: has a folder or an extension.
PATH_V4 = re.compile(r"`([\w./-]*(?:/[\w.-]+|\.\w+))`")


def entries_v4(log: str) -> tuple[list[tuple[set[str], str]], list[str]]:
    """([(paths named by a dated entry, its section's text)], problems) for DEVIATIONS_v4.md.

    An entry is a paragraph under a "## " heading; its section is the heading and every
    paragraph under it."""
    sections: list[list[str]] = []
    for ln in log.splitlines():
        if ln.startswith("## "):
            sections.append([ln])
        elif sections:
            sections[-1].append(ln)
    out: list[tuple[set[str], str]] = []
    bad: list[str] = []
    for sec in sections:
        text = "\n".join(sec)
        for para in re.split(r"\n\s*\n", "\n".join(sec[1:])):
            if not para.strip():
                continue
            if not DATE_V4.search(para):
                bad.append(f"{LOG_V4}: entry under {sec[0]!r} has no date "
                           f"({para.strip()[:60]!r})")
                continue
            out.append((set(PATH_V4.findall(para)), text))
    return out, bad


def covered_v4(ln: str, rel: str, name: str, ent4: list[tuple[set[str], str]]) -> bool:
    """Whether DEVIATIONS_v4.md covers label ``name`` on line ``ln`` of file ``rel``."""
    if name == "deviation" and LOG_V4 in ln:
        return True
    for paths, section in ent4:
        named = {p for p in paths if p == rel or p in ln}
        if named and LABELS[name].search(section):
            return True
    return False


def entries(plan: str) -> tuple[dict[str, str], list[str]]:
    """(entry number -> its text, problems) for the entries of section 12."""
    lines = plan.splitlines()
    starts = [i for i, ln in enumerate(lines) if ln.strip() == HEADING]
    if len(starts) != 1:
        return {}, [f"{PLAN.as_posix()}: expected one {HEADING!r} heading, found "
                    f"{len(starts)}"]
    out: dict[str, list[str]] = {}
    bad: list[str] = []
    current = None
    for ln in lines[starts[0] + 1:]:
        if ln.startswith("## "):
            break
        m = ENTRY.match(ln)
        if m:
            current = m.group(1)
            if current in out:
                bad.append(f"plan 12.{current} appears twice")
            date = (m.group(3) or "").strip()
            if not DATE.match(date):
                bad.append(f"plan 12.{current} has no date in its heading (found {date!r})")
            out[current] = [ln]
        elif current is not None:
            out[current].append(ln)
        elif ln.strip():
            bad.append(f"text in plan 12 before its first dated entry: {ln.strip()[:60]!r}")
    return {k: "\n".join(v) for k, v in out.items()}, bad


def files(root: Path) -> list[Path]:
    fs = [f for f in sorted((root / "outputs").rglob("*")) if f.is_file()]
    fs += [root / "README.md"] if (root / "README.md").exists() else []
    fs += sorted((root / "data" / "extracted").glob("*.csv"))
    return fs


def problems(root: Path = ROOT) -> tuple[list[str], list[str]]:
    """(failures, descriptions of covered files)."""
    plan = (root / PLAN).read_text(encoding="utf-8")
    ent, bad = entries(plan)
    # The dated entries are append-only: once logged, an entry may never disappear.
    for n in sorted(REQUIRED_ENTRIES - set(ent), key=int):
        bad.append(f"plan 12.{n} is missing (dated entries are never removed)")
    ent4: list[tuple[set[str], str]] = []
    if (root / LOG_V4).exists():
        ent4, bad4 = entries_v4((root / LOG_V4).read_text(encoding="utf-8"))
        bad += bad4
    ok: list[str] = []
    for f in files(root):
        rel = f.relative_to(root).as_posix()
        text = f.read_text(encoding="utf-8", errors="replace")
        n_cov = 0
        unlogged: list[str] = []
        for k, ln in enumerate(text.splitlines(), start=1):
            refs = set(REF.findall(ln))
            labels = [name for name, rx in LABELS.items() if rx.search(ln)]
            if not refs and not labels and not WHOLE.search(ln):
                continue
            missing = sorted(r for r in refs if r not in ent)
            if missing:
                unlogged.append(f"line {k}: names plan 12.{', plan 12.'.join(missing)}, "
                                f"which does not exist")
                continue
            for name in labels:
                if any(LABELS[name].search(ent[r]) for r in refs):
                    continue
                if name == "deviation" and WHOLE.search(ln) and not (
                        {"post hoc", "exploratory"} & set(labels)):
                    continue
                if covered_v4(ln, rel, name, ent4):
                    continue
                unlogged.append(f"line {k}: labelled {name!r} but names no dated plan 12 "
                                f"entry (or {LOG_V4} entry) that carries that label")
            n_cov += 1
        if unlogged:
            bad += [f"{rel} {u}" for u in unlogged[:5]]
            if len(unlogged) > 5:
                bad.append(f"{rel}: {len(unlogged) - 5} more such line(s)")
        elif n_cov:
            ok.append(f"{rel} ({n_cov} line(s))")
    return bad, ok


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(ROOT), help="repository root (default: this one)")
    root = Path(ap.parse_args(argv).root)
    try:
        bad, ok = problems(root)
    except Exception as e:  # noqa: BLE001  any error is a failed check
        bad, ok = [f"{type(e).__name__}: {e}"], []
    if bad:
        for b in bad:
            print(f"FAIL: {b}")
        return 1
    ent, _ = entries((root / PLAN).read_text(encoding="utf-8"))
    ent4 = (entries_v4((root / LOG_V4).read_text(encoding="utf-8"))[0]
            if (root / LOG_V4).exists() else [])
    print(f"OK: {len(ent)} dated plan 12 entries, {len(ent4)} dated {LOG_V4} entries; "
          f"labelled or referring lines in {len(ok)} "
          f"file(s) are covered: {'; '.join(ok) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
