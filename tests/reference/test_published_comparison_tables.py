"""The tables that compare the model with Yasuda et al.'s volunteers, in both documents.

`docs/MODEL.md` and `docs/VERIFICATION.md` each print the two ratios Yasuda et
al. measured and, beside the elimination ratio, what this model gives. A reader
judges the model by the distance between those columns, so a figure that has
gone stale tells them the model is closer to, or further from, the volunteers
than it is.

Until `PL-0VBB` nothing read those tables. Sevoflurane's five-minute
elimination ratio was changed from 0.2328 to 0.2338 in `docs/MODEL.md` and
1,626 tests passed, because the only copy any test read was the one in
`tests/reference/test_published_wash_in_and_elimination.py`.

Each test here reads one table from the document as printed and compares every
cell with the value that module holds. That is where the published
measurements and the model's own ratios live, and its own tests hold those
ratios to the model, so the chain from the model to a printed figure now has a
check at each step. Each comparison is made at the number of decimal places the
table prints, so no tolerance is chosen: `0.900` and a printed `0.90` agree,
and `0.2338` printed for `0.2328` does not.

The figures that the same sections print outside these tables are read by
`tests/reference/test_published_wash_in_figures.py`.
"""

import pytest
from test_published_wash_in_and_elimination import (
    MODELLED_ELIMINATION_RATIOS,
    OPEN_CIRCUIT_ELIMINATION_RATIOS,
    PUBLISHED_MEASUREMENTS,
    PUBLISHED_WASH_IN_TIME_COURSE,
    PublishedMeasurement,
    _clamped_wash_in,
)
from test_supported_input_range_figures import DOCS, _as_printed, _one, _section

MODEL_PATH = DOCS / "MODEL.md"
VERIFICATION_PATH = DOCS / "VERIFICATION.md"

#: The heading of each section that prints one of the tables.
WASH_IN_SECTION = "### Wash-in at 30 minutes: agrees"
EARLY_WASH_IN_SECTION = "### The first 25 minutes of wash-in"
ELIMINATION_SECTION = "### Elimination at five minutes: does not agree"
VALIDATION_SECTION = "### Published wash-in and elimination validation test"

#: The characters the documents print for a spread and for a negative sign.
#: Python's own formatting uses a hyphen, so a signed figure is converted
#: before it is compared.
PLUS_MINUS = "\N{PLUS-MINUS SIGN}"
PRINTED_MINUS = "\N{MINUS SIGN}"

#: A cell holding a mean and its standard deviation, such as `0.157 ± 0.020`.
SPREAD_CELL = rf"([\d.]+) {PLUS_MINUS} ([\d.]+)"

#: A cell holding a distance in standard deviations, such as `+3.79 SD`, which
#: the tables always print with its sign.
DISTANCE_CELL = rf"([+{PRINTED_MINUS}][\d.]+) SD"


def _signed_as_printed(value: float, printed: str) -> str:
    """`value` with its sign, to as many decimal places as `printed` has.

    The result is spelled as the tables spell it, with the document's own minus
    sign, so that a failure message reads the way the table reads.
    """

    places = len(printed.split(".")[1]) if "." in printed else 0

    return f"{value:+.{places}f}".replace("-", PRINTED_MINUS)


def _printed_name(measurement: PublishedMeasurement) -> str:
    """The agent's name as the first cell of a table row prints it."""

    return measurement.agent_id.capitalize()


@pytest.mark.parametrize(
    "measurement", PUBLISHED_MEASUREMENTS, ids=[m.label for m in PUBLISHED_MEASUREMENTS]
)
def test_the_model_document_prints_the_published_wash_in_measurements(
    measurement: PublishedMeasurement,
) -> None:
    """Hold the wash-in table of `docs/MODEL.md` to the stored published measurements.

    The table gives what Yasuda et al. measured, not what the model gives, and
    the section's claim is that the model lands inside every row's standard
    deviation. A changed mean or spread here would move that claim without any
    model run changing.
    """

    section = _section(MODEL_PATH, WASH_IN_SECTION)
    # regex: one row of a markdown table, named by the agent and the cohort
    # size that together identify it, as this module's other patterns are.
    mean, deviation, inspired, journal = _one(
        rf"\| {_printed_name(measurement)} \| {SPREAD_CELL} "
        rf"\| n={measurement.cohort_size} \| ([\d.]+)% \| \*([^*]+)\* 1991 \|",
        section,
    )

    assert mean == _as_printed(measurement.wash_in_mean, mean)
    assert deviation == _as_printed(measurement.wash_in_standard_deviation, deviation)
    assert inspired == _as_printed(measurement.published_inspired_percent, inspired)
    assert journal in measurement.source, (
        f"docs/MODEL.md's wash-in table names {journal!r} as the source of "
        f"{_printed_name(measurement)} at n={measurement.cohort_size}, which is not the "
        f"stored source {measurement.source!r}"
    )


