"""Mutation check for the v4 analysis code: each mutant must make at least one test fail.

Run from the repository root:  python -I verification/mutate_v4.py
Each mutant edits one source line in place, runs the named tests, and restores the file.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# (file, original text, mutated text, tests)
MUTANTS = [
    ("src/dmgap/validity.py", "def p1(rows: list[dict], null: float = 1.0,", "def p1(rows: list[dict], null: float = 0.0,",
     "tests/test_validity.py"),
    ("src/dmgap/fe.py", "        running = max(running, min(1.0, (m - rank) * pvals[i]))",
     "        running = max(running, min(1.0, pvals[i]))", "tests/test_validity.py"),
    ("src/dmgap/fe.py", "    return [r for r in rows if n[r[key]] >= 2], gone",
     "    return rows, []", "tests/test_validity.py"),
    ("src/dmgap/validity.py", "        diff = float(m.params[0] - m.params[1])",
     "        diff = float(m.params[1] - m.params[0])", "tests/test_validity.py"),
    ("src/dmgap/validity.py", "    return floor * p_u / y", "    return p_u / y", "tests/test_validity.py"),
    ("src/dmgap/policy.py", "VERIFY_COVERAGE, VERIFY_PROB, LINK_TARGET_FLAG, LINK_TARGET = 0.90, 0.95, 0.80, 0.90",
     "VERIFY_COVERAGE, VERIFY_PROB, LINK_TARGET_FLAG, LINK_TARGET = 0.90, 0.50, 0.80, 0.90", "tests/test_policy.py"),
    ("src/run_v4.py", "    if got != rec:", "    if False:", "tests/test_run_v4.py::test_refuses_tampered_plan"),
    ("src/dmgap/deaths.py", "    return math.log(1 - step * (rr_death - 1) * removed)",
     "    return math.log(1 + step * (rr_death - 1) * removed)", "tests/test_deaths.py"),
    ("src/dmgap/yardstick.py", "    o = _odds(m_draws) * _odds(p_u) / _odds(p_india)",
     "    o = _odds(m_draws) * _odds(p_india) / _odds(p_u)", "tests/test_yardstick.py"),
    ("src/dmgap/policy.py", "    return p_u * (rr - 1) / (1 + p_u * (rr - 1))", "    return p_u * (rr - 1)",
     "tests/test_policy.py"),
    ("src/dmgap/validity.py", "    if p_holm < ALPHA:", "    if p_holm <= 1.0:", "tests/test_validity.py"),
    ("src/dmgap/dag.py", "            if n in given or n in seen:", "            if n in seen:", "tests/test_dag.py"),
    ("src/extract/itr_hiv.py", "        if r[\"value\"] is not None and k is not None and int(r[\"value\"]) > int(k):",
     "        if False:", "tests/test_extract_hiv.py"),
    ("src/dmgap/external.py", "    if got != exp:", "    if False:", "tests/test_external.py"),
]


def main() -> int:
    survived = []
    for f, old, new, tests in MUTANTS:
        p = ROOT / f
        src = p.read_bytes()
        text = src.decode("utf-8")
        if text.count(old) != 1:
            print(f"BAD MUTANT (pattern count {text.count(old)}): {f}: {old.strip()[:60]}")
            survived.append(f)
            continue
        p.write_bytes(text.replace(old, new).encode("utf-8"))
        try:
            r = subprocess.run([sys.executable, "-I", "-W", "ignore", "-m", "pytest", "-q", "-x", *tests.split()],
                               cwd=ROOT, capture_output=True, text=True)
        finally:
            p.write_bytes(src)
        killed = r.returncode != 0
        print(("KILLED  " if killed else "SURVIVED") + f"  {f}: {new.strip()[:70]}")
        if not killed:
            survived.append(f"{f}: {new.strip()}")
    print(f"{len(MUTANTS) - len(survived)}/{len(MUTANTS)} killed")
    return 1 if survived else 0


if __name__ == "__main__":
    raise SystemExit(main())
