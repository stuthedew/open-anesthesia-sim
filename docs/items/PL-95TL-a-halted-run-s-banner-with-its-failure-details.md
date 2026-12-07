---
id: PL-95TL
title: A halted run's banner with its failure details, and two compared runs' banners, may be taller than a refused setting's and push a Workspace's lesson further out of its Area; only one run's two-line refused-setting banner was measured (PL-11K6)
priority: P2
effort: M
status: ready
classes: defect, ux
feature: presentation-safety
touches: tests/integration/simulation_view/test_simulation_view_page.py, docs/INTERFACE.md
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-07
filed-pr: 2398
payoff: the document's promise about where a Workspace's lesson goes while the run's banner shows holds for every banner, not only the shortest
---

**Problem.** A halted run's banner with its failure details, and two compared runs' banners, may be taller than a refused setting's and push a Workspace's lesson further out of its Area; only one run's two-line refused-setting banner was measured (PL-11K6)

**Why it matters.** The banner shows when a user most needs the plot: a halt and a comparison. `docs/INTERFACE.md` says each shipped Workspace keeps its lesson in view at the listed screen sizes, with the lesson scrolling inside its Area by no more than the banner's height (`PL-11K6`). That was measured for one run's two-line refused-setting banner only, so for a taller banner the statement is untested.

**Done when.** A halted run's banner with its failure details, and the banners of two compared runs, are measured at the screen sizes the lesson-whole test lists. The test covers the tallest of them, and `docs/INTERFACE.md` states what each does to the lesson, or the layout keeps the lesson in view.

**Reclassified at triage, 2026-12-07.** Filed with no class. It is a `defect`: a known gap in expected test coverage, by the triage rule from `PL-W0WC`, because `docs/INTERFACE.md`'s statement on the banner and the lesson is a requirement that no test checks for these banners.

**Generator check.** The fact misread is how much room the Areas keep while the run's banner shows, the fact `PL-11K6` names; the layout tests measured one banner's height and the document generalised it. No head names that fact (`bin/docket generators --misread`, read 2026-12-07), and this is the second item on it, so it is not yet a generator.
