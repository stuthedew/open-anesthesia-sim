"""The figures in `docs/MODEL.md` § "Time constants" are the model's own.

The section gives the six time constants of the coupled system, and the period
of its one oscillation, at the reference adult's default flows and at the
maximum supported flows. Its bullets restate the extremes in words and in other
units. A clinician reads these figures to judge how fast the model can respond.

`test_modal_time_constants_are_the_pinned_ones` in
`tests/reference/test_coupled_dynamics.py` holds the same modes as literals, so
a change to the model fails there. Before `PL-KHZM`, nothing read the section,
so a figure edited by hand, or left behind by a partial update, failed nothing.
This module reads each figure from the section as printed, with a narrow
pattern for the sentence or table row that states it, as
`tests/reference/test_independent_solution_figures.py` does. It computes the
expected value with `_modal_time_constants`, which takes the eigenvalues of the
oracle's derivative in `test_coupled_dynamics.py` and calls no solver in
`core/`, or with arithmetic on the stored parameters. It compares the two at
the precision the section prints, so no tolerance is chosen.

Two figures in the section are read by other tests. Isoflurane's 5.83 s, the
fastest time constant at any supported setting, needs a search over the
supported ranges, which
`test_the_fastest_time_constant_is_the_one_the_model_document_prints` in
`tests/unit/test_governing_equations.py` makes. Sevoflurane's isolated muscle
time constant of 135 minutes is read by
`test_the_muscle_group_equilibrates_in_the_minutes_printed` in
`tests/reference/test_known_limitations_figures.py`.
"""

import math
import sys
from functools import cache
from pathlib import Path

import pytest

from anesthesia_sim.core.parameters import load_agent_parameters, load_reference_adult_parameters
from anesthesia_sim.core.units import SECONDS_PER_HOUR, SECONDS_PER_MINUTE

# The modes are computed by the oracle that the coupled-dynamics test builds.
# Its directory is put on the path, as pytest does when it collects that
# directory, so both tests use the one function.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_coupled_dynamics import AGENT_IDS, _modal_point, _modal_time_constants
from test_supported_input_range_figures import DOCS, _one, _section

MODEL_PATH = DOCS / "MODEL.md"
SECTION_HEADING = "### Time constants"

#: The words in the table's first column that name each set of flows, with the
#: name `test_coupled_dynamics._modal_point` gives the same flows.
FLOW_SETTINGS = {"defaults": "defaults", "maximums": "corner"}

#: How the section counts rows in words.
COUNT_WORDS = {"four": 4, "five": 5, "six": 6}


@cache
def _section_text() -> str:
    return _section(MODEL_PATH, SECTION_HEADING)


def _printed(pattern: str) -> tuple[str, ...]:
    """The figures of the one sentence in the section that `pattern` matches."""

    return _one(pattern, _section_text())


def _number(printed: str) -> float:
    """A figure as the section prints it, with a space between groups of three digits."""

    return float(printed.replace(" ", ""))


def _at_printed_precision(value: float, printed: str) -> float:
    """`value` rounded as `printed` is.

    The section prints a figure with a decimal point to as many decimal places
    as it shows. It prints a whole number of more than three digits to three
    significant figures, such as 10 300 s, and any other whole number to the
    nearest unit, such as 365 s or 13 hours.
    """

    digits = printed.replace(" ", "")
    if "." in digits:
        return round(value, len(digits.split(".")[1]))
    if len(digits) > 3:
        return round(value, 3 - len(digits))

    return float(round(value))


def _assert_as_printed(value: float, printed: str, what: str) -> None:
    assert _at_printed_precision(value, printed) == _number(printed), (
        f"{what} is {value!r}, which the section should print as "
        f"{_at_printed_precision(value, printed)!r}, not {printed}"
    )


@cache
def _modes(settings_name: str, agent_id: str) -> tuple[tuple[float, ...], float | None]:
    """The six time constants, fastest first, and the oscillation's period, in seconds."""

    return _modal_time_constants(agent_id, _modal_point(settings_name, agent_id))


def _table_rows() -> list[tuple[str, str, list[str]]]:
    """Each row of the section's table: its flows, its agent and its seven figures.

    A row that leaves the flows blank continues the flows of the row above it.
    The flows are returned as printed, such as "4, 4, 5 (defaults)".
    """

    text = MODEL_PATH.read_text(encoding="utf-8")
    start = text.index(f"\n{SECTION_HEADING}\n")
    end = text.index("\n### ", start + 1)
    rows = []
    flows = ""
    for line in text[start:end].splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not line.startswith("| ") or cells[1] not in AGENT_IDS:
            continue
        flows = cells[0] or flows
        rows.append((flows, cells[1], cells[2:]))

    return rows


def test_the_table_has_a_row_for_each_agent_at_each_set_of_flows() -> None:
    """Six rows: the three agents at the default flows and at the maximum flows."""

    printed = sorted(
        (FLOW_SETTINGS[flows.split("(")[1].rstrip(")")], agent_id)
        for flows, agent_id, _ in _table_rows()
    )

    assert printed == sorted(
        (name, agent_id) for name in FLOW_SETTINGS.values() for agent_id in AGENT_IDS
    )


