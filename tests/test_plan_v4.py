"""Task 5 (v4 plan): the approved analysis plan matches its recorded fingerprint."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_hash_matches():
    rec = (ROOT / "docs" / "analysis_plan_v4.sha256").read_text(encoding="utf-8").split()[0]
    got = hashlib.sha256((ROOT / "docs" / "analysis_plan_v4.md").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assert got == rec
