---
id: PL-BMBB
title: Where an Area's part in view is narrower than a pinned-row control while the page scrolls sideways, the control is cut, such as the schematic's axis-top selector below about 138 px
priority: P1
effort: M
status: ready
classes: defect, safety
feature: interface-areas
touches: src/anesthesia_sim/app/views.py, src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_area_header_page_scroll.py
added: 2026-11-28
payoff: no setting's control in a pinned row is shown cut, so a value is never seen without its unit
---

**Problem.** `PL-BQB6` made each line of an Area's header and its View's pinned row wrap at the width of the Area's part in view while the page scrolls sideways. A control in such a row keeps a fixed width, so where the part in view is narrower than the control and its row's margins, the window's edge or the Area's own right edge still cuts the control. For the compartment schematic's axis-top selector (`ChartCeilingSelector`, 110 px wide, in a row with 14 px margins on each side) that is below about 138 px. The selector's text is the axis top as a MAC multiple, such as "4.5 ×MAC", and its start is drawn first, so a cut leaves the number without its "×MAC".

**Why it matters.** A number seen without its unit could be misread, which `CLAUDE.md`'s safety standard counts as a safety failure. The chart's MAC axis is labelled with its unit, and the selector names a setting rather than a modelled value, so the risk is lower than for the unit line `PL-BQB6` fixed. It takes a row of Areas a user arranges wider than the window, with an Area cut to a strip less than 138 px wide.

**What the test checks today.** `tests/integration/test_area_header_page_scroll.py`'s sideways test checks a control only where the Area's part in view is as wide as the control and its row's margins, so this cut passes it.

**Direction.** Find what the platform guides and Gas Man or Blender do with a control in a region narrower than the control, before choosing. Routes to weigh: hide the control while it cannot be drawn whole, as the schematic hides a label it cannot draw whole (`PL-GWTR`); let the selector shrink and elide its text with an ellipsis, as `wrapped_lines` does for a word (`app/qt_widgets.py`); or keep it and show it cut. Whether a cut control is acceptable is the owner's call where it carries a unit (`PL-KBBJ`).

**Done when.** Where an Area's part in view is narrower than a pinned-row control and its row's margins, the control is never shown cut: the route chosen from a cited source is built, and `tests/integration/test_area_header_page_scroll.py` checks a part in view narrower than the axis-top selector.

**Generator check.** The fact misread is the width of an Area's part in view while the page scrolls sideways, which `PL-BQB6` read for text and not for a control of fixed width. `PL-BQB6` and `PL-WV2L` are the other two items on it, both closed by fixes to the same layout code; this third is the same reader's last case, so it is fixed here rather than recorded as a head.
