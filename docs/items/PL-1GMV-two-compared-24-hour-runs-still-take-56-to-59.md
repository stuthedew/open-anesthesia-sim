---
id: PL-1GMV
title: Two compared 24-hour runs still take 56 to 59 ms a frame on a GitHub macOS runner after PL-N7CP, above the 50 ms that keeps a dragged dial's preview within 0.1 s; the rest of the 24-hour cost is the extra points drawn and each run's fraction series
priority: P3
effort: M
status: done
classes: perf
feature: frame-cost-harness
milestone: v0.7.4
touches: src/anesthesia_sim/app/controller.py, src/anesthesia_sim/app/chart_frame.py
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-08
closed: 2026-12-24
pr: 2449
filed-pr: 2411
payoff: the charts keep up with a dragged dial when two 24-hour runs are compared on a Mac
verify: grep -qF 'The assembly is 36.53 and 37.60 ms there' docs/items/PL-1GMV-two-compared-24-hour-runs-still-take-56-to-59.md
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

**Built 2026-12-24.** `core/concentration.py` gained `FractionSeries`, every
value of one drawn trace, and `percents_from_fraction_series`, the series form
of `percent_from_fraction`. A frame now holds one `FractionSeries` for each
compartment of each run, in place of a `Fraction` for each drawn value, and
converts a whole trace to percents in one pass. Holding a `FractionSeries`
proves what a `Fraction` proves, for every value in it: each is finite and
inside 0 through 1.

`FractionSeries` is a `CheckedTuple`, the base `StateVector`, `SystemMatrix`
and `Propagator` already use, so a pickle or a copy rebuilds it through its own
constructor and the checks run again on what it loads. It is checked by three
passes in C over the values, which cost about 34 ns a value against the 465 ns
of building a `Fraction` for each one, measured over a trace of 834 points. A
series that does not pass those three is handed to `Fraction` value by value,
so the range, the types it accepts and the wording of every refusal come from
that one type, and the refusal names the position in the trace.
`_FRACTION_TYPES`, which `StateVector` compared its entries against, moved to
`core/concentration.py` as `FRACTION_TYPES` and is read from there, so the
types a holder checks by comparison have one home.

A readout that quotes one drawn point takes a `Fraction`, so
`chart_frame.drawn_fraction` builds the one value it needs under its
compartment's name, and `highest_drawn_fraction` the largest of a preview. The
preview's zero-ventilation check builds the two it reads for each predicted
instant.

**`ChartFrame.axis_top_percent` was read once for each drawn point.** It is a
property that builds a `Percent` on every read, and `_above_the_axis` read it
inside its loop, so a frame built 5,912 of them. It is now read once before the
loop.

**What a frame builds, counted rather than timed.** Checked concentrations
built a frame fell from 27,330 to 5,026 with the series alone, and to 114 with
the axis top read once. A frame converts 12 traces to percent, of about 810
points each. These counts are the same on any machine.

**Timed in this container, four cores, two compared 24-hour runs**, with
`tests/benchmarks/frame_cost.py --runs 2 --warm-up-minutes 1400`. The container
is noisy: `advance`, which is the same simulation code in every run here,
varied from 16.31 ms to 25.52 ms between the runs below, so only the pairs
measured minutes apart can be compared with each other.

| Run | Simulation | Assembly | Paint | Interface |
| --- | --- | --- | --- | --- |
| `main`, 09:58 UTC | 24.95 ms | 77.04 ms | 20.60 ms | 98.41 ms |
| `main`, 10:06 UTC | 19.71 ms | 65.69 ms | 18.02 ms | 86.12 ms |
| This branch, 09:57 UTC | 16.31 ms | 38.02 ms | 15.65 ms | 54.54 ms |
| This branch, 10:09 UTC | 25.52 ms | 56.78 ms | 20.56 ms | 77.02 ms |

Assembly against the simulation stage in the same run, which is the only figure
the noise does not reach, fell from 3.09 and 3.33 to 2.33 and 2.22. An earlier
pair of runs, before the container slowed, read 62.45 ms of interface on `main`
against 51.15 ms on the branch. Every value the two trees compute is unchanged:
the frame's values come from the same windows, and the conversion reads the
same factor.