@pytest.mark.parametrize("row", range(6))
def test_each_table_row_gives_the_modes_at_its_flows(row: int) -> None:
    """Each row's flows are the ones its modes were computed at, and each figure is one mode.

    The first column gives fresh gas flow, alveolar ventilation and cardiac
    output in L/min. The next six give the time constants, fastest first, and
    the last gives the period of the oscillation that the two fastest terms
    form, or "none" where those two terms do not oscillate.
    """

    flows, agent_id, figures = _table_rows()[row]
    settings_name = FLOW_SETTINGS[flows.split("(")[1].rstrip(")")]
    point = _modal_point(settings_name, agent_id)
    fresh_gas, ventilation, cardiac_output = (
        float(flow) for flow in flows.split("(")[0].split(",")
    )
    time_constants, period = _modes(settings_name, agent_id)

    assert (fresh_gas, ventilation, cardiac_output) == (
        point.fresh_gas_flow_l_min,
        point.alveolar_ventilation_l_min,
        point.cardiac_output_l_min,
    ), f"{agent_id}'s row prints the flows {flows}, but its modes are computed at {point}"
    assert len(figures) == 7, f"{agent_id}'s row at {flows} has {len(figures)} figures"
    for index, (printed, tau) in enumerate(zip(figures[:6], time_constants, strict=True)):
        _assert_as_printed(tau, printed, f"{agent_id}'s tau_{index + 1} at {flows}")
    if period is None:
        assert figures[6] == "none", f"{agent_id} at {flows} has no oscillation"
    else:
        _assert_as_printed(period, figures[6], f"{agent_id}'s period at {flows}")


def test_the_fastest_time_constant_spans_the_range_printed() -> None:
    """The fastest term at each set of flows spans the two ranges the first bullet gives."""

    default_low, default_high, maximum_low, maximum_high = _printed(
        r"The fastest time constant is ([\d.]+) to ([\d.]+) s at the default flows and "
        r"([\d.]+) to ([\d.]+) s at the maximum flows"
    )
    for settings_name, low, high in (
        ("defaults", default_low, default_high),
        ("corner", maximum_low, maximum_high),
    ):
        fastest = [_modes(settings_name, agent_id)[0][0] for agent_id in AGENT_IDS]
        _assert_as_printed(min(fastest), low, f"the shortest fastest term at {settings_name}")
        _assert_as_printed(max(fastest), high, f"the longest fastest term at {settings_name}")


def test_the_slowest_time_constant_spans_the_range_printed_in_seconds_and_hours() -> None:
    """The slowest term over all six rows spans the range the second bullet gives."""

    shortest_s, shortest_h, longest_s, longest_h = _printed(
        r"The slowest is the fat group's, at ([\d ]+) s \((\d+) hours\) to ([\d ]+) s "
        r"\((\d+) hours\)"
    )
    slowest = [
        _modes(settings_name, agent_id)[0][-1]
        for settings_name in FLOW_SETTINGS.values()
        for agent_id in AGENT_IDS
    ]

    _assert_as_printed(min(slowest), shortest_s, "the shortest slowest term")
    _assert_as_printed(min(slowest) / SECONDS_PER_HOUR, shortest_h, "it in hours")
    _assert_as_printed(max(slowest), longest_s, "the longest slowest term")
    _assert_as_printed(max(slowest) / SECONDS_PER_HOUR, longest_h, "it in hours")


