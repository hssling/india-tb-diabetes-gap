"""Post hoc analyses added after the planned v4 analysis (docs/analysis_plan_v4.md). Each is exploratory and is
labelled post hoc wherever it is reported. Uses the same data loaders as src/run_v4.py.

Run from the repository root:  python -I src/posthoc_v4.py   ->  outputs/v4/posthoc_v4.json

1. Coverage split: log E(D) = State + year + b_C log(K/N) + b_N log N.
2. P1 without 2018; long difference 2019 to 2023 (one observation per State).
3. HIV elasticity on 2018, 2019 and 2021 only (positives from the same table type in those years).
4. Yield by screening-coverage band (<50%, 50-89%, >=90%), Poisson with offset log K, State and year effects.
5. Flag sensitivity: verify-screening flags with the pooled prevalence m fixed at 0.10-0.25, and with the expected
   share multiplied by a screening-test sensitivity s; the tipping value of m for each flagged State.
6. Largest shift caused by partial pooling (2023).
7. Permutation reference for the rank comparison.
8. P3 per percentage point, and the within-State range of the exposure.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import statsmodels.api as sm  # noqa: E402
from scipy.stats import t as t_dist  # noqa: E402
from tbprio import shrink  # noqa: E402

from src import run_v4  # noqa: E402
from src.dmgap import deaths, external, fe, policy, validity, yardstick  # noqa: E402
from src.extract import crosswalk  # noqa: E402

OUT = ROOT / "outputs" / "v4" / "posthoc_v4.json"
SEED = run_v4.SEED
BANDS = ((0.0, 0.5, "<50%"), (0.5, 0.9, "50-89%"), (0.9, 1.01, ">=90%"))
M_GRID = (0.10, 0.15, 0.20, 0.25)


def band(c: float) -> str:
    for lo, hi, lab in BANDS:
        if lo <= c < hi:
            return lab
    raise ValueError(c)


def coverage_split(rows):
    use = [r for r in rows if r["K"] and r["N"] and r["D"] is not None]
    use, _ = fe.drop_singletons(use)
    u, y = [r["unit"] for r in use], [r["year"] for r in use]
    lc = np.log([r["K"] / r["N"] for r in use])
    ln = np.log([float(r["N"]) for r in use])
    d = [r["D"] for r in use]
    bc = fe.poisson_fe(d, lc, u, y, covars=ln.reshape(-1, 1))
    bn = fe.poisson_fe(d, ln, u, y, covars=lc.reshape(-1, 1))
    return {"b_coverage": bc["beta"], "ci_coverage": bc["ci95"], "b_notified": bn["beta"], "ci_notified": bn["ci95"],
            "n_rows": len(use)}


def long_difference(rows, a=2019, b=2023):
    by = {(r["unit"], r["year"]): r for r in rows}
    x, z = [], []
    for u in crosswalk.UNITS:
        r0, r1 = by.get((u, a)), by.get((u, b))
        if r0 and r1 and all(v and v > 0 for v in (r0["K"], r1["K"], r0["D"], r1["D"])):
            x.append(math.log(r1["K"] / r0["K"]))
            z.append(math.log(r1["D"] / r0["D"]))
    X = np.column_stack([np.ones(len(x)), x])
    bhat = np.linalg.lstsq(X, np.array(z), rcond=None)[0]
    res = np.array(z) - X @ bhat
    n, k = X.shape
    xtx = np.linalg.inv(X.T @ X)
    meat = (X * res[:, None] ** 2).T @ X
    v = xtx @ meat @ xtx * n / (n - k)
    se = math.sqrt(v[1, 1])
    h = t_dist.ppf(0.975, n - k) * se
    return {"slope": float(bhat[1]), "ci95": [float(bhat[1] - h), float(bhat[1] + h)], "n_states": n}


def coverage_bands(rows):
    use = [r for r in rows if r["K"] and r["N"] and r["D"] is not None]
    use, _ = fe.drop_singletons(use)
    labs = [band(r["K"] / r["N"]) for r in use]
    cols = [np.array([1.0 if l == b else 0.0 for l in labs]) for _, _, b in BANDS[1:]]
    X = np.column_stack([np.ones(len(use))] + cols + [fe.dummies([r["unit"] for r in use]),
                                                       fe.dummies([r["year"] for r in use])])
    fe.require_full_rank(X)
    codes = np.unique([r["unit"] for r in use], return_inverse=True)[1]
    m = sm.GLM(np.array([float(r["D"]) for r in use]), X, family=sm.families.Poisson(),
               offset=np.log([float(r["K"]) for r in use])).fit(cov_type="cluster", cov_kwds={"groups": codes})
    G = len(set(codes))
    h = t_dist.ppf(0.975, G - 1)
    out = {"reference": BANDS[0][2], "n_by_band": {b: labs.count(b) for _, _, b in BANDS}}
    for i, (_, _, b) in enumerate(BANDS[1:], start=1):
        out[b] = {"yield_ratio": math.exp(m.params[i]),
                  "ci95": [math.exp(m.params[i] - h * m.bse[i]), math.exp(m.params[i] + h * m.bse[i])]}
    return out


def flags_at(o23, P, p_india, prior, m_point=None, s=1.0, n=10000, m_draws=None):
    """Number of verify-screening flags (coverage >= 0.9 and P(O/E < 0.5) >= 0.95) when the pooled prevalence is
    fixed at m_point (or drawn) and the expected share is multiplied by s."""
    flagged = []
    for i, r in enumerate(sorted(o23, key=lambda r: r["unit"])):
        md = np.full(n, m_point) if m_point is not None else m_draws
        e = yardstick.expected_calibrated(P[r["unit"]], p_india, md) * s
        q = yardstick.oe_posterior(r["D"], r["K"], e, prior, SEED + 7000 + i)
        if r["C1"] >= 0.9 and q["p_below_half"] >= 0.95:
            flagged.append(r["unit"])
    return flagged


def tipping_m(r, P, p_india, prior, grid=np.arange(0.05, 0.401, 0.005)):
    """Smallest pooled prevalence m (on a grid) at which the State is flagged for verification."""
    for m in grid:
        e = yardstick.expected_calibrated(P[r["unit"]], p_india, np.full(4000, m))
        if yardstick.oe_posterior(r["D"], r["K"], e, prior, SEED)["p_below_half"] >= 0.95:
            return float(round(m, 3))
    return None


def permutation_reference(n_units: int, observed_moved: int, n_sim: int = 20000, seed: int = SEED):
    rng = np.random.default_rng(seed)
    base = np.arange(n_units)
    moved, rho = [], []
    for _ in range(n_sim):
        p = rng.permutation(n_units)
        moved.append(int(np.sum(np.abs(p - base) >= 5)))
        rho.append(float(np.corrcoef(base, p)[0, 1]))
    moved, rho = np.array(moved), np.array(rho)
    return {"expected_moved_5plus": float(moved.mean()), "moved_95": [float(np.percentile(moved, 2.5)),
                                                                        float(np.percentile(moved, 97.5))],
            "p_le_observed": float(np.mean(moved <= observed_moved)),
            "spearman_null_95": [float(np.percentile(rho, 2.5)), float(np.percentile(rho, 97.5))]}


def main() -> int:
    run_v4.check_plan()
    dm = run_v4.load_dm()
    dmr, hvr = run_v4.dm_rows(dm), run_v4.hiv_rows()
    P = run_v4.prevalence()
    lit = external.literature_inputs()
    res: dict = {"label": "post hoc (exploratory); not part of the fingerprinted plan"}
    res["coverage_split"] = coverage_split(dmr)
    f = validity.p1([r for r in dmr if r["year"] != 2018], n_boot=0)
    res["p1_without_2018"] = {"beta": f["beta"], "ci95": f["ci95"]}
    res["long_difference_2019_2023"] = long_difference(dmr)
    h = validity.p1([r for r in hvr if r["year"] in (2018, 2019, 2021)], n_boot=0)
    res["hiv_2018_2021"] = {"beta": h["beta"], "ci95": h["ci95"]}
    res["coverage_bands"] = coverage_bands(dmr)

    use, _ = validity.usable(dmr)
    yr = [r for r in use if r["year"] == 2023]
    prior = shrink.beta_binomial(np.array([r["D"] for r in yr], float), np.array([r["K"] for r in yr], float))
    n23 = {u: dm[(u, 2023)]["notified"] for u in crosswalk.UNITS}
    p_india = sum(P[u] * n23[u] for u in crosswalk.UNITS) / sum(n23.values())
    o23 = [{**r, "C1": r["K"] / r["N"]} for r in yr]
    m_d = yardstick.prior_draws(*(lit["tbdm_prev_india"][k] for k in ("value", "lo", "hi")), 10000, SEED + 1)
    res["flags_main_check"] = flags_at(o23, P, p_india, prior, m_draws=m_d)
    res["flags_by_m"] = {f"{m:.2f}": flags_at(o23, P, p_india, prior, m_point=m) for m in M_GRID}
    s = run_v4_sensitivity()
    res["flags_test_sensitivity"] = {"s": s, "flagged": flags_at(o23, P, p_india, prior, s=s, m_draws=m_d)}
    res["tipping_m"] = {r["unit"]: tipping_m(r, P, p_india, prior) for r in o23
                        if r["unit"] in res["flags_main_check"]}

    import csv
    with open(ROOT / "outputs" / "v4" / "oe.csv", encoding="utf-8") as fh:
        oe = [r for r in csv.DictReader(fh) if r["year"] == "2023"]
    shifts = [abs(float(r["y"]) / float(r["e_cal_median"]) - float(r["oe_cal_median"])) for r in oe]
    res["pooling_max_shift"] = max(shifts)
    rr = json.loads((ROOT / "outputs" / "v4" / "results_v4.json").read_text(encoding="utf-8"))["rank_reversal_2023"]
    res["rank_permutation"] = permutation_reference(33, rr["n_moved_5plus"])

    p3r = run_v4.p3_rows(dm, hvr, external.load_deaths())
    p3 = deaths.p3(p3r, run_v4.P3_ADJUST)
    rng_ = []
    for u in crosswalk.UNITS:
        v = [r["linked_share"] for r in p3r if r["unit"] == u and r["linked_share"] is not None]
        if len(v) >= 2:
            rng_.append(100 * (max(v) - min(v)))
    res["p3_per_point"] = {"beta_per_1pt": p3["beta"] / 10, "ci95_per_1pt": [c / 10 for c in p3["ci95"]],
                           "linked_share_pct_range": [100 * min(r["linked_share"] for r in p3r if r["linked_share"]),
                                                      100 * max(r["linked_share"] for r in p3r if r["linked_share"])],
                           "median_within_state_range_pts": float(np.median(rng_))}
    OUT.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(res, indent=1)[:4000])
    return 0


def run_v4_sensitivity() -> float:
    """Sensitivity of random blood glucose for diabetes in people with TB (docs/inputs_v4.md), if recorded."""
    lit = external.literature_inputs()
    return float(lit["rbg_sensitivity"]["value"]) if "rbg_sensitivity" in lit else 1.0


if __name__ == "__main__":
    raise SystemExit(main())
