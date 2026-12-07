---
id: PL-11K6
title: The run's banner, shown for a refused setting, pushes Induction's wash-in plot out of its Area at 1440 by 900 and Maintenance's containers out at 1366 by 768
priority: P2
effort: M
status: ready
classes: defect, ux
feature: presentation-safety
touches: src/anesthesia_sim/app/run_view.py, src/anesthesia_sim/app/simulation_view.py, docs/INTERFACE.md, tests/integration/simulation_view/test_simulation_view_page.py
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-11-29
filed-pr: 2389
payoff: a refused setting's banner never pushes a Workspace's lesson out of view at the shipped screen sizes
---

**Problem.** The run's notice banner sits above the readouts, outside the Areas, and takes room when it shows. Measured on 2026-11-29 at `b20ca496` with a refused setting's banner showing (30 px tall where it wraps to two lines), Induction's wash-in plot was no longer wholly in view at 1440 by 900, and Maintenance's schematic containers were no longer wholly in view at 1366 by 768. `test_each_shipped_workspace_shows_its_lesson_whole_with_one_run` in `tests/integration/simulation_view/test_simulation_view_page.py` checks those sizes only with no banner showing. A refused drag shows this banner at its release today, and `PL-KCQX` adds a refused typed value to it.

**Why it matters.** The banner shows at the moments a user most needs the plot: a refused setting, the countdown to the longest supported run, and a halt. Each shipped Workspace is meant to show its lesson whole at the screen sizes `test_each_shipped_workspace_shows_its_lesson_whole_with_one_run` lists (`PL-D5J4`), and the banner breaks that at the two smallest sizes it lists.

**Done when.** With a refused setting's banner showing, Induction's wash-in plot is wholly in view at 1440 by 900 and Maintenance's containers at 1366 by 768, or `docs/INTERFACE.md` states which part may scroll while the banner shows and why. The lesson-whole test checks both sizes with the banner showing.

**Generator check.** The fact misread is how much room the Areas have, which the banner above them takes away while it shows. The layout tests measured the Areas only with no banner, so nothing read the room in the other state. No head names that fact (`bin/docket generators --misread`, read 2026-12-05), and no other open item misreads it. The fix is a test of the banner state beside the existing one.

**How it was found.** Measuring where `PL-KCQX` could report a typed value that the user leaves unapplied, on 2026-11-29.
