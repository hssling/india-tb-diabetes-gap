"""P2: recorded yield against an external yardstick, with partial pooling (v4 analysis plan).

The expected share of TB patients with diabetes in State u is
- calibrated (primary): odds(e_u) = odds(m) x odds(p_u) / odds(p_India), with m the pooled
  prevalence of diabetes among TB patients in India (docs/inputs_v4.md);
- RR route (upper sensitivity): e_u = p_u RR / (p_u RR + 1 - p_u).
The recorded yield is pooled towards the all-State yield by a beta prior (empirical Bayes, as in
v1-v3 draws.py), so a small State's ratio is not driven by noise. O/E = posterior yield / e_u,
with draws over the prior inputs.
"""
from __future__ import annotations

import numpy as np
from scipy.special import expit, logit

Z = 1.959963984540054


def prior_draws(value: float, lo: float, hi: float, n: int, seed: int, scale: str = "logit") -> np.ndarray:
    """Draws matching a published estimate and 95% CI: normal on the logit (proportions) or log
    (ratios) scale, centred on the estimate, SD from the CI width."""
    f, inv = (logit, expit) if scale == "logit" else (np.log, np.exp)
    sd = (f(hi) - f(lo)) / (2 * Z)
    rng = np.random.default_rng(seed)
    return inv(f(value) + sd * rng.standard_normal(n))


def _odds(p):
    p = np.asarray(p, float)
    return p / (1 - p)


def expected_calibrated(p_u: float, p_india: float, m_draws: np.ndarray) -> np.ndarray:
    o = _odds(m_draws) * _odds(p_u) / _odds(p_india)
    return o / (1 + o)


def expected_rr(p_u: float, rr_draws: np.ndarray) -> np.ndarray:
    rr = np.asarray(rr_draws, float)
    return p_u * rr / (p_u * rr + 1 - p_u)


def oe_posterior(D: int, K: int, e_draws: np.ndarray, prior: tuple[float, float], seed: int) -> dict:
    a, b = prior
    rng = np.random.default_rng(seed)
    y = rng.beta(a + D, b + K - D, size=len(e_draws))
    r = y / np.asarray(e_draws, float)
    return {"median": float(np.median(r)), "lo": float(np.percentile(r, 2.5)),
            "hi": float(np.percentile(r, 97.5)), "p_below_half": float(np.mean(r < 0.5)),
            "yield_median": float(np.median(y))}
