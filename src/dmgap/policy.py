"""Policy outputs of the v4 analysis (plan sections 6): action flags, rank reversal,
attributable burden and projections. All descriptive; projections are scenarios."""
from __future__ import annotations

import numpy as np
from scipy.stats import spearmanr

VERIFY_COVERAGE, VERIFY_PROB, LINK_TARGET_FLAG, LINK_TARGET = 0.90, 0.95, 0.80, 0.90


def action_flags(rows: list[dict]) -> list[dict]:
    """rows: unit, C1 (coverage), p_below_half (P(O/E < 0.5), calibrated), C3 (I/D)."""
    out = []
    for r in rows:
        f = []
        if r["C1"] is not None and r["C1"] >= VERIFY_COVERAGE and r["p_below_half"] is not None \
                and r["p_below_half"] >= VERIFY_PROB:
            f.append("verify_screening")
        if r["C1"] is not None and r["C1"] < VERIFY_COVERAGE:
            f.append("extend_screening")
        if r["C3"] is not None and r["C3"] < LINK_TARGET_FLAG:
            f.append("link_to_care")
        out.append({**r, "flags": ";".join(f) if f else "on_track"})
    return out


def rank_reversal(rows: list[dict], moved: int = 5) -> dict:
    """rows: unit, C1, oe (median O/E). Rank 1 = best."""
    use = [r for r in rows if r["C1"] is not None and r["oe"] is not None]
    checked = {r["unit"]: r["C1"] * min(1.0, r["oe"]) for r in use}

    def ranks(key):
        order = sorted(use, key=lambda r: (-key(r), r["unit"]))
        return {r["unit"]: i + 1 for i, r in enumerate(order)}

    rr, rc = ranks(lambda r: r["C1"]), ranks(lambda r: checked[r["unit"]])
    out = [{"unit": r["unit"], "C1": r["C1"], "checked": checked[r["unit"]],
            "rank_reported": rr[r["unit"]], "rank_checked": rc[r["unit"]],
            "moved": rc[r["unit"]] - rr[r["unit"]]} for r in use]
    rho = float(spearmanr([rr[u["unit"]] for u in use], [rc[u["unit"]] for u in use])[0]) \
        if len(use) > 2 else float("nan")
    return {"rows": sorted(out, key=lambda x: x["rank_reported"]), "spearman": rho,
            "n_moved": sum(abs(x["moved"]) >= moved for x in out)}


def paf(p_u: float, rr_draws: np.ndarray) -> np.ndarray:
    rr = np.asarray(rr_draws, float)
    return p_u * (rr - 1) / (1 + p_u * (rr - 1))


def projections(rows: list[dict], rr_death_draws: np.ndarray) -> tuple[list[dict], dict]:
    """rows: unit, K, D, I, e_lo (lower limit of the expected-yield band), death_rate (cohort).
    (a) extra recorded = max(0, e_lo K - D); (b) extra started = max(0, 0.9 D - I);
    (c) deaths averted = (b) x death_rate x (RR_death - 1) x 0.5, per draw."""
    rr = np.asarray(rr_death_draws, float)
    st, tot = [], np.zeros_like(rr)
    ta = tb = 0.0
    for r in rows:
        a = max(0.0, r["e_lo"] * r["K"] - r["D"]) if None not in (r["e_lo"], r["K"], r["D"]) else None
        b = max(0.0, LINK_TARGET * r["D"] - r["I"]) if None not in (r["D"], r["I"]) else None
        c = (b * r["death_rate"] * (rr - 1) * 0.5) if b is not None and r["death_rate"] is not None \
            else np.full_like(rr, np.nan)
        st.append({"unit": r["unit"], "extra_recorded": a, "extra_started": b, "deaths_averted_draws": c})
        ta += a or 0.0
        tb += b or 0.0
        tot = tot + np.nan_to_num(c)
    return st, {"extra_recorded": ta, "extra_started": tb, "deaths_averted_draws": tot}


def summarise(draws: np.ndarray) -> dict:
    d = np.asarray(draws, float)
    return {"median": float(np.median(d)), "lo": float(np.percentile(d, 2.5)),
            "hi": float(np.percentile(d, 97.5))}
