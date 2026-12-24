---
id: PL-1GMV
title: Two compared 24-hour runs still take 56 to 59 ms a frame on a GitHub macOS runner after PL-N7CP, above the 50 ms that keeps a dragged dial's preview within 0.1 s; the rest of the 24-hour cost is the extra points drawn and each run's fraction series
priority: P3
effort: M
status: ready
classes: perf
feature: frame-cost-harness
touches: src/anesthesia_sim/app/controller.py, src/anesthesia_sim/app/chart_frame.py
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-08
filed-pr: 2411
payoff: the charts keep up with a dragged dial when two 24-hour runs are compared on a Mac
---

**Problem.** Two compared 24-hour runs still take 56 to 59 ms a frame on a GitHub macOS runner after PL-N7CP, above the 50 ms that keeps a dragged dial's preview within 0.1 s; the rest of the 24-hour cost is the extra points drawn and each run's fraction series

**Measured 2026-12-08**, with `tests/benchmarks/frame_cost.py --runs 2 --warm-up-minutes 1400` on a throwaway workflow on GitHub's `macos-latest` runner (Apple M1, virtual, offscreen). The interface part of a frame (assembly and paint) took a median of 59.3 and 56.2 ms in two rounds after `PL-N7CP`, against 166.5 and 161.7 ms before it. On a thread's cloud container (4 CPUs, Intel Xeon at 2.30 GHz) it took 45.1 to 49.9 ms, against 92.2 to 94.8 ms before. The workflow file is `/mnt/project-files/v0.7.0/pl-n7cp/n7cp-mac-frame-cost.yml` in the project's shared folder. The runner is not the owner's Mac, and how close the two are was not measured.

**Where the rest of the cost is.** The same frame over one hour takes 26.5 to 28.7 ms on the container. A profile of both (`profile_diff.py` in the same folder) shows the 24-hour frame drawing about 48% more points: `RunDefinition.state_at` runs 18,705 times against 12,599, and `Concentration.__new__` 112,460 times against 75,824. Each drawn point costs its conversions to percent and MAC, the off-scale check and Qt's drawing. Each run's fraction series over 86,400 seconds adds about 3 ms, which is bound by memory: reading it through a numpy strided copy was tried and saved nothing. The extra points are inferred to be the peaks, troughs and crossings added between columns, which a longer window holds more of; this was not counted directly.

**Why it matters.** `docs/INTERFACE.md` § "A preview of an unapplied setting" promises the charts follow a dragged dial within 0.1 s while a frame takes less than 50 ms. A slower frame is followed by a pause as long as itself, so the interface stays correct, but the preview falls behind the hand late in a long case when two runs are compared.

**First step.** Count the drawn points by kind (column edges, peaks and troughs, crossings) for a 1-hour and a 24-hour window, to confirm where the extra points come from. Then weigh two routes: keep the run that is not being dragged from being rebuilt every frame, or make each drawn point cheaper. A cache of drawn values is stale-state risk on a displayed clinical value, so it needs a test that the cached window matches a fresh one.

**Generator check.** Not a generator. It is the remainder of `PL-N7CP`'s measurement, one cost on one path, and no head's `misread:` names the cost of a drawn point.

**Done when.** A whole frame with two compared 24-hour runs, chart frame and drawing included, takes less than 50 ms on the macOS runner, and a test holds the change that brought it there.

## The first step, taken 2026-12-24

**Counted 2026-12-24.** The peaks and troughs between columns are not where the
extra points come from. `_with_extremes` adds **3 points a frame** at a
one-hour window and 3 at a 24-hour window, out of 1,834 and 2,425 drawn points.
The count comes from wrapping `SimulationController.drawn_window`,
`drawn_seconds` and `_with_extremes` while `tests/benchmarks/frame_cost.py`
drove five frames of two runs, so the windows, the plot widths and the number
of charts are the shipped ones.

Where the points do come from: a frame asks for three windows, one for each run
and one for the branch control's own chart, and each window holds about as many
points as the plot has grid columns, 826 to 834 here. At a one-hour window the
branch's own window is short, 460 to 475 points, which is why that frame draws
fewer. So the number of drawn points is set by the plot's width, not by the
window's span, and the 24-hour frame draws 32% more points rather than 48%.

**Each drawn point costs about 24 us, and about 11 us of that is building
checked concentrations.** Measured in a project container with four cores on
`main` at `54748f7c`, with the benchmark at its defaults and two runs:

