---
id: PL-57GB
title: The concentration chart and wash-in plot Views gave a gap of spacing to each empty column of run lines, which left the concentration plot less than half its Area at 1366 by 768 in macOS's font
priority: P2
effort: S
status: ready
classes: defect, ux
feature: interface-matches-its-spec
touches: src/anesthesia_sim/app/views.py, tests/integration/simulation_view/test_simulation_view_page.py, docs/INTERFACE.md
deferred-from: v0.8.0 - captured after the freeze, and not safety or science
added: 2026-12-10
filed-pr: 2433
payoff: the concentration plot keeps at least half its Area at 1366 by 768 on a Mac, and no View gives a gap to a line it does not show
---

**Problem.** The concentration chart and wash-in plot Views gave a gap of spacing to each empty column of run lines, which left the concentration plot less than half its Area at 1366 by 768 in macOS's font

**Found 2026-12-10**, by the first run of `PL-2Y1L`'s macOS job (run 48520392831, job 149061314052). `test_the_concentration_plot_takes_half_its_area_on_a_laptop` failed there: in the Default Workspace at 1366 by 768, the plot was 231 px tall in a 480 px Area, and the test asks for at least half (`PL-K4CZ`).

**Cause.** A throwaway probe on the same runner (run 48522839920) listed the rows of the concentration chart View's column. Two of them were shown with no height: the column of each run's line about traces above the axis (`off_scale`) and the column of each run's line about unmarked changes (`unmarked_changes`), both `_RunLines` in `app/views.py`. A column of no height that is shown still adds one gap of the View's row spacing (`VIEW_ROW_SPACING`, 6 px), so the two cost the plot 12 px whenever no such line shows, which is most of the time. The wash-in plot View holds three such columns (`states`, `preview_notes`, `unmarked_changes`), and with one run in Induction at 1440 by 900 the last two were empty, which cost its plot 12 px as well. The rows above the plot in macOS's font are taller than in the Linux test fonts: the legend's box is 128 px there, 120 px in DejaVu Sans and 110 px in Inter. So only on macOS did the 12 px decide whether the plot had half its Area.

**Why it matters.** `PL-K4CZ` set the bar so that, at the smallest supported screen, the plot gets more height than the text that explains it. On a Mac the plot had less.

**Done when.** A `_RunLines` column is hidden while every line in it is hidden, a test fails while a row shown in the concentration chart View's column has no height, and the plot has at least half its Area at 1366 by 768 on the macOS job.

**Generator check.** The cause is `PL-2Y1L`'s: a layout checked only in the Linux test fonts, where the 12 px did not decide the bar. The fact misread is whether a shown column with nothing in it costs a View height. No other open item has this cause, so it is not a generator.
