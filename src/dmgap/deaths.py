"""P3: does linkage to diabetes care track TB deaths? (v4 analysis plan; docs/dag_v4.md).

Poisson regression of programme deaths among patients notified in a cohort, offset log notified,
on the share of notified patients linked to diabetes treatment (per 10 percentage points), with
State and cohort fixed effects and the DAG's adjustment set; CR1 by State, t on G - 1 df.
The negative-control outcome is deaths among drug-resistant patients.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.stats import t as t_dist

from . import fe

# DAG node -> measured columns (ledger pre-flight ruling)
PROXIES: dict[str, tuple[str, ...]] = {
    "identified": ("identified_share",),
    "prog_quality": ("hiv_test_cov", "ltfu_rate"),
    "hiv": ("hiv_pos_rate",),
    "recording": ("coverage_pct",),
    # sensitivity: first principal component of the two programme-quality proxies
    "prog_quality_pc1": ("quality_pc1",),
}


def _columns(adjust: list[str]) -> list[str]:
    cols: list[str] = []
    for node in adjust:
        if node not in PROXIES:
            raise KeyError(f"no measured proxy for DAG node {node!r}")
        cols += [c for c in PROXIES[node] if c not in cols]
    return cols


def _fit(rows: list[dict], outcome: str, adjust: list[str]) -> dict:
    cols = _columns(adjust)
    use = [r for r in rows if all(fe.finite(r.get(c)) for c in cols + [outcome, "notified", "linked_share"])
           and r["notified"] > 0]
    use, singles = fe.drop_singletons(use)
    x = np.array([10.0 * r["linked_share"] for r in use])
    cov = np.array([[float(r[c]) for c in cols] for r in use]) if cols else None
    try:
        out = fe.poisson_fe([r[outcome] for r in use], x, [r["unit"] for r in use],
                            [r["cohort"] for r in use], offset=np.log([float(r["notified"]) for r in use]),
                            covars=cov)
        out["estimable"] = bool(math.isfinite(out["se"]) and out["se"] < 10 * max(1.0, abs(out["beta"])))
    except ValueError as e:  # rank-deficient design: reported as not estimable
        nan = float("nan")
        out = {"beta": nan, "se": nan, "df": len({r["unit"] for r in use}) - 1, "ci95": [nan, nan],
               "n_rows": len(use), "n_units": len({r["unit"] for r in use}), "estimable": False,
               "reason": str(e)}
    out["p_one_sided"] = fe.p_one_sided(out, 0.0, "less") if out["estimable"] else float("nan")
    out.update({"outcome": outcome, "adjust": adjust, "columns": cols,
                "n_excluded_rows": len(rows) - len(use), "excluded_singleton_units": singles})
    return out


def p3(rows: list[dict], adjust: list[str]) -> dict:
    return _fit(rows, "prog_died", adjust)


def negative_control(rows: list[dict], adjust: list[str]) -> dict:
    return _fit(rows, "prog_died_dr", adjust)


def mde(se: float, df: int, alpha: float = 0.05, power: float = 0.8) -> float:
    """Minimum detectable effect (absolute, log scale) for a one-sided test."""
    return (t_dist.ppf(1 - alpha, df) + t_dist.ppf(power, df)) * se


def plausible_log_effect(rr_death: float, step: float = 0.10, removed: float = 0.5) -> float:
    """Log change in the cohort death rate if `step` more of the notified were linked and linkage
    removed `removed` of their excess risk (approximation: the baseline rate stands in for the
    rate without diabetes)."""
    return math.log(1 - step * (rr_death - 1) * removed)
