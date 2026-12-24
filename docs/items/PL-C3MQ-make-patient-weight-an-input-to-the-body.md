---
id: PL-C3MQ
title: Make patient weight an input to the body equations, within the body model's sourced range
priority: P1
effort: L
status: blocked
classes: feature, science, safety
feature: patient-model
touches: src/anesthesia_sim/core, src/anesthesia_sim/data, src/anesthesia_sim/app, docs/MODEL.md, docs/PARAMETERS.md, tests
blocked-by: PL-PTYM
deferred-from: v0.7.0 - filed 2026-11-27 as v0.8.0's Required scope (PL-8NDZ), after Gate 3 froze. Not live: checked 2026-11-27 at 009da829, the tree has no patient age or weight input and no fifth compartment, so no displayed value is wrong until this work starts
added: 2026-11-27
payoff: a user sets the patient's weight and the body the agent fills is computed from it
recurrences: 2026-12-24 PL-DH8W
---

**Problem.** Weight is not an input. The body is the stored reference adult,
so two patients of different weights get the same uptake.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 10. Weight is what most changes
uptake between two adults of the same age. `PL-YKSM` showed that scaling only
the flows makes a light patient equilibrate more slowly, the wrong way round,
so the volumes, the flows, the alveolar gas volume and ventilation move
together or not at all (planned-milestone item 30).

**What changed in the re-scope.** Weight no longer scales a stored body by one
rule. It is one of the four characteristics the body equations take (`PL-5PNY`
specifies them, `PL-PTYM` builds them), so the volumes and flows move together
because they are computed from the same body rather than because a rule keeps
them in step. The range is the body model's own, held on its record by
`PL-1NYQ`: a body mass index from 18.5 to 60 (Berton et al. 2022, *Clin
Pharmacokinet* 61:1251-70, PMC9439993).

**Done when.** A user can set the patient's weight; the compartment volumes,
the blood flows, cardiac output and ventilation all follow from it through the
body equations; the limits on cardiac output and ventilation move with it; and
`docs/MODEL.md` states what weight changes and over what range.

**Re-scoped 2026-12-24** by `PL-VZHT`, from the owner's confirmed record. What changed is named above.

**Generator check.** None: filed by the v0.8.0 scoping round (`PL-8NDZ`) from its approved scope, not by a finding.
