---
id: PL-NPR0
title: Rewrite docs/VERIFICATION.md's account of what keeps a real patient's data out of a run, now that four patient characteristics are inputs
priority: P1
effort: S
status: blocked
classes: docs, safety
feature: patient-model
touches: docs/VERIFICATION.md
blocked-by: PL-R8JK, PL-C3MQ, PL-B3SZ
deferred-from: v0.7.0 - filed 2026-11-27 as v0.8.0's Required scope (PL-8NDZ), after Gate 3 froze. Not live: checked 2026-11-27 at 009da829, the tree has no patient age or weight input and no fifth compartment, so no displayed value is wrong until this work starts
added: 2026-11-27
payoff: the verification document names the safeguards that still hold once a run can be built from a real patient's data
---

**Problem.** `docs/VERIFICATION.md` § "What keeps a real patient's data out of
a run" names two safeguards, and the fixed reference adult is one of them
(`PL-DXJR`). Once age, sex, height and weight are inputs, a run can be built
from a real patient's data, so that safeguard is gone and the section
describes a protection that no longer exists.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 14. A reader who trusts the
section would believe the application cannot hold a real patient's data when
it can.

**Done when.** The section and its hazard row describe the safeguards that
hold with four patient characteristics as inputs, and name the test that
checks each.

**Re-scoped 2026-12-24** by `PL-VZHT`, from the owner's confirmed record. What changed is named above.

**Generator check.** None: filed by the v0.8.0 scoping round (`PL-8NDZ`) from its approved scope, not by a finding.
