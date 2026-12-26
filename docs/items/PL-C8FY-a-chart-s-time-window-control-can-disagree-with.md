---
id: PL-C8FY
title: A chart's time window control can disagree with the window that is saved, and its notice goes out of date after a pick
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/app/views.py, tests/integration/test_view_contract.py, tests/integration/simulation_view/test_simulation_view_held_window.py
added: 2026-12-26
---

**Problem.** A chart's time window control can disagree with the window that is saved, and its notice goes out of date after a pick

**What happens.**

1. A chart whose saved settings cannot be read says "This View's saved settings could not be read, so it shows its default settings." The user picks 1 hour. The plot, the control and the saved setting are then 1 hour, and the notice still says that the View shows its default settings.
2. When a pick of 1 hour is followed by a frame that cannot be drawn, the control goes back to "Fit run", but 1 hour is what is saved. Picking "Fit run" again does nothing. After Reset the chart opens at 1 hour.

**Cause.** Nothing hides the notice after the chart is built. In the second case, `_TimeWindow` stores the pick before the frame is drawn, and the control shows the last window drawn.

**Why it matters.** The first is a false statement on screen. The second is a surprise after a failure. The window is labelled correctly throughout, so no value is misread.

**Done when.** The notice goes, or stays true, after the first pick, and the control and the saved window agree after a pick whose frame fails. A test covers each.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform. The failed frame in the second case was forced.
