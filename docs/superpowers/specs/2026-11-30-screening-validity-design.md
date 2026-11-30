# Design: does reported diabetes screening among TB patients measure screening? (v4 of the TB–diabetes paper)

Date: 30 Nov 2026. Status: draft for the author's approval.

## 1. Intent and why

The TB–diabetes cascade paper (v1–v3) was declined without review by Primary Care Diabetes, IJTLD ("relatively small
amount of new information") and DMSCRR (priority). It describes a cascade against a benchmark taken from the
States themselves (the 75th-percentile State), so two of its findings are partly true by construction, and it has no
external yardstick and no consequence.

The author asked for the paper to be made novel, innovative and stronger, and chose approach C (below). The new
paper asks whether India's headline indicator, "92.5% of notified TB patients screened for diabetes", measures real
screening, and whether linking TB patients to diabetes care shows up in deaths. It joins the author's line of work on
whether TB programme indicators measure what they claim (death recording, provenance).

## 2. Goals, non-goals, anti-goals

- **Goals:** three predictions fixed in a fingerprinted analysis plan before any of them is computed; an external
  yardstick (epidemiology, not the States' own distribution); a policy message on what the screening indicator can
  and cannot certify.
- **Non-goals:** re-extracting the TB–diabetes tables (the existing extraction and its checks are reused unchanged);
  patient-level inference; a new data source that needs downloading.
- **Anti-goals:** a paper that relabels the v3 cascade; claims that a State "fakes" screening (the data can show
  only that recorded yield is inconsistent with genuine screening); "first" claims; numbers already seen presented as
  blind tests.

## 3. Constraints

- Reuse the existing repo `tb_diabetes_gap` (public hssling/india-tb-diabetes-gap), its extraction, crosswalk, NFHS-5
  reference prevalence p_u (sex-weighted) and test suite. All existing tests keep passing.
- Data years 2018, 2019, 2021, 2022, 2023 (33 analysable units, as in v3).
- The death outcome comes from the death-recording study: `tb_death_recording/data/panel_same.csv` (cohorts 2017,
  2018, 2020, 2021, 2022). It is copied into this repo with its SHA-256 recorded; overlap with the diabetes years is
  2018, 2021 and 2022.
- **Honesty about prior sight:** the cascade, the yield-to-prevalence ratios at k = 1, 1.5 and 2, and the
  between-State H1 slope were computed and published in v1–v3. The new plan says so. Only P1, P3 and the
  RR-based expectation of P2 are new computations.
- Analysis plan (addendum to docs/analysis_plan.md, as `docs/analysis_plan_v4.md`) is fingerprinted (SHA-256 in the
  repo and in a commit) and approved by the author before P1–P3 are computed.
- No manuscript text in the public repo; the manuscript lives in git-ignored `manuscript/v4/`. Frozen v1–v3 folders
  are untouched.
- Journal: hybrid or APC-free, verified from its own guide. Proposal: Indian Journal of Tuberculosis (subscription,
  free; verified 13 Nov 2026); the author decides. Word limits follow the chosen journal.

## 4. Approaches considered

- **A. Validity test of the screening indicator alone** (P1 + P2). Strong novelty for the effort; no consequence.
- **B. Linkage and deaths alone** (P3). Gives a consequence, but only 3 overlapping years, heavy dilution and
  confounding; a null is likely.
- **C. A as the main analysis, B as a pre-specified secondary prediction.** **Chosen by the author (30 Nov 2026).**
  It keeps A's strength and adds the consequence question with its power stated in advance.

## 5. The design (as decided)

### P1. Within-State elasticity: do more screenings find proportionally more diabetes? (primary)

- Unit-year panel, 5 years. Outcome: identified TB–DM count D; exposure: screened count K (known status).
- Model: Poisson (or quasi-Poisson) log-linear, log E[D_ut] = α_u + γ_t + β·log K_ut, State and year fixed effects,
  errors clustered by State (CR1, t on G−1 df) with a wild cluster bootstrap as a check.
- **Interpretation fixed in advance:** if additional screening were done as recorded and reached patients like those
  screened before, β ≈ 1. β < 1 means extra recorded screening found proportionally fewer people with diabetes. This
  is consistent with either recording of screening that did not happen, or screening that reached lower-risk patients
  later (known diabetes is ascertained first). P1 alone cannot separate the two; P2 bears on which is plausible.
- Prediction: β < 1 (one-sided test of H0: β = 1). Report β with its 95% CI.
- Sensitivities: drop 2021 (COVID); new diagnoses only, where printed; weights; leave-one-State-out.

### P2. External yardstick: recorded yield against the yield genuine screening should give (descriptive, not a test)

- **Why it is not a labelled prediction:** the recorded yields are already known (v1–v3: 2023 median about 0.08,
  coverage ≥ 90% in 24 States). Against any external yardstick almost every State falls short, so a "majority
  flagged" prediction would be foregone. P2 is therefore reported as an estimate with uncertainty and feeds the
  action matrix; the tests of the paper are P1, the HIV positive control and P3.
- **Primary yardstick (calibrated):** directly measured diabetes prevalence among TB patients in India from a
  published pooled estimate of screening studies with laboratory confirmation (to be identified and verified from
  source), scaled to each State by its NFHS-5 prevalence relative to the national value: e_u = m·(odds scaling of
  p_u / p_India), with m's uncertainty carried as a prior.
- **Upper yardstick (sensitivity):** e_u = p_u·RR / (p_u·RR + 1 − p_u), with RR from Jeon and Murray 2008 (pooled
  cohort RR 3.11, 95% CI 2.27–4.26; verified against the source; any mismatch is reported, not corrected silently).
- Ratio O/E = recorded yield / e_u by State and year, from the hierarchical model below.
- **Action-matrix rule fixed in advance:** "verify screening" when recorded coverage ≥ 90% and the posterior
  probability that O/E < 0.5 is ≥ 0.95 under the calibrated yardstick.
- Numerator: D counts newly diagnosed or known diabetes among those screened, matching NFHS-5's raised-or-treated
  definition; it is never called "newly diagnosed". Age and sex: sex is weighted as in v3; the age mismatch between
  TB patients and NFHS adults is a stated limitation (no State age-specific TB data exist).

### P3. Consequence: does linkage to diabetes care track TB deaths? (secondary)

- Unit-cohort panel for 2018, 2021, 2022: outcome programme deaths among notified (from the death-recording panel),
  offset log(notified); exposure: share of the notified who were identified with diabetes and linked to treatment
  (C2·C3 path, i.e. linked / notified), State and year fixed effects, CR1 errors.
- Prediction: a negative coefficient.
- **Power stated in advance:** the plan computes the minimum detectable effect from the observed variance before the
  estimate is seen. The 2018 linkage measure ("linked to NCD clinic") differs from later years: a sensitivity drops
  2018. Programme deaths are under-recorded (death-recording study), which is stated.

### Robust analytics (author's request, 30 Nov 2026: "advanced robust analytics")

- **Positive control (the key design strength).** The same annexures print, by State and year, TB patients tested for
  HIV and those found HIV-positive. HIV testing is a laboratory result reported through NACO, so it is a recorded
  test whose yield should behave like genuine testing. P1 is repeated for HIV (elasticity of HIV-positive count to
  tested count) and the **difference in elasticities** (diabetes minus HIV) is estimated jointly with a State-clustered
  bootstrap. If diabetes falls short of 1 and HIV does not, the shortfall is specific to diabetes screening, not a
  general recording or selection artefact of the reports. HIV extraction reuses tb_priority_tool's ITR State parser
  where it already reads these columns, with the same printed-total checks.
- **Partial pooling for P2.** O/E is estimated in a Bayesian hierarchical binomial model (State random effects,
  year effects, RR and p_u uncertainty carried as priors), giving each State a posterior probability that O/E < 0.5.
  The flag uses that probability (≥ 0.95) as well as the frequentist bound; both are reported. Small States are no
  longer flagged on noise alone.
- **Selection versus recording (bounds).** Under the most favourable assumption for genuine screening (everyone
  screened later has the lowest risk, i.e. no diabetes beyond those already known), compute the smallest β that
  selection alone could produce from the printed counts; an observed β below that bound cannot be explained by
  selection. Reported as a partial-identification bound, not a point estimate.
- **Robustness:** wild cluster bootstrap-t for every FE coefficient; leave-one-State-out; a specification curve over
  the defensible choices (years, weights, RR source, prevalence measure, 2021 in/out), reported as the share of
  specifications agreeing in sign and label.
- **P3 power:** minimum detectable effect computed before the estimate; a negative-control outcome (a death measure
  that diabetes linkage should not move, e.g. deaths among drug-resistant patients, if the builder confirms it is
  separable) checks for confounding by general programme quality.
- **Causal diagram (DAG)**, drawn before estimation and fixed in the plan: diabetes prevalence, general programme
  quality, HIV, urbanisation and death-recording completeness as common causes; the minimal adjustment set for P3
  and the paths P1's fixed effects do and do not block are derived from it (dagitty rules, implemented or checked in
  code). It is Figure 1 of the paper.
- **PCA, in two limited roles only:** (a) a programme-quality index from State indicators already extracted in the
  author's repositories (HIV testing coverage, treatment success, nutrition-payment coverage), used as the DAG's
  adjustment variable in P3; (b) a check of whether diabetes-screening yield loads with general programme quality or
  stands apart. Not a headline result.
- **Rank-reversal check (instead of TOPSIS/MCDA):** do States' standings on diabetes screening change when reported
  coverage is replaced by yield-checked coverage? One table, no weights. Network analysis and TOPSIS/MCDA were
  considered and dropped (unstable with 33 units; judgment weights; overlap with the author's State priority tool
  paper EPP-D-26-01579).

### Policy and practice outputs (author's request: "policy practice relevant, guiding")

- **State action matrix.** Each State is placed, with posterior probabilities, in one of three cells: (i) *verify
  screening* (high recorded coverage, yield far below expectation: audit how screening is done and recorded, e.g.
  whether a glucose value is recorded in Ni-kshay); (ii) *confirm and record* (yield plausible, but people identified
  are not linked); (iii) *link to care* (identification adequate, linkage low). The matrix is a table the programme
  can act on, not a ranking.
- **Indicator redesign, made concrete.** A proposed reporting rule: screening coverage is reported together with
  the yield and its expected band for the State (from P2), so that a coverage figure is accepted only when its yield
  is plausible. The paper shows what each State's 2023 report would look like under this rule.
- **Attributable burden (added 30 Nov 2026, author's request).** Population attributable fraction of TB due to
  diabetes by State, PAF_u = p_u(RR − 1)/(1 + p_u(RR − 1)), applied to notifications and to programme deaths, with
  RR and p_u uncertainty by draws. Descriptive context: it shows where diabetes drives the most TB, which weights the
  action matrix. Literature has national estimates; the State layer is presented as context, not a novelty claim.
- **Projections (scenarios, labelled as such).** Per State and nationally, per year: (a) additional TB patients with
  diabetes recorded if yield reached the lower bound of its expected band; (b) additional people started on diabetes
  treatment if linkage reached 90%; (c) TB deaths that linkage might avert, using the verified death RR and the same
  "half the excess" assumption as P3. All with draws over the literature inputs; never called forecasts.
- **Economic evaluation: not a full cost-effectiveness analysis.** It would need costs and effects of linkage the
  data do not contain, would rest almost entirely on assumptions, and would need its own reporting standard (CHEERS)
  and word budget. At most, if a verified Indian unit cost of a glucose test is found, one scenario line gives the
  test cost per additional TB–DM patient recorded. A proper economic evaluation is a separate paper.
- **Practice points:** record the glucose test and its value, separate new from known diabetes in the register, and
  count linkage as treatment started. Each is tied to the finding that motivates it.

### Multiplicity and reporting

- The labelled tests are P1, the HIV difference in elasticities, and P3. Each is one-sided at α = 0.05 before Holm
  across the three. All estimates are reported with CIs.
- **Three labels:** "supported", "not supported" (CI excludes the predicted direction or rules out the plausible
  effect), and "inconclusive" (CI includes both zero and the plausible effect). For P3 the plausible effect is fixed in
  the plan from published estimates (excess TB death risk with diabetes, about RR 1.9, Baker et al. 2011, to be
  verified), assuming linkage removes half the excess among those linked; if the MDE exceeds it, P3 is declared
  underpowered in advance.

### Calls made after the design review (30 Nov 2026; the author can overrule)

- P2 moved from a labelled prediction to a descriptive estimate (its outcome was foreseeable from v1–v3 numbers).
- Calibrated Indian TB–DM prevalence is the primary yardstick; the RR route is the upper sensitivity.
- The "new diagnoses only" sensitivity is dropped unless the tables print the split.
- P1 is defined against the screened count K as written; adding log notified N is a sensitivity, and the within-State
  variation in K is reported so saturation is visible.
- Alignment: diabetes data year t (patients notified in t) is paired with the death cohort notified in t (2018, 2021,
  2022). P1–P3 use the same unit set: the analysable diabetes units mapped to the death panel's 35 units (DNH–DD and
  Ladakh–J&K merged as in both repos); programme deaths are by notifying State, so referral hubs stay in.
- Code is built and tested on fixtures and the real extraction, but no P1–P3 estimate is run until the author
  approves the fingerprinted plan.
- A departure log (DEVIATIONS.md) as in the other projects; results computed under the plan as fingerprinted are kept.

## 6. Deliverables

1. `docs/analysis_plan_v4.md` + SHA-256, approved by the author before estimation.
2. Code in `src/dmgap/` (new modules for P1–P3), tests written first, mutation check, run_all extended; all existing
   outputs unchanged.
3. Release v1.3.0 with a Zenodo DOI (code and data only).
4. Manuscript in `manuscript/v4/` for the chosen journal, rewritten from scratch around the new question (new title,
   new framing), with the overlap screen against v1–v3 and the public repo.

## 7. Left to the builder

- Exact fitting routine and bootstrap details (reuse tb_death_recording/src/tbdeath/stats.py where possible).
- File and function names; how the death panel is copied and hashed.
- Which published pooled Indian TB–DM prevalence to use for the P2 calibration (must be verified against its source).
- Figure design (black and white).
