---
id: PL-18MM
title: A tissue group builds its capacity 15 times a step and the patient builds its tuple of groups 9 times, although neither input changes within a step, which costs about 6% of every step
priority: P3
effort: S
status: untriaged
classes: perf
feature: patient-model
touches: src/anesthesia_sim/core/tissue.py, src/anesthesia_sim/core/patient.py, tests/unit/test_tissue.py
deferred-from: v0.8.0 - measured and filed 2026-12-24, after the 2026-12-10 freeze
added: 2026-12-24
filed-pr: 2446
payoff: a step costs 6% less with every check it makes today, measured
---

**Problem.** A tissue group builds its capacity 15 times a step and the patient builds its tuple of groups 9 times, although neither input changes within a step, which costs about 6% of every step

**Problem.** A tissue group's capacity is its volume times its tissue:gas
partition coefficient, and `TissueGroup.capacity_l` forms it again on every
read: 15 times a step in the default case, because the step reads the whole
state three times and each read divides a group's agent amount by its capacity,
and each write of an agent amount checks it against the capacity too.
`PatientCompartments.tissues` builds its tuple of the three groups nine times a
step from the same three fields. Neither input changes within a step.

**Measured 2026-12-24**, in a project container with four cores, on `main` at
`d742731b`. Caching both, so each is formed once and again whenever an input is
written, brought six simulated hours of whole-second steps from 2.446 s to
2.284 s, a 6.4% saving. `PL-07T5` has the whole measurement of the step and
why the rest of its cost is the checked types doing their work.

**Why it was not taken there.** A stored capacity is a value derived from two
others held beside them in a guarded compartment, and nothing in the tree would
catch the stored copy going stale. `PL-07T5` accepted the step's cost rather
than add it for 6%.

**Done when.** Each of the two is formed once, written by the same guarded
setter that writes its inputs, with a test that a write of a volume or a
coefficient leaves the stored capacity equal to the product of the two, and the
release's trajectory comparison shows no computed value changed.

**Generator check.** Not a generator: one measurement, of two properties in two
modules.
