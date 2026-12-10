---
id: PL-95TL
title: A halted run's banner with its failure details, and two compared runs' banners, may be taller than a refused setting's and push a Workspace's lesson further out of its Area; only one run's two-line refused-setting banner was measured (PL-11K6)
priority: P2
effort: M
status: done
classes: defect, ux
feature: presentation-safety
milestone: v0.7.0
touches: tests/integration/simulation_view/test_simulation_view_page.py, tests/unit/test_view_registry.py, docs/INTERFACE.md, src/anesthesia_sim/app/view_registry.py, src/anesthesia_sim/app/area_layout.py, src/anesthesia_sim/app/run_view.py, src/anesthesia_sim/app/simulation_view.py, src/anesthesia_sim/app/qt_widgets.py
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-07
closed: 2026-12-07
pr: 2409
filed-pr: 2398
payoff: the document's promise about where a Workspace's lesson goes while the run's banner shows holds for every banner, not only the shortest
tests: tests/integration/simulation_view/test_simulation_view_page.py::test_the_run_s_banner_moves_each_lesson_no_further_than_its_own_height, tests/integration/simulation_view/test_simulation_view_page.py::test_a_halted_run_s_open_details_move_each_lesson_no_further_than_the_banner_s_height, tests/unit/test_view_registry.py::test_the_too_small_notice_says_to_hide_a_run_s_open_failure_details_first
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

**Review fold, 2026-12-07.** Two blind review passes found five points, all fixed.

1. Pass 1 F1 (should-fix): with the details open at 1366 by 768, the schematic's too-small notice told the user to "Make the window taller, or choose a smaller View", and never that hiding the details gives the room back. While any run's details are open, every too-small notice now starts "Hide the failure details, ...". It describes the action rather than the button, as Microsoft's Writing Style Guide, "Formatting text in instructions" (https://learn.microsoft.com/en-us/style-guide/procedures-instructions/formatting-text-in-instructions, read 2026-12-07), asks: "Avoid talking about UI elements. Instead, describe what the customer needs to do." Each run's `FailureDetails` toggle reaches `SimulationView._state_run_details`, which tells `AreaLayout.show_run_details`, and each `AreaFrame` passes it to `too_small_text`. Against the code before the fix, `uv run pytest tests/integration/simulation_view/test_simulation_view_page.py -k "open_details and Maintenance-1366"` failed with `assert 'Hide the failure details, ' in 'It needs at least 720 by 174 px; this Area is 720 by 167. Make the window taller, or choose a smaller View from the menu above.'`.
2. Pass 1 F2 and pass 2 F2 (should-fix, the same point): the open-details test accepted a lesson taller than its Area in any Workspace on a scroll bar alone, and a too-small notice in any Area. It now allows the taller case only for the Maintenance schematic and requires scrolling its Area to the end to bring the lesson's foot into view, and it requires the one visible notice to be the schematic's.
3. Pass 2 F1 (should-fix): the banner test never checked that the lesson was there, so a lesson replaced by a too-small notice passed. Both tests now require the Workspace's whole lesson.
4. Pass 1 F3 (optional): `docs/INTERFACE.md` no longer said that two runs' banners are unmeasured. It now says so.

**Docs checked at close-out:** `docs/INTERFACE.md` (§ on the run's banner and the Areas, updated), `docs/MODEL.md`, `docs/VERIFICATION.md`, `docs/PARAMETERS.md` and `README.md` (none states the banner's height or the too-small notice's wording).
