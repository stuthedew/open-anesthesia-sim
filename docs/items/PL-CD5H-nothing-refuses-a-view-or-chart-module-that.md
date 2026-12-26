---
id: PL-CD5H
title: Nothing refuses a View or chart module that imports the model's stepping modules and works out a run's state itself
priority: P2
effort: S
status: ready
classes: infra
feature: executable-instructions
touches: tools/import_boundary_check.py, tests/unit/test_import_boundary_check.py, .claude/rules/run-is-its-definition.md
added: 2026-12-26
payoff: a View cannot show a value it worked out itself in place of the one the run recorded
---

**Problem.** Nothing refuses a View or chart module that imports the model's stepping modules and works out a run's state itself

**Reproduced 2026-12-26.** With an import of `AgentUptakeSystem` added to
`src/anesthesia_sim/app/playback.py`, `tools/import_boundary_check.py` still
reports 0 errors.

**Why it matters.** `.claude/rules/run-is-its-definition.md` says that the step
is the only code that computes the state of a reached second, and that every
reader takes it from the run's record. A View that steps the model itself, or
reads a compartment back, can show a value that differs from the recorded one
(`PL-MH9J`).

**Done when.** `tools/import_boundary_check.py` refuses an import of
`core/uptake_system.py`, `core/prediction.py`, `core/simulation.py` or
`core/stored_states.py` from any module under `app/` except `app/controller.py`,
which is the only one that imports them today. The rule file keeps what the check
cannot see: that the controller itself reads the record again and does not
recompute.

**Generator check.** Not a generator: the item comes from an audit the owner asked for, and each of its rules is a separate fact. No head in `bin/docket generators --misread` states this one.
