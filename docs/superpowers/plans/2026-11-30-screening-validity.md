# Screening-validity analysis (v4) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Test whether India's recorded diabetes screening of TB patients behaves like real screening (P1, HIV positive control), describe the shortfall against an external yardstick (P2), and test whether linkage to diabetes care tracks TB deaths (P3), producing a State action matrix.

**Architecture:** New modules in the existing `dmgap` package and one new extractor; the v1–v3 extraction and outputs are reused unchanged. A separate entry point `src/run_v4.py` refuses to run unless `docs/analysis_plan_v4.md` matches its recorded SHA-256, and writes `outputs/v4/`. Fixed-effects Poisson models follow `tb_death_recording` v1.0.0 (`src/tbdeath/p2.py`, `stats.py`; MIT, same author), ported with attribution.

**Tech Stack:** Python 3.14, numpy 2.3.5, scipy 1.16.3, statsmodels (add the version installed in tb_death_recording to pyproject), PyMuPDF (as already used), pytest; matplotlib for figures.

**Spec:** `docs/superpowers/specs/2026-11-30-screening-validity-design.md` (approved 30 Nov 2026).

## Global Constraints

- Years: diabetes data years 2018, 2019, 2021, 2022, 2023; P3 years 2018, 2021, 2022 (death cohort notified in t paired with diabetes data year t).
- Units: the v3 analysable units mapped to the death panel's 35 units (DNH–DD and Ladakh–J&K merged as in both repos); P1, HIV and P3 use the same unit set; referral hubs stay in.
- Every extracted table passes: State sum = printed India value (or a recorded gap), positive ≤ tested ≤ notified, every unit present. A missing unit raises; it is never skipped.
- No P1, HIV or P3 estimate, and no P2 ratio from the calibrated yardstick, is computed before the author approves `docs/analysis_plan_v4.md` and its SHA-256 is committed (Task 5 is a hard stop).
- Labels: "supported", "not supported", "inconclusive", one-sided α = 0.05, Holm across P1, HIV difference and P3. P2 is descriptive.
- Action-matrix rule: "verify screening" when coverage ≥ 0.90 and posterior P(O/E < 0.5) ≥ 0.95 (calibrated yardstick).
- Literature values are used only after verification against the source; mismatches are reported, never corrected silently.
- Seeds: `SEED = 20261130`; `N_BOOT = 9999`; `N_DRAWS = 10000`. Reruns are byte-identical.
- No manuscript text in the repo. v1–v3 outputs and frozen manuscript folders are untouched; all existing tests keep passing.
- Run Python as `python -I`; never run project scripts with `--help`.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. A unit-year with screened count K = 0 or missing: excluded from P1 with a logged reason (log K undefined); D = 0 with K > 0 is kept. Test in Task 6.
2. A unit present in one source but not another after the crosswalk (the "Lakshwadeep" failure): raises with the unit name. Tests in Tasks 1 and 2.
3. A State with one usable year contributes nothing under State fixed effects: excluded explicitly and counted in the output, not silently. Test in Task 6.
4. Recorded yield y = 0 in the selection bound (p_u / y): bound undefined and flagged, no division error. Test in Task 6.
5. Printed HIV-positive count above the tested count (print error): flagged in the checks and excluded from P1-HIV, not clipped. Test in Task 1.

---

### Task 1: Extract HIV tested and HIV-positive counts

**Files:**
- Create: `src/extract/itr_hiv.py`, `data/extracted/hiv_panel.csv`, `data/extracted/hiv_total_checks.csv`
- Test: `tests/test_extract_hiv.py`

**Interfaces:**
- Consumes: `src/extract/annex.py` cell reading and `itr_dm.py` conventions (`TableSpec`, `Field`, `YEAR_OF`, crosswalk); table locations from `tb_priority_tool/src/extract/itr_state.py` (`ITR2019_A1.2`, `ITR2020_A2.1`, `TBAR2022_A2.1`, `ITR2023_A2.1`, `ITR2024_A2.1`, column `hiv_known`) plus the adjacent HIV-positive column.
- Produces: `hiv_panel.csv` with columns `unit,year,measure,value,source_file,pdf_page,table_id,flag`, measures `hiv_known`, `hiv_positive`; `itr_hiv.load() -> list[dict]`.

