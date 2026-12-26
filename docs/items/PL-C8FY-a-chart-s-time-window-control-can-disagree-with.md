---
id: PL-C8FY
title: A chart's time window control can disagree with the window that is saved, and its notice goes out of date after a pick
priority: P2
effort: S
status: done
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/app/views.py, tests/integration/simulation_view/test_simulation_view_held_window.py, tests/integration/test_view_contract.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2502
payoff: a chart's window control, its notice and what is saved always agree
tests: tests/integration/simulation_view/test_simulation_view_held_window.py::test_a_window_whose_frame_fails_is_not_kept, tests/integration/simulation_view/test_simulation_view_held_window.py::test_a_window_picked_while_the_chart_is_withheld_is_the_next_one_drawn, tests/integration/simulation_view/test_simulation_view_held_window.py::test_fit_run_picked_while_the_chart_is_withheld_ends_the_hold, tests/integration/test_view_contract.py::test_a_window_the_user_picks_ends_the_notice_that_the_default_is_shown
---

**Problem.** A chart's time window control can disagree with the window that is saved, and its notice goes out of date after a pick

**What happens.**

1. A chart whose saved settings cannot be read says "This View's saved settings could not be read, so it shows its default settings." The user picks 1 hour. The plot, the control and the saved setting are then 1 hour, and the notice still says that the View shows its default settings.
2. When a pick of 1 hour is followed by a frame that cannot be drawn, the control goes back to "Fit run", but 1 hour is what is saved. Picking "Fit run" again does nothing. After Reset the chart opens at 1 hour.

**Cause.** Nothing hides the notice after the chart is built. In the second case, `_TimeWindow` stores the pick before the frame is drawn, and the control shows the last window drawn.

**Why it matters.** The first is a false statement on screen. The second is a surprise after a failure. The window is labelled correctly throughout, so no value is misread.

**Design, 2026-12-26: two small fixes, no rebuild.** `_TimeWindow` holds the window asked for and the window drawn, and both are needed, because a frame can fail. Three commits have touched it, and no wrong label was found.

1. **The notice about unreadable settings ends with the first pick.** `_choose` clears `notice_text`, and each chart View reads the notice from there on every frame rather than once when it is built.
2. **A pick whose frame fails is undone.** After `_request_frame` returns with the drawn window unchanged, put `time_base` and `held_start_s` back to the window drawn. The control already goes back (`PL-G3K7`), so what is saved then agrees with it, and picking again works. Where nothing has been drawn yet, or the chart is withheld, the pick stays. The two arrows and the follow button do the same.

**Done when.** The notice goes, or stays true, after the first pick, and the control and the saved window agree after a pick whose frame fails. A test covers each.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform. The failed frame in the second case was forced.

**Built, 2026-12-26, with two changes to the design.** Built at high effort, with the fixes after the review at xhigh. One independent review at xhigh effort.

1. The window object owns the notice label, so nothing copies the notice on each frame.
2. A chart whose frame is withheld keeps the pick, and its control now shows it.

**Review findings fixed.** The window goes back to the one on the plot even where showing the halt fails too. "Fit run" ends a hold at once. Before, a user who picked "Fit run" and then a width while the chart was withheld went back to the old stretch of the run.

**Not changed: review finding 2.** When a frame fails and the only frame kept for the picked window was sampled for a narrower chart, the chart is emptied and says so, and it keeps the pick (`_withholds`, case 2). The text of `_TimeWindow` now says this.

**Documents checked.** `docs/INTERFACE.md` § "The chart's time base", which already says that "Fit run" ends a hold and that a withheld chart shows no window, and the lines of `docs/ARCHITECTURE.md` that name `views.py`. None describes the notice or what the control shows after an error.
