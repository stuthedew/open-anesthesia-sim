---
id: PL-1NYQ
title: Give each body model a record of the patient range it is supported over, and check the patient's inputs against that record
priority: P1
effort: M
status: blocked
classes: feature, safety, science
feature: patient-model
touches: src/anesthesia_sim/core, src/anesthesia_sim/data, docs/MODEL.md, docs/PARAMETERS.md, tests
blocked-by: PL-PTYM
added: 2026-12-24
filed-pr: 2437
payoff: a patient outside the body model's published range is refused rather than given plausible numbers, and a later model brings its own range
---

**Problem.** Nothing in the tree says which patients the body model is valid
for. The reference adult's record holds its volumes and flows but no range,
so the only statement of what the model covers would be the limits written
into the input controls.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 3. A model is claimed only for
the ground its data covers: "The qualification will only be valid for
situations covered by the qualification dataset" (European Medicines Agency,
EMA/CHMP/458101/2016, p. 13), and "It is important to explicitly state any
limitations of the model and provide a rationale for why they do not reduce
confidence in using the model for the COU", the context of use, which "may be
narrower than the overall model capability" (US Food and Drug Administration,
Assessing the Credibility of Computational Modeling and Simulation in Medical
Device Submissions, 2023, p. 35). `CLAUDE.md`'s safety-critical standard
makes model selection and model-compatibility logic safety-critical. The
owner asked on 2026-12-15 whether the code will cope when a patient needs a
different model, and this is the answer: the range travels with the model
rather than with the controls, so a later child model brings its own.

**The change.** `src/anesthesia_sim/data/patients/reference_adult.json`
already carries a schema version, an id and a display name. It gains the
patient range its equations are supported over, and the population they were
derived from. The patient's inputs are checked against the chosen model's
record. Age 18 to 80 years and a body mass index of 18.5 to 60 are the
reference adult's range: Berton et al. cover a body mass index of 18.5 to 60
and call their model "robust up to a BMI of 40 kg/m2 and less robust with a
BMI between 40 and 60" (*Clin Pharmacokinet* 2022;61:1251-70, PMC9439993).

**Done when.** The body model's record states its age and body-mass-index
range and the population its equations come from; a patient outside that
range is refused with a notice that names the limit, the value entered and
the model; a body mass index above 40 is accepted with a notice that the body
equations are less certain there; the refusals and the notice are tested at
each limit; and `docs/MODEL.md` and `docs/PARAMETERS.md` state the range.

**Generator check.** None: filed by the v0.8.0 re-scoping round (`PL-VZHT`) from the owner's confirmed scope, not by a finding.