| | One-hour window | 24-hour window |
| --- | --- | --- |
| Drawn points a frame | 1,834 | 2,425 |
| Assembly (`present`) | 31.72 ms | 47.74 ms |
| Paint | 10.49 ms | 14.59 ms |
| Interface, the two together | 42.32 ms | 62.45 ms |

A presentation of two 24-hour runs builds **27,330 checked concentrations a
frame**, 12,682 `Fraction`s and 14,648 `Percent`s, or about 11 for each drawn
point: `_run_frame` builds a `Fraction` for each of the six compartment
fractions and the wash-in ratio at every point, and `percents` converts each of
them to a checked `Percent` for the axis. One construction costs 0.95 us
(`PL-07T5`), so the constructions are about 26 ms of the 62 ms interface. A
profile of `present` alone agrees: `core/concentration.py` holds 15.6% of its
own time and `core/checked_number.py` 7.0%, with most of the 32.9% in built-in
calls being the `isinstance` and `float.__new__` calls those two make.

**The route this points to, of the two the brief named.** Making each drawn
point cheaper, rather than holding a run's window between frames. Every one of
those values was already checked when the run stored its state, and
`_run_frame` checks each of them again, one value at a time, on every frame.
Checking a whole series once, as an array, keeps the guarantee that every drawn
value is inside 0 to 1 and finite, and keeps a type that proves the check ran,
which is what `.claude/rules/expert-review.md` asks for under "Parse, don't
validate". The other route holds a window of drawn clinical values between
frames, which is the stale-state risk the brief already flagged.

## A trace is checked once for the whole series, 2026-12-24

**Built 2026-12-24.** `core/concentration.py` gained `FractionSeries`, a
checked series of fractions, and `percents_from_fraction_series`, the series
form of `percent_from_fraction`. A frame now holds one `FractionSeries` for
each compartment of each run, in place of a `Fraction` for each drawn value,
and converts a whole trace to percents in one pass. Having a `FractionSeries`
proves what a `Fraction` proves, for every value in it: each is finite and
inside 0 through 1. The check is three passes in C over the values rather than
one check for each, so it costs about 60 ns a value against 950 ns. The series
refuses what `Fraction` refuses, including a `bool`, a value built as another
checked quantity and a value the chart could not draw.

A readout that quotes one drawn point takes a `Fraction`, so `at(index)` builds
the one value it needs, and `highest()` the largest. The preview's
zero-ventilation check builds the two it reads for each predicted instant.

**`ChartFrame.axis_top_percent` was read once for each drawn point.** It is a
property that builds a `Percent` on every read, and `_above_the_axis` read it
inside its loop, so a frame built 5,912 of them. It is now read once before the
loop.

**Measured in this container, four cores, two compared 24-hour runs**, with
`tests/benchmarks/frame_cost.py --runs 2 --warm-up-minutes 1400`:

| | Before | Checked by series | And the axis top read once |
| --- | --- | --- | --- |
| Assembly (`present`) | 47.74 ms | 40.08 ms | 36.36 ms |
| Paint | 14.59 ms | 14.67 ms | 14.72 ms |
| Interface, the two together | 62.45 ms | 56.35 ms | 51.15 ms |

Checked concentrations built a frame fell from 27,330 to 5,026 and then to 114.
`present`'s own Python work fell by 60% under the profiler, and its calls a
frame from 601,341 to 272,055. Every value the two trees compute is unchanged:
the frame's values come from the same windows, and the conversion reads the
same factor.

**What is left, measured.** Two things, in the order they are worth taking.
Each drawn instant is built as a checked `CaseInstant`, 6,350 a frame, and
each state read for a point is built as a `StateVector`, 2,100 a frame. The two
are about 6 ms of the 51 ms, and the same treatment applies: check a window's
instants once rather than one at a time. After that the remaining cost is Qt's
own layout of the readouts (`app/qt_widgets.py`'s `_lines` and `_lay_out`,
3,360 calls a frame) and the fraction series that `core/stored_states.py` reads
through numpy.

**The macOS figure is not measured yet.** The target in "Done when" is a frame
under 50 ms on a GitHub macOS runner, and this container is not that runner.
The item's own first measurement had the runner at 56 to 59 ms where a
container was at 45 to 50, and this container was at 62.45 ms before the change,
so it is slower than the one that measured 45 to 50. The figure has to be read
from a throwaway workflow on `macos-latest`, as `PL-N7CP`'s was.
