---
id: PL-BMBB
title: Where an Area's part in view is narrower than a pinned-row control while the page scrolls sideways, the control is cut, such as the schematic's axis-top selector below about 138 px
priority: P1
effort: M
status: done
classes: defect, safety
feature: interface-areas
milestone: v0.7.0
touches: src/anesthesia_sim/app/views.py, src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/area_layout.py, tests/integration/test_area_header_page_scroll.py, tests/integration/test_qt_widgets.py, tests/integration/simulation_view/test_simulation_view_halt.py, docs/INTERFACE.md
added: 2026-11-28
closed: 2026-12-07
pr: 2406
payoff: no setting's control in a pinned row is shown cut, so a value is never seen without its unit
tests: tests/integration/test_area_header_page_scroll.py::test_a_pinned_row_gives_each_of_its_lines_the_height_its_words_need_where_it_is_drawn, tests/integration/test_area_header_page_scroll.py::test_the_axis_top_hidden_by_a_sideways_scroll_hands_the_focus_to_the_view_chooser_and_back, tests/integration/test_qt_widgets.py::test_a_flow_layout_hides_a_widget_it_withholds_while_the_row_is_too_narrow_for_it
---

**Problem.** `PL-BQB6` made each line of an Area's header and its View's pinned row wrap at the width of the Area's part in view while the page scrolls sideways. A control in such a row keeps a fixed width, so where the part in view is narrower than the control and its row's margins, the window's edge or the Area's own right edge still cuts the control. For the compartment schematic's axis-top selector (`ChartCeilingSelector`, 110 px wide, in a row with 14 px margins on each side) that is below about 138 px. The selector's text is the axis top as a MAC multiple, such as "4.5 ×MAC", and its start is drawn first, so a cut leaves the number without its "×MAC".

**Why it matters.** A number seen without its unit could be misread, which `CLAUDE.md`'s safety standard counts as a safety failure. The chart's MAC axis is labelled with its unit, and the selector names a setting rather than a modelled value, so the risk is lower than for the unit line `PL-BQB6` fixed. It takes a row of Areas a user arranges wider than the window, with an Area cut to a strip less than 138 px wide.

**What the test checks today.** `tests/integration/test_area_header_page_scroll.py`'s sideways test checks a control only where the Area's part in view is as wide as the control and its row's margins, so this cut passes it.

**Direction.** Find what the platform guides and Gas Man or Blender do with a control in a region narrower than the control, before choosing. Routes to weigh: hide the control while it cannot be drawn whole, as the schematic hides a label it cannot draw whole (`PL-GWTR`); let the selector shrink and elide its text with an ellipsis, as `wrapped_lines` does for a word (`app/qt_widgets.py`); or keep it and show it cut. Whether a cut control is acceptable is the owner's call where it carries a unit (`PL-KBBJ`).

**Done when.** Where an Area's part in view is narrower than a pinned-row control and its row's margins, the control is never shown cut: the route chosen from a cited source is built, and `tests/integration/test_area_header_page_scroll.py` checks a part in view narrower than the axis-top selector.

**Generator check.** The fact misread is the width of an Area's part in view while the page scrolls sideways, which `PL-BQB6` read for text and not for a control of fixed width. `PL-BQB6` and `PL-WV2L` are the other two items on it, both closed by fixes to the same layout code; this third is the same reader's last case, so it is fixed here rather than recorded as a head.

**Route chosen, 2026-12-07.** The control and its label are hidden while the row is narrower than the control, and shown again once it is wide enough. If the control had the keyboard focus, the focus moves to the Area's View chooser first and comes back when the control shows, as `PL-WV2L` does for a hidden View. Sources read this session:

1. Apple, Human Interface Guidelines, "Toolbars" (https://developer.apple.com/design/human-interface-guidelines/toolbars, read 2026-12-07): "The system automatically adds an overflow menu in macOS or iPadOS when items no longer fit", and items in the center area "automatically collapse into the system-managed overflow menu when the window shrinks enough in size". So a platform takes an item that does not fit out of the bar rather than drawing it cut.
2. Blender Manual, "Regions" (https://docs.blender.org/manual/en/latest/interface/window_system/regions.html, read 2026-12-07): "A region can be scrolled vertically and/or horizontally by dragging it with the MMB". Blender leaves the header's contents cut and lets the user scroll the region.

Hiding was taken over an overflow menu because the row only gets this narrow while the page scrolls sideways, and scrolling the page back brings the whole Area, control included, into view, which is the way back Blender's scrolled region also offers. An overflow button would be a second control for one rarely reached case. Eliding the selector's text was refused because an ellipsis replaces the end of "4.5 ×MAC", which is the unit. Showing it cut, Blender's way, is the failure this item records.

**Built.** `FlowLayout.withhold_where_narrower` hides a widget while the row is narrower than the part of it that cannot shrink, and emits `withholding` and `restored`. `_panel_row` registers the schematic's axis-top item with the selector as that part. `AreaFrame` moves the focus on `withholding`. Measured in the sideways test window: the selector is hidden from a part in view of 120 px (row 92 px, less than the selector's 110 px), and shown at 720 px.

**Review fold, 2026-12-07.** Two blind review passes found four optional points, all fixed. The schematic's line under the axis-top control ("Choose a top to replace it.") stayed on screen while the control it names was hidden, so it is now hidden and shown with the control (both passes found it). That line changes after the row's layout pass ends, through a queued connection, because a line shown during the pass kept the zero height it had while hidden: measured with the new test, the line was 0 px tall at a 110 px row where its words need 165 px, until the connection was queued. The row hides a withheld control again if its owner shows it while the row is still too narrow. The focus no longer returns to the control when the user moved it off the View chooser after the hand-over. Rule used for the control's least width: `max(minimumWidth, minimumSizeHint().width())`, kept over Qt's `QWidgetItem.minimumSize()`, which returns 0 for a hidden widget and so cannot measure a withheld control.

**Docs checked at close-out:** `docs/INTERFACE.md` (§ on the Area header and pinned row, updated), `docs/MODEL.md`, `docs/VERIFICATION.md` and `docs/PARAMETERS.md` (no statement about the pinned row), `README.md` (no statement about it).

The full check then failed one test, the halt gate's reader of connections in `tests/integration/simulation_view/test_simulation_view_halt.py`, which expected `connect` to take one argument. It now takes the slot as the first argument and ignores the connection's type.
