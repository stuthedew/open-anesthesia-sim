---
id: PL-XXWY
title: Re-run the wash-in, elimination and 24-hour washout comparisons on the five-compartment model, and check the new equations against an independent calculation
priority: P1
effort: M
status: blocked
classes: science
feature: patient-model
touches: tests/reference, docs/VERIFICATION.md
blocked-by: PL-PTYM
deferred-from: v0.7.0 - filed 2026-11-27 as v0.8.0's Required scope (PL-8NDZ), after Gate 3 froze. Not live: checked 2026-11-27 at 009da829, the tree has no patient age or weight input and no fifth compartment, so no displayed value is wrong until this work starts
added: 2026-11-27
payoff: the new model's wash-in, elimination and 24-hour washout are checked against measured human data and an independent calculation
---

**Problem.** The published comparisons were run on the four-compartment model
at the stored reference body. The model changes under this milestone, so none
of them says anything about what ships.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 5. The late washout is the curve
the fifth compartment exists to fit. The comparisons today are wash-in at 30
minutes, elimination at 5 minutes, and the first 24 hours of elimination
against Yasuda's mean curves (`PL-KK1Q`). Each one checks the published curve
rather than the equations, so the new equations also need an independent
reference calculation. A model checked only against the data it was fitted to
has not been validated: "Calibration evidence is weak in comparison to
validation evidence" (US Food and Drug Administration, Assessing the
Credibility of Computational Modeling and Simulation in Medical Device
Submissions, 2023, p. 23). The body values here are taken from published
sources rather than fitted, so these comparisons stay validation.

**The age and obesity studies.** Strum et al. 1991 (*Anesth Analg* 73:310-8),
Eger, Bahlman and Munson 1971 (*Anesthesiology* 35:365-72) and Lemmens et al.
2008 are the measured data for the age and size behaviour. No route has
reached their texts; the publishers refuse this environment. They join the
comparison if the texts arrive before this work starts. The release does not
wait for them (project owner, 2026-12-24, ratified), and where they have not
arrived `docs/MODEL.md` records that the age and size behaviour has not been
checked against measured patients.

**Done when.** All three comparisons are re-run on the five-compartment model,
and each result is recorded beside the four-compartment result as agreeing or
not; and a test checks the new equations against an independently calculated
reference.

**Re-scoped 2026-12-24** by `PL-VZHT`, from the owner's confirmed record. What changed is named above.

**Generator check.** None: filed by the v0.8.0 scoping round (`PL-8NDZ`) from its approved scope, not by a finding.
