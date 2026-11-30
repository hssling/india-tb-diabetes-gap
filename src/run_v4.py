"""The v4 analysis (docs/analysis_plan_v4.md, approved and fingerprinted 30 Nov 2026).

Run from the repository root:  python -I src/run_v4.py  [--out DIR] [--fast]

Refuses to run unless the plan matches docs/analysis_plan_v4.sha256. Writes outputs/v4/*.csv and
outputs/v4/results_v4.json; reruns with the same inputs give byte-identical files. --fast uses
fewer bootstrap and prior draws (for tests only; never for reported results).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from tbprio import shrink  # noqa: E402

from src.dmgap import deaths, external, fe, pca, policy, robust, validity, yardstick  # noqa: E402
from src.extract import crosswalk, itr_hiv  # noqa: E402

PLAN = ROOT / "docs" / "analysis_plan_v4.md"
PLAN_SHA = ROOT / "docs" / "analysis_plan_v4.sha256"
DM_PANEL = ROOT / "data" / "extracted" / "dm_panel.csv"
PREV = ROOT / "outputs" / "reference_prevalence.csv"
OUT = ROOT / "outputs" / "v4"

SEED = 20261130
FULL = {"n_boot": 9999, "n_pairs": 1999, "n_draws": 10000}
FAST = {"n_boot": 199, "n_pairs": 49, "n_draws": 2000}
YEARS = (2018, 2019, 2021, 2022, 2023)
P3_COHORTS = (2018, 2021, 2022)
MAIN_YEAR = 2023
P3_ADJUST = ["identified", "prog_quality"]
PLAUSIBLE = deaths.plausible_log_effect(1.89)


def sha_lf(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check_plan(plan: Path = PLAN, sha_file: Path = PLAN_SHA) -> str:
    rec = sha_file.read_text(encoding="utf-8").split()[0]
    got = sha_lf(plan)
    if got != rec:
        raise SystemExit(f"analysis plan changed: {got} != recorded {rec}; log a deviation first")
    return got


# ---- data ---------------------------------------------------------------------------------

def load_dm() -> dict[tuple[str, int], dict]:
    out: dict[tuple[str, int], dict] = {}
    with open(DM_PANEL, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            k = (r["unit"], int(r["year"]))
            v = None if r["value"] == "" else int(r["value"])
            out.setdefault(k, {"unit": r["unit"], "year": int(r["year"])})[r["measure"]] = v
    return out


def dm_rows(dm) -> list[dict]:
    return [{"unit": u, "year": y, "K": dm[(u, y)]["known_status"], "D": dm[(u, y)]["diabetic"],
             "N": dm[(u, y)]["notified"], "I": dm[(u, y)]["initiated"]}
            for u in crosswalk.UNITS for y in YEARS]


def hiv_rows() -> list[dict]:
    rows = itr_hiv.load()
    itr_hiv.require_units(rows, crosswalk.UNITS, YEARS)
    by = {(r["unit"], r["year"], r["measure"]): r for r in rows}
    out = []
    for u in crosswalk.UNITS:
        for y in YEARS:
            pos = by[(u, y, "hiv_positive")]
            out.append({"unit": u, "year": y, "K": by[(u, y, "hiv_known")]["value"], "D": pos["value"],
                        "exclude": "co-infected > known status" if "positive_gt_known" in pos["flag"] else ""})
    return out


def prevalence() -> dict[str, float]:
    with open(PREV, encoding="utf-8", newline="") as f:
        return {r["unit"]: float(r["p_sex_weighted"]) for r in csv.DictReader(f)}


def _ratio(a, b):
    return None if a is None or not b else a / b


# tbprio steps: S1 is achievement against target; S2-S6 are loss rates (not tested for rifampicin,
# died, lost to follow-up, drug-resistant treatment not successful, HIV status not known).
LOSS_STEPS = ("S2", "S3", "S4", "S5", "S6")


def performance(step: str, rate: float | None) -> float | None:
    """Orient a programme step so that higher is better."""
    if rate is None:
        return None
    return 1.0 - rate if step in LOSS_STEPS else rate


def p3_rows(dm, hiv, dth) -> list[dict]:
    hk = {(r["unit"], r["year"]): r["K"] for r in hiv}
    d = {(r["unit"], r["cohort"]): r for r in dth}
    out = []
    for u in crosswalk.UNITS:
        for c in P3_COHORTS:
            m, x = dm[(u, c)], d[(u, c)]
            out.append({"unit": u, "cohort": c, "notified": x["notified"], "prog_died": x["prog_died"],
                        "prog_died_dr": x["prog_died_dr"],
                        "linked_share": _ratio(m["initiated"], x["notified"]),
                        "identified_share": _ratio(m["diabetic"], x["notified"]),
                        "hiv_test_cov": _ratio(hk[(u, c)], x["notified"]),
                        "ltfu_rate": _ratio(x["ltfu"], x["notified"])})
    ok = [r for r in out if r["hiv_test_cov"] is not None and r["ltfu_rate"] is not None]
    pc = pca.fit(np.array([[r["hiv_test_cov"], r["ltfu_rate"]] for r in ok]), ["hiv_test_cov", "ltfu_rate"])
    for r, s in zip(ok, pc["scores"][:, 0]):
        r["quality_pc1"] = float(s)
    for r in out:
        r.setdefault("quality_pc1", None)
    return out


# ---- analysis -----------------------------------------------------------------------------

def _p1_spec(rows, years, model, log_n, holm_scale, n_boot):
    """One P1 specification. Labels follow the plan's rule: the p-value is scaled by the main
    test's Holm factor; the OLS variant uses the restricted wild cluster bootstrap p."""
    use = [r for r in rows if r["year"] in years]
    f = validity.p1(use, n_boot=n_boot if model == "ols" else 0, with_log_n=log_n, seed=SEED)
    if model == "poisson":
        b, (lo, hi), p = f["beta"], f["ci95"], f["p_one_sided"]
    else:
        b, (lo, hi), p = f["ols_beta"], f["ols_ci95"], f["ols_wcr_p_one_sided"]
    pa = holm_scale(p)
    return {"spec": f"years={'all' if len(years) == 5 else 'no2021'};model={model};logN={log_n}",
            "beta": b, "lo": lo, "hi": hi, "p": p, "p_holm_scaled": pa,
            "label": validity.label(pa, lo, hi, 1.0, "less")}


