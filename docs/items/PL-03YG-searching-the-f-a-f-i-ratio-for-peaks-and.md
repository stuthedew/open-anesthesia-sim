---
id: PL-03YG
title: Searching the F_A/F_I ratio for peaks and troughs (PL-DN13) adds about 5 ms per run per frame on a 12-hour window (14.7 against 9.4 ms); measure a 24-hour window and decide whether the search needs arrays instead of Python lists
priority: P3
effort: S
status: done
classes: perf
feature: run-computed-one-way
milestone: v0.7.0
touches: src/anesthesia_sim/app/qt_chart.py, src/anesthesia_sim/app/chart_time_base.py
deferred-from: v0.7.0 - present at the freeze, not safety or science, and no user sees a wrong value from it; the gate is otherwise clear and the release waits on the owner test drive, so it is deferred rather than holding the release (triage 2026-11-23)
added: 2026-11-22
closed: 2026-12-07
pr: 2407
payoff: a 24-hour run does not make the chart lag behind the clock
---

**Problem.** Searching the F_A/F_I ratio for peaks and troughs (PL-DN13) adds about 5 ms per run per frame on a 12-hour window (14.7 against 9.4 ms); measure a 24-hour window and decide whether the search needs arrays instead of Python lists

**Why it matters.** The chart redraws while a run plays, and a run may last 24 hours. If the search grows with the window, a 24-hour window could make the chart lag behind the clock, which is a stale display.

**Done when.** The search's cost on a 24-hour window is measured and recorded here with the machine and date. If it adds more than the frame budget that `docs/INTERFACE.md` states for a redraw, the search runs on arrays and a test pins its result against the list version.

**Generator check.** A one-off: a cost measurement of one new search, not a misread fact.

**Reproduced 2026-11-23.** The 12-hour figures in the title are the measurement from `PL-DN13`'s branch; no 24-hour figure exists yet, which is the work.

**Measured 2026-12-07.** On this thread's cloud container (4 CPUs, Intel Xeon at 2.30 GHz, nothing else running), one desflurane run was stepped for 24 hours with the dial at 12%, then 6% from 629 s and 3% from 12 hours. `SimulationController.drawn_window` over the whole 24 hours at 1,001 columns took a median of 36.1 ms with the ratio search and 30.6 ms with `extreme_seconds_with_gaps` replaced by one that returns nothing, over 30 frames each. So the search adds 5.5 ms a frame per run on a 24-hour window, against 1.7 ms on a 12-hour window (18.4 against 16.7 ms) and 0.9 ms on a one-hour window (5.7 against 4.8 ms). It grows with the window, as the 1,001 columns hold more seconds each, but it stays a ninth of `docs/INTERFACE.md`'s 50 ms frame (§ "A preview of an unapplied setting", the paragraph on inputs, `PL-NKFD`), and a sixth of what the window costs without it. The script is `release-trajectory/chart_frame_cost_24h.py` in the project's shared folder.

**Decided 2026-12-07: the search stays on Python lists.** The Done-when asks for arrays only where the search adds more than the frame budget, and it adds 5.5 ms of 50. Arrays would save at most those 5.5 ms. What does approach the budget is the window itself: 30.6 ms a run without the search, so two compared runs over 24 hours spend more than 50 ms in `drawn_window` alone. `docs/INTERFACE.md` already says what then happens: the next frame waits as long as the slow one took. That cost is recorded as its own item, filed with this closure.

**Done 2026-12-07.** The measurement and the decision above close the item: the peak search stays on Python lists. `PL-N7CP` records the larger cost the measurement found, in drawing a 24-hour window. Documents checked: `docs/VERIFICATION.md` and `docs/ARCHITECTURE.md` do not describe how the search is stored.