@pytest.mark.parametrize(
    "measurement", PUBLISHED_MEASUREMENTS, ids=[m.label for m in PUBLISHED_MEASUREMENTS]
)
def test_the_verification_document_prints_the_published_wash_in_measurements(
    measurement: PublishedMeasurement,
) -> None:
    """Hold the wash-in table of `docs/VERIFICATION.md` to the stored published measurements.

    This table states the same four rows as the one in `docs/MODEL.md` and
    gives each one's full citation, which the test compares in full.
    """

    section = _section(VERIFICATION_PATH, VALIDATION_SECTION)
    # regex: the wash-in row. Its fourth cell is an inspired percentage, which
    # is what tells it apart from the elimination row in the same section.
    mean, deviation, inspired, source = _one(
        rf"\| {_printed_name(measurement)} \| {SPREAD_CELL} "
        rf"\| n={measurement.cohort_size} \| ([\d.]+)% \| ([^|]+?) \|",
        section,
    )

    assert mean == _as_printed(measurement.wash_in_mean, mean)
    assert deviation == _as_printed(measurement.wash_in_standard_deviation, deviation)
    assert inspired == _as_printed(measurement.published_inspired_percent, inspired)
    assert source == measurement.source


@pytest.mark.parametrize(
    "measurement", PUBLISHED_MEASUREMENTS, ids=[m.label for m in PUBLISHED_MEASUREMENTS]
)
def test_the_verification_document_prints_the_published_elimination_measurements(
    measurement: PublishedMeasurement,
) -> None:
    """Hold the elimination table of `docs/VERIFICATION.md` to the stored published measurements."""

    section = _section(VERIFICATION_PATH, VALIDATION_SECTION)
    # regex: the elimination row. Its fourth cell is a citation, which begins
    # with a letter, and that is what tells it apart from the wash-in row.
    mean, deviation, source = _one(
        rf"\| {_printed_name(measurement)} \| {SPREAD_CELL} "
        rf"\| n={measurement.cohort_size} \| ([A-Za-z][^|]*?) \|",
        section,
    )

    assert mean == _as_printed(measurement.elimination_mean, mean)
    assert deviation == _as_printed(measurement.elimination_standard_deviation, deviation)
    assert source == measurement.source


@pytest.mark.parametrize(
    "measurement", PUBLISHED_MEASUREMENTS, ids=[m.label for m in PUBLISHED_MEASUREMENTS]
)
def test_the_model_document_prints_the_pinned_elimination_ratios(
    measurement: PublishedMeasurement,
) -> None:
    """Hold the elimination table of `docs/MODEL.md` to the model's pinned ratios.

    The row gives the published mean and spread, then the ratio this model
    gives as it ships with its distance from that mean, then the ratio the
    test-only open circuit gives with its distance. A change to the model that
    moved either ratio, or an edit that moved a printed figure on its own,
    fails here.
    """

    section = _section(MODEL_PATH, ELIMINATION_SECTION)
    # regex: the row of the elimination table, which carries two model ratios
    # each followed by its distance from the published mean.
    mean, deviation, shipped, shipped_distance, open_circuit, open_distance = _one(
        rf"\| {_printed_name(measurement)} \| n={measurement.cohort_size} \| {SPREAD_CELL} "
        rf"\| ([\d.]+), {DISTANCE_CELL} \| ([\d.]+), {DISTANCE_CELL} \|",
        section,
    )
    shipped_ratio = MODELLED_ELIMINATION_RATIOS[measurement.agent_id]
    open_circuit_ratio = OPEN_CIRCUIT_ELIMINATION_RATIOS[measurement.agent_id]

    assert mean == _as_printed(measurement.elimination_mean, mean)
    assert deviation == _as_printed(measurement.elimination_standard_deviation, deviation)
    assert shipped == _as_printed(shipped_ratio, shipped)
    assert shipped_distance == _signed_as_printed(
        measurement.elimination_distance_in_standard_deviations(shipped_ratio), shipped_distance
    )
    assert open_circuit == _as_printed(open_circuit_ratio, open_circuit)
    assert open_distance == _signed_as_printed(
        measurement.elimination_distance_in_standard_deviations(open_circuit_ratio), open_distance
    )


