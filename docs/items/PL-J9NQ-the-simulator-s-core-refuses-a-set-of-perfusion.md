---
id: PL-J9NQ
title: The simulator's core refuses a set of perfusion fractions that does not sum to 1, in both core/parameters.py and core/patient.py, so the v0.8.0 body model's unassigned flow - the share of cardiac output going to bone, marrow, gonads and thymus, which take up no agent - cannot be expressed without changing that invariant
priority: P1
effort: M
status: ready
classes: defect
feature: patient-model
touches: src/anesthesia_sim/core/parameters.py, src/anesthesia_sim/core/patient.py
deferred-from: v0.8.0 - not live: checked 2026-12-26 against the tree, the shipped reference adult's three fractions sum to 1 exactly, so the invariant refuses nothing today and no displayed value is wrong
added: 2026-12-26
filed-pr: 2501
payoff: the body model can give bone, marrow, gonads and thymus their share of cardiac output instead of inflating every tissue group's flow by a tenth
---

**Problem.** The simulator's core refuses a set of perfusion fractions that does not sum to 1, in both core/parameters.py and core/patient.py, so the v0.8.0 body model's unassigned flow - the share of cardiac output going to bone, marrow, gonads and thymus, which take up no agent - cannot be expressed without changing that invariant

**Problem.** `_ReferenceAdultPayload._perfusion_fractions_must_sum_to_one` in
`src/anesthesia_sim/core/parameters.py` and `PatientCompartments.__post_init__`
in `src/anesthesia_sim/core/patient.py` both refuse a set of perfusion
fractions that differs from 1.0 by more than `FLOW_FRACTION_TOLERANCE`
(1e-12). The v0.8.0 body model gives the vessel-rich, muscle and fat groups
0.9214 of cardiac output at its reference patient, and the remaining 0.0786
goes to bone, bone marrow, gonads and thymus, which take up no agent. That
unassigned share cannot be written today.

**How it was found.** Writing the v0.8.0 specification (`PL-5PNY`), 2026-12-26,
while checking the flow balance over the supported range. The unassigned share
stays between 0.0121 and 0.0786 across that range and is never negative.

**Why it matters.** Renormalising the three fractions to 1 instead would
inflate every group's blood flow by about a tenth and shorten every time
constant by the same amount, silently. `docs/MODEL.md` section "The patient
model that is specified but not yet built" specifies a named unassigned flow
that returns arterial blood to the mixed-venous pool unchanged, which is Davis
and Mapleson's peripheral shunt (Table I, p. 401).

**Done when** the core accepts a fourth, agent-free share of cardiac output,
the invariant checks that all four shares sum to 1, and a test shows that the
three tissue groups' absolute flows are unchanged by its presence.

**Generator check.** One invariant written in two places, which `PL-5PNY` found once; a one-off of the body model's arrival, not a mechanism.