def _p3_spec(rows, cohorts, adjust_name, holm_scale):
    adj = {"dag": P3_ADJUST, "pc1": ["identified", "prog_quality_pc1"], "none": []}[adjust_name]
    f = deaths.p3([r for r in rows if r["cohort"] in cohorts], adj)
    if not f["estimable"]:
        return {"spec": f"cohorts={'all' if len(cohorts) == 3 else 'no2018'};adjust={adjust_name}",
                "beta": f["beta"], "lo": f["ci95"][0], "hi": f["ci95"][1], "p": None, "p_holm_scaled": None,
                "label": "not estimable", "underpowered": None}
    pa = holm_scale(f["p_one_sided"])
    return {"spec": f"cohorts={'all' if len(cohorts) == 3 else 'no2018'};adjust={adjust_name}",
            "beta": f["beta"], "lo": f["ci95"][0], "hi": f["ci95"][1], "p": f["p_one_sided"], "p_holm_scaled": pa,
            "label": validity.label(pa, f["ci95"][0], f["ci95"][1], 0.0, "less", plausible=PLAUSIBLE),
            "underpowered": bool(deaths.mde(f["se"], f["df"]) > abs(PLAUSIBLE))}


def _clean(fit: dict) -> dict:
    return {k: v for k, v in fit.items() if k not in ("excluded",)}


