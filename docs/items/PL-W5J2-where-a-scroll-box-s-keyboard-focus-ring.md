---
id: PL-W5J2
title: Where a scroll box's keyboard focus ring crosses its vertical scroll bar's handle, which PL-NVT4 fills in MUTED, the ring changes those pixels by only 2.3:1 instead of 3:1, and while the pointer is on the handle the handle turns INK and that stretch of the ring vanishes into it
priority: P3
effort: S
status: done
classes: defect
feature: chrome-colour-audit
milestone: v0.7.0
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_qt_style.py, tests/integration/test_keyboard_focus.py, docs/INTERFACE.md
deferred-from: v0.7.0 - the look of a focus ring, with no clinical value behind it; it is fixed in the pull request that triages it
added: 2026-11-29
closed: 2026-12-05
pr: 2392
filed-pr: 2388
payoff: a keyboard user sees the whole focus ring round a scroll box, along its scroll bar too, even with the pointer on the handle
tests: tests/integration/test_qt_style.py::test_a_scroll_box_s_ring_changes_every_pixel_it_covers_by_3_to_1, tests/integration/test_keyboard_focus.py::test_no_scroll_bar_lies_under_a_scroll_box_s_focus_ring
---

**Problem.** Where a scroll box's keyboard focus ring crosses its vertical scroll bar's handle, which PL-NVT4 fills in MUTED, the ring changes those pixels by only 2.3:1 instead of 3:1, and while the pointer is on the handle the handle turns INK and that stretch of the ring vanishes into it

**Found 2026-11-29** by the review of `PL-NVT4`'s change, measured under the
offscreen platform with the style installed. The `FocusRing` on the chart key
box, on each View's scroll area and on the page runs its right side over the
vertical scroll bar. Where it crosses the handle, the focus changes those
pixels from `MUTED` to `INK`, which is 2.30:1. On the panel the same ring
changes by 11.5:1. Before `PL-NVT4` the handle was near-white, so the whole
ring changed by about 11:1. The ring still shows on the other three sides, so
WCAG 2.2 SC 2.4.7 is met. `FocusRing`'s docstring holds every pixel of the
ring to a 3:1 change, after SC 2.4.13, and that is not true along the handle.

**Why it matters.** A keyboard user finds the focused control by its ring. On a
scroll box the ring is the only mark of the focus, and a stretch of it that
changes by too little to see, or vanishes under the pointer, makes the box
harder to find. No clinical value depends on it.

**Done when.** No scroll box that carries a focus ring has a scroll bar under
the ring, and every pixel the ring covers changes by at least 3:1 when the
focus arrives, along the scroll bar too, with a test for each.

**Generator check.** Not a generator. This item and `PL-VBFS` share one cause:
`FocusRing` draws inside a scroll box's outer edge, which is the band where Qt
places the scroll bars and the rows, and nothing kept that band clear. That is
two items, and both close here. Open and closed items were searched for "focus
ring" beside "cross", "touch", "cover" and "overlap" on 2026-12-05, and no
third instance was found. The new dashboard-wide test fails on the next scroll
box that puts a bar under its ring.

**Sources read 2026-12-05.** WCAG 2.2 SC 2.4.13 (Focus Appearance) and its
Understanding document, at w3.org. The criterion asks the focus indicator's
area to change by at least 3:1 between the focused and unfocused states, over
at least the area of a 2 px perimeter. The Understanding document places the
smallest qualifying ring against the component's outer edge, and notes that an
offset ring also qualifies. Microsoft's "Guidelines for visual feedback", at
learn.microsoft.com, section "High Visibility Focus Visuals", draws a 2 px
primary border outside a 1 px secondary border, which starts 1 px from the
control's bounds. So the primary border keeps 2 px clear of the control, which
is the source of `PL-VBFS`'s 2 px gap.

**Fix.** The ring stays on the box's outer edge, where the criterion places it.
`keep_scroll_bars_clear_of_ring` in `app/qt_widgets.py` sets the margins of the
layout in the container Qt holds each scroll bar in, so each bar sits
`FOCUS_RING_WIDTH` px inside the box's edge on its outer sides. Every pixel the
ring covers is then the box's own surface while the box has no focus. A
vertical bar is 12 px wide instead of 14, and sits 2 px inside its box's edge,
on the page, on each View's scroll area and in each small box. `FocusRing`
calls the function for every scroll box it marks, so a scroll box added later
gets it too.

**Regression tests.** `test_a_scroll_box_s_ring_changes_every_pixel_it_covers_by_3_to_1`
in `tests/integration/test_qt_style.py`, and
`test_no_scroll_bar_lies_under_a_scroll_box_s_focus_ring` in
`tests/integration/test_keyboard_focus.py`. Run against the code before the
fix with `QT_QPA_PLATFORM=offscreen uv run pytest -q tests/integration/test_qt_style.py -k scroll_box`,
the first fails with "assert 1.8255061161571355 >= 3.0": the least change
under the ring is 1.83:1, at the bar. With
`QT_QPA_PLATFORM=offscreen uv run pytest -q tests/integration/test_keyboard_focus.py -k scroll_bar_lies`,
the second fails with "FittedScroll 'Control changes': bar at (382, 0, 14, 54)
in a box of 396 x 68 px", one of 24 bars it lists.

**Mac check, 2026-12-05.** The same throwaway workflow that checked `PL-2DMD`
ran the new tests on GitHub's `macos-latest` runner, under Qt's Cocoa platform
and the Mac's own style (run 47479349108). The test that no scroll bar lies
under a ring passed there, as did the alignment test and the refusal test of
`PL-VBFS`. So the scroll bars' containers take the margins on a Mac too. The
two tests that press Tab measured nothing there: the runner's hidden window
never recorded a keyboard focus change, and each test's own guard stopped it.

**Docs checked, 2026-12-05.** `docs/INTERFACE.md`: the focus-ring requirement
in § "Color contrast, and the standard this interface is held to", the note on
the code behind the colour requirements, the developers' note on the pinned
headings and the scroll boxes, and the paragraph on the list of setting
changes. `docs/ARCHITECTURE.md`, `README.md` and
`.claude/skills/run-the-app/SKILL.md` were searched for the scroll boxes, their
least heights and the scroll bars' width, and say nothing this change makes
untrue. The least-height comments in `app/theme.py` were rewritten.
