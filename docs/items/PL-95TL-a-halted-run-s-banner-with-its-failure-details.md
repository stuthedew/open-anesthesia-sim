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


**Measured, 2026-12-07.** Each banner was shown in the shipped Workspaces at every size in `_LESSON_WHOLE_SCREENS_PX`, in the container's font (Inter) and in DejaVu Sans, which the CI runners draw in.

1. A halted run's banner, details closed, is 65 px tall in Inter and 62 px in DejaVu Sans at 1366 to 1536 px wide, and 50 px or 62 px at 1920. It scrolls the lesson at the same two sizes as a refused setting's banner, Induction at 1440 by 900 (by 33 px in Inter, 21 in DejaVu) and Maintenance at 1366 by 768 (by 32 px, 16 px), and nowhere else. So `_BANNER_SCROLLS_THE_LESSON_PX` holds for both banners in both fonts.
2. With "Show details" open the banner is 152 px in Inter and 144 px in DejaVu. Induction at 1440 by 900 scrolls by 120 px (Inter) or 103 px (DejaVu). Maintenance at 1536 by 864 scrolls by 23 px or 2 px. Maintenance at 1366 by 768 shows the schematic's too-small notice in Inter, and in DejaVu leaves an Area 138 px tall under a lesson about 186 px tall, which the user scrolls through. The other sizes keep the lesson whole. The sizes differ between fonts, so the test for this case checks each size for one of the documented outcomes instead of a list.
3. Two compared runs do not keep the lesson whole even with no banner: Induction's wash-in plot scrolls (by 200 px at 1440 by 900 and 63 px at 1920 by 1080 in Inter), and Maintenance's schematic shows its too-small notice at 1366 by 768, 1440 by 900 and 1536 by 864 and scrolls at 1920 by 1080, as `PL-CBYS` documents. The one-run promise of `PL-D5J4` does not extend to two runs, so `docs/INTERFACE.md` now says so, and no two-run banner test was added.

Opening the details at 1366 by 768 can replace the Maintenance schematic with the too-small notice. That is the existing rule for an Area too short for a row of containers (`PL-GWTR`), applied while the run is halted and the user has asked for the details; the notice goes when the details close.