@pytest.mark.parametrize(
    "measurement", PUBLISHED_MEASUREMENTS, ids=[m.label for m in PUBLISHED_MEASUREMENTS]
)
def test_the_verification_document_prints_the_pinned_shipped_ratio(
    measurement: PublishedMeasurement,
) -> None:
    """Hold the shipped-circuit comparison of `docs/VERIFICATION.md` to the model's pinned ratio."""

    section = _section(VERIFICATION_PATH, VALIDATION_SECTION)
    # regex: the row that gives the shipped ratio, the published mean and
    # spread, and the distance between them.
    shipped, mean, deviation, distance = _one(
        rf"\| {_printed_name(measurement)} \| n={measurement.cohort_size} \| ([\d.]+) "
        rf"\| {SPREAD_CELL} \| {DISTANCE_CELL} \|",
        section,
    )
    shipped_ratio = MODELLED_ELIMINATION_RATIOS[measurement.agent_id]

    assert shipped == _as_printed(shipped_ratio, shipped)
    assert mean == _as_printed(measurement.elimination_mean, mean)
    assert deviation == _as_printed(measurement.elimination_standard_deviation, deviation)
    assert distance == _signed_as_printed(
        measurement.elimination_distance_in_standard_deviations(shipped_ratio), distance
    )


@pytest.mark.parametrize(
    "measurement", PUBLISHED_MEASUREMENTS, ids=[m.label for m in PUBLISHED_MEASUREMENTS]
)
def test_the_verification_document_prints_the_pinned_open_circuit_ratio(
    measurement: PublishedMeasurement,
) -> None:
    """Hold the open-circuit comparison of `docs/VERIFICATION.md` to the model's pinned ratios.

    The open circuit is a condition no setting of the simulator produces, and
    the section says so. The figures are still the model's own output, so they
    go stale the same way.
    """

    section = _section(VERIFICATION_PATH, VALIDATION_SECTION)
    # regex: the row of the open-circuit table, which gives the shipped
    # distance first and then the open-circuit ratio with its own distance.
    shipped_distance, open_circuit, open_distance, mean, deviation = _one(
        rf"\| {_printed_name(measurement)} \| n={measurement.cohort_size} \| {DISTANCE_CELL} "
        rf"\| ([\d.]+), {DISTANCE_CELL} \| {SPREAD_CELL} \|",
        section,
    )
    shipped_ratio = MODELLED_ELIMINATION_RATIOS[measurement.agent_id]
    open_circuit_ratio = OPEN_CIRCUIT_ELIMINATION_RATIOS[measurement.agent_id]

    assert shipped_distance == _signed_as_printed(
        measurement.elimination_distance_in_standard_deviations(shipped_ratio), shipped_distance
    )
    assert open_circuit == _as_printed(open_circuit_ratio, open_circuit)
    assert open_distance == _signed_as_printed(
        measurement.elimination_distance_in_standard_deviations(open_circuit_ratio), open_distance
    )
    assert mean == _as_printed(measurement.elimination_mean, mean)
    assert deviation == _as_printed(measurement.elimination_standard_deviation, deviation)


#: The windows that the early wash-in table groups the published time points
#: into, as the first and last minute of each.
EARLY_WASH_IN_WINDOWS = ((1.0, 3.0), (5.0, 5.0), (7.5, 25.0))

#: The two points that desflurane's row names on their own. Its distance rises
#: to 10 minutes and falls after it, so one range cannot describe the window.
DESFLURANE_NAMED_MINUTES = (7.5, 10.0)

#: The part of that window which desflurane's row does describe as a range.
DESFLURANE_TAIL_WINDOW = (12.5, 25.0)

#: A cell holding the two ends of a window, such as `+0.48 to +0.77 SD`. The
#: table prints the end nearest the published mean first in three of its four
#: rows and the earlier minute first in the fourth, so the test compares the
#: pair without its order.
RANGE_CELL = rf"([+{PRINTED_MINUS}][\d.]+) to ([+{PRINTED_MINUS}][\d.]+) SD"

#: The cohorts whose row states one range for each window. Desflurane's does
#: not, and `test_the_model_document_prints_desfluranes_early_wash_in` holds it.
EVENLY_MOVING_COHORTS = tuple(m for m in PUBLISHED_MEASUREMENTS if m.agent_id != "desflurane")


def _early_distances(
    measurement: PublishedMeasurement, first_min: float, last_min: float
) -> tuple[float, ...]:
    """The model's distance from each of one cohort's published points in a window, in their SDs.

    The run is the clamped wash-in that
    `test_early_wash_in_matches_published_human_measurement` checks each point
    against, so the table and the gate read one run.
    """

    return tuple(
        point.distance_in_standard_deviations(
            _clamped_wash_in(point.agent_id).ratios[point.time_min]
        )
        for point in PUBLISHED_WASH_IN_TIME_COURSE
        if point.agent_id == measurement.agent_id
        and point.cohort_size == measurement.cohort_size
        and first_min <= point.time_min <= last_min
    )