def test_the_slowest_terms_and_the_isolated_ones_are_those_printed() -> None:
    """The third bullet's figures for one agent at the default flows.

    It gives the two slowest terms in minutes and hours, the isolated time
    constant $V \\lambda_{t:g} / (f Q \\lambda_{b:g})$ of the fat and
    vessel-rich groups, and the two terms nearest the vessel-rich group's,
    which lies between them. The isolated time constants are arithmetic on the
    stored parameters, written out here.

    The bullet opens with the claim that every group changes more slowly than
    its isolated time constant. So the two slowest terms are held longer than
    the muscle and fat groups' isolated time constants, as well as equal to
    their printed figures.
    """

    agent_id, slower_minutes, slowest_hours = _printed(
        r"For (\w+) at the default flows, the two slowest terms are about (\d+) minutes "
        r"and (\d+) hours"
    )
    (fat_hours,) = _printed(r"minutes for muscle and (\d+) hours for fat")
    vessel_rich_minutes, below_minutes, above_minutes = _printed(
        r"The vessel-rich group's isolated time constant is about ([\d.]+) minutes, and no "
        r"term of the model runs at that pace: the nearest are about (\d+) minutes? and "
        r"(\d+) minutes"
    )
    time_constants, _ = _modes("defaults", agent_id)
    patient = load_reference_adult_parameters()
    agent = load_agent_parameters(agent_id)
    cardiac_output = float(patient.default_cardiac_output_l_min)
    blood_gas = float(agent.blood_gas_partition_coefficient)

    def isolated_minutes(group: str) -> float:
        volume = float(getattr(patient, f"{group}_volume_l"))
        tissue_gas = float(getattr(agent, f"{group}_tissue_gas_partition_coefficient"))
        flow = float(getattr(patient, f"{group}_perfusion_fraction")) * cardiac_output

        return volume * tissue_gas / (flow * blood_gas)

    vessel_rich = isolated_minutes("vessel_rich")
    muscle = isolated_minutes("muscle")
    fat = isolated_minutes("fat")

    _assert_as_printed(time_constants[4] / SECONDS_PER_MINUTE, slower_minutes, "tau_5 in min")
    _assert_as_printed(time_constants[5] / SECONDS_PER_HOUR, slowest_hours, "tau_6 in h")
    _assert_as_printed(fat / 60.0, fat_hours, "fat's isolated tau in h")
    _assert_as_printed(vessel_rich, vessel_rich_minutes, "the vessel-rich isolated tau in min")
    _assert_as_printed(time_constants[2] / SECONDS_PER_MINUTE, below_minutes, "tau_3 in min")
    _assert_as_printed(time_constants[3] / SECONDS_PER_MINUTE, above_minutes, "tau_4 in min")
    assert (
        time_constants[2] / SECONDS_PER_MINUTE
        < vessel_rich
        < (time_constants[3] / SECONDS_PER_MINUTE)
    ), f"the vessel-rich group's {vessel_rich!r} min is not between tau_3 and tau_4"
    assert time_constants[4] / SECONDS_PER_MINUTE > muscle, (
        f"tau_5 of {time_constants[4] / SECONDS_PER_MINUTE!r} min is not slower than the "
        f"muscle group's isolated {muscle!r} min"
    )
    assert time_constants[5] / SECONDS_PER_MINUTE > fat, (
        f"tau_6 of {time_constants[5] / SECONDS_PER_MINUTE!r} min is not slower than the "
        f"fat group's isolated {fat!r} min"
    )


def test_the_oscillation_is_in_the_rows_and_of_the_periods_printed() -> None:
    """The fourth bullet: how many rows oscillate, their periods, and the decay over half a period.

    Over half a period the oscillating pair shrinks by $e^{T / 2\\tau}$, where
    $T$ is the period and $\\tau$ the pair's time constant. The bullet gives
    the least such factor as a whole power of $e$ that it is at least, and
    as a number to two significant figures.
    """

    (count,) = _printed(r"In (\w+) of the six rows, the two fastest terms form one oscillation")
    low, high, exponent, mantissa, power = _printed(
        r"Its period is ([\d ]+) to ([\d ]+) s, and over half a period it shrinks by a factor "
        r"of at least \$`e\^\{(\d+)\}`\$, about \$`([\d.]+)\\times10\^\{(\d+)\}`\$"
    )
    oscillating = [
        modes
        for settings_name in FLOW_SETTINGS.values()
        for agent_id in AGENT_IDS
        if (modes := _modes(settings_name, agent_id))[1] is not None
    ]
    periods = [period for _, period in oscillating if period is not None]
    least_decay = min(period / (2.0 * taus[0]) for taus, period in oscillating if period)
    factor = math.exp(least_decay)

    assert len(oscillating) == COUNT_WORDS[count], f"{len(oscillating)} rows oscillate"
    _assert_as_printed(min(periods), low, "the shortest period")
    _assert_as_printed(max(periods), high, "the longest period")
    assert math.floor(least_decay) == int(exponent), f"the least decay is e^{least_decay!r}"
    assert round(factor / 10 ** int(power), len(mantissa.split(".")[1])) == float(mantissa), (
        f"the least decay over half a period is {factor:.3g}"
    )


def test_the_alveolar_turnover_figures_are_those_printed() -> None:
    """The opening paragraph's two alveolar time constants, from the stored parameters.

    Ventilation alone turns the alveolar gas over with $V_A / \\dot V_A$.
    With blood uptake as well, and the inspired and venous fractions held
    fixed, the time constant is $V_A / (\\dot V_A + Q \\lambda_{b:g})$.
    """

    turnover_s, volume_l, ventilation_l_min = _printed(
        r"which is ([\d.]+) s for the reference adult \(\$`V_A = ([\d.]+)`\$ L, "
        r"\$`\\dot V_A = ([\d.]+)`\$ L/min\)"
    )
    uptake_s, agent_id = _printed(r"which is ([\d.]+) s for the reference adult on (\w+)")
    patient = load_reference_adult_parameters()
    volume = float(patient.alveolar_gas_volume_l)
    ventilation = float(patient.default_alveolar_ventilation_l_min)
    blood_uptake = float(patient.default_cardiac_output_l_min) * float(
        load_agent_parameters(agent_id).blood_gas_partition_coefficient
    )

    assert (_number(volume_l), _number(ventilation_l_min)) == (volume, ventilation)
    _assert_as_printed(volume / ventilation * SECONDS_PER_MINUTE, turnover_s, "V_A / V'_A")
    _assert_as_printed(
        volume / (ventilation + blood_uptake) * SECONDS_PER_MINUTE,
        uptake_s,
        f"V_A / (V'_A + Q lambda) on {agent_id}",
    )
