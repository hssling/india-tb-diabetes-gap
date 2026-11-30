# Analysis plan v4: does recorded diabetes screening of TB patients behave like screening?

Version 1.0, 30 Nov 2026. Fixed before any estimate below is computed. Its SHA-256 (text with LF line
endings) is recorded in `docs/analysis_plan_v4.sha256` and checked by `src/run_v4.py`, which refuses to
run if the plan has changed. Any later change is logged in `DEVIATIONS.md` with results under both
versions. Design: `docs/superpowers/specs/2026-11-30-screening-validity-design.md`.

## 1. What was already seen (prior sight)

Versions 1–3 of this study (registered plan `docs/analysis_plan.md`) computed and published, for the
same States and years: screening coverage C1, recorded yield y (diabetes recorded among those screened),
linkage C3, the ratio of yield to NFHS-5 prevalence at multipliers 1, 1.5 and 2, and the between-State
regression of yield on prevalence. In 2023 the median yield was about 0.08 and 24 States reported at
least 90% screened. The author and the analyst therefore know that recorded yields fall short of
population prevalence in most States. The analyses below that use only these quantities (P2, the
selection bound's inputs) are descriptive. The labelled tests (P1, H, P3) use relationships that have
not been computed: within-State change over time, the HIV comparison, and deaths.

## 2. Data (all extracted and checked before this plan)

- **Diabetes cascade** (`data/extracted/dm_panel.csv`, v1–v3 extraction): for 33 units and data years
  2018, 2019, 2021, 2022 and 2023: notified N, screened K (known diabetes status), recorded with
  diabetes D (known or newly diagnosed), started on treatment I (2018: "linked to NCD clinic").
- **HIV** (`data/extracted/hiv_panel.csv`, Task 1): TB patients with known HIV status (the programme's
  count, same kind of column as K) and TB-HIV co-infected patients diagnosed (reported by the National
  AIDS Control Programme, NACP). All printed India totals reconcile or are recorded print differences.
- **Deaths** (`data/external/death_panel_same.csv`, tb-death-recording v1.0.0): programme deaths and
  deaths among drug-resistant patients for patients notified in 2018, 2021 and 2022, loss to follow-up,
  mapped to the 33 units.
- **Programme indicators** (`data/external/priority_state_panel.csv`, india-tb-priority-tool v1.0.1):
  S1 notification against target, S2 rifampicin testing among bacteriologically confirmed (2023), S5
  drug-resistant treatment success (2021 cohort), S6 HIV testing.
- **Reference prevalence** p_u: NFHS-5 raised or treated blood glucose, sex-weighted to TB notifications
  (v1–v3, `outputs/reference_prevalence.csv`). p_India = mean of p_u weighted by 2023 notified.
- **Published inputs** (`data/external/literature_inputs.csv`, verified, `docs/inputs_v4.md`): RR of TB
  with diabetes 3.11 (2.27–4.26); RR of death during TB treatment with diabetes 1.89 (1.52–2.36); pooled
  diabetes prevalence among TB patients in India 0.20 (0.15–0.27).

**Exclusions** (each listed in the outputs with its reason): unit-years with K = 0 or missing; D
missing; D > K (v1–v3 NA rule) or co-infected > known status; units with D = 0 in every usable year; units
with a single usable year (no within-State information). Programme deaths are by notifying State, so
referral hubs stay in.

## 3. Labelled tests

All three use Poisson regression with State and year fixed effects, cluster-robust (CR1) standard errors
by State and a t reference on G − 1 degrees of freedom (G = States). Each is one-sided at α = 0.05, and
Holm's correction is applied across the three.

**Labels.** "Supported": Holm-adjusted p < 0.05. "Not supported": the 95% CI excludes the predicted
direction, or (P3) rules out the plausible effect. "Inconclusive": otherwise.

### P1. Within-State elasticity of recorded diabetes to recorded screening

- Model: log E[D_ut] = α_u + γ_t + β log K_ut, five years.
- Meaning fixed in advance: if extra recorded screening were real and reached patients like those
  screened before, β ≈ 1. β < 1 means extra recorded screening found proportionally fewer people with
  diabetes: either screening recorded but not done, or screening that reached lower-risk patients later.
  Section 4 bears on which.
- Prediction: β < 1. H0: β = 1.
- Sensitivities (not labelled): OLS of log(D + 0.5) on log K with the same fixed effects and a restricted
  wild cluster bootstrap-t (9,999 Rademacher draws) for H0 β = 1; excluding 2021; adding log N as a
  covariate; leave-one-State-out range.

### H. HIV positive control: difference in elasticities

- The same model for co-infected diagnosed on known HIV status. HIV status is a laboratory result, and
  its positives are counted by a second programme (NACP); only the denominator comes from the same
  programme records as K.
- The difference β_DM − β_HIV is estimated in one stacked model (condition-specific State and year
  effects, log K × condition), CR1 by State.
- Prediction: β_DM − β_HIV < 0. H0: difference = 0.
- Check (not labelled): a State-resampling (pairs) cluster bootstrap of the difference, 1,999 draws,
  percentile 95% CI.
- Reading: a shortfall in diabetes but not in HIV is specific to diabetes screening; a shortfall in both
  points to the screening denominators or to case mix.

### P3. Linkage to diabetes treatment and TB deaths (secondary)

- Model: log E[deaths_uc] = log N_uc + α_u + γ_c + β (10 × I_uc / N_uc) + adjustment, cohorts 2018, 2021,
  2022 (diabetes data year c paired with the death cohort notified in c). β is per 10 percentage points
  of notified patients started on diabetes treatment.
- Adjustment from the causal diagram (`docs/dag_v4.md`): {identified, programme quality}, measured as
  D/N, HIV testing coverage (known HIV status / N) and loss to follow-up (cohort lost / notified).
  Diabetes prevalence and urbanisation do not vary within States over these years and are absorbed by
  the State effects.
- Prediction: β < 0. H0: β = 0.
- Plausible effect, fixed now: log(1 − 0.10 × (1.89 − 1) × 0.5) = −0.0455 per 10 points (linkage removes
  half the excess death risk of the people linked; the baseline rate stands in for the rate without
  diabetes).
- Power: the minimum detectable effect (one-sided α 0.05, power 0.8) is computed from the fitted standard
  error. If it exceeds 0.0455, P3 is reported as underpowered, whatever its label.
- Negative control (not labelled): the same model with deaths among drug-resistant patients as the
  outcome; linkage should not change them. A clear "effect" there signals confounding by programme
  quality.
- Sensitivities: excluding 2018 (different linkage measure); the first principal component of the two
  quality proxies instead of both; no adjustment; leave-one-State-out range. A fit whose design is not of
  full rank or whose standard error is not finite is reported as not estimable.

## 4. Selection versus recording: the bound

If every patient screened later had at least the general adult prevalence p_u of diabetes (TB patients
carry a higher risk, so this is conservative), the elasticity of genuine screening cannot fall below
β_min = p_u / y (marginal yield over average yield). Reported per State (2023) and pooled
(Σ p_u K / Σ D over usable rows). Sensitivity: floor 0.5 × p_u (TB patients are younger than NFHS adults
on average). Reading fixed in advance: if the upper 95% bound of β_DM lies below the pooled β_min, lower
yield among later-screened patients cannot by itself explain the shortfall.

## 5. P2. The external yardstick (descriptive)

- Expected share of TB patients with diabetes: calibrated (primary), odds(e_u) = odds(m) × odds(p_u) /
  odds(p_India), m from 0.20 (0.15–0.27); RR route (upper sensitivity), e_u = p_u RR / (p_u RR + 1 − p_u),
  RR from 3.11 (2.27–4.26). Published inputs enter as 10,000 draws, normal on the logit (m) or log (RR)
  scale with SD from the CI.
- Recorded yield pooled by an empirical-Bayes beta prior fitted across States within each year (as in
  v1–v3); O/E = posterior yield / e_u, 10,000 draws; median, 95% interval and P(O/E < 0.5), per State and
  year; main year 2023.
- Coverage table for 2023: coverage, recorded yield and the expected band (2.5th–97.5th percentile of the
  calibrated e_u); a yield is "within band" if it is at or above the band's lower limit.

## 6. Policy outputs (descriptive)

- **Action flags per State (2023)**, any that apply:
  - *verify screening*: coverage ≥ 0.90 and P(O/E < 0.5) ≥ 0.95 (calibrated);
  - *extend screening*: coverage < 0.90;
  - *link to care*: linkage I/D < 0.80;
  - *on track*: none of the above.
- **Rank reversal:** States ranked by reported coverage and by yield-checked coverage (coverage ×
  min(1, median O/E)); Spearman correlation and the States moving five or more places.
- **Attributable burden:** PAF_u = p_u(RR − 1) / (1 + p_u(RR − 1)), with draws over RR; TB notifications
  (2023) and programme deaths (2022 cohort) attributable to diabetes = PAF × count (for deaths an
  approximation, stated).
- **Projections (scenarios, never forecasts), 2023, per State and India, median and 95% interval over
  draws:** (a) additional people recorded with diabetes if yield reached the band's lower limit:
  max(0, e_lo K − D); (b) additional people started on treatment if linkage reached 90%: max(0, 0.9 D −
  I); (c) deaths that (b) might avert: (b) × State death rate (2022 cohort) × (RR_death − 1) × 0.5.
- **PCA (role b):** 2023 cross-section of S1, S2, S5, S6, loss to follow-up (2022 cohort), coverage,
  yield and linkage, standardised; loadings and variance explained of the first two components. The
  death rate is left out (it is P3's outcome). Descriptive only.

## 7. Robustness summary

A specification curve for P1 (years all or without 2021; Poisson or OLS; with or without log N) and for
P3 (with or without 2018; DAG proxies, their first principal component, or no adjustment), reported as
the share of specifications agreeing with the main estimate in sign and in label.

## 8. Fixed values

Seed 20261130; 9,999 wild bootstrap draws; 1,999 pairs-bootstrap draws; 10,000 prior draws; α 0.05
one-sided; Holm across P1, H and P3. Outputs: `outputs/v4/*.csv` and `outputs/v4/results_v4.json`,
byte-identical on rerun.

## 9. Calls made in this plan that the design left open

- The action matrix of the design (verify screening / confirm and record / link to care) is made
  operational as four flags that can co-occur (section 6), because the design's middle cell overlapped
  the others.
- Linkage in P3 is measured as started on treatment / notified (I/N), so a State's exposure reflects
  both identification and linkage; identification (D/N) is adjusted for, as the diagram requires.
- The HIV control's numerator is the NACP co-infected count, the only positive count the reports print.
