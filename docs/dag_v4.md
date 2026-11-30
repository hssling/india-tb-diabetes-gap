# Causal diagram for the v4 analysis

Encoded in `src/dmgap/dag.py` (`EDGES`). Units are State-years. Arrows are assumptions; each is
stated so a reader can dispute it.

| Edge | Why |
|---|---|
| urban → dm_prev | Diabetes is more common in urban populations (NFHS-5). |
| urban → prog_quality | Facilities, laboratories and staff are denser in urban areas. |
| urban → deaths | Access to care and case mix differ by urbanisation. |
| dm_prev → identified | More diabetes in the population means more TB patients with diabetes to find. |
| dm_prev → deaths | Diabetes raises the risk of death during TB treatment. |
| prog_quality → screening_real | Better-run programmes test more patients. |
| prog_quality → screening_recorded | Recording practice (Ni-kshay entry) depends on programme management. |
| prog_quality → linkage | Referral to diabetes care depends on the same staff and systems. |
| prog_quality → deaths, deaths_dr | General programme performance affects survival of all patients. |
| prog_quality → recording | Completeness of recorded outcomes depends on programme management. |
| screening_real → screening_recorded | Real tests are recorded (the indicator's intended meaning). |
| screening_real → identified | Only a real test can identify diabetes not already known. |
| identified → linkage | Only identified patients can be linked (linkage is measured as linked / notified). |
| linkage → deaths | The effect P3 asks about. |
| hiv → deaths, deaths_dr | HIV raises TB mortality. |
| recording → deaths, deaths_dr | Recorded deaths depend on how completely deaths are recorded (death-recording study). |

**Not observed:** screening_real. **Measured by proxies:** prog_quality (HIV testing coverage,
loss to follow-up), hiv (TB-HIV co-infected / known status), recording (MCCD certification
coverage).

**Back-door sets for linkage → deaths:** {dm_prev, prog_quality} and {identified,
prog_quality}. P3 uses {identified, prog_quality}: dm_prev and urban do not vary within States
over the study years and are absorbed by State fixed effects. deaths_dr is never in an
adjustment set; it is the negative-control outcome (it shares prog_quality, hiv and recording
with deaths but not linkage).

**P1 (screening_recorded → identified):** the exposure of interest is the recorded count. The
diagram shows why its elasticity separates the two meanings of the indicator: identified depends
on screening_real, which drives screening_recorded only where recording is genuine.
