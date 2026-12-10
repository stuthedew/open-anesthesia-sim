---
id: PL-VBFS
title: The control changes box's keyboard focus ring touches the first letter of its empty-state line, No settings changed yet in this run.
priority: P3
effort: S
status: done
classes: defect
feature: interface-design-review
milestone: v0.7.0
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/theme.py, src/anesthesia_sim/app/views.py, src/anesthesia_sim/app/run_view.py, tests/integration/test_keyboard_focus.py, tests/integration/test_qt_widgets.py, docs/INTERFACE.md
deferred-from: v0.7.0 - the look of a focus ring, with no clinical value behind it; it is fixed in the pull request that triages it
added: 2026-11-29
closed: 2026-12-05
pr: 2392
filed-pr: 2388
payoff: the focus ring round a small scroll box never touches the words inside it
tests: tests/integration/test_keyboard_focus.py::test_a_scroll_box_s_focus_ring_keeps_clear_of_the_rows_in_it, tests/integration/test_keyboard_focus.py::test_a_scroll_box_s_rows_line_up_with_its_column_and_its_ring_lies_in_the_margin, tests/integration/test_keyboard_focus.py::test_a_scroll_box_s_edge_keeps_clear_of_the_rows_above_and_below_it, tests/integration/test_keyboard_focus.py::test_a_scroll_box_refuses_a_column_whose_margin_would_cut_off_its_ring, tests/integration/test_qt_widgets.py::test_a_squeezed_fitted_scroll_box_keeps_its_least_height_of_rows_in_view
---

**Problem.** The control changes box's keyboard focus ring touches the first letter of its empty-state line, No settings changed yet in this run.

**Found 2026-11-29** by the review of `PL-NVT4`'s change, under the offscreen
platform. When Tab reaches the control changes box before any setting has
changed, its `FocusRing` touches the first letter of the line "No settings
changed yet in this run." The same happens without `PL-NVT4`'s style.

**Why it matters.** A ring that touches the text it surrounds makes the first
letter harder to read and the focus harder to see. No clinical value depends
on it, but the same box later lists the setting changes of a run.

**Done when.** The rows of every small scroll box, the record of control
changes and the chart keys among them, keep at least 2 px of clear space
inside the box's focus ring, with a test that fails where a row is closer.

**Generator check.** Not a generator. It shares one cause with `PL-W5J2`:
`FocusRing` draws inside a scroll box's outer edge, and nothing kept that band
clear of the bars and the rows. Both close here, and `PL-W5J2` records the
search for a third instance.

**Sources read 2026-12-05.** Microsoft's "Guidelines for visual feedback", at
learn.microsoft.com, section "High Visibility Focus Visuals", draws a 2 px
primary border outside a 1 px secondary border, which starts 1 px from the
control's bounds. So the primary border keeps 2 px clear of the control. WCAG 2.2 SC 2.4.13's Understanding document, at w3.org, notes that a
ring offset from the component still qualifies. `PL-W5J2` holds the rest.

**Fix.** `FittedScroll` in `app/qt_widgets.py` sets viewport margins of
`ROWS_CLEARANCE_PX`, which is `FOCUS_RING_WIDTH` plus `FOCUS_RING_GAP` (2 px,
from the Microsoft guidance), so its rows sit 4 px inside the box's edge on
every side. Its size hints add the same band, so the box asks for the room.

That alone moved the rows 4 px to the right of the heading above them, which
breaks the left edge the column's rows share. So `FittedScroll.add_to` adds the
box to its column through a layout item that gives it 4 px more than its place
on the left and on the right. The rows then start at the column's left edge,
as before, and the ring lies in the column's 14 px margin. This is how a CSS
outline works: MDN's page on `outline`, read 2026-12-05, says that "outlines
don't take up space, so they don't affect the layout of the document in any
way". Apple's `NSView.alignmentRectInsets`, read the same day, lets "custom
views that draw ornamentation around their content" be aligned "based on their
content, rather than just their frame". `add_to` refuses a column whose side
margin is narrower than 4 px, because the ring would be cut off there.

**Fix, second part, 2026-12-05.** In CI, which draws text in DejaVu Sans, the
band at the top and the bottom made the chart key's box 8 px taller. The
concentration plot then took 243 px of its 488 px Area at 1366 by 768, 1 px
less than half, and
`test_the_concentration_plot_takes_half_its_area_on_a_laptop` failed. So
`add_to` also lets the box reach into the column's gaps above and below its
place, as far as leaves `FOCUS_RING_GAP` clear of the next row, and never more
than `ROWS_CLEARANCE_PX`. That is 4 px in a View's column, whose rows are 6 px
apart, and 2 px in a run's record, whose rows are 4 px apart. The box then
takes no more of a View's column than before this item, and 4 px more of a
run's record. `add_to` also refuses a column whose top or bottom margin is
narrower than that reach. The half test failed in DejaVu Sans on the tree
before this part, and passes in both fonts after it.
`test_a_scroll_box_s_edge_keeps_clear_of_the_rows_above_and_below_it` holds the
clear space: with the box reaching 4 px into the record's 4 px gaps, it fails
with "'Control changes': 0 px from LinesHeldLabel at (14, 33, 396, 30)".

**Regression test.** `test_a_scroll_box_s_focus_ring_keeps_clear_of_the_rows_in_it`
in `tests/integration/test_keyboard_focus.py`. Two more tests there hold the
alignment and the refusal:
`test_a_scroll_box_s_rows_line_up_with_its_column_and_its_ring_lies_in_the_margin`
and `test_a_scroll_box_refuses_a_column_whose_margin_would_cut_off_its_ring`. Run against the code before the
fix with `QT_QPA_PLATFORM=offscreen uv run pytest -q tests/integration/test_keyboard_focus.py -k keeps_clear`,
it fails with "'Control changes': -2 px clear", one of three boxes it lists.

**Review, 2026-12-05.** Both blind review passes found that the 4 px band at
the top and the bottom came out of the box's least height. A box squeezed to
that height then showed 8 px less of its rows: 22 px of a run's record instead
of the 30 px that shows two lines, and 28 px of a chart's key instead of 36 px,
so the second line was cut through its letters. The band is now added to the
least height, and `CHART_KEY_LEAST_HEIGHT` and `RECORD_ENTRIES_LEAST_HEIGHT`
in `app/theme.py` say that they count the rows in view.
`test_a_squeezed_fitted_scroll_box_keeps_its_least_height_of_rows_in_view` in
`tests/integration/test_qt_widgets.py` fails without the fix with
"assert 22 == 30". Both passes also asked for the throwaway macOS workflow to
be removed before the merge, which it was.

**Docs checked, 2026-12-05.** `docs/INTERFACE.md`: the focus-ring requirement
in § "Color contrast, and the standard this interface is held to", the note on
the code behind the colour requirements, the developers' note on the pinned
headings and the scroll boxes, and the paragraph on the list of setting
changes. `docs/ARCHITECTURE.md`, `README.md` and
`.claude/skills/run-the-app/SKILL.md` were searched for the scroll boxes, their
least heights and the scroll bars' width, and say nothing this change makes
untrue. The least-height comments in `app/theme.py` were rewritten.
