"""Task 3 (v4 plan): published inputs, each verified against its source."""
from src.dmgap import external

REQUIRED = ("rr_tb_given_dm", "tbdm_prev_india", "rr_death_given_dm")


def test_inputs_complete():
    inp = external.literature_inputs()
    for k in REQUIRED:
        r = inp[k]
        assert r["lo"] < r["value"] < r["hi"], k
        assert r["doi"].startswith("10.") and r["verified_on"], k


def test_expected_values():
    inp = external.literature_inputs()
    assert (inp["rr_tb_given_dm"]["value"], inp["rr_tb_given_dm"]["lo"], inp["rr_tb_given_dm"]["hi"]) == (3.11, 2.27, 4.26)
    assert (inp["rr_death_given_dm"]["value"], inp["rr_death_given_dm"]["lo"], inp["rr_death_given_dm"]["hi"]) == (1.89, 1.52, 2.36)
    assert (inp["tbdm_prev_india"]["value"], inp["tbdm_prev_india"]["lo"], inp["tbdm_prev_india"]["hi"]) == (0.20, 0.15, 0.27)
