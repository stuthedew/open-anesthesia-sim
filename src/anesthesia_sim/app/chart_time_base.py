"""How wide the chart's visible window is, and how that window is ruled.

This module does pure arithmetic over simulated time. It is independent of any
toolkit. From the scientific core it takes only the length of a step and the
check that a case's instant is in range. Nothing here reads simulation state, builds
a control, or formats a string. Given the newest instant on the chart and a
choice, it returns a width, a pair of axis bounds and a list of tick positions,
and `app/qt_chart.py` draws them.

**It is a view control and changes no model state.** Choosing a time base
changes only which part of the run is drawn. No step is resized, no state is
discarded, and no calculation is re-run. A case watched at 15 minutes and the
same case watched at 12 hours are the same run, step for step. So nothing in
this module can affect `CLAUDE.md`'s determinism requirement.

**Why the widths are a fixed ladder rather than a free zoom.** `PL-012` made
the decision and `PL-SSBP` builds it. The selected duration is the *width* of
the window, so seconds-per-pixel depends on the choice rather than on how long
the run has been going. If the window grew continuously with the run, every
trace's apparent slope would change while the underlying rate did not. That
would be a misleading visual encoding of rate of rise, which is exactly the
quantity that uptake and distribution are taught by. Discrete steps also make
one step a meaningful change rather than a nudge. Each rung is at least half
again as wide as the one below it, and most are twice as wide.

**Why the ladder reaches below what the selector offers.** The project owner
set the selectable list at 15 minutes to 12 hours (2026-09-04). "Fit run" is
the default mode and has to work at ten seconds as well as at ten hours. So the
ladder carries three rungs below 15 minutes. Fitting a thirty-second run to a
fifteen-minute axis would draw the whole of induction into the leftmost 3% of
the plot, and induction is the moment a user is most likely to be watching.
Those three rungs can be reached by fitting but not by choosing, because
choosing one would zoom into a span with nothing in it.

**Nothing here assumes twelve hours is the end of the list.** The ladder is
data. `fit_to_run` continues past its widest rung by doubling rather than by
refusing, so a case that has run past every declared width still shows whole.
That matters for the mode's honesty as much as for its reach. If "Fit run"
silently showed the most recent twelve hours of a fourteen-hour case, the
display would be asserting something false about what the user is looking at.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
import numpy.typing as npt

from anesthesia_sim.app.wash_in import is_wash_in
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import CaseInstant, require_case_instant

__all__ = [
    "CHART_LIVE_HEADROOM_FRACTION",
    "FIT_RUN_KEY",
    "SELECTABLE_TIME_BASES",
    "TIME_BASE_LADDER",
    "ChartTimeBase",
    "ChartWindow",
    "drawn_seconds",
    "earlier_start_s",
    "extreme_seconds",
    "fit_to_run",
    "fitted_window",
    "following_window",
    "gridline_at_or_before",
    "held_window",
    "later_start_s",
    "preview_window",
    "grid_spacing_s",
    "saved_time_base",
    "saved_time_base_value",
    "tick_times",
    "time_base_for_span",
]

# The fraction of the window kept clear to the right of the newest instant while
# the window is following the run. It is proportional rather than a fixed number
# of seconds, so the newest point sits the same distance in from the frame's edge
# at every width. Ten seconds of clearance would be a fifth of a one-minute axis
# and invisible on a twelve-hour one. The fraction is small enough that the width
# a user selected is still very nearly the width they are reading.
CHART_LIVE_HEADROOM_FRACTION: Final = 0.02

# The key of the selector's "Fit run" entry. It is a sentinel rather than a
# width, because fitting is a *rule* for choosing the width each frame, not one
# of the widths it chooses among.
FIT_RUN_KEY: Final = "fit"

# The narrowest width the selector offers. Below this the ladder exists only
# for fitting; see the module docstring.
SELECTABLE_TIME_BASE_FLOOR_S: Final = 900.0


@dataclass(frozen=True, slots=True)
class ChartTimeBase:
    """One rung of the ladder: a window width and the interval it is ruled at.

    The width and the interval are kept together deliberately. `PL-012`
    required the gridline interval to be derived from the width rather than
    fixed. The fixed 60 s interval that it replaced would rule a twelve-hour
    axis into 720 lines, which would look like a solid gray block. Pairing the
    two in one record makes the derivation a fact about the rung, rather than
    a calculation that each caller repeats. Every width on the ladder is ruled
    into four to six intervals. That range looks like a grid, rather than like
    a bare axis or a hatch.
    """

    span_s: float
    """The width of the visible window, in simulated seconds."""

    tick_interval_s: float
    """The interval between gridlines and axis labels, in simulated seconds."""

    @property
    def live_headroom_s(self) -> float:
        """Clearance kept to the right of the newest instant while following the run.

        Only `following_window` uses it. Fitting takes no clearance, and that
        is not an oversight. A fitted window is at least as wide as the run by
        construction, so the clearance is already there. Charging the headroom
        against the fit as well would push a run of exactly fifteen minutes
        onto the thirty-minute rung and draw it across half the plot.
        """

        return self.span_s * CHART_LIVE_HEADROOM_FRACTION


# Every width the chart can take, narrowest first. The widths and their
# intervals are declared rather than computed, because both are judgments
# about readability. One is how much of a case a user wants in one view. The
# other is how many lines rule that view legibly. Neither follows from
# arithmetic. The three rungs below `SELECTABLE_TIME_BASE_FLOOR_S` can be
# reached only by fitting.
TIME_BASE_LADDER: Final = (
    ChartTimeBase(span_s=60.0, tick_interval_s=15.0),
    ChartTimeBase(span_s=120.0, tick_interval_s=30.0),
    ChartTimeBase(span_s=300.0, tick_interval_s=60.0),
    ChartTimeBase(span_s=900.0, tick_interval_s=180.0),
    ChartTimeBase(span_s=1800.0, tick_interval_s=300.0),
    ChartTimeBase(span_s=3600.0, tick_interval_s=600.0),
    ChartTimeBase(span_s=7200.0, tick_interval_s=1800.0),
    ChartTimeBase(span_s=14400.0, tick_interval_s=3600.0),
    ChartTimeBase(span_s=28800.0, tick_interval_s=7200.0),
    ChartTimeBase(span_s=43200.0, tick_interval_s=7200.0),
)

# The widths the selector lists beside "Fit run": fifteen minutes to twelve
# hours, as the project owner settled on 2026-09-04.
SELECTABLE_TIME_BASES: Final = tuple(
    time_base for time_base in TIME_BASE_LADDER if time_base.span_s >= SELECTABLE_TIME_BASE_FLOOR_S
)


def fit_to_run(newest_instant_s: CaseInstant) -> ChartTimeBase:
    """Return the narrowest width that shows the case whole, from induction to its newest instant.

    This function is half of the "Fit run" mode, which is the default.
    `fitted_window` is the other half. Under that mode `min_x` stays pinned at
    the case's zero. So the width returned here decides whether the whole case
    is on the plot, and it is always wide enough that it is.

    **It is given an instant, not a length.** The window starts at induction
    rather than at the opening of any one run, so its width has to reach the
    newest instant on the case's axis. On a trunk, that instant is also the
    run's length. On a branch it is not. A branch forked at 900 s and advanced
    60 s stands at 960 s, and a width fitted to its 60 s would end the axis
    before the branch began (`PL-59WB`).

    Past the widest declared rung, the ladder is continued by doubling both
    the width and its interval. The function does not return the widest rung
    and show only part of the run. Doubling keeps the four to six intervals
    that every declared rung is divided into, so a fitted twenty-four-hour
    axis is ruled like a twelve-hour one.

    Args:
        newest_instant_s: The instant at which the furthest-advanced run on
            the chart stands, in seconds on the case's axis. It is the same
            value that `following_window` is given. It is a `CaseInstant`, so
            it is finite and inside the supported run length (`PL-9DF9`).

    Returns:
        The rung to draw the case against.

    Raises:
        TypeError: If `newest_instant_s` was not built as a `CaseInstant`.
            This is the one function here that checks the instant again. Its
            doubling loop would never end for an infinite instant, and a NaN
            would return the widest rung without containing the run, so a
            caller that the type checker does not read gets a refusal rather
            than a hang.
    """

    require_case_instant("newest_instant_s", newest_instant_s)

    for time_base in TIME_BASE_LADDER:
        if time_base.span_s >= newest_instant_s:
            return time_base

    widest = TIME_BASE_LADDER[-1]
    span_s = widest.span_s
    tick_interval_s = widest.tick_interval_s

    while span_s < newest_instant_s:
        span_s *= 2.0
        tick_interval_s *= 2.0

    return ChartTimeBase(span_s=span_s, tick_interval_s=tick_interval_s)


def time_base_for_span(span_s: float) -> ChartTimeBase:
    """Return the declared rung of this width.

    A selection arriving from the interface is resolved through this
    function. It raises on a width that the ladder does not carry, rather
    than falling back to a nearby one. A value that is not on the ladder
    means that the control and `TIME_BASE_LADDER` have diverged. That is a
    defect to surface, not a user error to absorb, because the options *are*
    the ladder.

    Args:
        span_s: The width to look up, in simulated seconds.

    Returns:
        The rung of exactly that width.

    Raises:
        ValueError: If no rung has that width.
    """

    for time_base in TIME_BASE_LADDER:
        if time_base.span_s == span_s:
            return time_base

    raise ValueError(f"no chart time base spans {span_s!r} s")


def saved_time_base(saved: object) -> ChartTimeBase | None:
    """Return the time base that a chart saved as `saved`, or None for "Fit run".

    `app/views.py` reads a chart View's saved state through this function. The
    saved form is `FIT_RUN_KEY` for "Fit run", or the width in seconds, as
    `saved_time_base_value` writes it. Only a width that the selector offers is
    accepted, because a chart can be set only to a width its control can show.

    Args:
        saved: The value read from the saved state.

    Returns:
        The `ChartTimeBase` of that width, or None for "Fit run".

    Raises:
        ValueError: If `saved` is neither `FIT_RUN_KEY` nor the width in
            seconds of one of `SELECTABLE_TIME_BASES`. A `bool` is rejected,
            even though Python treats True as 1.
    """

    if isinstance(saved, str) and saved == FIT_RUN_KEY:
        return None

    if not isinstance(saved, bool) and isinstance(saved, int | float):
        for time_base in SELECTABLE_TIME_BASES:
            if time_base.span_s == saved:
                return time_base

    raise ValueError(f"no chart time base the selector offers is saved as {saved!r}")


def saved_time_base_value(time_base: ChartTimeBase | None) -> str | float:
    """How a chart saves `time_base`: `FIT_RUN_KEY` for None ("Fit run"), else the width in seconds.

    `saved_time_base` reads the value back.
    """

    return FIT_RUN_KEY if time_base is None else time_base.span_s


def fitted_window(time_base: ChartTimeBase) -> tuple[float, float]:
    """Return the axis bounds of the "Fit run" mode: the whole case, pinned at induction.

    This function is the other half of `fit_to_run`, and it is trivial by
    design. It is a named rule rather than an expression at the call site,
    because *which* end is pinned is the whole difference between the two
    modes. A mode difference that lives in an inline `max()` is one that
    nobody can find.

    Args:
        time_base: The rung `fit_to_run` chose for this run.

    Returns:
        `(min_x, max_x)` in simulated seconds.
    """

    return 0.0, time_base.span_s


def following_window(
    time_base: ChartTimeBase, newest_instant_s: CaseInstant
) -> tuple[float, float]:
    """Return the axis bounds that a chosen width shows while the window follows the run.

    The width is exactly `time_base.span_s` at every point of every run, and
    the whole design rests on that property. A trace's slope on the plot is
    then a fixed multiple of its rate, so it can be compared between two
    moments of one run and between two runs. Early in a run, the window does
    not shrink to the part of the run simulated so far. It stays at its full
    width with the run occupying the left part of it, so a run shorter than
    the chosen width still shows whole. Shrinking the window would make the
    axis rescale continuously, which is the encoding `PL-012` rejected.

    Once the run outgrows the width, the window slides and keeps the newest
    instant `time_base.live_headroom_s` in from the right edge. A user who
    moves the window back holds it instead (`held_window`), and the window
    follows the run again once it is moved back up to this one.

    Args:
        time_base: The rung the user selected.
        newest_instant_s: The instant at which the furthest-advanced run
            stands. It is a `CaseInstant`, checked where
            `assemble_chart_frame` reads it.

    Returns:
        `(min_x, max_x)` in simulated seconds, exactly `span_s` apart.
    """

    start_s = max(0.0, newest_instant_s + time_base.live_headroom_s - time_base.span_s)

    return start_s, start_s + time_base.span_s


@dataclass(frozen=True, slots=True)
class ChartWindow:
    """Which part of the case a chart asks to see: its width, and whether the user holds it.

    A chart follows the run unless the user has moved its window back
    (`PL-Z7LY`). A held window keeps its left edge where the user put it,
    so new samples do not move it, and a user looking back at induction
    is not carried away from it by the run. Two charts that ask for the same
    window are drawn from one frame, so this record is the key the
    dashboard assembles frames by.

    Attributes:
        time_base: The width the user chose, or None for "Fit run".
        held_start_s: The held window's left edge, in seconds on the case's
            axis, or None while the window follows the run. "Fit run" shows
            the whole run, so it has nothing to hold.

    Raises:
        ValueError: `held_start_s` is given with "Fit run".
        TypeError: `held_start_s` was not built as a `CaseInstant`.
    """

    time_base: ChartTimeBase | None
    held_start_s: CaseInstant | None

    def __post_init__(self) -> None:
        if self.held_start_s is None:
            return

        if self.time_base is None:
            raise ValueError(
                f'a window held at {self.held_start_s} s needs a chosen width, not "Fit run"'
            )

        require_case_instant("held_start_s", self.held_start_s)


def held_window(
    time_base: ChartTimeBase, held_start_s: CaseInstant, newest_instant_s: CaseInstant
) -> tuple[float, float] | None:
    """Return the axis bounds of a held window, or None where it has reached the run's own window.

    A held window keeps the chosen width and the left edge the user moved
    it to, so the run's new samples fall to the right of it unseen. It holds
    only while it starts before the window that follows the run. A window
    moved up to that one, or past it, follows the run again: moving later
    is how a user returns to the present, as scrolling to the bottom of a
    live log does. A Reset or an agent change takes the run back to zero, so
    the following window starts at zero and a held window gives way to it.

    Args:
        time_base: The width the user chose.
        held_start_s: The left edge the user moved the window to.
        newest_instant_s: The instant at which the furthest-advanced run
            stands.

    Returns:
        `(min_x, max_x)` in simulated seconds, exactly `span_s` apart, or
        None where the window follows the run.
    """

    following_start_s, _ = following_window(time_base, newest_instant_s)

    if held_start_s >= following_start_s:
        return None

    return float(held_start_s), held_start_s + time_base.span_s


def earlier_start_s(time_base: ChartTimeBase, start_s: float) -> CaseInstant:
    """Return the left edge one step earlier: a gridline at least one interval back, or zero.

    The step goes to the last gridline at or before `start_s` less one
    gridline interval. So every step moves the window by at least one
    interval, a quarter to a sixth of its width, and by less than two. Most
    of what was on screen before the step stays on screen after it. A step
    to a gridline also puts both edges of a held window on labeled times.
    A step that a whole interval would take below zero stops at zero.

    Args:
        time_base: The width the window is drawn at.
        start_s: The window's left edge now, in simulated seconds.

    Returns:
        The new left edge, as a whole second on the case's axis.

    Raises:
        ValueError: `start_s` is not more than zero, so there is nothing
            earlier to show.
    """

    if not start_s > 0.0:
        raise ValueError(f"a window that starts at {start_s!r} s has nothing earlier to show")

    interval_s = int(time_base.tick_interval_s)

    return CaseInstant(max(0, (math.floor(start_s / interval_s) - 1) * interval_s))


def gridline_at_or_before(time_base: ChartTimeBase, start_s: CaseInstant) -> CaseInstant:
    """Return the last gridline of `time_base` at or before `start_s`.

    A held window keeps its place when the user chooses another width, and
    this moves its left edge onto the new width's gridlines, so both edges
    still fall on labeled times.

    Args:
        time_base: The width the window is to be drawn at.
        start_s: The held left edge, on the case's axis.

    Returns:
        The gridline, as a whole second on the case's axis.
    """

    interval_s = int(time_base.tick_interval_s)

    return CaseInstant(start_s // interval_s * interval_s)


def later_start_s(
    time_base: ChartTimeBase, start_s: float, newest_instant_s: CaseInstant
) -> CaseInstant | None:
    """Return the left edge one step later, or None where that step reaches the run's own window.

    The step goes to the first gridline at or after `start_s` plus one
    gridline interval, so it mirrors `earlier_start_s`. Where the window
    there would start at or after the window that follows the run, the step
    returns the window to following the run, as `held_window` says, and None
    says so.

    Args:
        time_base: The width the window is drawn at.
        start_s: The window's left edge now, in simulated seconds, at least
            zero.
        newest_instant_s: The instant at which the furthest-advanced run
            stands.

    Returns:
        The new left edge, as a whole second on the case's axis, or None
        for the window that follows the run.
    """

    interval_s = int(time_base.tick_interval_s)
    later_s = (math.ceil(start_s / interval_s) + 1) * interval_s
    following_start_s, _ = following_window(time_base, newest_instant_s)

    if later_s >= following_start_s:
        return None

    return CaseInstant(later_s)


def preview_window(time_base: ChartTimeBase, reach_s: CaseInstant) -> tuple[float, float]:
    """Return the axis bounds during a preview: the same width, with the reach at mid-plot.

    A window that follows the run keeps only `live_headroom_s` to the right of
    the run. That is 2% of the width, which leaves no room for a prediction.
    Widening the axis to make room would rescale every slope on the plot, a
    change of encoding that `PL-012` rejected. So the window keeps its width
    and slides so that the run's reach sits at the middle. Half the width
    shows the run that happened, and half shows the prediction (`PL-5B1N`,
    project owner, 2026-09-27, ratified). Early in a run the window stops at
    zero, as `following_window` does, and the reach then sits left of the
    middle.

    The slide lasts only as long as the preview. The dashboard asks for this
    window while a drag is held. Once the drag is released, it asks for the
    following or fitted window again. So the axis moves at the press and
    moves back at the release.

    Args:
        time_base: The width the chart is drawn at, chosen or fitted.
        reach_s: The instant the previewing run has reached.

    Returns:
        `(min_x, max_x)` in simulated seconds, exactly `span_s` apart.
    """

    require_case_instant("reach_s", reach_s)
    start_s = max(0.0, reach_s - time_base.span_s / 2.0)

    return start_s, start_s + time_base.span_s


def tick_times(start_s: float, stop_s: float, interval_s: float) -> tuple[float, ...]:
    """Return where the gridlines and axis labels fall inside one window.

    The ticks are multiples of the interval measured from the case's zero,
    never from the window's left edge. They are measured from the case's
    zero rather than from any one run's opening, so a trunk and a branch
    drawn on one axis are ruled by the same gridlines. `docs/INTERFACE.md`
    § "Minimum displayed outputs" states the same rule. Measuring from zero
    keeps each gridline at the same simulated time as the window slides
    underneath it. Ticks derived from the edge would drift with the edge, so
    the grid would crawl and every label would be rewritten on every frame.

    Args:
        start_s: Left edge of the window, in simulated seconds.
        stop_s: Right edge of the window, in simulated seconds.
        interval_s: Spacing between ticks, in simulated seconds.

    Returns:
        The tick positions inside `[start_s, stop_s]`, earliest first.

    Raises:
        ValueError: If `interval_s` is not a positive finite number, or if
            the window's edges are not finite and ordered.
    """

    if not math.isfinite(interval_s) or interval_s <= 0.0:
        raise ValueError(f"tick interval must be positive and finite, got {interval_s!r}")

    if not math.isfinite(start_s) or not math.isfinite(stop_s) or stop_s < start_s:
        raise ValueError(f"window must be finite and ordered, got ({start_s!r}, {stop_s!r})")

    first = math.ceil(start_s / interval_s)
    last = math.floor(stop_s / interval_s)

    return tuple(index * interval_s for index in range(first, last + 1))


def drawn_seconds(
    first_s: int, last_s: int, spacing_s: int, events_s: Iterable[int]
) -> tuple[CaseInstant, ...]:
    """Return the seconds of a run at which one window of the chart draws a point.

    Each is a whole second, so each point is a state that the run stored
    (`core/stored_states.py`). No point is drawn between two seconds, because
    its value would have to be made up from its neighbors (`PL-MH9J`).

    **The grid is anchored to the case's zero, not to the window.** Columns
    fall on multiples of `spacing_s` on the case's own axis. So a window that
    follows the run keeps every second it drew in the last frame and gains at
    most one. A trunk and its branches draw at the same seconds, so two
    traces on one axis can be read against each other (`PL-2R2C`).
    `docs/INTERFACE.md` § "What the chart draws" states the rule.

    **Every control change inside the window is drawn.** The model's
    response has its sharp corners where a setting changed, and a grid that
    stepped over a change would draw a straight line through the corner.

    **Both bounds are drawn.** The readouts show the state at the run's last
    second, so the right-hand end of a trace is the value the readout beside
    it shows.

    Args:
        first_s: The window's first second.
        last_s: The window's last second, which is not before `first_s`.
        spacing_s: The distance between grid columns, in whole seconds, at
            least one (`grid_spacing_s`).
        events_s: The seconds at which a setting changed. Those outside the
            window are ignored.

    Returns:
        The seconds to draw, ascending, each once.

    Raises:
        ValueError: `spacing_s` is less than one, or `last_s` is before
            `first_s`.
    """

    if spacing_s < 1:
        raise ValueError(f"column spacing must be at least one second, got {spacing_s!r}")

    if last_s < first_s:
        raise ValueError(f"a window from {first_s} s to {last_s} s ends before it begins")

    seconds = {int(first_s), int(last_s)}
    seconds.update(range((first_s // spacing_s + 1) * spacing_s, last_s, spacing_s))
    seconds.update(int(event_s) for event_s in events_s if first_s < event_s < last_s)

    return tuple(CaseInstant(second) for second in sorted(seconds))


def extreme_seconds(first_s: int, traces: npt.ArrayLike, drawn_s: Sequence[int]) -> set[int]:
    """Return the seconds between drawn seconds at which a trace is highest or lowest.

    A trace can turn between two drawn seconds. After the vaporizer is turned
    down, the alveolar concentration keeps rising for a few seconds and then
    falls. A line drawn through the two columns on either side of that peak
    passes below it. So the chart also draws the second of the peak. Each
    stretch between two neighboring drawn seconds is searched for the
    second with the highest value and the second with the lowest. Either one
    is returned where its value lies outside both of the stretch's ends.
    Where a trace only rises or only falls across a stretch, nothing is
    returned for it.

    With these seconds drawn as well, no stored value of the trace lies above
    or below the drawn line's range in its own stretch, and each peak and
    trough is drawn at its stored value (`PL-BLZJ`). This is the lowest and
    the highest of the four points per column that M4 keeps: Jugel U, Jerzak
    Z, Hackenbroich G, Markl V. M4: A Visualization-Oriented Time Series Data
    Aggregation. Proc VLDB Endow. 2014;7(10):797-808. The first and the last
    are the stretch's own ends.

    **A second with no value is left out of the search.** The F_A/F_I ratio
    has none at a second whose inspired fraction the readout shows as
    `<0.01%` or `0.00%`, or that a step at zero ventilation reached
    (`wash_in.wash_in_quotients`, `PL-DN13`). Such a second is never
    returned, and an end of a stretch that has no value is not compared
    with. So a value inside a stretch is returned where it lies outside each
    end that has a value. Where neither end has one, the highest and the
    lowest values inside are both returned. No value is put in place of a
    missing one.

    The search works on whole arrays rather than one second at a time,
    because a 24-hour window holds 86,400 seconds of each of seven traces and
    the chart searches it every frame (`PL-N7CP`).

    Args:
        first_s: The second of each trace's first value.
        traces: One trace, or several traces of one length as the rows of a
            two-dimensional array. Each holds the trace's value at each
            second from `first_s`, one entry per second
            (`StoredStates.fraction_series`), and NaN at a second where it
            has no value.
        drawn_s: The seconds already drawn, ascending, each within the
            traces (`drawn_seconds`).

    Returns:
        The seconds to draw as well, for every trace together. Where a value
        is reached at several seconds of one stretch, the first of them is
        returned. At most two seconds are returned for each trace in each
        stretch.

    Raises:
        ValueError: `traces` has more than two dimensions.
    """

    values = np.asarray(traces)

    if values.ndim > 2:
        raise ValueError(f"traces are one series or rows of series, not shape {values.shape}")

    values = np.atleast_2d(values)
    drawn = np.asarray(drawn_s) - first_s
    # Only a stretch with at least one second between its ends is searched.
    searched = np.flatnonzero(np.diff(drawn) >= 2)

    if searched.size == 0:
        return set()

    left = drawn[searched]
    right = drawn[searched + 1]
    starts = left + 1
    lengths = right - starts
    # Each stretch's inside runs from `starts` up to but not including
    # `right`. `reduceat` reduces between neighboring indices, so the even
    # entries of these bounds are the insides, and the odd ones the gaps
    # between them, which are dropped.
    bounds = np.empty(2 * searched.size, dtype=np.int64)
    bounds[0::2] = starts
    bounds[1::2] = right
    # `fmax` and `fmin` pass over NaN, and give NaN only where every value
    # inside is NaN.
    highest = np.fmax.reduceat(values, bounds, axis=1)[:, 0::2]
    lowest = np.fmin.reduceat(values, bounds, axis=1)[:, 0::2]
    left_values = values[:, left]
    right_values = values[:, right]
    found: set[int] = set()

    for extremes, outside_left, outside_right in (
        (highest, highest > left_values, highest > right_values),
        (lowest, lowest < left_values, lowest < right_values),
    ):
        # A comparison with NaN is false, so an extreme that is NaN is never
        # outside, and an end that is NaN is not compared with.
        outside = (outside_left | np.isnan(left_values)) & (outside_right | np.isnan(right_values))
        outside &= ~np.isnan(extremes)

        for row in np.flatnonzero(outside.any(axis=1)):
            # Only the stretches whose extreme lies outside both ends are read
            # again, to find the second it was reached at. A trace turns in
            # few of them, so this reads few of the window's seconds.
            chosen = np.flatnonzero(outside[row])
            chosen_lengths = lengths[chosen]
            # The index of each second inside the chosen stretches, one
            # stretch after another, and which of them it belongs to.
            stretch = np.repeat(np.arange(chosen.size), chosen_lengths)
            inside = np.arange(chosen_lengths.sum()) + np.repeat(
                starts[chosen] - (np.cumsum(chosen_lengths) - chosen_lengths), chosen_lengths
            )
            hits = np.flatnonzero(values[row, inside] == extremes[row, chosen][stretch])
            # The first second of each stretch that reaches its extreme. Each
            # chosen stretch reaches it at least once.
            _, first = np.unique(stretch[hits], return_index=True)
            found.update(first_s + int(index) for index in inside[hits[first]])

    return found


def wash_in_crossing_seconds(
    first_s: int, ratios: npt.NDArray[np.float64], drawn_s: Sequence[int]
) -> set[int]:
    """Return the second at which F_A/F_I crosses equilibrium between two drawn seconds.

    The wash-in plot ends a stretch on the column at which the ratio left
    the wash-in domain, so that the curve meets the equilibrium line rather
    than stopping short of it (`chart_frame.wash_in_stretches`). Where the
    columns are far apart, the next drawn column can be minutes past the
    crossing. After the dial is closed, the ratio there can be far above 1,
    past what the plot draws, and the trace then stops in clear space below
    the line with no mark that it ended (`PL-CJJ1`). So the chart also draws
    the second at which the ratio crossed. That second is a stored state. When
    the ratio leaves the domain, one step carries it no more than 3% past
    equilibrium, as `chart_frame.wash_in_stretches` says. When it enters, a
    large rise of the dial can carry it in one step from above the plot's top
    to well below the line, and the second returned then lies above the top.

    For each pair of neighboring drawn seconds, the rule looks for one
    crossing:

    - **Leaving the domain.** The left second is wash-in and the right one is
      not. The first second after the left one that is not wash-in is
      returned, if it has a ratio.
    - **Entering the domain.** The right second is wash-in and the left one is
      not. The last second before the right one that is not wash-in is
      returned, if it has a ratio.

    A second with no ratio is never returned. Where the first second outside
    the domain has none, the stretch ends because there is nothing to divide
    by, and no crossing is drawn, as before.

    Args:
        first_s: The second of `ratios[0]`.
        ratios: The ratio at each second from `first_s`, one entry per
            second, and NaN at a second where it has no value
            (`wash_in.wash_in_quotients`).
        drawn_s: The seconds already drawn, ascending, each within `ratios`.

    Returns:
        The seconds to draw as well. At most one is returned for each pair of
        neighboring drawn seconds.
    """

    def outside(ratio: float) -> bool:
        return math.isnan(ratio) or not is_wash_in(ratio)

    found: set[int] = set()

    for left_s, right_s in itertools.pairwise(drawn_s):
        left = ratios[left_s - first_s]
        right = ratios[right_s - first_s]
        inside = range(left_s + 1, right_s)

        if not outside(left) and outside(right):
            crossing_s = next(
                second for second in (*inside, right_s) if outside(ratios[second - first_s])
            )
        elif outside(left) and not outside(right):
            crossing_s = next(
                second
                for second in (*reversed(inside), left_s)
                if outside(ratios[second - first_s])
            )
        else:
            continue

        if crossing_s not in (left_s, right_s) and not math.isnan(ratios[crossing_s - first_s]):
            found.add(crossing_s)

    return found


def grid_spacing_s(raw_spacing_s: float) -> int:
    """Round a column spacing down onto whole steps of the run, and never below one step.

    A run stands only on whole seconds (`core/simulation_step.py`), so a chart
    column is drawn only at one. A spacing of one second or more is rounded
    down, never up, so each column is still no more than one pixel's width of
    time from the next. That is the chart's guarantee in `docs/INTERFACE.md`
    § "What the chart draws". A spacing of less than one second is raised to
    one second, because the run holds nothing between two seconds to draw.
    There the line segment between two columns spans more than a pixel. That
    happens where an axis shows fewer seconds than the plot has pixels across
    it: a one-minute axis on a plot wider than 60 px, and a fifteen-minute
    axis on one wider than 900 px.

    Args:
        raw_spacing_s: The axis span divided by its intervals, in simulated
            seconds. It must be positive and finite.

    Returns:
        The spacing to evaluate the grid at, as a whole number of simulated
        seconds that is a multiple of `SIMULATION_STEP_S`.

    Raises:
        ValueError: If `raw_spacing_s` is not a positive finite number.
    """

    if not math.isfinite(raw_spacing_s) or raw_spacing_s <= 0.0:
        raise ValueError(f"column spacing must be positive and finite, got {raw_spacing_s!r}")

    return max(math.floor(raw_spacing_s / SIMULATION_STEP_S), 1) * SIMULATION_STEP_S
