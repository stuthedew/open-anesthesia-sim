"""The frame-cost harness still runs, and still reports the three stages it names.

The harness itself is a measurement, and a measurement has no pass mark, so
nothing here asserts a duration. These tests assert the part that can be
decided: that the harness still drives a real dashboard, that its cadence
arithmetic agrees with the shipped constants, and that it refuses a
configuration whose timings would not be a measurement.

Those checks are the whole reason the harness is kept rather than rewritten a
sixth time (`PL-ZG5J`). A harness that has silently stopped compiling against
`SimulationView.present` is worth less than none, because the session that
finds it broken writes a new one and the method is lost again. These tests
fail instead.

Timings are excluded deliberately, not overlooked. A CI runner's speed is
not a property of this repository, so a threshold here would fire because of
the runner rather than the code. `CLAUDE.md` names that failure: "a check
that fires every run without changing a decision is a defect in the check".
What frame cost *should* be is a judgment, and it belongs in the item that
asks the question.

Both configurations, the one-run dashboard and the trunk-and-branch one,
run at 5x over a short warm-up, so the suite pays a few frames rather than
the seconds a real measurement takes. 5x is the slowest rate at which every
frame takes a step. At 1x two frames take no step, and the harness's check
that every run advanced would then pass for a run that had halted.

`frame_cost` imports as a bare module because this directory has no
`__init__.py`. In pytest's default `prepend` import mode, pytest looks upward
from a test file for the first directory that is not a package, and puts that
directory on `sys.path`. The rest of `tests/` is collected by the same
mechanism. Running the harness as a script puts its own directory there.
Adding an `__init__.py` here would break both.
"""

import math
from collections.abc import Iterator

import pytest
from frame_cost import (
    DEFAULT_MULTIPLIER,
    FrameSample,
    Measurement,
    innermost_first,
    measure,
    report,
    steps_per_frame,
)
from PySide6.QtWidgets import QApplication, QScrollArea, QVBoxLayout, QWidget

from anesthesia_sim.app.dashboard_frame import (
    MAX_DISPLAYED_RUNS,
    RENDER_INTERVAL_S,
    SIMULATION_TICK_INTERVAL_MS,
)
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.units import MILLISECONDS_PER_SECOND

#: Simulated seconds of warm-up. Long enough that the dashboard has history
#: to draw, short enough that this suite is not a benchmark.
_WARM_UP_S = 30.0

_FRAMES = 2

#: Every stage that a `FrameSample` records, including the control stage.
_STAGES = ("advance_s", "present_s", "paint_s", "settled_s")


@pytest.fixture(scope="module", autouse=True)
def _plain_application() -> Iterator[QApplication]:
    """Start the shared `QApplication` before the harness can, so that it stays plain.

    When no application is running, the harness starts one and installs the
    interface's own style and palette on it for the rest of the process. That is
    right for a measurement, which has the process to itself. Here, every later
    test in the worker would be drawn in them (`PL-X54B`).
    """

    existing = QApplication.instance()

    yield existing if isinstance(existing, QApplication) else QApplication([])


@pytest.fixture(scope="module")
def measurement() -> Measurement:
    """One short run of the harness at its default run count, shared by every test here."""

    return measure(multiplier=5, frames=_FRAMES, warm_up_s=_WARM_UP_S)


@pytest.fixture(scope="module")
def two_run_measurement() -> Measurement:
    """One short run of the harness over a trunk and a branch on one chart."""

    return measure(multiplier=5, frames=_FRAMES, warm_up_s=_WARM_UP_S, runs=2)


# ------------------------------------------------------- the cadence maths


def test_steps_per_frame_is_the_render_interval_at_the_playback_rate() -> None:
    """A frame advances as much simulated time as its real interval claims.

    The expected value is written from the definition rather than from the
    arithmetic the harness uses. So a change to either constant has to agree
    with what the rate means: `multiplier` simulated seconds per real second,
    over `RENDER_INTERVAL_S` real seconds, in steps of `SIMULATION_STEP_S`. At
    1x that is a fifth of a step, which the run loop carries from frame to
    frame until a whole step is owed.
    """

    for multiplier in (1, 5, 20, 60, 300):
        simulated_s = multiplier * RENDER_INTERVAL_S

        assert steps_per_frame(multiplier) == pytest.approx(simulated_s / SIMULATION_STEP_S)


def test_the_top_rate_advances_sixty_steps_a_frame() -> None:
    """This pins the number that the harness's own docstring quotes."""

    assert steps_per_frame(DEFAULT_MULTIPLIER) == 60


def test_a_frame_is_a_whole_number_of_simulation_ticks() -> None:
    """The render interval is a whole number of ticks, so a frame can be counted in them."""

    ticks = RENDER_INTERVAL_S * MILLISECONDS_PER_SECOND / SIMULATION_TICK_INTERVAL_MS

    assert math.isclose(ticks, round(ticks), rel_tol=0.0, abs_tol=1e-9)
    assert round(ticks) >= 1


def test_an_unoffered_playback_rate_is_refused() -> None:
    """The harness measures rates the interface offers, or none.

    The check is left to `app/playback.py` rather than repeated here. Nobody
    sees the cadence of a rate that this application cannot play, so measuring
    it would produce a real number about no configuration anyone uses.
    """

    with pytest.raises(SimulationConfigurationError):
        steps_per_frame(7)