def analyse(n_boot: int, n_pairs: int, n_draws: int) -> tuple[dict, dict[str, list[dict]]]:
    dm = load_dm()
    dmr, hvr = dm_rows(dm), hiv_rows()
    dth = external.load_deaths()
    external.require_units(dth, crosswalk.UNITS)
    p3r = p3_rows(dm, hvr, dth)
    P = prevalence()
    lit = external.literature_inputs()
    tables: dict[str, list[dict]] = {}
    res: dict = {}

    # P1, H, P3
    p1 = validity.p1(dmr, n_boot=n_boot, seed=SEED)
    p1h = validity.p1(hvr, n_boot=n_boot, seed=SEED)
    dif = validity.diff_elasticity(dmr, hvr, n_boot=n_pairs, seed=SEED)
    p3 = deaths.p3(p3r, P3_ADJUST)
    nc = deaths.negative_control(p3r, P3_ADJUST)
    p3["mde"] = deaths.mde(p3["se"], p3["df"])
    p3["plausible_effect"] = PLAUSIBLE
    p3["underpowered"] = bool(p3["mde"] > abs(PLAUSIBLE))
    ps = [p1["p_one_sided"], dif["p_one_sided"], p3["p_one_sided"] if p3["estimable"] else 1.0]
    holm = fe.holm(ps)
    res["holm"] = {"tests": ["P1", "H", "P3"], "p_raw": ps, "p_holm": holm}
    p1["label"] = validity.label(holm[0], *p1["ci95"], 1.0, "less")
    dif["label"] = validity.label(holm[1], *dif["ci95"], 0.0, "less")
    p3["label"] = (validity.label(holm[2], *p3["ci95"], 0.0, "less", plausible=PLAUSIBLE)
                   if p3["estimable"] else "not estimable")
    tables["exclusions"] = ([{"analysis": "P1", **e} for e in p1["excluded"]]
                            + [{"analysis": "H", **e} for e in p1h["excluded"]])
    res["P1"], res["P1_hiv"], res["H"], res["P3"], res["P3_negative_control"] = \
        _clean(p1), _clean(p1h), dif, p3, nc

    # sensitivities
    s1 = lambda p: robust.scaled_p(p, ps[0], holm[0])  # noqa: E731
    s3 = lambda p: robust.scaled_p(p, ps[2], holm[2])  # noqa: E731
    curve = [_p1_spec(dmr, yrs, m, ln, s1, n_boot) for yrs in (YEARS, (2018, 2019, 2022, 2023))
             for m in ("poisson", "ols") for ln in (False, True)]
    curve3 = [_p3_spec(p3r, c, a, s3) for c in (P3_COHORTS, (2021, 2022)) for a in ("dag", "pc1", "none")]
    by = {r["spec"]: r for r in curve + curve3}
    res["sensitivity"] = {"P1_no2021": by["years=no2021;model=poisson;logN=False"],
                          "P1_logN": by["years=all;model=poisson;logN=True"],
                          "P3_no2018": by["cohorts=no2018;adjust=dag"],
                          "P3_pc1": by["cohorts=all;adjust=pc1"],
                          "P3_none": by["cohorts=all;adjust=none"]}
    tables["spec_curve"] = [{"test": "P1", **r} for r in curve] + [{"test": "P3", **r} for r in curve3]
    res["spec_agreement"] = {"P1": robust.agreement(curve, p1["beta"], p1["label"], 1.0),
                             "P3": robust.agreement([r for r in curve3 if r["label"] != "not estimable"],
                                                    p3["beta"], p3["label"], 0.0)}
    res["leave_one_out"] = {
        "P1": robust.leave_one_out(lambda rs: validity.p1(rs, n_boot=0)["beta"], dmr),
        "P1_hiv": robust.leave_one_out(lambda rs: validity.p1(rs, n_boot=0)["beta"], hvr),
        "P3": robust.leave_one_out(lambda rs: deaths.p3(rs, P3_ADJUST)["beta"], p3r)}

    # selection bound
    use, _ = validity.usable(dmr)
    res["selection_bound"] = {"pooled_floor_1": validity.selection_bound_pooled(dmr, P, 1.0),
                              "pooled_floor_0.5": validity.selection_bound_pooled(dmr, P, 0.5),
                              "p1_upper": p1["ci95"][1]}
    res["selection_bound"]["below_bound"] = bool(p1["ci95"][1] < res["selection_bound"]["pooled_floor_1"])
    tables["selection_bound_2023"] = [
        {"unit": r["unit"], "y": r["D"] / r["K"], "p_u": P[r["unit"]],
         "bound_floor_1": validity.selection_bound(r["D"] / r["K"], P[r["unit"]], 1.0),
         "bound_floor_0.5": validity.selection_bound(r["D"] / r["K"], P[r["unit"]], 0.5)}
        for r in use if r["year"] == MAIN_YEAR]

    # P2
    m_d = yardstick.prior_draws(*(lit["tbdm_prev_india"][k] for k in ("value", "lo", "hi")), n_draws, SEED + 1)
    rr_d = yardstick.prior_draws(*(lit["rr_tb_given_dm"][k] for k in ("value", "lo", "hi")), n_draws, SEED + 2,
                                 scale="log")
    rrd_d = yardstick.prior_draws(*(lit["rr_death_given_dm"][k] for k in ("value", "lo", "hi")), n_draws,
                                  SEED + 3, scale="log")
    n23 = {u: dm[(u, MAIN_YEAR)]["notified"] for u in crosswalk.UNITS}
    p_india = sum(P[u] * n23[u] for u in crosswalk.UNITS) / sum(n23.values())
    res["p_india"] = p_india
    oe_rows = []
    for y in YEARS:
        yr = [r for r in use if r["year"] == y]
        prior = shrink.beta_binomial(np.array([r["D"] for r in yr], float), np.array([r["K"] for r in yr], float))
        for i, r in enumerate(sorted(yr, key=lambda r: r["unit"])):
            pu = P[r["unit"]]
            ec = yardstick.expected_calibrated(pu, p_india, m_d)
            er = yardstick.expected_rr(pu, rr_d)
            sd = SEED + 100 * y + i
            c = yardstick.oe_posterior(r["D"], r["K"], ec, prior, sd)
            q = yardstick.oe_posterior(r["D"], r["K"], er, prior, sd)
            oe_rows.append({"unit": r["unit"], "year": y, "K": r["K"], "D": r["D"], "y": r["D"] / r["K"],
                            "C1": _ratio(r["K"], r["N"]), "C3": _ratio(r["I"], r["D"]), "p_u": pu,
                            "e_cal_median": float(np.median(ec)), "e_cal_lo": float(np.percentile(ec, 2.5)),
                            "e_cal_hi": float(np.percentile(ec, 97.5)),
                            "oe_cal_median": c["median"], "oe_cal_lo": c["lo"], "oe_cal_hi": c["hi"],
                            "p_below_half_cal": c["p_below_half"], "e_rr_median": float(np.median(er)),
                            "oe_rr_median": q["median"], "oe_rr_lo": q["lo"], "oe_rr_hi": q["hi"],
                            "p_below_half_rr": q["p_below_half"]})
    tables["oe"] = oe_rows
    o23 = [r for r in oe_rows if r["year"] == MAIN_YEAR]
    res["P2_2023"] = {"n_states": len(o23),
                      "median_oe_cal": float(np.median([r["oe_cal_median"] for r in o23])),
                      "median_oe_rr": float(np.median([r["oe_rr_median"] for r in o23])),
                      "n_p_below_half_ge_0.95_cal": sum(r["p_below_half_cal"] >= 0.95 for r in o23),
                      "n_within_band": sum(r["y"] >= r["e_cal_lo"] for r in o23)}
    tables["coverage_band_2023"] = [{"unit": r["unit"], "C1": r["C1"], "y": r["y"], "band_lo": r["e_cal_lo"],
                                     "band_hi": r["e_cal_hi"], "within_band": r["y"] >= r["e_cal_lo"]}
                                    for r in o23]

    # policy
    flags = policy.action_flags([{"unit": r["unit"], "C1": r["C1"], "p_below_half": r["p_below_half_cal"],
                                  "C3": r["C3"]} for r in o23])
    tables["action_flags_2023"] = flags
    res["action_flags_2023"] = {k: sum(k in f["flags"].split(";") for f in flags)
                                for k in ("verify_screening", "extend_screening", "link_to_care", "on_track")}
    rr_ = policy.rank_reversal([{"unit": r["unit"], "C1": r["C1"], "oe": r["oe_cal_median"]} for r in o23])
    tables["rank_reversal_2023"] = rr_["rows"]
    res["rank_reversal_2023"] = {"spearman": rr_["spearman"], "n_moved_5plus": rr_["n_moved"]}
    dth22 = {r["unit"]: r for r in dth if r["cohort"] == 2022}
    paf_rows, tot_n, tot_d = [], np.zeros(n_draws), np.zeros(n_draws)
    for u in crosswalk.UNITS:
        pf = policy.paf(P[u], rr_d)
        an, ad = pf * n23[u], pf * dth22[u]["prog_died"]
        tot_n, tot_d = tot_n + an, tot_d + ad
        paf_rows.append({"unit": u, "paf_median": float(np.median(pf)),
                         "attrib_notified_2023": float(np.median(an)), "attrib_deaths_2022": float(np.median(ad))})
    proj_in = [{"unit": r["unit"], "K": r["K"], "D": r["D"], "I": dm[(r["unit"], MAIN_YEAR)]["initiated"],
                "e_lo": r["e_cal_lo"], "death_rate": _ratio(dth22[r["unit"]]["prog_died"],
                                                            dth22[r["unit"]]["notified"])} for r in o23]
    st, nat = policy.projections(proj_in, rrd_d)
    pr = {r["unit"]: r for r in st}
    for r in paf_rows:
        p = pr.get(r["unit"])
        r.update({"extra_recorded": p["extra_recorded"] if p else None,
                  "extra_started": p["extra_started"] if p else None,
                  "deaths_averted_median": float(np.nanmedian(p["deaths_averted_draws"])) if p else None})
    tables["paf_projections_2023"] = paf_rows
    res["national"] = {"attrib_notified_2023": policy.summarise(tot_n),
                       "attrib_deaths_2022": policy.summarise(tot_d),
                       "extra_recorded": nat["extra_recorded"], "extra_started": nat["extra_started"],
                       "deaths_averted": policy.summarise(nat["deaths_averted_draws"])}

    # PCA (role b): 2023 cross-section
    ind = external.load_indicators()
    step = {(r["unit"], r["step"]): _ratio(r["numerator"], r["denominator"]) for r in ind if r["year"] == MAIN_YEAR}
    names = ["S1", "S2", "S5", "S6", "ltfu_2022", "C1", "y", "C3"]
    mat, units = [], []
    for r in o23:
        v = [performance(s, step.get((r["unit"], s))) for s in ("S1", "S2", "S5", "S6")] + [
            _ratio(dth22[r["unit"]]["ltfu"], dth22[r["unit"]]["notified"]), r["C1"], r["y"], r["C3"]]
        if all(x is not None for x in v):
            mat.append(v)
            units.append(r["unit"])
    pc = pca.fit(np.array(mat), names)
    res["pca_2023"] = {"n_units": len(units), "names": names, "explained": pc["explained"][:2].tolist(),
                       "pc1": pc["loadings"][0].tolist(), "pc2": pc["loadings"][1].tolist()}
    return res, tables


