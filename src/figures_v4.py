"""Figures for the v4 analysis (black and white; shapes, not colour). Reads outputs/v4.

Run from the repository root:  python -I src/figures_v4.py
Writes outputs/v4/figures/Figure_{1,2,3}.tif (600 dpi, LZW) and .png.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from src.dmgap import dag  # noqa: E402

V4 = ROOT / "outputs" / "v4"
FIG = V4 / "figures"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "svg.hashsalt": "v4",
                     "pdf.fonttype": 42})

LABEL = {"urban": "Urbanisation", "dm_prev": "Diabetes\nprevalence", "prog_quality": "Programme\nquality",
         "screening_real": "Screening\ndone", "screening_recorded": "Screening\nrecorded",
         "identified": "Diabetes\nidentified", "linkage": "Linked to\ntreatment", "deaths": "TB deaths",
         "deaths_dr": "Deaths, drug-\nresistant TB", "hiv": "HIV", "recording": "Death\nrecording"}
POS = {"urban": (0.6, 2.6), "dm_prev": (2.3, 4.6), "prog_quality": (2.3, 1.2), "screening_real": (3.9, 3.4),
       "screening_recorded": (4.1, 0.4), "identified": (5.6, 4.6), "linkage": (7.2, 4.6), "deaths": (8.9, 3.0),
       "deaths_dr": (8.9, 0.9), "hiv": (7.6, 0.2), "recording": (5.8, 0.5)}


def _save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    meta = {"Software": None}
    fig.savefig(FIG / f"{name}.png", dpi=300, metadata=meta)
    fig.savefig(FIG / f"{name}.tif", dpi=600, pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)


def figure_dag():
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    ax.set_xlim(-0.2, 9.9)
    ax.set_ylim(-0.4, 5.3)
    ax.axis("off")
    box = {}
    for n, (x, y) in POS.items():
        ls = "--" if n not in dag.OBSERVED else "-"
        lw = 1.6 if n in ("linkage", "deaths", "screening_recorded", "identified") else 0.8
        box[n] = ax.text(x, y, LABEL[n], ha="center", va="center", fontsize=7, zorder=3,
                         bbox={"boxstyle": "round,pad=0.35", "fc": "white", "ec": "black", "ls": ls, "lw": lw})
    fig.canvas.draw()
    inv = ax.transData.inverted()
    half = {}
    for n, t in box.items():
        (x0, y0), (x1, y1) = inv.transform(t.get_bbox_patch().get_window_extent())
        half[n] = ((x1 - x0) / 2 + 0.04, (y1 - y0) / 2 + 0.06)
    for a, b in dag.EDGES:
        (xa, ya), (xb, yb) = POS[a], POS[b]
        dx, dy = xb - xa, yb - ya

        def frac(n):
            hx, hy = half[n]
            return min(hx / abs(dx) if dx else float("inf"), hy / abs(dy) if dy else float("inf"))

        ta, tb = frac(a), 1 - frac(b)
        bold = (a, b) == ("linkage", "deaths")
        ax.annotate("", xy=(xa + tb * dx, ya + tb * dy), xytext=(xa + ta * dx, ya + ta * dy), zorder=2,
                    arrowprops={"arrowstyle": "-|>", "lw": 1.6 if bold else 0.7, "color": "black",
                                "mutation_scale": 9, "shrinkA": 0, "shrinkB": 0})
    _save(fig, "Figure_1")


def figure_elasticities(res):
    rows = [("Diabetes, main", res["P1"]["beta"], res["P1"]["ci95"], "o", "black"),
            ("Diabetes, without 2021", res["sensitivity"]["P1_no2021"]["beta"],
             [res["sensitivity"]["P1_no2021"]["lo"], res["sensitivity"]["P1_no2021"]["hi"]], "o", "white"),
            ("Diabetes, adjusted for notifications", res["sensitivity"]["P1_logN"]["beta"],
             [res["sensitivity"]["P1_logN"]["lo"], res["sensitivity"]["P1_logN"]["hi"]], "o", "white"),
            ("HIV (control), main", res["P1_hiv"]["beta"], res["P1_hiv"]["ci95"], "s", "black")]
    fig, ax = plt.subplots(figsize=(5.2, 2.4))
    for i, (lab, b, (lo, hi), mk, fc) in enumerate(rows):
        y = len(rows) - i
        ax.plot([lo, hi], [y, y], color="black", lw=1)
        ax.plot([b], [y], marker=mk, mfc=fc, mec="black", ms=6, ls="none")
    ax.axvline(1.0, color="black", lw=0.8)
    for key, ls, txt, ha, dxt in (("pooled_floor_1", "--", "bound (floor p)", "right", -0.03),
                                  ("pooled_floor_0.5", ":", "bound (floor 0.5p)", "right", -0.03)):
        sb = res["selection_bound"][key]
        ax.axvline(sb, color="black", lw=0.8, ls=ls)
        ax.text(sb + dxt, len(rows) + 0.55, txt, ha=ha, va="bottom", fontsize=6)
    ax.text(1.03, len(rows) + 0.55, "1:1", ha="left", va="bottom", fontsize=6)
    ax.set_xlim(-0.05, max(2.0, res["selection_bound"]["pooled_floor_1"] + 0.2))
    ax.set_yticks(range(len(rows), 0, -1), [r[0] for r in rows])
    ax.set_ylim(0.4, len(rows) + 1.3)
    ax.set_xlabel("Elasticity of recorded cases to recorded tests (95% CI)")
    fig.tight_layout()
    _save(fig, "Figure_2")


def figure_oe():
    with open(V4 / "oe.csv", encoding="utf-8") as f:
        oe = [r for r in csv.DictReader(f) if r["year"] == "2023"]
    with open(V4 / "action_flags_2023.csv", encoding="utf-8") as f:
        flags = {r["unit"]: r["flags"] for r in csv.DictReader(f)}
    oe.sort(key=lambda r: float(r["oe_cal_median"]))
    fig, ax = plt.subplots(figsize=(5.2, 6.4))
    for i, r in enumerate(oe):
        lo, hi, m = float(r["oe_cal_lo"]), float(r["oe_cal_hi"]), float(r["oe_cal_median"])
        verify = "verify_screening" in flags[r["unit"]]
        ax.plot([lo, hi], [i, i], color="black", lw=0.8)
        ax.plot([m], [i], marker="^" if verify else "o", mfc="black" if verify else "white", mec="black",
                ms=5, ls="none")
    ax.axvline(1.0, color="black", lw=0.8)
    ax.axvline(0.5, color="black", lw=0.8, ls="--")
    ax.set_yticks(range(len(oe)), [r["unit"] for r in oe], fontsize=6.5)
    ax.set_xlabel("Recorded / expected share with diabetes, 2023 (95% interval)")
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], marker="^", mfc="black", mec="black", ls="none", ms=5,
                              label="Verify screening (coverage ≥ 90%,\nP(ratio < 0.5) ≥ 0.95)"),
                       Line2D([], [], marker="o", mfc="white", mec="black", ls="none", ms=5, label="Other States")],
              loc="lower right", fontsize=6.5, frameon=True)
    ax.set_xscale("log")
    ax.set_xticks([0.1, 0.2, 0.5, 1, 2], ["0.1", "0.2", "0.5", "1", "2"])
    fig.tight_layout()
    _save(fig, "Figure_3")


def main() -> int:
    res = json.loads((V4 / "results_v4.json").read_text(encoding="utf-8"))
    figure_dag()
    figure_elasticities(res)
    figure_oe()
    print("wrote", FIG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
