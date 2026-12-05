---
id: PL-VBFS
title: The control changes box's keyboard focus ring touches the first letter of its empty-state line, No settings changed yet in this run.
priority: P3
effort: S
status: ready
classes: defect
feature: interface-design-review
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/theme.py, src/anesthesia_sim/app/views.py, src/anesthesia_sim/app/run_view.py, tests/integration/test_keyboard_focus.py, docs/INTERFACE.md
deferred-from: v0.7.0 - the look of a focus ring, with no clinical value behind it; it is fixed in the pull request that triages it
added: 2026-11-29
filed-pr: 2388
payoff: the focus ring round a small scroll box never touches the words inside it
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

**Regression test.** `test_a_scroll_box_s_focus_ring_keeps_clear_of_the_rows_in_it`
in `tests/integration/test_keyboard_focus.py`. Two more tests there hold the
alignment and the refusal:
`test_a_scroll_box_s_rows_line_up_with_its_column_and_its_ring_lies_in_the_margin`
and `test_a_scroll_box_refuses_a_column_whose_margin_would_cut_off_its_ring`. Run against the code before the
fix with `QT_QPA_PLATFORM=offscreen uv run pytest -q tests/integration/test_keyboard_focus.py -k keeps_clear`,
it fails with "'Control changes': -2 px clear", one of three boxes it lists.
