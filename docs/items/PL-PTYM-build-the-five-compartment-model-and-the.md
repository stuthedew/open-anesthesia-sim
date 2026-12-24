---
id: PL-PTYM
title: Build the five-compartment model and the patient's body in core/, with the agent conserved across every compartment
priority: P1
effort: L
status: blocked
classes: science, feature
feature: patient-model
touches: src/anesthesia_sim/core, src/anesthesia_sim/data, tests
blocked-by: PL-5PNY
deferred-from: v0.7.0 - filed 2026-11-27 as v0.8.0's Required scope (PL-8NDZ), after Gate 3 froze. Not live: checked 2026-11-27 at 009da829, the tree has no patient age or weight input and no fifth compartment, so no displayed value is wrong until this work starts
added: 2026-11-27
payoff: the simulator computes Eger's five-compartment model and the patient's own body, and conserves the agent
---

**Problem.** `core/` computes four compartments for one stored body. The
specification in `PL-5PNY` adds a fifth compartment and a body computed from
the patient's age, sex, height and weight, and changes nothing a user sees
until it is built.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 2. The model a user sees is
whatever `core/` computes. Agent conservation is a release gate under the
development rules, and a fifth compartment is a new place for agent to go
missing. Once the volumes and flows are computed rather than stored, every one
of them is a result that the rest of the model depends on.

**Done when.** `core/` computes the intertissue compartment, the larger lung
store and the patient's compartment volumes, blood flows, cardiac output and
ventilation as `docs/MODEL.md` specifies them, and a test checks that the
amount of agent is conserved across all compartments, to the precision the
existing conservation tests use.

**Re-scoped 2026-12-24** by `PL-VZHT`, from the owner's confirmed record. What changed is named above.

**Generator check.** None: filed by the v0.8.0 scoping round (`PL-8NDZ`) from its approved scope, not by a finding.
