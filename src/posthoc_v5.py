"""Post hoc analyses added for the v5 manuscript (after the planned v4 analysis, docs/analysis_plan_v4.md). Each is
exploratory, uses only the saved v4 outputs, and is labelled post hoc wherever it is reported.

Run from the repository root:  python -I src/posthoc_v5.py   ->  outputs/v4/posthoc_v5.json

1. Care cascade of expected cases, 2023. For each State: notified N = K / C1; expected people with diabetes among
   all notified = N x e; among those with known status = K x e; recorded = D; started = C3 x D. Three losses:
   unscreened (N e - K e), yield (K e - D, floored at 0) and linkage (D - C3 D). The largest loss names the step a
   State would fix first. Run with e at the median and at the 95% limits of the expected share.
2. Concentration of the v4 scenario gains (paf_projections_2023.csv): share of the national extra recorded and extra
   started held by the top 5 and top 10 States, and the number of States that hold half and 80% of each.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "v4"
LOSSES = ("unscreened", "yield", "linkage")


def cascade_row(r: dict) -> dict:
    K, D, C1, C3, e = (float(r[k]) for k in ("K", "D", "C1", "C3", "e"))
    N = K / C1
    exp_all, exp_known, started = N * e, K * e, C3 * D
    loss = {"unscreened": exp_all - exp_known, "yield": max(0.0, exp_known - D), "linkage": D - started}
    big = max(LOSSES, key=lambda k: loss[k])
    return {"unit": r["unit"], "notified": N, "expected_all": exp_all, "expected_known": exp_known,
            "recorded": D, "started": started, **{f"loss_{k}": v for k, v in loss.items()},
            "largest_loss": big if loss[big] > 0 else "none"}


def concentration(vals: dict[str, float], k: int) -> dict:
    top = sorted(vals, key=lambda u: -vals[u])[:k]
    return {"top": top, "share": sum(vals[u] for u in top) / sum(vals.values())}


def states_for_share(vals: dict[str, float], q: float) -> int:
    tot, run = sum(vals.values()), 0.0
    for i, v in enumerate(sorted(vals.values(), reverse=True), 1):
        run += v
        if run >= q * tot - 1e-9:
            return i
    return len(vals)


def _national(rows: list[dict]) -> dict:
    keys = ("notified", "expected_all", "expected_known", "recorded", "started",
            "loss_unscreened", "loss_yield", "loss_linkage")
    nat = {k: sum(r[k] for r in rows) for k in keys}
    nat["share_recorded_of_expected"] = nat["recorded"] / nat["expected_all"]
    nat["share_started_of_expected"] = nat["started"] / nat["expected_all"]
    tot_loss = nat["loss_unscreened"] + nat["loss_yield"] + nat["loss_linkage"]
    nat.update({f"share_{k}": nat[f"loss_{k}"] / tot_loss for k in LOSSES})
    nat["states_by_largest_loss"] = {k: sorted(r["unit"] for r in rows if r["largest_loss"] == k)
                                     for k in (*LOSSES, "none")}
    nat["n_by_largest_loss"] = {k: len(v) for k, v in nat["states_by_largest_loss"].items()}
    return nat


def main() -> dict:
    with open(OUT / "oe.csv", encoding="utf-8") as fh:
        oe = [r for r in csv.DictReader(fh) if r["year"] == "2023" and r["C1"] and r["K"]]
    res = {"label": "post hoc (v5 manuscript); exploratory", "n_states": len(oe), "cascade": {}}
    for tag, col in (("median", "e_cal_median"), ("lo", "e_cal_lo"), ("hi", "e_cal_hi")):
        rows = [cascade_row({**r, "e": r[col]}) for r in oe]
        res["cascade"][tag] = _national(rows)
        if tag == "median":
            res["cascade_by_state"] = rows
    with open(OUT / "paf_projections_2023.csv", encoding="utf-8") as fh:
        pj = list(csv.DictReader(fh))
    for col in ("extra_recorded", "extra_started"):
        vals = {r["unit"]: float(r[col]) for r in pj if r[col] not in ("", None)}
        res[col] = {"total": sum(vals.values()),
                    "top5": concentration(vals, 5), "top10": concentration(vals, 10),
                    "states_for_half": states_for_share(vals, 0.5), "states_for_80": states_for_share(vals, 0.8)}
    (OUT / "posthoc_v5.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    r = main()
    c = r["cascade"]["median"]
    print(json.dumps({k: v for k, v in c.items() if k != "states_by_largest_loss"}, indent=1))
    for col in ("extra_recorded", "extra_started"):
        print(col, round(r[col]["total"]), r[col]["top5"], r[col]["states_for_half"], r[col]["states_for_80"])
    for t in ("lo", "hi"):
        print(t, round(r["cascade"][t]["expected_all"]), round(r["cascade"][t]["loss_yield"]),
              r["cascade"][t]["n_by_largest_loss"])
