---
id: PL-WV2L
title: While the page scrolls sideways, the compartment schematic's pinned row can grow by a wrapped line under its axis top control, and the Area does not check again that its box still shows a whole row of containers
priority: P2
effort: M
status: done
classes: defect, ux
feature: schematic
milestone: v0.7.0
touches: src/anesthesia_sim/app/area_layout.py, src/anesthesia_sim/app/pinned_heading.py, src/anesthesia_sim/app/qt_schematic.py, tests/integration/test_compartment_schematic_view.py, tests/integration/test_pinned_heading.py, docs/INTERFACE.md, docs/ARCHITECTURE.md
blocked-by: PL-BQB6
deferred-from: v0.7.0 - new: PL-B3M6's review found it on 2026-11-28; not safety or science, and no user sees a wrong value from it, since the canvas paints no container that is not whole (reproduced 2026-11-28)
added: 2026-11-28
closed: 2026-11-29
pr: 2385
filed-pr: 2369
payoff: a user who scrolls the page sideways is shown the too-small notice, which says how to make room, rather than a schematic with no containers at any scroll position
tests: tests/integration/test_compartment_schematic_view.py::test_a_sideways_scroll_that_wraps_the_pinned_row_shows_the_too_small_notice, tests/integration/test_compartment_schematic_view.py::test_a_sideways_scroll_that_shows_the_too_small_notice_keeps_the_focus_in_the_area, tests/integration/test_pinned_heading.py::test_a_heading_that_slides_says_so_once_a_sideways_scroll_changes_its_width
---

**Problem.** While the page scrolls sideways, the compartment schematic's pinned row can grow by a wrapped line under its axis top control, and the Area does not check again that its box still shows a whole row of containers

Found by pass 2 of `PL-B3M6`'s blind review (should-fix), 2026-11-28.
`PinnedHeadingSection` draws an Area's header and pinned row narrower while
the page scrolls sideways, down to the widest line's least width. Since
`PL-B3M6`, the schematic's pinned row holds the line under its axis top
control, which wraps, so the heading takes its height from `heightForWidth`
at the drawn width (`_height_at`). Drawn narrower, the line can take one more
row, and the heading and the space reserved under it grow by that row. The
box that scrolls the View then gets shorter. `AreaLayout._legible_need`
measures the row at the Area's full width, and no settle follows a sideways
scroll. So a box that was just tall enough can become too short to show a
whole row of containers, and the containers are drawn cut (`PL-GWTR`).

It needs four things at once: a layout of Areas wider than the window, which
no shipped Workspace makes at 1024 by 768 or larger (`PL-BQB6`'s
measurement); the line shown, which takes a refused, unsaved or unused saved
top; a box within one text row (14 to 15 px) of the schematic's legible
height; and a sideways scroll. Measuring the row at its least width instead
was tried in `PL-B3M6` and refused: it tips the Maintenance Workspace at 1440
by 900 with two compared runs into the too-small notice in the container's
font whenever the line shows.

Whatever `PL-BQB6` decides for lines cut by a sideways scroll decides this
too. With an ellipsis, the line keeps its rows while slid. With wrapping, the
Area has to check its box again when the heading grows.

