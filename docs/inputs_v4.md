# Published inputs for the v4 analysis (verified 30 Nov 2026)

Values are in `data/external/literature_inputs.csv`. Each was read from the source record on Europe
PMC (abstract, and full text where noted); none was taken from memory. No value differed from the
value expected in the analysis design.

1. **Risk of TB with diabetes (P2 upper yardstick, attributable fraction).** Jeon and Murray,
   PLoS Med 2008: random-effects pooled relative risk from cohort studies 3.11 (95% CI 2.27–4.26).
   The 2008 correction (PMC2522258) changes only the numbering of search terms in Box 1.

2. **Risk of death during TB treatment with diabetes (P3 plausible effect, death projection).**
   Baker et al., BMC Med 2011: pooled unadjusted RR 1.89 (1.52–2.36), 23 studies. The adjusted
   estimate (4 studies, 4.95, 2.69–9.10) is larger and less precise; the unadjusted value is used
   because it is the conservative choice for a plausible effect and is based on six times as many
   studies.

3. **Diabetes among TB patients in India (P2 calibrated yardstick).** Samal et al., BMC Pulm Med
   2026: pooled prevalence 20% (15%–27%), 22 studies, 67,155 people, studies published 2011–2024.
   - Searches of Europe PMC (30 Nov 2026) found no other India-only pooled estimate.
   - Diabetes was defined by random or fasting glucose (WHO thresholds); definitions varied between
     included studies, and the paper does not separate known from newly diagnosed diabetes. The
     yardstick is therefore an approximate national level, not a laboratory-confirmed benchmark;
     its CI is carried in full.
   - Regional pooled estimates are reported (South about 31%, North and West about 12%, East about
     7%). They are not used for the yardstick, because State scaling uses each State's own NFHS-5
     prevalence; they are cited as context.
   - The paper is internally inconsistent about which study was smallest and largest (limitations
     versus results); this does not affect the pooled estimate.

4. **Unit cost of a glucose test (optional economic line).** No verified Indian unit cost was
   sought from a programme or published costing source in this round, so the optional
   cost-per-case scenario is not computed. It can be added only with a verified source.
