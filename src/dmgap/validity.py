"""P1 (within-State elasticity of identified to screened), the HIV positive control and the
selection bound (v4 analysis plan; docs/analysis_plan_v4.md).

Rows are dicts with unit, year, K (screened / tested) and D (identified / co-infected).
"""
from __future__ import annotations

import math

import numpy as np

from . import fe

N_BOOT = 9999
ALPHA = 0.05


def usable(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Rows with K > 0 and D known; the rest with a reason. Units whose D is zero in every
    usable year are dropped (their fixed effect is not finite)."""
    keep, out = [], []
    for r in rows:
        if r.get("K") in (None, 0):
            out.append({"unit": r["unit"], "year": r["year"], "reason": f"K={r.get('K')}"})
        elif r.get("D") is None:
            out.append({"unit": r["unit"], "year": r["year"], "reason": "D missing"})
        elif r.get("exclude"):
            out.append({"unit": r["unit"], "year": r["year"], "reason": r["exclude"]})
        else:
            keep.append(r)
    tot: dict[str, int] = {}
    for r in keep:
        tot[r["unit"]] = tot.get(r["unit"], 0) + int(r["D"])
    zero = {u for u, s in tot.items() if s == 0}
    out += [{"unit": r["unit"], "year": r["year"], "reason": "D=0 in every year"} for r in keep
            if r["unit"] in zero]
    return [r for r in keep if r["unit"] not in zero], out


def p1(rows: list[dict], null: float = 1.0, n_boot: int = N_BOOT, seed: int = fe.SEED,
       with_log_n: bool = False) -> dict:
    """Poisson FE elasticity of D with respect to K; one-sided test of beta < null, plus the
    OLS sensitivity log(D + 0.5) on log K with a restricted wild cluster bootstrap (skipped when
    n_boot = 0). `with_log_n` adds log N (rows need "N") as a covariate."""
    use, excluded = usable(rows)
    if with_log_n:
        excluded += [{"unit": r["unit"], "year": r["year"], "reason": "N missing"} for r in use
                     if not r.get("N")]
        use = [r for r in use if r.get("N")]
    use, singles = fe.drop_singletons(use)
    unit, year = [r["unit"] for r in use], [r["year"] for r in use]
    lk = np.log([float(r["K"]) for r in use])
    d = np.array([float(r["D"]) for r in use])
    cov = np.log([float(r["N"]) for r in use]).reshape(-1, 1) if with_log_n else None
    fit = fe.poisson_fe(d, lk, unit, year, covars=cov)
    fit["p_one_sided"] = fe.p_one_sided(fit, null, "less")
    X = fe.fe_design(lk, unit, year, cov)
    b, se = fe.ols_cluster(np.log(d + 0.5), X, np.array(unit))
    from scipy.stats import t as t_dist
    half = t_dist.ppf(0.975, fit["df"]) * se[1]
    fit["ols_beta"], fit["ols_se"] = float(b[1]), float(se[1])
    fit["ols_ci95"] = [float(b[1] - half), float(b[1] + half)]
    fit["ols_p_one_sided"] = float(t_dist.cdf((b[1] - null) / se[1], fit["df"]))
    ystar = np.log(d + 0.5) - null * lk
    fit["ols_wcr_p_one_sided"] = (fe.wild_cluster_p(ystar, X, 1, np.array(unit), n_boot=n_boot,
                                                    seed=seed, direction="less") if n_boot else None)
    fit.update({"null": null, "excluded": excluded, "excluded_singleton_units": singles,
                "n_excluded_singletons": len(singles), "with_log_n": with_log_n})
    return fit


def diff_elasticity(dm_rows: list[dict], hiv_rows: list[dict], n_boot: int = 1999,
                    seed: int = fe.SEED) -> dict:
    """beta_DM - beta_HIV from a stacked Poisson model (condition-specific unit and year effects,
    log K x condition), CR1 by State; plus a State (pairs) cluster bootstrap of the difference."""
    a, _ = usable(dm_rows)
    b, _ = usable(hiv_rows)
    common = sorted({r["unit"] for r in a} & {r["unit"] for r in b})

    def fit(units: list[str]) -> tuple[float, float, int, bool]:
        st = []
        for k, u in enumerate(units):
            for cond, src in (("dm", a), ("hiv", b)):
                st += [{**r, "c": cond, "cu": f"{cond}|{u}#{k}", "cl": f"{u}#{k}"}
                       for r in src if r["unit"] == u]
        st.sort(key=lambda r: (r["cl"], r["c"], r["year"]))
        lk = np.log([float(r["K"]) for r in st])
        is_dm = np.array([1.0 if r["c"] == "dm" else 0.0 for r in st])
        # full-rank design, no intercept: the two slopes, every condition-unit effect, and year
        # effects within each condition with that condition's first year as reference
        cols = [lk * is_dm, lk * (1 - is_dm), fe.dummies([r["cu"] for r in st], drop_first=False)]
        for cond in ("dm", "hiv"):
            yrs = sorted({r["year"] for r in st if r["c"] == cond})[1:]
            cols += [np.array([1.0 if (r["c"] == cond and r["year"] == y) else 0.0 for r in st])
                     for y in yrs]
        X = np.column_stack(cols)
        fe.require_full_rank(X)
        import statsmodels.api as sm
        codes = np.unique([r["cl"] for r in st], return_inverse=True)[1]
        m = sm.GLM(np.array([float(r["D"]) for r in st]), X, family=sm.families.Poisson()).fit(
            cov_type="cluster", cov_kwds={"groups": codes})
        v = m.cov_params()
        diff = float(m.params[0] - m.params[1])
        se = float(math.sqrt(v[0, 0] + v[1, 1] - 2 * v[0, 1]))
        return diff, se, len(set(codes)), True

    diff, se, G, full = fit(common)
    from scipy.stats import t as t_dist
    half = t_dist.ppf(0.975, G - 1) * se
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(n_boot):
        pick = list(rng.choice(common, size=len(common), replace=True))
        try:
            boots.append(fit(pick)[0])
        except Exception:  # noqa: BLE001 - a resample with a degenerate design is skipped and counted
            continue
    n_ok = len(boots)
    boots = np.array(boots) if boots else np.array([np.nan])
    return {"diff": diff, "se": se, "df": G - 1, "ci95": [diff - half, diff + half],
            "p_one_sided": float(t_dist.cdf(diff / se, G - 1)),
            "boot_ci95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
            "n_boot_ok": n_ok, "n_boot": n_boot, "n_units": G, "design_full_rank": full}


def selection_bound(y, p_u, floor: float = 1.0) -> float | None:
    """Smallest elasticity genuine screening could give if every patient screened later had at
    least `floor` x p_u diabetes prevalence while the average recorded yield is y:
    marginal / average = floor * p_u / y. None when y is 0 or missing."""
    if y is None or p_u is None or y == 0:
        return None
    return floor * p_u / y


def selection_bound_pooled(rows: list[dict], p: dict[str, float], floor: float = 1.0) -> float | None:
    """Pooled bound: sum(floor * p_u * K) / sum(D) over usable rows."""
    use, _ = usable(rows)
    den = sum(float(r["D"]) for r in use)
    if den == 0:
        return None
    return sum(floor * p[r["unit"]] * float(r["K"]) for r in use) / den


def label(p_holm: float, lo: float, hi: float, null: float, direction: str,
          plausible: float | None = None) -> str:
    """'supported' when the Holm-adjusted one-sided p < 0.05; 'not supported' when the 95% CI
    excludes the predicted direction or rules out the plausible effect; otherwise
    'inconclusive'."""
    if p_holm < ALPHA:
        return "supported"
    if direction == "less":
        if lo >= null or (plausible is not None and lo > plausible):
            return "not supported"
    else:
        if hi <= null or (plausible is not None and hi < plausible):
            return "not supported"
    return "inconclusive"