# ---------------------------------------------------------- the harness runs


def test_the_harness_reports_one_sample_per_frame(measurement: Measurement) -> None:
    assert len(measurement.samples) == _FRAMES
    assert all(isinstance(sample, FrameSample) for sample in measurement.samples)


def test_every_stage_is_timed_and_finite(measurement: Measurement) -> None:
    """Each stage produced a real, non-negative duration.

    A missing, negative or infinite stage means that the harness has stopped
    measuring what it names. That is the failure this suite exists to catch,
    and a reader of the numbers could not see it.
    """

    for sample in measurement.samples:
        for stage in _STAGES:
            seconds = getattr(sample, stage)

            assert math.isfinite(seconds)
            assert seconds >= 0.0


def test_the_frame_total_is_its_three_stages_and_excludes_the_control(
    measurement: Measurement,
) -> None:
    """`settled_s` is the control for the paint, so it is not part of the frame."""

    for sample in measurement.samples:
        assert math.isclose(sample.interface_s, sample.present_s + sample.paint_s)
        assert math.isclose(sample.total_s, sample.advance_s + sample.interface_s)


def test_the_measurement_records_the_configuration_it_ran(measurement: Measurement) -> None:
    """The record of what was measured travels with the numbers, not with whoever ran it."""

    assert measurement.multiplier == 5
    assert measurement.runs == 1
    # Five simulated seconds for each real second, over a frame of a fifth of
    # a second, is one step of one second.
    assert measurement.steps_per_frame == 1
    assert measurement.budget_s == RENDER_INTERVAL_S
    assert measurement.warm_up_s == _WARM_UP_S


def test_the_median_and_the_worst_come_from_the_samples(measurement: Measurement) -> None:
    for stage in _STAGES:
        timings = [getattr(sample, stage) for sample in measurement.samples]

        assert measurement.worst_s(stage) == max(timings)
        assert min(timings) <= measurement.median_s(stage) <= max(timings)


def test_the_harness_measures_a_two_run_dashboard(two_run_measurement: Measurement) -> None:
    """A trunk and its branch on one chart, which is what v0.5.0 draws (`PL-WPDB`).

    The run count is read off the dashboard rather than echoed from the
    request, so this test fails if the branch never got onto the dashboard.
    The harness itself checks that the chart was in view for the paint and
    that every run advanced its full share of every frame. Those checks raise
    rather than return a measurement, so this fixture is what exercises them.
    """

    assert two_run_measurement.runs == 2
    assert len(two_run_measurement.samples) == _FRAMES

    for sample in two_run_measurement.samples:
        for stage in _STAGES:
            seconds = getattr(sample, stage)

            assert math.isfinite(seconds)
            assert seconds >= 0.0


# -------------------------------------------------------------- the report


def test_the_report_names_every_stage_and_the_configuration(measurement: Measurement) -> None:
    """A reader of the output can tell what was measured without reading the source."""

    printed = report(measurement)

    for expected in ("advance", "present", "paint", "interface", "frame", "Control"):
        assert expected in printed

    assert f"{measurement.multiplier}x real time" in printed
    assert f"{measurement.steps_per_frame:g} steps" in printed
    assert "not a frame rate" in printed


def test_the_report_names_how_many_runs_were_drawn(
    measurement: Measurement, two_run_measurement: Measurement
) -> None:
    """Two columns measured side by side differ only in the run count, so the report states it."""

    assert "1 run on the dashboard" in report(measurement)
    assert "2 runs on the dashboard" in report(two_run_measurement)


# ------------------------------------------- the configurations it refuses


@pytest.mark.parametrize(("frames", "warm_up_s"), [(0, 1.0), (-1, 1.0), (1, -1.0)])
def test_a_configuration_that_would_measure_nothing_is_refused(
    frames: int, warm_up_s: float
) -> None:
    with pytest.raises(ValueError):
        measure(multiplier=1, frames=frames, warm_up_s=warm_up_s)


@pytest.mark.parametrize("runs", [0, MAX_DISPLAYED_RUNS + 1])
def test_a_run_count_the_dashboard_cannot_draw_is_refused(runs: int) -> None:
    """The harness refuses the count before it builds anything.

    The dashboard is not left to refuse it after the warm-up.
    """

    with pytest.raises(ValueError, match="a dashboard draws between 1 and"):
        measure(multiplier=1, frames=1, warm_up_s=1.0, runs=runs)


# ------------------------------------------- scrolling the chart into view


def test_the_chart_is_scrolled_into_view_in_its_area_before_the_page() -> None:
    """`PL-CBYS`: of two nested scroll areas, the inner one comes first, in any given order.

    The chart sits in its Area's scroll box, which sits in the page's. The
    harness scrolls the inner box first, so the chart is in view in its Area
    before the page brings the Area into the window. An earlier sort counted
    each box's ancestors in the list being sorted, which Python shows as empty
    during the sort, so the given order was kept.
    """

    _ = QApplication.instance() or QApplication([])
    outer = QScrollArea()
    holder = QWidget()
    inner = QScrollArea()
    QVBoxLayout(holder).addWidget(inner)
    outer.setWidget(holder)

    assert innermost_first([outer, inner]) == [inner, outer]
    assert innermost_first([inner, outer]) == [inner, outer]
