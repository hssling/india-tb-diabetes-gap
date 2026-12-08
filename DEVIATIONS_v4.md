# Departures from the v4 analysis plan

Plan: `docs/analysis_plan_v4.md` (SHA-256 b0136ce4…, approved 30 Nov 2026). The plan text is unchanged.
The changes below are corrections to the code that implements it, found by an independent code review on
1 Dec 2026, after the first full run (outputs at commit 6bc2961). Both sets of results
are kept: the first run in git history, the corrected run in `outputs/v4/`.

| # | What was wrong | Correction | Effect on results |
|---|---|---|---|
| 1 | The stacked model for the HIV comparison (H) had a design one column short of full rank (an intercept plus year effects for both conditions), so its sandwich standard error was arbitrary (it changed with row order). | Full-rank design without an intercept: both slopes, every condition-State effect, and year effects within each condition with its first year as reference. Every Poisson fit now refuses a rank-deficient design. | H difference unchanged (0.533). SE 0.247 → 0.184; 95% CI 0.03–1.04 → 0.16–0.91; one-sided p 0.98 → 0.997; State-resampling CI unchanged (0.25–0.93), with all 1,999 draws now usable (1,924 before). Label unchanged: not supported. |
| 2 | Labels in the specification curve and sensitivity table used unadjusted p-values, while the plan labels with Holm-adjusted p; the OLS rows used the cluster-robust t p-value instead of the wild cluster bootstrap the plan names for the OLS sensitivity. | Each specification's p-value is multiplied by its main test's Holm factor before labelling; OLS rows use the restricted wild cluster bootstrap p (9,999 draws). | P1 specifications agreeing with the main label: 6 of 8 → 3 of 8 (all 8 still below 1). P1 adjusted for notifications: "supported" → "inconclusive" (CI 0.67–1.01). P3 unchanged (2 of 6). |
| 3 | The programme indicators S2, S5 and S6 from the priority tool are loss rates (not tested for rifampicin; drug-resistant treatment not successful; HIV status not known), but the plan and the PCA treated them as performance. | Loss rates are turned into performance (1 − rate) before the PCA; S1 (achievement against target) is unchanged. | Loadings of S2, S5 and S6 change sign; variance explained unchanged (44% and 16%). |
| 4 | P3 used two denominators: the death cohort's notified count for the offset and the diabetes table's notified count for the exposure and covariates (ratio 0.80–1.02). The plan writes one N. | One N, the cohort notified count, for the offset, the exposure (started on diabetes treatment / N), identified (D/N) and HIV testing coverage. | P3 β 0.044 → 0.021 (CI −0.37 to 0.41); still inconclusive and underpowered (MDE 0.49 versus plausible 0.046). Negative control −0.68 → −0.67. |

Unchanged by all four corrections: P1 (0.84, 0.72–0.96, supported), P2, the selection bound, the action
flags, rank reversal, attributable burden and projections.

## Post hoc analyses

Added on 1 December 2026, after the planned analysis, and reported as exploratory (`src/posthoc_v4.py`, output
`outputs/v4/posthoc_v4.json`, tests in `tests/test_posthoc_v4.py`): the elasticity without 2018; the long
difference from 2019 to 2023; the HIV elasticity for 2018, 2019 and 2021, when positives come from the same table
type; yield by screening-coverage band; verify-screening flags with the pooled prevalence fixed at 0.10 to 0.25 and
the tipping value for each flagged State; the largest shift caused by partial pooling; a permutation reference for
the rank comparison; and the death-model coefficient per percentage point. None changes a planned estimate or label.

A second set, added on 8 December 2026 (`src/posthoc_v5.py`, output `outputs/v4/posthoc_v5.json`, tests in
`tests/test_posthoc_v5.py`), uses only saved v4 outputs: a 2023 cascade of expected cases by State (notified people
recovered as K / C1; expected cases among all notified and among those screened; recorded; started on treatment),
the losses at testing, finding and starting treatment and the step with the largest loss, each at the median and
both 95% limits of the expected share; and the share of the national scenario gains held by the top 5 and top 10
States. None changes a planned estimate or label.

