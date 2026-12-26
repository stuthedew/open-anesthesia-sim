---
id: PL-CD5H
title: Nothing refuses a View or chart module that imports the model's stepping modules and works out a run's state itself
priority: P2
effort: S
status: done
classes: infra
feature: executable-instructions
milestone: v0.7.6
touches: tools/import_boundary_check.py, tests/unit/test_import_boundary_check.py, .claude/rules/run-is-its-definition.md, .claude/rules/ui-calculations.md
added: 2026-12-26
closed: 2026-12-26
pr: 2464
payoff: a View cannot show a value it worked out itself in place of the one the run recorded
tests: tests/unit/test_import_boundary_check.py::TestAnalyze::test_a_view_importing_what_steps_the_model_is_refused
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

**Built 2026-12-26.** `tools/import_boundary_check.py` holds four more
boundaries, one for each module named above, and allows them only in
`app/controller.py`. No file under `src/` had to change. A View that needs
something new asks the controller for it. `core/simulation_step.py` stays open
to every View, because it holds only the length of a step.

The tool's docstring said that five invariants were declared, and its table held
19. The sentence no longer gives a count.

**Documents checked 2026-12-26.** `.claude/rules/run-is-its-definition.md` keeps
what the check cannot see, which is how the controller itself reads a state.
`.claude/rules/ui-calculations.md` lists what the tool checks, and now names
this. `docs/ARCHITECTURE.md` § "Layering" sends a reader to the tool's table for
the full list, so it stays true, and so does `docs/VERIFICATION.md`, which
describes only the clock boundary.

**Fixed on the way.** `tools/us_spelling_check.py` typed the simulator's path,
`tests` and the four specification documents itself. It now reads them from
`tools/product_paths.py`. `PL-CYN9` holds why no check refused the copy.
