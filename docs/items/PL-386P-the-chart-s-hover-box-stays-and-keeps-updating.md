---
id: PL-386P
title: The chart's hover box stays and keeps updating after the page scrolls away from the pointer
priority: P2
effort: S
status: ready
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/app/qt_chart.py, tests/integration
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
payoff: the hover box shows only the point that the pointer is over
---

**Problem.** The chart's hover box stays and keeps updating after the page scrolls away from the pointer

**What happens.** Rest the pointer on the newest point of the Concentrations chart and press Page Down, so that the page scrolls and the pointer is no longer over the plot. The box stays, and its time and values move on with the run. In the run it went from 20 to 35 minutes, and the alveolar value from 1.28% to 1.34%. Moving the pointer by one pixel clears it.

**Cause.** `_HoverReadout` works from the last pointer position that it was told. `PL-LTKL` clears that position when the pointer leaves the plot, but Qt sends no leave event when the page moves under a pointer that is still.

**Why it matters.** Each value is right for the time printed beside it. But the box answers for a place where the user is not pointing, which is the fault `PL-LTKL` was filed for.

**Design, 2026-12-26: a small fix.** Ask where the pointer is when the frame is drawn, rather than keep the last position that was told. React's guide (https://react.dev/learn/choosing-the-state-structure, "Avoid redundant state") says not to store what can be worked out. W3C Pointer Events 3 (https://www.w3.org/TR/pointerevents3/, section 4.1.4) makes a browser report that a still pointer has left an element, or entered one, when a layout change moves what lies under it. Qt does not, so the chart has to look. On a frame, take the global pointer position, map it to the plot, and use it only if it is inside the part of the plot that is visible (`visibleRegion`). Otherwise clear the box. `underMouse()` is not enough, because Qt updates it from the same leave event that never comes. This also corrects a page that scrolls by less than the plot's height, where the pointer is still over the plot but at another time.

**Done when.** A frame draws the box only for the place that the pointer is over now. Tests scroll the page under a resting pointer, once so far that it leaves the plot and once so that it stays over it, and find no box in the first and the new place's values in the second.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
