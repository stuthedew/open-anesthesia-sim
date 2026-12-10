---
id: PL-N7CP
title: A 24-hour window costs SimulationController.drawn_window about 31 ms a run before the F_A/F_I search, so two compared 24-hour runs pass the 50 ms frame that keeps a drag's preview within 0.1 s (measured for PL-03YG)
priority: P3
effort: M
status: done
classes: perf
feature: frame-cost-harness
milestone: v0.7.0
touches: src/anesthesia_sim/app/controller.py, src/anesthesia_sim/app/chart_time_base.py, src/anesthesia_sim/app/wash_in.py, src/anesthesia_sim/core/run_definition.py, docs/ARCHITECTURE.md, docs/INTERFACE.md, tests/unit/test_chart_time_base.py, tests/unit/test_wash_in.py, tests/unit/test_run_definition.py, tests/unit/test_controller_drawn_seconds.py
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-07
closed: 2026-12-08
pr: 2411
payoff: the charts keep up with a dragged dial when two 24-hour runs are compared
tests: tests/unit/test_controller_drawn_seconds.py::test_a_long_window_does_its_per_second_work_on_arrays, tests/unit/test_controller_drawn_seconds.py::test_the_ventilated_seconds_are_the_reaching_ventilation_of_each_second, tests/unit/test_chart_time_base.py::test_the_array_search_returns_what_a_stretch_by_stretch_search_returns, tests/unit/test_chart_time_base.py::test_several_traces_are_searched_each_on_its_own_and_their_seconds_joined, tests/unit/test_wash_in.py::test_the_quotients_of_a_series_are_the_quotient_at_each_second_bit_for_bit, tests/unit/test_wash_in.py::test_the_quotients_of_any_series_are_the_quotient_at_each_second, tests/unit/test_run_definition.py::test_the_reaching_stretches_name_each_second_s_reaching_stretch_over_every_range
---

**Problem.** A 24-hour window costs SimulationController.drawn_window about 31 ms a run before the F_A/F_I search, so two compared 24-hour runs pass the 50 ms frame that keeps a drag's preview within 0.1 s (measured for PL-03YG)

**Measured 2026-12-07**, for `PL-03YG`, on a thread's cloud container (4 CPUs, Intel Xeon at 2.30 GHz). `drawn_window` over a whole 24-hour desflurane run at 1,001 columns took a median of 30.6 ms with the F_A/F_I peak search removed and 36.1 ms with it. A 12-hour window took 16.7 ms and 18.4 ms. The script is `release-trajectory/chart_frame_cost_24h.py` in the project's shared folder. This counts only `drawn_window`: the chart frame and the drawing come on top of it, and were not measured.

**Why it matters.** `docs/INTERFACE.md` says the charts follow a dragged dial within Nielsen Norman Group's 0.1-second limit only while a frame takes less than 50 ms to draw. With two runs compared over 24 hours, `drawn_window` alone takes about 61 to 72 ms a frame, so the preview of a drag falls behind the hand late in a long case. The interface stays correct: the next frame waits as long as the slow one took.

**First step.** Measure a whole frame with two compared 24-hour runs, chart frame and drawing included, on the owner's Mac as well as here, before choosing a fix.

**Triage, 2026-12-07.** Not a defect. `docs/INTERFACE.md` promises the 0.1-second follow only "as long as a frame takes less than 50 ms to draw", and says what a slower frame does: a pause as long as itself, so drawing never takes more than half the time. Two compared 24-hour runs meet that stated behavior, so no current requirement fails. It is a performance item: P3, because it reaches only the longest supported runs compared side by side, while a drag is under way.

**Generator check.** Not a generator. The fact it reads is how long `drawn_window` takes over a whole 24-hour window. `PL-03YG`, closed, measured the same function for the F_A/F_I search alone, and no head's `misread:` names this cost.

**Done when.** A whole frame with two compared 24-hour runs, chart frame and drawing included, is measured here and on a Mac, and either it takes less than 50 ms, or a cheaper `drawn_window` brings it there and a test of the frame cost holds it.

**Measured and fixed 2026-12-08.** A chart window now searches its seconds as whole arrays: `chart_time_base.extreme_seconds` takes every trace of a window as rows of one array, `wash_in.wash_in_quotients` forms F_A/F_I for every second at once, and `RunDefinition.reaching_stretches` gives the controller each setting's stretch of the window instead of one lookup for each second. Over a whole 24-hour run, `drawn_window` took 7.1 to 9.5 ms against 29.7 ms before, and 7.2 ms against 53.9 ms for a run with an apnoea. The whole frame was measured with `tests/benchmarks/frame_cost.py --runs 2 --warm-up-minutes 1400`. Its interface part (assembly and paint) took a median of 45.1 to 49.9 ms here against 92.2 to 94.8 ms before, and 59.3 and 56.2 ms on a GitHub macOS runner (Apple M1, virtual) against 166.5 and 161.7 ms before. A digest of every drawn second and state over two 24-hour runs was the same before and after on both platforms, so the charts draw the same points. `test_a_long_window_does_its_per_second_work_on_arrays` fails if the controller goes back to one call for each second: on the old code it counted 1,221 calls for 20 drawn seconds.

**Done when, met here and not on the macOS runner.** The frame takes less than 50 ms on this container, and the runner's frame is a third of what it was. The rest of its cost is the extra points a 24-hour window draws, which is not `drawn_window`'s search, so it moved to `PL-1GMV` (two compared 24-hour runs still above 50 ms on the macOS runner) with its measurements and profile.

**Review, 2026-12-08.** Two blind passes: pass 1 found that `wash_in_quotients` states the quotient rules a second time and that only sampled points held the two copies together, fixed with a property test over any doubles; pass 2 found nothing. The self-audit then found 24 mutants of changed lines uncaught. Seventeen changed only a refusal's text, now compared whole. The rest dropped a dtype argument: the conversion of the ventilation to true and false read a NaN or any non-zero number as ventilated, so it is now refused, and the other conversions are gone. The audit then accepted, with 271 mutants caught.