- [ ] **Step 1: Write failing tests**: `test_hiv_india_totals_match_print` (2018 India `hiv_known` = 1,438,912 as printed in ITR 2019 A1.2; State sum within the recorded gap), `test_hiv_every_unit_every_year` (all crosswalk units × 5 years present; a missing unit raises `KeyError` naming it), `test_positive_above_known_is_flagged` (synthetic row positive 12 > known 10 → flag `positive_gt_known`, value kept).
- [ ] **Step 2: Run** `python -I -m pytest tests/test_extract_hiv.py -v`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** `read_all()`, `total_checks()`, `write_all()` in `itr_hiv.py`, reading by cell position as `itr_dm.py` does. Record any India-row difference in a `RECORDED_GAPS` dict with the page.
- [ ] **Step 4: Run** the tests and `python -I src/extract/itr_hiv.py`. Expected: PASS; `hiv_total_checks.csv` all `ok` or recorded.
- [ ] **Step 5: Commit** `feat: extract TB-HIV tested and positive counts by State`.

### Task 2: External inputs: death panel and programme indicators

**Files:**
- Create: `src/dmgap/external.py`, `data/external/death_panel_same.csv`, `data/external/priority_state_panel.csv`
- Modify: `data/source_manifest.csv` (add both with source repo, version and SHA-256)
- Test: `tests/test_external.py`

**Interfaces:**
- Produces: `external.load_deaths() -> list[dict]` (unit, cohort, notified, prog_died, prog_died_ds, prog_died_dr, ltfu); `external.load_indicators() -> list[dict]` (unit, year, step, numerator, denominator); `external.units_common() -> list[str]`.

- [ ] **Step 1: Failing tests**: `test_copies_match_manifest_hash`; `test_death_units_cover_dm_units` (every v3 analysable unit maps to a death-panel unit; a missing one raises naming it); `test_years_aligned` (cohorts 2018, 2021, 2022 present for every unit).
- [ ] **Step 2: Run**; expected FAIL.
- [ ] **Step 3: Implement** by copying `tb_death_recording/data/panel_same.csv` (v1.0.0) and `tb_priority_tool/data/extracted/state_panel.csv` (v1.0.1) byte-for-byte, recording SHA-256 in the manifest; loaders verify the hash on read.
- [ ] **Step 4: Run**; expected PASS.
- [ ] **Step 5: Commit** `feat: pinned external inputs (death panel, programme indicators)`.

### Task 3: Literature inputs, verified

**Files:**
- Create: `data/external/literature_inputs.csv` (`key,value,lo,hi,source,doi,page_or_table,verified_on`), `docs/inputs_v4.md`
- Test: `tests/test_literature_inputs.py`

- [ ] **Step 1: Failing test**: `test_inputs_complete` (keys `rr_tb_given_dm`, `tbdm_prev_india`, `rr_death_given_dm` each with value, CI, DOI and a `verified_on` date; optional key `cost_glucose_test_inr`, used only if present and verified).
- [ ] **Step 2: Verify each value from the source text** (Europe PMC or the publisher): Jeon and Murray 2008 PLoS Med (expected RR 3.11, 2.27–4.26); a published pooled prevalence of diabetes among TB patients in India with laboratory confirmation (choose the most recent systematic review; record its pooled estimate and CI); Baker et al. 2011 BMC Med (expected death RR 1.89, 1.52–2.36). Record any mismatch with the expected value in `docs/inputs_v4.md`.
- [ ] **Step 3: Run** `python -I -m pytest tests/test_literature_inputs.py`; expected PASS.
- [ ] **Step 4: Commit** `docs: verified literature inputs for v4`.

### Task 4: Causal diagram and adjustment sets

**Files:**
- Create: `src/dmgap/dag.py`, `docs/dag_v4.md` (edges with one-line justification each)
- Test: `tests/test_dag.py`

**Interfaces:**
- Produces: `dag.EDGES: tuple[tuple[str, str], ...]`; `dag.d_separated(edges, x, y, given) -> bool`; `dag.minimal_adjustment_sets(edges, exposure, outcome) -> list[frozenset[str]]` (back-door criterion, brute force over subsets of non-descendants of the exposure, minimal by inclusion).

