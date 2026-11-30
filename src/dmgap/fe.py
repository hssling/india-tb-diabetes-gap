"""Fixed-effects count models and cluster inference for the v4 analysis.

`holm`, `ols_cluster` and `wild_cluster_p` are ported from hssling/tb-death-recording v1.0.0
(src/tbdeath/stats.py, MIT, same author; DOI 10.5281/zenodo.24662356); `wild_cluster_p` gains a
`direction` argument. `poisson_fe` follows that repository's src/tbdeath/p2.py: a Poisson GLM
with cluster-robust (CR1) errors by State and a t reference on G - 1 degrees of freedom.
"""
from __future__ import annotations

import math

import numpy as np
import statsmodels.api as sm
from scipy.stats import t as t_dist

SEED = 20261130


def holm(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    out, running = [0.0] * m, 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        out[i] = running
    return out


def ols_cluster(y: np.ndarray, X: np.ndarray, groups: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """OLS coefficients and CR1 cluster-robust standard errors."""
    n, k = X.shape
    xtx_inv = np.linalg.pinv(X.T @ X)
    b = xtx_inv @ X.T @ y
    u = y - X @ b
    meat = np.zeros((k, k))
    gs = np.unique(groups)
    for g in gs:
        s = X[groups == g].T @ u[groups == g]
        meat += np.outer(s, s)
    G = len(gs)
    v = xtx_inv @ meat @ xtx_inv * (G / (G - 1)) * ((n - 1) / (n - k))
    return b, np.sqrt(np.diag(v))


def wild_cluster_p(y: np.ndarray, X: np.ndarray, k: int, groups: np.ndarray, n_boot: int = 9999,
                   seed: int = SEED, direction: str = "greater") -> float:
    """One-sided restricted wild cluster bootstrap-t p-value (Rademacher weights) for H0:
    coefficient k = 0 against k > 0 ("greater") or k < 0 ("less")."""
    sign = 1.0 if direction == "greater" else -1.0
    b, se = ols_cluster(y, X, groups)
    t_obs = sign * b[k] / se[k]
    Xr = np.delete(X, k, axis=1)
    br = np.linalg.pinv(Xr.T @ Xr) @ Xr.T @ y
    fit_r, u_r = Xr @ br, y - Xr @ br
    gs, inv = np.unique(groups, return_inverse=True)
    rng = np.random.default_rng(seed)
    count = 0
    for _ in range(n_boot):
        w = rng.choice((-1.0, 1.0), size=len(gs))[inv]
        bb, sb = ols_cluster(fit_r + u_r * w, X, groups)
        count += (sign * bb[k] / sb[k]) >= t_obs
    return (1 + count) / (n_boot + 1)


def dummies(labels: list, drop_first: bool = True) -> np.ndarray:
    levels = sorted(set(labels), key=str)
    if drop_first:
        levels = levels[1:]
    return np.column_stack([[1.0 if v == lv else 0.0 for v in labels] for lv in levels]) \
        if levels else np.zeros((len(labels), 0))


def fe_design(x: np.ndarray, unit: list, year: list, covars: np.ndarray | None = None) -> np.ndarray:
    """[intercept, x, covariates, unit dummies, year dummies]; x is column 1."""
    cols = [np.ones(len(unit)), np.asarray(x, float)]
    parts = [np.column_stack(cols)]
    if covars is not None and covars.size:
        parts.append(np.asarray(covars, float).reshape(len(unit), -1))
    parts += [dummies(unit), dummies(year)]
    return np.column_stack(parts)


def poisson_fe(y, x, unit: list, year: list, offset=None, covars=None) -> dict:
    """Poisson regression of counts y on x with State and year fixed effects; CR1 by State, t on
    G - 1 df. Returns the coefficient on x."""
    y = np.asarray(y, float)
    X = fe_design(x, unit, year, covars)
    require_full_rank(X)
    codes = np.unique(np.asarray(unit, dtype=object).astype(str), return_inverse=True)[1]
    fit = sm.GLM(y, X, family=sm.families.Poisson(), offset=None if offset is None else
                 np.asarray(offset, float)).fit(cov_type="cluster", cov_kwds={"groups": codes})
    b, se = float(fit.params[1]), float(fit.bse[1])
    G = len(set(unit))
    half = t_dist.ppf(0.975, G - 1) * se
    return {"beta": b, "se": se, "df": G - 1, "ci95": [b - half, b + half], "n_rows": len(y),
            "n_units": G, "pearson_phi": float(fit.pearson_chi2 / max(1, fit.df_resid))}


def require_full_rank(X: np.ndarray) -> None:
    """A rank-deficient design gives arbitrary sandwich variances; refuse it."""
    r = np.linalg.matrix_rank(X)
    if r < X.shape[1]:
        raise ValueError(f"design not of full rank ({r} < {X.shape[1]} columns)")


def p_one_sided(fit: dict, null: float, direction: str) -> float:
    """One-sided p for H0: beta = null against beta < null ("less") or > null ("greater")."""
    t = (fit["beta"] - null) / fit["se"]
    return float(t_dist.cdf(t, fit["df"]) if direction == "less" else t_dist.sf(t, fit["df"]))


def drop_singletons(rows: list[dict], key: str = "unit") -> tuple[list[dict], list[str]]:
    """Units with one usable row add nothing under unit fixed effects; return (rows kept,
    dropped units)."""
    n: dict[str, int] = {}
    for r in rows:
        n[r[key]] = n.get(r[key], 0) + 1
    gone = sorted(u for u, c in n.items() if c < 2)
    return [r for r in rows if n[r[key]] >= 2], gone


def finite(v) -> bool:
    return v is not None and not (isinstance(v, float) and math.isnan(v))
