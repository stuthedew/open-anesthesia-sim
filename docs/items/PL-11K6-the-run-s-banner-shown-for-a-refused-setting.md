---
id: PL-11K6
title: The run's banner, shown for a refused setting, pushes Induction's wash-in plot out of its Area at 1440 by 900 and Maintenance's containers out at 1366 by 768
priority: P2
effort: M
status: done
classes: defect, ux
feature: presentation-safety
milestone: v0.7.0
touches: src/anesthesia_sim/app/run_view.py, src/anesthesia_sim/app/simulation_view.py, docs/INTERFACE.md, tests/integration/simulation_view/test_simulation_view_page.py
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-11-29
closed: 2026-12-07
pr: 2398
filed-pr: 2389
payoff: a refused setting's banner moves a Workspace's lesson by no more than its own height, inside the lesson's own Area, and the document says at which screen sizes
tests: tests/integration/simulation_view/test_simulation_view_page.py::test_the_run_s_banner_moves_each_lesson_no_further_than_its_own_height
---

**Problem.** The run's notice banner sits above the readouts, outside the Areas, and takes room when it shows. Measured on 2026-11-29 at `b20ca496` with a refused setting's banner showing (30 px tall where it wraps to two lines), Induction's wash-in plot was no longer wholly in view at 1440 by 900, and Maintenance's schematic containers were no longer wholly in view at 1366 by 768. `test_each_shipped_workspace_shows_its_lesson_whole_with_one_run` in `tests/integration/simulation_view/test_simulation_view_page.py` checks those sizes only with no banner showing. A refused drag shows this banner at its release today, and `PL-KCQX` adds a refused typed value to it.

**Why it matters.** The banner shows at the moments a user most needs the plot: a refused setting, the countdown to the longest supported run, and a halt. Each shipped Workspace is meant to show its lesson whole at the screen sizes `test_each_shipped_workspace_shows_its_lesson_whole_with_one_run` lists (`PL-D5J4`), and the banner breaks that at the two smallest sizes it lists.

**Done when.** With a refused setting's banner showing, Induction's wash-in plot is wholly in view at 1440 by 900 and Maintenance's containers at 1366 by 768, or `docs/INTERFACE.md` states which part may scroll while the banner shows and why. The lesson-whole test checks both sizes with the banner showing.

**Generator check.** The fact misread is how much room the Areas have, which the banner above them takes away while it shows. The layout tests measured the Areas only with no banner, so nothing read the room in the other state. No head names that fact (`bin/docket generators --misread`, read 2026-12-05), and no other open item misreads it. The fix is a test of the banner state beside the existing one.

**Decided 2026-12-07: the second route of the Done-when.** Measured on this branch at `baed9398` in Inter, a refused setting's banner is 30 px tall at both sizes, and with the page's 12 px spacing under it the lesson's Area loses 42 px. The wash-in plot then ends 19 px below its Area's edge at 1440 by 900, and Maintenance's containers 18 px below at 1366 by 768. Before the banner opened they had 14 px and 24 px to spare. No layout that keeps the banner where it is can fit it in that room. The other routes each cost more than the scroll: a banner drawn over the Areas hides the top of a View for as long as it stays, which is until the next applied setting, and room kept for the banner while it is hidden takes the same height from every Workspace all the time. Moving the banner out of the always-shown region would move a value `docs/INTERFACE.md` § "Minimum displayed outputs" requires, which is the owner's call (`PL-KBBJ`), and nothing measured here makes the case for it. So the banner stays, the lesson scrolls inside its own Area by no more than the banner's height and spacing at the two sizes, and `docs/INTERFACE.md` says so beside the rule that a View scrolls inside its Area.

**Blind review, 2026-12-07.** Pass 1 found that at the two sizes a user who leaves the banner showing sees the lesson's Area with a scroll bar and the cut part not drawn, until a setting is applied or the Area is scrolled. That is the cost this decision accepts. The test fails if a later change makes the lesson fit, but only so that the two sizes are taken out of `docs/INTERFACE.md` and the test's list, as the list of sizes is held to be true in both directions. Pass 1 also found that `docs/INTERFACE.md` claimed the lesson stays whole at the other sizes for any banner, where only one run's refused-setting banner was measured. The paragraph now says that a halted run's banner and two compared runs' banners can be taller and were not measured, and `PL-95TL` records measuring them.

**How it was found.** Measuring where `PL-KCQX` could report a typed value that the user leaves unapplied, on 2026-11-29.

**Docs checked 2026-12-07.** `docs/INTERFACE.md` § "Values that must stay reachable" (the new paragraph on the banner, beside the rule that a View scrolls inside its Area) and the schematic's note for developers, whose sizes are measured with no banner and stay true, and `README.md`, which names no screen size.