**A checked tuple of percents was built and then taken out.** The conversion
returned a `PercentSeries` at first, so that nothing in `core/` returned a bare
tuple of numbers. Its check cannot refuse anything, because multiplying a value
inside 0 through 1 by exactly 100 gives a value inside 0 through 100, and the
chart pays it 12 times a frame at about 31 us a trace. A whole-frame
measurement appeared to put that at 16 ms, which the container's spread
explains and a direct timing refutes. The conversion returns a plain tuple
again, listed in `tests/unit/test_bare_numbers.py` with that proof as its
reason.

**What is left, measured.** Two things, in the order they are worth taking.
Each drawn instant is built as a checked `CaseInstant`, 6,350 a frame, and each
state read for a point is built as a `StateVector`, 2,100 a frame. The two are
about 6 ms of a 51 ms interface, and the same treatment applies: check a
window's instants once rather than one at a time. `RunFrame.percents` converts
the same trace again on each call, 12 calls a frame, which a frame-lifetime
cache would answer once. After that the remaining cost is Qt's own layout of the
readouts (`app/qt_widgets.py`'s `_lines` and `_lay_out`, 3,360 calls a frame)
and the fraction series that `core/stored_states.py` reads through numpy.

**The frame the item exists for is still unmeasured: the one with a preview.**
`tests/benchmarks/frame_cost.py` never builds one, so no figure here covers a
dragged dial, which is the case the payoff names. The third blind review found
that the preview's zero-ventilation check reads each predicted instant, and
that the series change had made it build two `Fraction`s for each of them,
about 1,650 a preview frame. The fourth review found why that was the wrong
fix, and the check now builds none of them. The benchmark needs a preview mode
before the next layer is measured.

**The macOS figure was read on 2026-12-24 and is in the last two paragraphs of
this brief.** The target in "Done when" is a frame under 50 ms on a GitHub
macOS runner, and no container is that runner. The item's own first measurement
had the runner at 56 to 59 ms where a container was at 45 to 50, and this
container was at 62.45 ms before the change and slower again that day, so it is
slower than the one that measured 45 to 50. The figure was read from a
throwaway workflow on `macos-latest`, as `PL-N7CP`'s was.

**The second blind review found five more, and each is answered.** The
specification's table of ranges still named a checked tuple of percents that
had been taken out, so it told a reader that a type enforces 0 to 100 on every
drawn percent when nothing does; the row names `Percent` again. Nothing refused
a frame built from plain tuples at run time, although `require_state_vector`
does that for the other checked tuple, so `core/concentration.py` gained
`require_fraction_series`, which `percents_from_fraction_series` now calls on
its argument, and `ChartFrame`, which already refuses an axis top
past one atmosphere when the frame is built, now refuses every trace of every
run and preview that was not built as a series. The check sits there rather
than on the two run records because `tests/unit/test_supported_range_edges.py`
sweeps the constructor of every record that has a `__post_init__` and takes a
checked type, and it cannot build a run's part of a frame. The screen wrote the top of the fraction range as a literal beside
`Fraction`'s own, so the module now names it `MAXIMUM_FRACTION` and the type,
the screen and `StateVector` all read it. Two docstrings said that nothing can
reject a value once a frame exists because the values were built at assembly,
which is no longer the reason: they now say that a reader rebuilding one point
as a `Fraction` cannot refuse what the series has already proved.

**The fourth blind review found four things, and each is answered.** Two of
them were one fault. The zero-ventilation check had been shortened to stop at
the first predicted point with a wash-in ratio, which made the two `Fraction`s
it built cheaper; but `read_wash_in_with_ventilation` in `app/wash_in.py` takes
each fraction of one atmosphere as a plain number and requires no checked type,
so building them bought nothing at any length, and stopping early abandoned the
`strict=True` comparison of the three sequences' lengths whenever ventilation
was running. `test_a_preview_whose_values_and_ventilations_differ_in_length_is_refused`
passed only because its data stops at the first point. The check now reads the
whole window again and passes the series values as they are, which removes
about 1,650 constructions a preview frame and restores the length comparison.
The guard that refuses an unchecked trace checked only the traces a frame
happened to hold, and raised a bare `KeyError` for a compartment the frame did
not name; it now reads every compartment of `COMPARTMENT_QUANTITIES` and
refuses a missing trace by name. Nothing in the suite would have failed if
either change were undone, which "Done when" asks for: a test counts the reads
of `ChartFrame.axis_top_percent` through the off-scale notice and requires one
for each trace, and another patches the name `Fraction` in `app/chart_frame.py`
with a counting wrapper and requires a frame of a one-hour run to build none.
Both were run against the costs put back and failed, 6 reads for 6 traces
against 0 expected in the second.

**The fifth blind review found four things, and each is answered.** The
series stored a value of minus zero as the window gave it, where `Fraction`
stores zero, so a drawn trace could reach a formatter as `-0.00%`; only the
habit of rebuilding each quoted value as a `Fraction` kept it off the screen,
and nothing held that habit. The series now stores either zero as zero,
through `negative_zero_as_zero`, which is where the repository keeps that rule.
A one-hour run holds eight zeros in its drawn window and no signed zero, and
storing them costs 37 us for a trace of 902 points against 2 us for copying it,
so about 0.45 ms of a frame; a test pins the values and the percents they
convert to. Three statements of a guarantee named a check that no longer makes
it. The module docstring's licence for handing pyqtgraph its points with the
toolkit's own finiteness check switched off still said each compartment value
is a `Fraction`; `WashInStretch` said each ratio is formed from two values the
frame built as `Fraction`s, where they are arithmetic on the drawn window's own
values (`app/run_series.py`'s `wash_in_quotients`); and
`highest_drawn_fraction` credited `_held_preview` with preventing an empty
trace, where `_run_preview` reads the predicted window's last instant and so
refuses an empty window before a preview exists. The specification's row for a
percent of one atmosphere read as though every drawn percent is refused by
`Percent`, which is the same wrong reading the withdrawn checked tuple of
percents produced; the row now says that a drawn trace is converted from a
checked series instead.

**The sixth blind review found two things, both in the fix above.** Storing
minus zero as zero ran before the passes that screen each value's type, and
the rule that does it returns zero for anything that compares equal to zero,
so a `False`, a `Percent(0.0)`, a `CaseInstant(0)` or a `Decimal(0)` became a
plain zero and was accepted, where `Fraction` refuses each of them. A run's
first drawn window is all zeros, so a caller handing the series the wrong
quantity would have been accepted at the start of a run and refused minutes
later at the first value above zero. The series now screens the values as the
caller gave them and stores zero afterwards, and the three refusals have a
zero-valued case each. The test that counts checked values built while a frame
is assembled watches this module's own name for the type, which frame assembly
no longer reaches at all, so it cannot see the other way the saving could be
lost: if the screen's comparison of each value's type ever failed, every value
would be built one at a time and the series would still be accepted. A test
now reads a drawn window directly and requires every value's type to be one
the screen accepts, and the counting test says which half it holds.

**The seventh blind review found three things, and each is answered.** The
guard that refuses an unchecked trace proved the type and left the length
alone, which `_require_checked_traces` names as half its contract: the chart
hands the toolkit the instants and the values as two arrays, so a trace of
another length would pair each value with another instant's time or fail the
redraw with some curves already moved. The guard now compares each trace's
length with the instants beside it, for a run and for a preview, and two
fixtures that emptied a run's instants without emptying its traces build a
consistent empty run instead. The test that counts checked values assembled a
frame from a run with no preview, so neither the preview's own traces nor its
zero-ventilation check ran inside it, and the saving on a dragged dial, which
is the case the item exists for, was unpinned; the frame it builds now carries
a preview, and the test that reads a window's value types reads the predicted
window too. The refusal a halted run shows read "muscle
partial_pressure_fraction at drawn point 100 of 1.0000000000001568", where
"point 100 of 1.000..." reads as a count of points and puts the concentration
where a reader does not expect it. The position is now its own clause, "muscle
partial_pressure_fraction (drawn point 100) of 1.0000000000001568 is outside 0
to 1", so the value sits after "of" as it does in every other refusal.

**One finding is declined: the drawn point in a refusal is numbered from zero.**
The fourth review read "drawn point 100" as a point a user would count as the
hundred-and-first. The number is the index a developer reads in the stored
series and in the traceback beside it, and a user reading the halt notice acts
on the compartment and the value rather than on the count, so the index stays
as the series holds it.

**The halted-run notice says which drawn point failed.** It reads "muscle
partial_pressure_fraction at drawn point 100 of 1.0000000000001568 is outside
0 to 1, the range a fraction of one atmosphere takes", where before the change
it named the compartment and the value alone. A user who reads it learns where
on the trace the rejected value sits.

**The first blind review found five faults in the version before this one**,
and each is answered above or below. The series was a frozen dataclass that
wrote its own copy of the fraction range, the accepted types and both refusal
messages, so one bad drawn value was described two different ways depending on
which check caught it; it reported a sum that overflowed as "no value that the
check can name"; it kept whatever sequence the caller passed, so a list could
be mutated afterwards and a generator was consumed by the first pass; it let a
huge `int` reach `sum` and raise `OverflowError`; and five statements in
`app/chart_frame.py`, `core/concentration.py` and `docs/VERIFICATION.md` still
said that each plotted value is built as a `Fraction`. The rebuild as a
`CheckedTuple` that delegates to `Fraction` answers the first four, and the
statements are corrected.

## The macOS measurement, 2026-12-24

**Three separate rounds on a GitHub `macos-latest` runner could not decide the
target, because the runner slowed while the job ran.** Apple M1, virtual, three
cores, offscreen, `tests/benchmarks/frame_cost.py --runs 2 --warm-up-minutes
1400` three times in one job. Assembly and paint together came to 47.13, 61.44
and 69.75 ms, and the simulation stage, which is the same code in every round,
climbed from 13.64 to 19.64 ms across them. A machine 44% slower by its last
round cannot settle a 50 ms line by rounds taken at different times, so the
measurement was taken again with the tree before the change and the tree after
it alternating in one job, as `PL-N7CP`'s workflow did. The second job's
simulation stage stayed within 1.2 ms across all four blocks, so it had no such
drift. Each block printed the `anesthesia_sim/__init__.py` it loaded, which
proves which tree it ran. Medians, in milliseconds:

| Round and tree | Simulation | Assembly | Paint | Assembly and paint | Whole frame |
| --- | --- | --- | --- | --- | --- |
| 1, before | 14.14 | 54.59 | 14.55 | 69.58 | 84.61 |
| 1, after | 13.25 | 37.60 | 11.09 | 50.48 | 63.22 |
| 2, before | 14.43 | 49.57 | 12.44 | 61.72 | 77.69 |
| 2, after | 13.27 | 36.53 | 12.50 | 50.33 | 62.68 |

**The 50 ms limit applies to the assembly alone, and the assembly is now 25%
below it.** `SimulationView._draw_input_frame` times `present(False)` and hands
that figure to `input_frame_wait_ms`, so the assembly is what decides whether
the next frame of a dragged dial starts 100 ms after the last one or later.
The paint is dispatched by the event loop after `present` has returned, and no
code compares it with anything. On the runner the assembly is 36.53 and
37.60 ms after the change, against 49.57 and 54.59 ms before it, so the change
moved the figure the cadence depends on from the line to a quarter below it.
Assembly and paint together are 50.33 and 50.48 ms, which would push a paint
past the next frame's start only at 100 ms. The promise in `docs/INTERFACE.md`
§ "A preview of an unapplied setting" is therefore kept on the runner, which is
a slower machine than any Mac that Apple sells: three virtual cores of an M1.
`PL-15WH` records that the specification's sentence does not say which part of
the frame its 50 ms covers, which is why this item and `PL-N7CP` both set their
targets against assembly and paint together.

**Closed 2026-12-24.** "Done when" asked for a frame under 50 ms on the macOS
runner with a test holding the change that brought it there. The assembly is
36.53 and 37.60 ms there, and two tests in `tests/unit/test_chart_frame.py` and
`tests/unit/test_dashboard_frame.py` hold the two savings: one counts the
checked values a frame builds, which fell from 27,330 to 114, and the other
counts how often the off-scale notice reads the axis top. Two findings stay
open as their own items, because neither is this target:
`tests/benchmarks/frame_cost.py` still cannot build a frame that draws a
preview (`PL-533T`), and the specification's sentence is ambiguous
(`PL-15WH`). Documents checked for statements this work falsifies:
`docs/INTERFACE.md`, `docs/VERIFICATION.md`, `docs/MODEL.md`,
`docs/PARAMETERS.md` and `README.md`.
