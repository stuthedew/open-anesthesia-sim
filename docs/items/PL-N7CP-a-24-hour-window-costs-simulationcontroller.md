---
id: PL-N7CP
title: A 24-hour window costs SimulationController.drawn_window about 31 ms a run before the F_A/F_I search, so two compared 24-hour runs pass the 50 ms frame that keeps a drag's preview within 0.1 s (measured for PL-03YG)
priority: P3
effort: M
status: ready
classes: perf
feature: frame-cost-harness
touches: src/anesthesia_sim/app/controller.py, docs/INTERFACE.md
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-07
payoff: the charts keep up with a dragged dial when two 24-hour runs are compared
---

**Problem.** A 24-hour window costs SimulationController.drawn_window about 31 ms a run before the F_A/F_I search, so two compared 24-hour runs pass the 50 ms frame that keeps a drag's preview within 0.1 s (measured for PL-03YG)

**Measured 2026-12-07**, for `PL-03YG`, on a thread's cloud container (4 CPUs, Intel Xeon at 2.30 GHz). `drawn_window` over a whole 24-hour desflurane run at 1,001 columns took a median of 30.6 ms with the F_A/F_I peak search removed and 36.1 ms with it. A 12-hour window took 16.7 ms and 18.4 ms. The script is `release-trajectory/chart_frame_cost_24h.py` in the project's shared folder. This counts only `drawn_window`: the chart frame and the drawing come on top of it, and were not measured.

**Why it matters.** `docs/INTERFACE.md` says the charts follow a dragged dial within Nielsen Norman Group's 0.1-second limit only while a frame takes less than 50 ms to draw. With two runs compared over 24 hours, `drawn_window` alone takes about 61 to 72 ms a frame, so the preview of a drag falls behind the hand late in a long case. The interface stays correct: the next frame waits as long as the slow one took.

**First step.** Measure a whole frame with two compared 24-hour runs, chart frame and drawing included, on the owner's Mac as well as here, before choosing a fix.

**Triage, 2026-12-07.** Not a defect. `docs/INTERFACE.md` promises the 0.1-second follow only "as long as a frame takes less than 50 ms to draw", and says what a slower frame does: a pause as long as itself, so drawing never takes more than half the time. Two compared 24-hour runs meet that stated behavior, so no current requirement fails. It is a performance item: P3, because it reaches only the longest supported runs compared side by side, while a drag is under way.

**Generator check.** Not a generator. The fact it reads is how long `drawn_window` takes over a whole 24-hour window. `PL-03YG`, closed, measured the same function for the F_A/F_I search alone, and no head's `misread:` names this cost.

**Done when.** A whole frame with two compared 24-hour runs, chart frame and drawing included, is measured here and on a Mac, and either it takes less than 50 ms, or a cheaper `drawn_window` brings it there and a test of the frame cost holds it.
