---
id: PL-386P
title: The chart's hover box stays and keeps updating after the page scrolls away from the pointer
priority: P2
effort: S
status: done
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/app/qt_chart.py, tests/integration/test_qt_chart.py, tests/integration/test_qt_rendering.py, docs/INTERFACE.md
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2500
payoff: the hover box shows only the point that the pointer is over
tests: tests/integration/test_qt_chart.py::test_a_frame_drawn_after_the_page_scrolls_answers_for_what_the_pointer_is_over_now, tests/integration/test_qt_chart.py::test_the_hover_answers_only_in_the_part_of_the_plot_in_view
---

**Problem.** The chart's hover box stays and keeps updating after the page scrolls away from the pointer

**What happens.** Rest the pointer on the newest point of the Concentrations chart and press Page Down, so that the page scrolls and the pointer is no longer over the plot. The box stays, and its time and values move on with the run. In the run it went from 20 to 35 minutes, and the alveolar value from 1.28% to 1.34%. Moving the pointer by one pixel clears it.

**Cause.** `_HoverReadout` works from the last pointer position that it was told. `PL-LTKL` clears that position when the pointer leaves the plot, but Qt sends no leave event when the page moves under a pointer that is still.

**Why it matters.** Each value is right for the time printed beside it. But the box answers for a place where the user is not pointing, which is the fault `PL-LTKL` was filed for.

**Design, 2026-12-26: a small fix.** Ask where the pointer is when the frame is drawn, rather than keep the last position that was told. React's guide (https://react.dev/learn/choosing-the-state-structure, "Avoid redundant state") says not to store what can be worked out. W3C Pointer Events 3 (https://www.w3.org/TR/pointerevents3/, section 4.1.4) makes a browser report that a still pointer has left an element, or entered one, when a layout change moves what lies under it. Qt does not, so the chart has to look. On a frame, take the global pointer position, map it to the plot, and use it only if it is inside the part of the plot that is visible (`visibleRegion`). Otherwise clear the box. `underMouse()` is not enough, because Qt updates it from the same leave event that never comes. This also corrects a page that scrolls by less than the plot's height, where the pointer is still over the plot but at another time.

**Done when.** A frame draws the box only for the place that the pointer is over now. Tests scroll the page under a resting pointer, once so far that it leaves the plot and once so that it stays over it, and find no box in the first and the new place's values in the second.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.

**Built, 2026-12-26, with two changes to the design.** Built at high effort, with the fixes after the review at xhigh. Two independent reviews at xhigh effort.

1. The chart keeps the pointer's screen position from its last move and maps it on each frame. The design asked Qt for the pointer's global position. Qt still sends a leave when the pointer goes to another window, which a position alone cannot show.
2. While every run is paused, no frame is drawn, so the box scrolls with the point it names until the pointer moves. `docs/INTERFACE.md` now tells the user so. A plot that scrolls under a still pointer shows no box until the pointer moves, which it also says.

**Review findings fixed.** Both reviews found that the part of a plot under a pinned heading still counted as in view, because Qt does not know that the heading is opaque. The chart now asks `pinned_heading.in_view`, which already owns that question. The box is also placed inside the part of the plot in view. Placed by the whole plot, it could lose the end of a value at the edge of the scroll box. `test_the_hover_answers_only_in_the_part_of_the_plot_in_view` covers both, and fails on the reviewed code.

**Documents checked.** `docs/INTERFACE.md`, at every line about the hover box, and the lines of `docs/ARCHITECTURE.md` that name `qt_chart.py`. The section that says when the box shows is updated, and no other line says where the pointer has to be.
