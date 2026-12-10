---
id: PL-4XNT
title: The too-small notice hides an Area's pinned row too, so a schematic that a top that cannot be saved tips into the notice also hides the axis top control and the line that says why
priority: P2
effort: M
status: done
classes: defect, ux
feature: schematic
milestone: v0.7.0
touches: src/anesthesia_sim/app/area_layout.py, tests/integration/test_compartment_schematic_view.py, docs/INTERFACE.md
deferred-from: v0.7.0 - new: PL-B3M6's review found it on 2026-11-28; not safety or science, and no user sees a wrong value from it, since the too-small notice shows no value (triage 2026-11-28)
added: 2026-11-28
closed: 2026-11-28
pr: 2377
filed-pr: 2369
payoff: a user whose axis top cannot be saved still reads why in the schematic's Area and can pick another top there, rather than losing the whole schematic to a notice
tests: tests/integration/test_compartment_schematic_view.py::test_an_area_too_short_for_the_line_under_the_axis_top_control_shows_the_too_small_notice, tests/integration/test_compartment_schematic_view.py::test_an_area_with_room_for_the_notice_alone_hides_the_pinned_row_and_shows_the_notice_whole, tests/integration/test_compartment_schematic_view.py::test_an_area_with_room_for_the_whole_notice_but_not_the_pinned_row_too_keeps_the_advice, tests/integration/test_compartment_schematic_view.py::test_a_settle_leaves_the_keyboard_focus_on_the_axis_top_control_over_the_too_small_notice
---

**Problem.** The too-small notice hides an Area's pinned row too, so a schematic that a top that cannot be saved tips into the notice also hides the axis top control and the line that says why

Found by both passes of `PL-B3M6`'s blind review (pass 1 should-fix, pass 2
optional), 2026-11-28. `AreaFrame._set_content_hidden` hides the pinned row
with the View while the too-small notice shows. Since `PL-B3M6`, the line
under the schematic's axis top control is in that row and counts in the
height the schematic needs. In an Area within the line's height (15 to 36 px)
of that height, a pick that cannot be saved, or a refused or unused saved top
at launch, replaces the whole schematic with the too-small notice. The
control and the line go with it, so the user does not read why the top will
not be kept, and cannot pick another top in that Area. The notice states the
size the View needs and how to give it that size, so no value is misread.
Measured 2026-11-28: the Maintenance Workspace at 1440 by 900 with two
compared runs leaves the box 21 px taller than the schematic needs in the
container's font, and the 21 px line fits exactly.

A route to weigh: keep the pinned row shown over the too-small notice, so the
unit lines, the control and the line stay in view. That changes how every
View with a pinned row looks while its Area is too small, so it needs a
source first (Blender's manual and the platform guides on a region too small
for its content).

**Reproduced 2026-11-28** (offscreen platform, the container's font, on
`main` at `b44506f7`). A Workspace that shows only the schematic, in a window
1366 px wide and just tall enough for the schematic without the line, with a
preferences store whose every save fails. Before the pick, the schematic, its
pinned row and its "Axis top" control are visible. After a pick of 4 ×MAC,
which cannot be saved, the Area reports itself too small (222 px needed below
its header, 201 px available), and the schematic, its pinned row, the control
and the line under it are all hidden. The line's text is set, so it would say
"The application could not save this axis top...", but nobody can read it.

**Why it matters.** A top that cannot be saved should cost the user a line of
explanation and nothing more. Here it costs the whole schematic in that Area,
and it removes the control that the line asks the user to use. So in a
Workspace whose only "Axis top" control is the schematic's, the user can
neither read why the top will not be kept nor pick another top, short of
dragging a border or resizing the window. This fails the requirement in
`docs/INTERFACE.md` § "The chart's fixed MAC axis" that each chart and
schematic "says under its "Axis top" control" why a top is not kept, and asks
the reader to choose one. `PL-B3M6`'s first done-when asked that no Area
swap its View because of the line, and that clause was replaced by a
measurement when the line moved into the pinned row, with this item recording
what the swap hides. No value is misread: the notice shows no value and
states the size the View needs.

**Generator check.** A one-off. The misread fact is what an Area keeps in view
while a notice takes its View's place: `AreaFrame._set_content_hidden` hides
the pinned row with the View. No head's `misread:` states it. The closest,
`PL-DKQ5`, is about the lines a shown value needs beside it, and here no value
is shown. It is not a re-entry, because `PL-B3M6` left the swap knowingly and
named this item in its brief.

**Done when.** In an Area that is just too short for the schematic and the
line, a pick that cannot be saved leaves the "Axis top" control and the line
under it visible in that Area. A pick, through that visible control, of the
top the next launch opens at clears the line and shows the schematic again.
A test shows both. The sentence in `docs/INTERFACE.md` § "The compartment
schematic: what its heights, amounts and share bar assert" that says the notice takes the place of the row with the control
and the line is rewritten to match. The route, such as keeping the pinned row
over the too-small notice, is chosen from a cited source (Blender's manual
and the platform guides on a region too small for its content), as the
second paragraph above says.

