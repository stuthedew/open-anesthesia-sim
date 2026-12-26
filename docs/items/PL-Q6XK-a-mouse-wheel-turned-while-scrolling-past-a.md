---
id: PL-Q6XK
title: A mouse wheel turned while scrolling past a selector changes the branch point, the chart's time base, the axis top, the agent or the playback rate
priority: P2
effort: S
status: done
classes: defect, ux
feature: interface-matches-its-spec
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/views.py, src/anesthesia_sim/app/qt_agent_price.py, tests/integration/test_keyboard_focus.py, tests/integration/test_qt_widgets.py
deferred-from: v0.8.0 - found on 2026-12-26 by a review of the branch-point list; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2497
payoff: a user who scrolls past a selector changes nothing in the simulation or its charts
tests: tests/integration/test_keyboard_focus.py::test_a_mouse_wheel_changes_no_selector_on_the_dashboard_until_it_has_the_focus, tests/integration/test_qt_widgets.py::test_a_mouse_wheel_over_the_branch_point_selector_keeps_the_point_until_it_has_the_focus
---

**Problem.** A mouse wheel turned while scrolling past a selector changes the branch point, the chart's time base, the axis top, the agent or the playback rate

**What happens.** Qt's combo box changes its value on a wheel event even when it does not have focus. Every View sits in an Area that scrolls. So a user who turns the wheel to scroll, with the pointer over a selector, changes the point where the next branch opens, the time a chart shows, or the top of its MAC axis. The run's agent and playback selectors do the same, although they do not scroll. An agent change also starts the run again.

**Cause.** `wheel_only_with_focus` in `app/qt_widgets.py` stops this, and each control had to ask for it. The agent cost View's selectors, its price date and the marks editor's fields ask for it (`PL-B396`, `PL-8FSN`, `PL-CHX0`). The other selectors never did.

**Why it matters.** The change is easy to miss, because the user is looking at the page moving and not at the selector. A branch then opens at a moment that the user did not choose.

**Design, 2026-12-26.** `SelectorComboBox`, which every selector here is built from, asks for the guard itself. `FocusedComboBox`, which was `SelectorComboBox` with the guard, is then the same class, and it is removed. A selector added later has the guard without asking.

**Done when.** A test turns the wheel over every selector on a dashboard that holds every kind of View, and over the branch-point selector, and none changes until it has focus.

**Generator check.** The cause is a guard that each control had to remember to ask for, and three earlier items added it one control at a time. The design above ends that for selectors. The two spin boxes and the date field that Qt would also let the wheel change already have it.

**How it was found.** The blind review of `PL-9PYP` (an open branch-point list), 2026-12-26. A walk over the built dashboard then found the others: before the fix the agent, the playback rate, both charts' time bases and all three axis tops changed on one wheel notch without focus.

**Built 2026-12-26 with `PL-9PYP`.** As designed. `SelectorComboBox` asks for the guard, and `FocusedComboBox` is gone.

**Shown to fail without the fix.** The walk over the dashboard failed on the code before the change. With its assertions turned into prints, one notch changed the agent, the playback rate, both time bases and all three axis tops.

**Documents checked.** Every line of `docs/INTERFACE.md` and `docs/ARCHITECTURE.md` that names a wheel. They are about the setting sliders and the time axis, and none describes a selector.

**Effort.** Built and reviewed at `xhigh`.
