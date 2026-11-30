"""Robustness helpers for the v4 analysis (plan section 7)."""
from __future__ import annotations


def leave_one_out(fn, rows: list[dict], key: str = "unit") -> dict:
    """fn(rows) -> float, recomputed leaving out each unit in turn."""
    units = sorted({r[key] for r in rows})
    vals = {u: fn([r for r in rows if r[key] != u]) for u in units}
    lo = min(vals, key=vals.get)
    hi = max(vals, key=vals.get)
    return {"min": vals[lo], "max": vals[hi], "unit_at_min": lo, "unit_at_max": hi}


def agreement(results: list[dict], main_beta: float, main_label: str, null: float) -> dict:
    """Share of specifications on the same side of the null as the main estimate, and with the
    same label."""
    side = (main_beta < null)
    n = len(results)
    return {"n": n,
            "share_sign": sum((r["beta"] < null) == side for r in results) / n if n else float("nan"),
            "share_label": sum(r["label"] == main_label for r in results) / n if n else float("nan")}