**Built 2026-11-28.** The row stays over the notice wherever both fit, the
route the second paragraph named. `AreaFrame._restate` measures the row and
the whole notice at the Area's width. Where both fit under the header, it
shows the row and gives the notice the height that is left. Where they do
not, it hides the row and gives the whole height to the notice, as before. So an Area held at its floor, which has room for the notice alone,
keeps the floor it had. The source is Blender's region layout, read at
`raw.githubusercontent.com/blender/blender/931bb2e7/source/blender/editors/screen/area.cc`
on 2026-11-28: `region_rect_recursive` places an editor's header regions
before its main region, gives the main region the rectangle that is left, and
marks a header region too small (`RGN_FLAG_TOO_SMALL`) only where the area
cannot hold it. `docs/interface-provenance.md` § "An editor cannot refuse a
size, and there is no minimum-size contract at all" records the same reading.
This does not reach that file's divergence "A required value is never hidden to
make room": the row holds no required value, and the notice still says the
View does not fit. No manual or platform guide covers a region too small for
its content in more detail than that source.

Measured on the offscreen platform in the container's font: the Maintenance
Workspace at 1366 by 768 with a branch open gives the schematic's Area 110 px
under its header, the row needs 44 px and the notice 85 px, so the row is
hidden there. At 1440 by 900 the Area is not too small.

`test_an_area_too_short_for_the_line_under_the_axis_top_control_shows_the_too_small_notice`
now checks that the notice, the control and the line are visible, with the row
above the notice and the notice drawn whole, and its existing end checks that
a top picked through that control clears the line and shows the schematic.
Run against `main` at `da24c42b` with only the test file changed (`QT_QPA_PLATFORM=offscreen
pytest tests/integration/test_compartment_schematic_view.py`), it fails at
`assert line.isVisible()`. The new
`test_an_area_with_room_for_the_notice_alone_hides_the_pinned_row_and_shows_the_notice_whole`
holds the other branch, and passes on `main` too, because `main` hid the row
everywhere.

**Blind review, 2026-11-28.** Both passes found that every settle hid the row
and showed it again while the notice showed, because `show_too_small` and
`show_pin` hid it through `_set_content_hidden` before `_restate` showed it.
Qt moves the focus out of a widget it hides and does not give it back
(`QWidgetPrivate::hide_helper` in qtbase 6.12's
`src/widgets/kernel/qwidget.cpp`, read at `raw.githubusercontent.com/qt/qtbase/v6.12.0`
on 2026-11-28), so a user on the "Axis top" control lost the focus to the
View chooser at each settle. `_set_content_hidden` now leaves the row to
`_restate` while the notice shows. Both passes also found that, in an Area
with room for the whole notice but not for the row as well, the first build
showed the row and cut the notice's sentence on how to make room. The row now
shows only where the row and the whole notice fit. NUREG-0700 Rev. 3,
guideline 2.7.3-1 (p. 2-86), read in full at `osti.gov/servlets/purl/1644018`
on 2026-11-28, asks that an error message "state the error and possible
subsequent operations", and the row holds such an operation only for some
Views. With the schematic beside the branch control in a window 1060 by 600
and the line shown, the Area has 169 px under its header, the row needs 65,
the whole notice 85 and the short statement 68. Pass 1 also found that the
row is measured at the Area's full width while the page scrolls sideways;
that is `PL-WV2L`'s work, and this thread builds it next.

`test_an_area_with_room_for_the_whole_notice_but_not_the_pinned_row_too_keeps_the_advice`
and `test_a_settle_leaves_the_keyboard_focus_on_the_axis_top_control_over_the_too_small_notice`
hold the two fixes. Run against this branch's commit `9ece6482` with only the
test file changed (`QT_QPA_PLATFORM=offscreen uv run pytest
tests/integration/test_compartment_schematic_view.py -k "whole_notice_but_not
or settle_leaves_the_keyboard"`), they fail at `assert not
schematic.pinned_row.isVisible()` and `assert selector.hasFocus()`.

Documents checked: `docs/INTERFACE.md` § "The compartment schematic: what its
heights, amounts and share bar assert" (rewritten as the done-when asks) and
its developer note, § "Values that must stay reachable" on a View too small
for its Area, `docs/interface-provenance.md` §§ "An editor cannot refuse a size" and
"Diverged, and each divergence has a specific cause", `docs/ARCHITECTURE.md`'s
package map entries for `area_layout.py`, `pinned_heading.py` and `sizing.py`,
`ROADMAP.md`'s lines naming `area_layout.py` and the too-small notice, and
`.claude/rules/ui-areas.md`. None but the first needed a change.
