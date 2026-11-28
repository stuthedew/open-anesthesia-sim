---
id: PL-4XNT
title: The too-small notice hides an Area's pinned row too, so a schematic that a top that cannot be saved tips into the notice also hides the axis top control and the line that says why
priority: P2
effort: M
status: ready
classes: defect, ux
feature: schematic
touches: src/anesthesia_sim/app/area_layout.py, tests/integration/test_compartment_schematic_view.py, docs/INTERFACE.md
deferred-from: v0.7.0 - new: PL-B3M6's review found it on 2026-11-28; not safety or science, and no user sees a wrong value from it, since the too-small notice shows no value (triage 2026-11-28)
added: 2026-11-28
filed-pr: 2369
payoff: a user whose axis top cannot be saved still reads why in the schematic's Area and can pick another top there, rather than losing the whole schematic to a notice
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
