---
id: PL-R8JK
title: Make patient age an input for adults, 18 to 80 years, refusing an age outside the range with a notice that names the limit, the value and the model
priority: P1
effort: M
status: blocked
classes: feature, safety
feature: patient-model
touches: src/anesthesia_sim/core, src/anesthesia_sim/data, src/anesthesia_sim/app, docs/MODEL.md, docs/INTERFACE.md, tests
blocked-by: PL-PTYM
deferred-from: v0.7.0 - filed 2026-11-27 as v0.8.0's Required scope (PL-8NDZ), after Gate 3 froze. Not live: checked 2026-11-27 at 009da829, the tree has no patient age or weight input and no fifth compartment, so no displayed value is wrong until this work starts
added: 2026-11-27
payoff: a user sets the patient's age, from 18 years, and an age outside the sourced range is refused with a notice that says why
---

**Problem.** Age is not an input. Every MAC figure on screen is a
40-year-old's, and the body is a 40-year-old's.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 8. Age is the input that moves
MAC: about 6% per decade for every agent (Mapleson 1996, *Br J Anaesth*
76:179-85, p. 181). It also moves cardiac output, which moves uptake.

**The range.** The lower limit is 18 years (project owner, 2026-11-27,
ratified, over children from 1 year on an adult body scaled by weight).
Mapleson's equation holds from 1 year (p. 181), and restricting his data to 18
and over barely changed the fit (p. 180). The body model is an adult's, and
young children's shares of body mass and cardiac output differ substantially
(Davis and Mapleson 1981, *Br J Anaesth* 53:399-405, p. 402). The upper limit
is 80 years, the oldest age in Schlender's cardiac-index table (*Clin
Pharmacokinet* 2016;55:1573, Table 3, PMC5107207); Mapleson's oldest group
averages 82.0 years (Table 1, p. 181). The default is 40 years, the age the
stored MAC belongs to. The range is held on the body model's record by
`PL-1NYQ`, so this work reads it rather than restating it.

**Done when.** A user can set an age within the range; an age outside it is
refused with a notice that names the limit, the value entered and the model;
and the refusal is tested at both limits.

**Re-scoped 2026-12-24** by `PL-VZHT`, from the owner's confirmed record. What changed is named above.

**Generator check.** None: filed by the v0.8.0 scoping round (`PL-8NDZ`) from its approved scope, not by a finding.