- [ ] **Step 1: Failing tests**: confounder triangle `Z→X, Z→Y, X→Y` gives `[{Z}]`; collider `X→C←Y` with `X→Y` gives `[set()]` and never includes C; M-bias graph gives `[set()]`; the study DAG for P3 (`linkage → deaths`) returns a set containing `prog_quality` and not `deaths_dr`.
- [ ] **Step 2: Run**; FAIL. **Step 3: Implement** d-separation by moralising the ancestral graph. **Step 4: Run**; PASS.
- [ ] **Step 5:** Study DAG nodes: `dm_prev, prog_quality, hiv, urban, recording, screening_recorded, screening_real, identified, linkage, deaths, deaths_dr`. Write `docs/dag_v4.md`. **Commit** `feat: causal diagram and back-door adjustment sets`.

### Task 5: Analysis plan v4 — HARD STOP for the author's approval

**Files:**
- Create: `docs/analysis_plan_v4.md`, `docs/analysis_plan_v4.sha256`
- Test: `tests/test_plan_v4.py` (`test_hash_matches`)

- [ ] **Step 1: Write the plan** from the spec, with every number fixed: models (Task 6–8 formulas), labels and Holm set, the selection-bound assumption (marginal screened patient's diabetes prevalence ≥ p_u; sensitivity 0.5·p_u), P3 plausible effect = baseline death rate × (1.89 − 1) × 0.5 × Δlinked share per 10 points, the MDE rule, sensitivities, specification-curve axes (years with/without 2021; weights none/K; yardstick calibrated/RR/RR limits; prevalence sex-weighted/simple), the rank-reversal table, the action-matrix rule, and a "prior sight" paragraph listing what v1–v3 already computed.
- [ ] **Step 2: Stop.** Send the plan to the author. Do not compute any P1, HIV or P3 estimate, or a calibrated P2 ratio, until the author approves.
- [ ] **Step 3: After approval**, write the SHA-256 (LF-normalised) to `docs/analysis_plan_v4.sha256`, run the test, commit `docs: analysis plan v4 (approved, fingerprinted)`.

### Task 6: P1, HIV control and the selection bound

**Files:**
- Create: `src/dmgap/fe.py` (ported `poisson_fe`, `wild_cluster_p`, `holm`), `src/dmgap/validity.py`
- Test: `tests/test_validity.py`

**Interfaces:**
- Produces: `fe.poisson_fe(y, logx, unit, year, offset=None) -> dict(beta, se, df, p_one_sided_vs(null), ci95, n_rows, n_units, n_excluded_singletons)`; `validity.p1(rows, condition="dm"|"hiv") -> dict`; `validity.diff_elasticity(dm_rows, hiv_rows, n_boot, seed) -> dict` (stacked model with condition × log K, State-clustered bootstrap); `validity.selection_bound(y, p_u, floor=1.0) -> float | None`; `validity.label(p_holm, lo, hi, null, direction, plausible=None) -> str`.

- [ ] **Step 1: Failing tests**: simulated panel with D = 0.1·K gives β ≈ 1 (±0.02); D fixed while K doubles gives β ≈ 0; K = 0 row excluded with reason; single-year unit counted in `n_excluded_singletons`; `selection_bound(0.08, 0.18) == 2.25`, `selection_bound(0, 0.18) is None`; `label` returns each of the three labels on constructed inputs.
- [ ] **Step 2: Run**; FAIL. **Step 3: Implement** (State and year fixed effects as dummies; CR1 with t on G−1 df; restricted wild cluster bootstrap-t as in tbdeath). **Step 4: Run**; PASS.
- [ ] **Step 5: Commit** `feat: P1 elasticity, HIV positive control, selection bound`.

### Task 7: P2 yardstick with partial pooling

**Files:**
- Create: `src/dmgap/yardstick.py`
- Test: `tests/test_yardstick.py`

**Interfaces:**
- Produces: `yardstick.expected_calibrated(p_u, p_india, m_draws) -> np.ndarray` (odds scaling: odds(e_u) = odds(m)·odds(p_u)/odds(p_india)); `yardstick.expected_rr(p_u, rr_draws) -> np.ndarray`; `yardstick.oe_posterior(D, K, e_draws, prior) -> dict(median, lo, hi, p_below_half)` using the v3 empirical-Bayes beta prior (`draws.EB`) for the yield.

- [ ] **Step 1: Failing tests**: `expected_calibrated` returns m when p_u = p_india; `expected_rr(0.2, 3.0)` = 0.6/1.4; a small State (K = 20) is pulled toward the pooled yield more than a large one; `p_below_half` is in [0, 1] and monotone in D.
- [ ] **Step 2–4:** FAIL, implement, PASS. **Step 5: Commit** `feat: external yardstick with partial pooling`.

### Task 8: P3, negative control, PCA and power

**Files:**
- Create: `src/dmgap/deaths.py`, `src/dmgap/pca.py`
- Test: `tests/test_deaths.py`, `tests/test_pca.py`

**Interfaces:**
- Produces: `deaths.p3(rows, adjust: list[str]) -> dict` (Poisson, offset log notified, exposure linked/notified per 10 points, State and year FE, adjustment set from `dag.minimal_adjustment_sets`); `deaths.negative_control(rows, adjust) -> dict` (outcome `prog_died_dr`, offset log notified); `deaths.mde(se, df, alpha=0.05, power=0.8) -> float`; `pca.fit(matrix, names) -> dict(loadings, explained, scores)` on standardised indicators.
- **Ruling (carried from spec, recorded here):** a time-invariant PCA index is absorbed by State FE, so P3 adjusts for the DAG set using the time-varying indicators directly (HIV testing coverage, LTFU rate); PC1 of those two is a sensitivity. PCA role (b) uses 2023 cross-sectional indicators (all priority-tool steps with a 2023 value, plus DM coverage, yield and linkage); the death rate is excluded from the PCA because it is P3's outcome.

- [ ] **Step 1: Failing tests**: simulated deaths with a true −0.1 effect recover it within its CI; `mde` equals (t_{0.95,df} + t_{0.80,df})·se; PCA of two perfectly correlated columns explains 100% in PC1; PCA rejects a column with zero variance.
- [ ] **Step 2–4:** FAIL, implement, PASS. **Step 5: Commit** `feat: P3 deaths model, negative control, PCA`.

### Task 9: Robustness, policy outputs, run_v4

**Files:**
- Create: `src/dmgap/robust.py`, `src/dmgap/policy.py`, `src/run_v4.py`, `src/figures_v4.py`
- Test: `tests/test_run_v4.py`

**Interfaces:**
- Produces: `robust.leave_one_out(fn, rows) -> dict(min, max)`; `robust.spec_curve(axes: dict, fn) -> list[dict]` with share agreeing in sign and label; `policy.action_matrix(rows) -> list[dict]` (cell ∈ verify_screening / confirm_and_record / link_to_care / none, with probabilities); `policy.coverage_band(rows, year=2023) -> list[dict]`; `policy.rank_reversal(rows) -> list[dict]`; `policy.paf(p_u_draws, rr_draws) -> np.ndarray` (PAF = p(RR−1)/(1+p(RR−1))) applied to notified and programme deaths; `policy.projections(rows, draws) -> list[dict]` (scenarios a–c of the spec, per State and India, median and 95% interval; `test_cost_per_case` only if the cost input exists). Extra failing tests: `paf(0.2, 3.0) == 0.4/1.4`; projections are zero for a State already at the target; the national projection equals the sum of States per draw. `run_v4.main()` checks the plan hash, runs everything, writes `outputs/v4/*.csv` and `outputs/v4/results_v4.json`; figures: Figure 1 DAG, Figure 2 elasticities (DM vs HIV with CIs), Figure 3 action matrix (black and white, shapes not colour, 600 dpi TIFF + PNG).

- [ ] **Step 1: Failing tests**: `run_v4` refuses with a tampered plan; two runs produce byte-identical `outputs/v4`; every unit appears exactly once in the action matrix; Holm is applied to exactly the three labelled tests.
- [ ] **Step 2–4:** FAIL, implement, PASS; then `python -I src/run_v4.py` and read `results_v4.json`.
- [ ] **Step 5: Commit** `feat: robustness, policy outputs and v4 pipeline`.

### Task 10: Mutation check, final review, release

- [ ] **Step 1:** Extend `verification/mutate_manuscript.py`-style mutation check to v4 modules (at least: β null 1→0, Holm off, singleton exclusion off, HIV/DM swapped in the difference, bound floor ignored, action threshold 0.95→0.5); every mutant must be killed.
- [ ] **Step 2:** Full suite `python -I -m pytest -q`; all v1–v3 tests still pass.
- [ ] **Step 3:** Final whole-branch review (most capable model); fix Critical/Important with RED→GREEN tests; log any post-fingerprint change in `DEVIATIONS.md` with both results.
- [ ] **Step 4: Ask the author** before the release; then release v1.3.0 via `tools/zenodo_release.py` (reserve → CITATION.cff/README → tag → push → publish), code and data only.