**Reproduced 2026-11-28, and corrected: no container is drawn cut**
(offscreen platform, the container's font, on `main` at `b44506f7`). A row of
four Areas in a window 1400 by 800: the schematic over the bookmarks in the
first column, then agent cost, wash-in and the concentration chart. Saves of
the preferences fail, and a pick of 4 ×MAC shows the line under the "Axis top"
control. With the schematic taking 43.5% of its column, its box is 1 px taller
than the schematic's legible height, and at the page's left end some position
of the View's own scroll shows the containers whole. With the page scrolled to
its right end, the Area's heading grows from 92 to 107 px, the box shrinks
from 131 to 116 px, and the Area still reports nothing too small. At every
position of the View's scroll, the canvas then paints no containers, and
paints `CUT_CONTAINERS_TEXT` ("The containers are not wholly in view, so the
schematic hides them. Scroll to see them.") in their place. So the canvas's
own guard from `PL-GWTR` holds, and the brief's "the containers are drawn
cut" above does not. What is left is that the Area does not show its
too-small notice, which `docs/INTERFACE.md` § "The compartment schematic: what its heights, amounts and share bar assert"
requires wherever the box is too short to show a whole row of containers
under a run's heading, and that the canvas tells the user to scroll when no
scroll shows the containers.

**Why it matters.** A user who scrolls the page sideways can be left with a
schematic that shows no containers at any scroll position, under a line
telling them to scroll to see them, where the specification promises the
notice that states the size the View needs and how to give it that size. No
value is shown cut or wrong, so it is not a `safety` item.

**Two more readers of the same height, named by `PL-BQB6`'s thread on
2026-11-28.** First, the schematic's own legible height read its run
heading's size hint (`RunSchematic` in `app/qt_schematic.py`). Since `#2372`
the run's name and its share caption wrap, so a run heading drawn narrower
than its one line is taller than its hint. `#2372` therefore takes the
heading's height at the width it is drawn (`RunSchematic.legible_height` and
`heading_height`), so this reader is fixed there. Second, a pinned row's `sizeHint().height()` is no longer the
height it is drawn at, because each wrapping line now has an ignored
horizontal size policy (`measured_at_drawn_width` in `app/pinned_heading.py`).
Measured at a width near 28 px, the schematic's row hints about 428 px.
Heights are read with `heightForWidth` at the drawn width, as `_row_height` in
`app/area_layout.py` does. `#2372` also re-places every heading when an Area's
splitter moves or resizes (`_AreaSplitter` in `app/area_layout.py`).

**Generator check.** A one-off for now. The misread fact is the height an
Area's heading takes at the width it is drawn. `AreaLayout._legible_need`
reads it at the Area's full width when the layout settles, and
`PinnedHeadingSection` reads it at the drawn width at every sideways scroll.
The two readers above read it a third and a fourth way. No head's `misread:`
states this fact, and no other item misreads it, so it is not yet a
generator. Should another item misread it, record one. It is not a re-entry
of `PL-GWTR`: until `PL-B3M6` the heading did not grow when slid, and this
item was filed while `PL-B3M6` was built.

**Was blocked by `PL-BQB6`**, which closed on 2026-11-28 in `#2372`. That
pull request makes every line of an Area's heading wrap at the part in view,
so it changes how the heading grows, and it edits the same two files. This
item builds on it. `#2372` also makes a heading's line tell the heading of
its new height while its View is hidden, and checks an Area's need against
its header's every line, but it adds no check of the box after a sideways
scroll.

**Done when.** Wherever the page is scrolled sideways, an Area whose box is
then too short to show a whole row of containers under a run's heading shows
its too-small notice, and the notice goes once the box is tall enough again.
The schematic's legible height counts its run heading and pinned row at the
widths they are drawn. A test scrolls the page sideways in the layout above,
or one like it, and checks both.


**Built 2026-11-28.** A heading now tells the layout when a sideways scroll
changes the width it is drawn at. `PinnedHeadingSection` emits `slid` once it
has been placed after a change in the widths of its parts out of view, and
`widths_out_of_view` returns those widths. `AreaLayout` connects each Area's
`slid` to `_heading_slid`, which checks the Areas' room once the event loop
runs again (`follow_needs`), once however many headings slid. `_legible_need`
measures the pinned row, `_header_height` the header, and `AreaFrame._restate`
both, at the width they are drawn (`_heading_width`: the Area's width less its
parts out of view), and `follow_needs` compares the header heights too. An
Area's need and floor stay measured at its full width, so the size at which
the layout holds an Area never depends on where the page is scrolled. Only the
check of the box against the View's legible height reads the drawn width.
`#2372` already counts the run's heading at its drawn width
(`RunSchematic.legible_height`).

Measured on the offscreen platform in the container's font, with one run and
the line shown, the schematic over the bookmarks at 43.5% of its column in a
window 1400 by 800: the box is 196 px under the header at the page's left end,
and the schematic needs 195. At 20 px across, the line wraps onto two rows and
the need is 210, so the notice shows, while the run's heading stays 42 px. In
DejaVu Sans, the font of the CI runners, the first short position is 150 px
across, where the run's heading has grown too.

`test_a_sideways_scroll_that_wraps_the_pinned_row_shows_the_too_small_notice`
sizes the Area to 1 px of slack from measurements, scrolls 10 px at a time, and
works out the need from the row and the run's heading as drawn. Run against
`77c3ac22`, `main` after `#2377`, with only the test file changed (`QT_QPA_PLATFORM=offscreen uv run
pytest tests/integration/test_compartment_schematic_view.py -k
sideways_scroll_that_wraps`), it fails at `assert schematic.isVisible() is not
short` with "at 20 px across, the box is 196 px and the schematic needs 210".

`test_a_heading_that_slides_says_so_once_a_sideways_scroll_changes_its_width`
in `tests/integration/test_pinned_heading.py` checks the new signal: a
sideways scroll emits `slid` once, with the widths out of view, and a scroll
down emits nothing.

**Blind review, 2026-11-29.** Two passes named four faults, and all four are
fixed on this branch. Measurements are on the offscreen platform in the
container's font, in the layout of the sideways test.

1. Pass 1, should-fix: while the page was scrolled far enough right, the
   header was counted shorter than it was drawn. `_row_height` raised the
   width to the header's least width, the View chooser's one line (230 px),
   but the header's size policy ignores its width, so a layout draws it at
   the part in view, and its words wrap there. At 520 px across, the header
   and its rule were drawn 44 px tall and counted 27, so the stated need and
   the stated room below the header were both 17 px out. `_row_height` now
   measures a row whose policy ignores its width at the width it is given,
   which is the rule `measured_at_drawn_width` cites from Qt. With only that
   change undone, the sideways test fails with "at 510 px across, the box is
   179 px and the schematic needs 363", `assert 390 == (363 + 44)`.
2. Pass 1, optional: `_restate` did not run after a sideways scroll, so an
   Area already showing the notice kept the row and the notice's text it had
   at the earlier position. `AreaFrame` now connects
   `PinnedHeadingSection.slid` to `_restate`. The case the pass named, a View
   with no legible height held below its need, was not built here. The same
   connection keeps the notice in the part in view (3), and with only it
   undone the sideways test fails at 40 px across, `assert 40 <= 34`.
3. Pass 2, should-fix: the notice stood at the Area's full width, so its
   first words were out of view on the left whenever this check showed it.
   At 20 px across, the notice's title started 14 px into the Area with 20 px
   of the Area out of view. `AreaNotice.span_part_in_view` now grows the
   notice's margins by the parts out of view, as the header's line does.
4. Pass 2, should-fix: hiding the View moved the keyboard focus. With the
   schematic's scroll box focused, at 20 px across the focus moved to the
   axis top control, the next widget in the focus order (Qt's `hide_helper`),
   and the page scrolls to show whichever widget that is.
   `AreaFrame._move_focus_out_of` now gives the focus to the View chooser,
   which stays in view, before the View or the pinned row is hidden, and
   `_give_focus_back` returns it when the widget shows again.

Run against this branch's `f17fcd09`, before these fixes
(`QT_QPA_PLATFORM=offscreen uv run pytest
tests/integration/test_compartment_schematic_view.py -k sideways_scroll`), the
sideways test fails with "at 20 px across, the box is 196 px and the schematic
needs 210", `assert 20 <= 14`, and the focus test fails at `assert
frame.chooser.hasFocus()`.

**Documents checked 2026-11-29**, for statements this change makes untrue:
`docs/INTERFACE.md` § "The compartment schematic: what its heights, amounts
and share bar assert" (changed: the box is checked again after a sideways
scroll, and the developer note names `_heading_width`,
`PinnedHeadingSection.slid`, `AreaNotice.span_part_in_view`,
`AreaFrame._move_focus_out_of` and the eleventh and twelfth tests), § on an
Area's header and pinned row staying in view (changed: a notice spans the part
in view, and a hidden View's focus moves to the View chooser), the developer
note on each Area's header and pinned row (still true: an Area's need counts
its header at the Area's width), and the passages on sideways scrolling;
`docs/ARCHITECTURE.md`'s package map for `area_layout.py` and
`pinned_heading.py` (changed: `slid` named); the lines that
`tools/doc_check.py candidates` listed in `docs/interface-provenance.md`,
`.claude/rules/ui-areas.md` and `ROADMAP.md`, none of which states when an
Area's box is checked.
