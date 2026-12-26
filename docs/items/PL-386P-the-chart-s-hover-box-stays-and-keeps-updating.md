---
id: PL-386P
title: The chart's hover box stays and keeps updating after the page scrolls away from the pointer
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/app/qt_chart.py, tests/integration/test_qt_chart.py
added: 2026-12-26
---

**Problem.** The chart's hover box stays and keeps updating after the page scrolls away from the pointer

**What happens.** Rest the pointer on the newest point of the Concentrations chart and press Page Down, so that the page scrolls and the pointer is no longer over the plot. The box stays, and its time and values move on with the run. In the run it went from 20 to 35 minutes, and the alveolar value from 1.28% to 1.34%. Moving the pointer by one pixel clears it.

**Cause.** `_HoverReadout` works from the last pointer position that it was told. `PL-LTKL` clears that position when the pointer leaves the plot, but Qt sends no leave event when the page moves under a pointer that is still.

**Why it matters.** Each value is right for the time printed beside it. But the box answers for a place where the user is not pointing, which is the fault `PL-LTKL` was filed for.

**Done when.** A frame that redraws the box first checks that the pointer is over the plot, and a test scrolls the page under a resting pointer.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