# ---- output -------------------------------------------------------------------------------

def _fmt(v):
    if isinstance(v, (bool, np.bool_)):
        return str(bool(v))
    if isinstance(v, (float, np.floating)):
        return "" if math.isnan(v) else repr(float(v))
    if isinstance(v, (list, tuple, np.ndarray)):
        return json.dumps([_jsonable(x) for x in v])
    return "" if v is None else str(v)


def _jsonable(v):
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, np.ndarray):
        return [_jsonable(x) for x in v.tolist()]
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return None if math.isnan(float(v)) else float(v)
    return v


def write(res: dict, tables: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        rows = [{k: v for k, v in r.items() if not k.endswith("_draws")} for r in rows]
        cols = list(dict.fromkeys(k for r in rows for k in r))
        with open(out / f"{name}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(cols)
            for r in rows:
                w.writerow([_fmt(r.get(c)) for c in cols])
    (out / "results_v4.json").write_text(json.dumps(_jsonable(res), indent=1, sort_keys=True) + "\n",
                                         encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--fast", action="store_true")
    a = ap.parse_args(argv)
    plan_sha = check_plan()
    k = FAST if a.fast else FULL
    res, tables = analyse(**k)
    res["plan_sha256"] = plan_sha
    res["settings"] = {**k, "seed": SEED, "fast": a.fast}
    res["inputs_sha256"] = {p: sha_lf(ROOT / p) for p in (
        "data/extracted/dm_panel.csv", "data/extracted/hiv_panel.csv", "outputs/reference_prevalence.csv",
        "data/external/death_panel_same.csv", "data/external/priority_state_panel.csv",
        "data/external/literature_inputs.csv")}
    write(res, tables, a.out)
    print("wrote", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