def _assert_range(printed: tuple[str, str], distances: tuple[float, ...], window: str) -> None:
    """Check that a cell's two figures are the nearest and furthest distances of its window."""

    low, high = printed
    expected = {_signed_as_printed(min(distances), low), _signed_as_printed(max(distances), high)}

    assert set(printed) == expected, (
        f"docs/MODEL.md's early wash-in table prints {low} to {high} SD over {window}, where "
        f"the model's distances over that window run from {min(distances):+.2f} to "
        f"{max(distances):+.2f} SD"
    )


def _assert_point(printed: str, distances: tuple[float, ...], window: str) -> None:
    """Check that a cell's one figure is the distance at the one point of its window."""

    assert len(distances) == 1, (
        f"{window} of the early wash-in table holds {len(distances)} published points, so its "
        f"one printed figure {printed} SD cannot describe it"
    )
    assert printed == _signed_as_printed(distances[0], printed), (
        f"docs/MODEL.md's early wash-in table prints {printed} SD at {window}, where the "
        f"model's distance there is {distances[0]:+.2f} SD"
    )


@pytest.mark.parametrize(
    "measurement", EVENLY_MOVING_COHORTS, ids=[m.label for m in EVENLY_MOVING_COHORTS]
)
def test_the_model_document_prints_the_early_wash_in_distances(
    measurement: PublishedMeasurement,
) -> None:
    """Hold the early wash-in table of `docs/MODEL.md` to the model's clamped run.

    Every figure in the row is this model's own output. The section reads them
    as showing that sevoflurane and isoflurane follow the published curves
    within one standard deviation, so a stale figure would leave that claim
    resting on a run the model no longer gives.
    """

    section = _section(MODEL_PATH, EARLY_WASH_IN_SECTION)
    # regex: the row of a cohort whose distance moves one way across each
    # window, so that two figures describe each of the outer windows.
    first_low, first_high, middle, last_low, last_high = _one(
        rf"\| {_printed_name(measurement)}, n={measurement.cohort_size} \| {RANGE_CELL} "
        rf"\| {DISTANCE_CELL} \| {RANGE_CELL} \|",
        section,
    )
    early, five_minutes, late = (
        _early_distances(measurement, first_min, last_min)
        for first_min, last_min in EARLY_WASH_IN_WINDOWS
    )

    _assert_range((first_low, first_high), early, "1 to 3 minutes")
    _assert_point(middle, five_minutes, "5 minutes")
    _assert_range((last_low, last_high), late, "7.5 to 25 minutes")


def test_the_model_document_prints_desfluranes_early_wash_in() -> None:
    """Hold desflurane's row of the early wash-in table to the model's clamped run.

    Desflurane's distance rises to 10 minutes and falls after it, so its last
    cell names two points and then gives a range over the rest. The section
    reads the row as showing that desflurane rises faster than its cohort and
    agrees from 12.5 minutes on, which is the shape those three parts carry.
    """

    measurement = next(m for m in PUBLISHED_MEASUREMENTS if m.agent_id == "desflurane")
    section = _section(MODEL_PATH, EARLY_WASH_IN_SECTION)
    # regex: desflurane's row, whose last cell names the 7.5 and 10 minute
    # points before giving a range over the minutes after them.
    first_low, first_high, middle, at_seven_half, at_ten, tail_low, tail_high = _one(
        rf"\| Desflurane, n={measurement.cohort_size} \| {RANGE_CELL} \| {DISTANCE_CELL} "
        rf"\| {DISTANCE_CELL} at 7.5 min, {DISTANCE_CELL} at 10 min, then {RANGE_CELL} \|",
        section,
    )
    early, five_minutes = (
        _early_distances(measurement, first_min, last_min)
        for first_min, last_min in EARLY_WASH_IN_WINDOWS[:2]
    )
    named = tuple(
        _early_distances(measurement, minute, minute) for minute in DESFLURANE_NAMED_MINUTES
    )
    tail = _early_distances(measurement, *DESFLURANE_TAIL_WINDOW)

    _assert_range((first_low, first_high), early, "1 to 3 minutes")
    _assert_point(middle, five_minutes, "5 minutes")
    _assert_point(at_seven_half, named[0], "7.5 minutes")
    _assert_point(at_ten, named[1], "10 minutes")
    _assert_range((tail_low, tail_high), tail, "12.5 to 25 minutes")
