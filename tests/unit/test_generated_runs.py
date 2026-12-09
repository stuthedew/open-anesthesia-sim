"""A generated run keeps what must hold after every action, however its settings are drawn.

Every other test steps the model from listed settings, and most step it once.
This test draws a run instead (`PL-GJ1W`). It draws either a shipped agent or a
set of volumes and partition coefficients from anywhere in the numerical
envelope (`docs/VERIFICATION.md` § "The numerical envelope"). A drawn set has one
volume and one tissue:blood coefficient for all three tissue groups. The test
draws the flows and the dial across their supported ranges and at their edges.
It then takes a series of actions. Each action changes at most one setting and
steps up to `MOST_STEPS_IN_AN_ACTION` times. A second test draws runs of the
supported length, whose actions add up to 86 400 one-second steps. After every
action, both tests check what must hold for any run:

1. Every fraction lies from 0 through 1, and between the lowest and highest of
   the opening state and the dial settings.
2. The amounts of agent held, delivered and exhausted balance.
3. Each running total equals the exactly rounded sum of its step amounts.
4. The state agrees with the exact solution of the linear system over the
   action, evaluated at 50 digits.
5. A prediction that starts from the state before the action agrees with the
   same exact solution, by both routes in `core/prediction.py`. The first takes
   the action's one-second steps (`predicted_states`). The second takes one
   propagator over each gap between a chart's columns (`predicted_states_at`).
   A preview draws the first route for its first hour and the second after it.
6. A run is never described as elimination when every compartment starts at
   the same fraction, the flows never change and the dial only rises.

The test then repeats the same actions on a fresh system and requires the same
bits.

Each comparison allows a stated amount of rounding, and `core/rounding.py`
states every amount. `run_rounding` gives the amount for a number of
propagators, the matrix exponentials that each advance the state over one
interval. Each call says how many propagators it counts. Hypothesis is steered
toward the draw with the largest difference relative to its allowance. Every
ordinary run draws the same runs, and a weekly run draws new ones
(`tests/hypothesis_profiles.py`). The weekly `generated-runs` job in
`.github/workflows/drift.yml` also draws many more of them: it sets
`GENERATED_RUN_DRAWS_MULTIPLIER`, and each test multiplies its number of draws
by it.

The agent balance's limit widens by what the squarings of the steps taken add
to their rounding bound (`PL-TLKY`). The test works that widening out itself,
from `run_rounding`, and holds the balance to it. It accepts no halt and no
other refusal from a step. The widened limit is above the summed rounding bound
of any run up to the supported length, so a halt would be a loss or gain of
agent that rounding does not account for (`tests/unit/test_rounding.py`).
"""

import math
import os
from decimal import Decimal
from itertools import pairwise
from typing import NamedTuple

from hypothesis import example, given, settings, target
from hypothesis import strategies as st
from test_numerical_envelope import _decimal_exponential, _squarings
from test_numerical_envelope_sweep import (
    CEILING,
    CEILING_DIAL_PERCENT,
    COEFFICIENT_CORNERS,
    VOLUMES,
    Corner,
    _system,
)

from anesthesia_sim.app.chart_frame import CHART_COLUMN_BUDGET_PER_SERIES
from anesthesia_sim.app.chart_time_base import drawn_seconds, grid_spacing_s
from anesthesia_sim.app.wash_in import WashInDomain, read_wash_in
from anesthesia_sim.core.concentration import Percent
from anesthesia_sim.core.governing_equations import (
    ALVEOLAR_FRACTION,
    DELIVERED_AGENT_L,
    EXHAUSTED_AGENT_L,
    FIRST_TISSUE_FRACTION,
    INSPIRED_FRACTION,
    STATE_SIZE,
    UNIT_STATE,
    VENOUS_FRACTION,
    StateVector,
    UptakeEquationSettings,
    build_system_matrix,
)
from anesthesia_sim.core.matrix_exponential import SquaringCount, SystemMatrix
from anesthesia_sim.core.numerical_envelope import MAXIMUM_VOLUME_L, MINIMUM_VOLUME_L
from anesthesia_sim.core.parameters import AGENT_DATA_FILENAMES
from anesthesia_sim.core.prediction import predicted_states, predicted_states_at
from anesthesia_sim.core.rounding import (
    RUNNING_TOTAL_ROUNDING,
    SMALLEST_FULL_PRECISION_MAGNITUDE,
    propagator_rounding,
    run_rounding,
)
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import (
    MAXIMUM_ALVEOLAR_VENTILATION_L_MIN,
    MAXIMUM_CARDIAC_OUTPUT_L_MIN,
    MAXIMUM_FRESH_GAS_FLOW_L_MIN,
    MAXIMUM_STEP_COUNT,
    AlveolarVentilation,
    CardiacOutput,
    CaseInstant,
    FreshGasFlow,
    StepCount,
)
from anesthesia_sim.core.uptake_system import AgentUptakeSystem

DRAWS_MULTIPLIER = int(os.environ.get("GENERATED_RUN_DRAWS_MULTIPLIER", "1"))
"""How many times its usual number of runs each test draws.

Every pass of the suite leaves it at 1. The weekly `generated-runs` job in
`.github/workflows/drift.yml` sets it to 50, so that each week draws 5 000 new
runs of up to 8 000 steps and 100 new runs of the supported length. A defect
of the kind of `PL-81Q2` was found only after 300 to 1 000 draws (`PL-GJ1W`).
"""

EXAMPLES = 100 * DRAWS_MULTIPLIER
"""How many runs of up to `MOST_ACTIONS` actions the first test draws."""

DAY_EXAMPLES = 1 + 2 * DRAWS_MULTIPLIER
"""How many runs of the supported length the second test draws, beside the two it lists.

Hypothesis first tries the simplest plan. Here that plan holds no agent, sets
every flow and the dial to zero, and so checks nothing. The count is therefore
one more than the drawn runs it is meant to give. Each run takes about 6 s on
one core, checks and replay included (measured 2026-12-07), so every pass of
the suite draws only two runs besides that plan.
"""

STEPS_IN_THE_LONGEST_RUN = int(MAXIMUM_STEP_COUNT)
"""The one-second steps of a run of the supported length, 24 h."""

MOST_ACTIONS = 4
"""The most actions in one run. Each action changes at most one setting and then steps."""

MOST_STEPS_IN_AN_ACTION = 2_000
"""The most steps one action takes in the first test.

A run then takes at most 8 000 steps. Each step is one second, so that is
8 000 s, a little over two hours. The second test covers the supported length.
"""

ACCOUNTING_RELATIVE_TOLERANCE = 1e-9
"""The agent balance must close to one part in 10**9 of the agent handled, widened by the squarings.

This is a published limit and not a rounding limit. The limit is this share
plus, for each step, what its squarings add to its rounding bound: the
`run_rounding` of its squarings less the `run_rounding` of none (`PL-TLKY`). `docs/VERIFICATION.md`
§ "Mass-balance identity" states it as the tolerance at which the model halts a
run. It is written here as a literal so that a change to the model's constant
fails this test.
"""

ACCOUNTING_ABSOLUTE_TOLERANCE_L = 1e-12
"""The agent balance also passes when it closes to within 1e-12 L of agent gas.

This is the model's second published limit. `docs/VERIFICATION.md` § "Mass-balance
identity" says that a step passes if it meets either bound, so a run that holds
little agent is judged by this one.
"""

SETTINGS = ("hold", "fresh gas flow", "alveolar ventilation", "cardiac output", "dial")
"""What one action may change. "hold" changes nothing and only steps."""


class Action(NamedTuple):
    """One setting moved to a position in its supported range, then a number of steps."""

    setting: str
    position: float
    steps: int


class Plan(NamedTuple):
    """A plan sets where one generated run opens and what is done to it.

    Each position is a share of the setting's supported range, from 0 at its
    lower edge to 1 at its upper edge. A plan for a shipped agent names it in
    `agent_id`, and the run opens with no agent in any compartment. A plan for
    any other run gives its volumes and coefficients in `corner`, and the run
    opens with every compartment at `opening_fraction`.
    """

    agent_id: str | None
    corner: Corner | None
    opening_fraction: float
    flows: tuple[float, float, float]
    dial: float
    actions: tuple[Action, ...]


_POSITIONS = st.sampled_from((0.0, 1.0)) | st.floats(0.0, 1.0)

_VOLUMES_L = st.sampled_from(VOLUMES) | st.floats(-2.0, 4.0).map(
    lambda exponent: min(max(10.0**exponent, MINIMUM_VOLUME_L), MAXIMUM_VOLUME_L)
)


@st.composite
def _interior_coefficients(draw: st.DrawFn) -> tuple[float, float]:
    """Draw a blood:gas and a tissue:blood coefficient whose product is inside the envelope too.

    Each is ten to a drawn power. The blood:gas power runs over the whole
    envelope, from -3 to 4. The tissue:gas coefficient is the blood:gas
    coefficient times the tissue:blood one. The tissue:blood power then runs
    over every value that keeps both the tissue:blood and the tissue:gas
    coefficient inside 1e-3 to 1e4. It stops 0.01 short of each end, so that
    rounding cannot take the product outside the envelope.
    """

    blood_gas_power = draw(st.floats(-3.0, 4.0))
    tissue_blood_power = draw(
        st.floats(max(-3.0, -3.0 - blood_gas_power) + 0.01, min(4.0, 4.0 - blood_gas_power) - 0.01)
    )

    return 10.0**blood_gas_power, 10.0**tissue_blood_power


_COEFFICIENTS = st.sampled_from(COEFFICIENT_CORNERS) | _interior_coefficients()

_ACTIONS = st.builds(
    Action,
    setting=st.sampled_from(SETTINGS),
    position=_POSITIONS,
    steps=st.integers(1, MOST_STEPS_IN_AN_ACTION),
)


_ACTION_LISTS = st.lists(_ACTIONS, min_size=1, max_size=MOST_ACTIONS).map(tuple)


@st.composite
def _actions_of_a_day(draw: st.DrawFn) -> tuple[Action, ...]:
    """Draw up to `MOST_ACTIONS` actions whose steps add up to the supported run length.

    The test draws where each action ends, as distinct whole seconds inside
    the run, so every action takes at least one step.
    """

    ends = sorted(
        draw(st.sets(st.integers(1, STEPS_IN_THE_LONGEST_RUN - 1), max_size=MOST_ACTIONS - 1))
    )

    return tuple(
        Action(
            setting=draw(st.sampled_from(SETTINGS)), position=draw(_POSITIONS), steps=end - start
        )
        for start, end in pairwise((0, *ends, STEPS_IN_THE_LONGEST_RUN))
    )


@st.composite
def _plans(draw: st.DrawFn, actions: st.SearchStrategy[tuple[Action, ...]] = _ACTION_LISTS) -> Plan:
    agent_id = draw(st.none() | st.sampled_from(tuple(AGENT_DATA_FILENAMES)))
    corner = None
    opening_fraction = 0.0

    if agent_id is None:
        circuit_l, alveolar_l, venous_l, tissue_l = (draw(_VOLUMES_L) for _ in range(4))
        blood_gas, tissue_blood = draw(_COEFFICIENTS)
        corner = Corner(circuit_l, alveolar_l, venous_l, tissue_l, blood_gas, tissue_blood)
        opening_fraction = draw(_POSITIONS) * CEILING

    return Plan(
        agent_id=agent_id,
        corner=corner,
        opening_fraction=opening_fraction,
        flows=(draw(_POSITIONS), draw(_POSITIONS), draw(_POSITIONS)),
        dial=draw(_POSITIONS),
        actions=draw(actions),
    )


def _largest_dial_percent(settings_now: UptakeEquationSettings) -> float:
    """Return the highest dial the run accepts.

    It is the lower of the vaporizer's maximum and the input ceiling.
    """

    return min(float(settings_now.max_delivered_concentration_percent), CEILING_DIAL_PERCENT)


def _build(plan: Plan) -> AgentUptakeSystem:
    fresh_gas = plan.flows[0] * MAXIMUM_FRESH_GAS_FLOW_L_MIN
    ventilation = plan.flows[1] * MAXIMUM_ALVEOLAR_VENTILATION_L_MIN
    cardiac_output = plan.flows[2] * MAXIMUM_CARDIAC_OUTPUT_L_MIN

    if plan.corner is not None:
        return _system(
            plan.corner,
            (fresh_gas, ventilation, cardiac_output),
            plan.opening_fraction,
            plan.dial * CEILING_DIAL_PERCENT,
        )

    assert plan.agent_id is not None
    system = AgentUptakeSystem.for_agent(plan.agent_id)
    system.set_fresh_gas_flow(FreshGasFlow(fresh_gas))
    system.set_alveolar_ventilation(AlveolarVentilation(ventilation))
    system.set_cardiac_output(CardiacOutput(cardiac_output))
    system.set_delivered_concentration_percent(
        Percent(plan.dial * _largest_dial_percent(system.equation_settings()))
    )

    return system


def _apply(system: AgentUptakeSystem, action: Action) -> None:
    if action.setting == "fresh gas flow":
        system.set_fresh_gas_flow(FreshGasFlow(action.position * MAXIMUM_FRESH_GAS_FLOW_L_MIN))
    elif action.setting == "alveolar ventilation":
        system.set_alveolar_ventilation(
            AlveolarVentilation(action.position * MAXIMUM_ALVEOLAR_VENTILATION_L_MIN)
        )
    elif action.setting == "cardiac output":
        system.set_cardiac_output(CardiacOutput(action.position * MAXIMUM_CARDIAC_OUTPUT_L_MIN))
    elif action.setting == "dial":
        system.set_delivered_concentration_percent(
            Percent(action.position * _largest_dial_percent(system.equation_settings()))
        )


def _squarings_widening(squarings: SquaringCount, steps: int) -> float:
    """Return what `steps` steps of `squarings` squarings each add to the agent balance's limit.

    It is the summed rounding bound of those steps less the summed bound of as
    many steps with no squaring, which is `PL-D88N`'s option C as the project
    owner chose it (`PL-TLKY`). It is worked out here from `run_rounding`, not
    read from the validator under test.
    """

    return run_rounding(squarings, StepCount(steps)) - run_rounding(
        SquaringCount(0), StepCount(steps)
    )


def _column_seconds(opened_s: int, last_s: int) -> tuple[CaseInstant, ...]:
    """Return the seconds after `opened_s` at which a chart draws, its axis spanning to `last_s`.

    The chart has the fewest columns any chart has
    (`CHART_COLUMN_BUDGET_PER_SERIES`), so its columns are as far apart as any
    chart draws them: 579 s on an axis of 24 h. A propagator over a longer gap
    takes more squarings, and its rounding bound doubles with each one. The
    columns are spaced by the chart's own rule (`grid_spacing_s`) and fall on a
    grid anchored to the case's zero (`drawn_seconds`). So the first gap and the
    last can be shorter than the others, and a prediction at these seconds forms
    up to three different propagators. The last second is always drawn.
    """

    spacing_s = grid_spacing_s((last_s - opened_s) / (CHART_COLUMN_BUDGET_PER_SERIES - 1))

    return tuple(
        second
        for second in drawn_seconds(opened_s, last_s, spacing_s, events_s=())
        if second > opened_s
    )


def _held_agent_l(settings_now: UptakeEquationSettings, state: tuple[float, ...]) -> float:
    """Return the agent held in the compartments, in liters of gas, from the settings and the state.

    Each gas compartment holds its volume times its fraction. The venous pool
    holds its volume times the blood:gas coefficient times its fraction. Each
    tissue holds its volume times its tissue:gas coefficient times its fraction
    (`docs/MODEL.md` § "Equations"). This is computed here and not
    read from the system under test.
    """

    blood_gas = settings_now.blood_gas_partition_coefficient

    return (
        settings_now.circuit_volume_l * state[INSPIRED_FRACTION]
        + settings_now.alveolar_volume_l * state[ALVEOLAR_FRACTION]
        + settings_now.venous_volume_l * blood_gas * state[VENOUS_FRACTION]
        + sum(
            tissue.volume_l
            * tissue.tissue_blood_partition_coefficient
            * blood_gas
            * state[FIRST_TISSUE_FRACTION + index]
            for index, tissue in enumerate(settings_now.tissues)
        )
    )


def _exact_state(matrix: SystemMatrix, state: tuple[float, ...], steps: int) -> list[Decimal]:
    """Return the state after `steps` steps of one second, from `state`, at 50 digits.

    Between two setting changes the model is a linear system with constant
    coefficients, so its exact solution is the matrix exponential applied to
    the state. The interval is the number of steps times the one-second step,
    a whole number of seconds, so the reference covers the same time as the
    stepped run.
    """

    propagator = _decimal_exponential(matrix, str(steps * SIMULATION_STEP_S))

    return [
        sum(propagator[row][column] * Decimal(state[column]) for column in range(STATE_SIZE))
        for row in range(STATE_SIZE)
    ]


class Residuals:
    """The largest difference each check has seen, as a multiple of its rounding allowance."""

    def __init__(self, *, enforce: bool) -> None:
        self.enforce = enforce
        self.worst: dict[str, float] = {}

    def record(self, check: str, difference: float, allowance: float, context: object) -> None:
        if difference == 0.0:
            ratio = 0.0
        elif allowance > 0.0:
            ratio = difference / allowance
        else:
            ratio = math.inf

        self.worst[check] = max(self.worst.get(check, 0.0), ratio)

        if self.enforce:
            assert ratio <= 1.0, (
                f"{check}: a difference of {difference!r} is {ratio:.3g} times its rounding "
                f"allowance of {allowance!r}; {context}"
            )


class _Run:
    """Keeps the stepped system and the history of one generated run as it executes."""

    def __init__(self, plan: Plan) -> None:
        self.plan = plan
        self.system = _build(plan)
        self.settings = self.system.equation_settings()
        opening = self.system.state_vector()
        self.opening_held_l = _held_agent_l(self.settings, opening)
        self.dial_fraction = float(self.settings.delivered_concentration_percent) / 100.0
        fractions = opening[:DELIVERED_AGENT_L]
        self.lowest = min(*fractions, self.dial_fraction)
        self.highest = max(*fractions, self.dial_fraction)
        # With one starting fraction at or below the dial, constant flows and a
        # dial that only rises, every compartment rises toward the dial and the
        # alveolar fraction never passes the inspired one.
        self.only_washes_in = max(fractions) <= self.dial_fraction
        self.steps = 0
        self.delivered_l: list[float] = []
        self.exhausted_l: list[float] = []
        self.matrix: SystemMatrix = build_system_matrix(self.settings)
        """The system matrix of the settings the run is under now."""
        self.stepped_rounding = 0.0
        self.squarings_widening = 0.0
        """What the squarings of the steps taken add to their summed rounding bound."""

    @property
    def elapsed_s(self) -> int:
        """The instant the run has reached, in whole seconds: the steps taken times the step."""

        return self.steps * SIMULATION_STEP_S

    def state(self) -> StateVector:
        """Return the stepped state with the running totals in its two accumulated-amount entries.

        The system's state vector (`AgentUptakeSystem.state_vector`) leaves those
        two entries at zero, because the system keeps the running totals in its
        validator. The states that a run stores carry the totals since the run
        opened, so this method returns the stepped state in the same form.
        """

        state = list(self.system.state_vector())
        accounting = self.system.agent_simulation_validation
        state[DELIVERED_AGENT_L] = accounting.delivered_agent_l
        state[EXHAUSTED_AGENT_L] = accounting.exhausted_agent_l

        return StateVector(state)

    def change(self, action: Action) -> None:
        """Apply one action's setting, and note the settings the run is now under."""

        _apply(self.system, action)
        changed = self.system.equation_settings()

        if changed == self.settings:
            return

        dial_fraction = float(changed.delivered_concentration_percent) / 100.0

        # An unchanged dial means that a flow changed. After a flow change or a
        # lowered dial, the alveolar fraction may truly pass the inspired one.
        if dial_fraction <= self.dial_fraction:
            self.only_washes_in = False

        self.settings = changed
        self.matrix = build_system_matrix(changed)
        self.dial_fraction = dial_fraction
        self.lowest = min(self.lowest, dial_fraction)
        self.highest = max(self.highest, dial_fraction)

    def step(self, steps: int) -> None:
        """Take `steps` steps, and note what their rounding adds to the run's allowances.

        Any refusal from a step fails the test, a halt on the agent balance
        included (`PL-TLKY`).
        """

        squarings = _squarings(self.matrix, SIMULATION_STEP_S)

        for _ in range(steps):
            result = self.system.advance()
            self.delivered_l.append(result.fresh_gas_exchange.delivered_agent_l)
            self.exhausted_l.append(result.fresh_gas_exchange.exhausted_agent_l)
            self.steps += 1

        self.stepped_rounding += run_rounding(squarings, StepCount(steps))
        self.squarings_widening += _squarings_widening(squarings, steps)

    def _scales(self, owed_l: float) -> tuple[float, ...]:
        """Return what each state entry's difference is measured against.

        A fraction is measured against the highest fraction the run can hold,
        and an accumulated amount against the agent the run has to account for.
        """

        scales = [max(self.highest, SMALLEST_FULL_PRECISION_MAGNITUDE)] * STATE_SIZE
        scales[DELIVERED_AGENT_L] = max(owed_l, SMALLEST_FULL_PRECISION_MAGNITUDE)
        scales[EXHAUSTED_AGENT_L] = scales[DELIVERED_AGENT_L]
        scales[UNIT_STATE] = 1.0

        return tuple(scales)

    def check(self, before: StateVector, action: Action, residuals: Residuals) -> None:
        """Check everything that must hold once `action` has run from the state `before`."""

        state = self.state()
        context = f"after {self.steps} steps of {self.plan}, at {state}"
        stepped = self.stepped_rounding

        assert all(math.isfinite(value) for value in state), context

        for fraction in state[:DELIVERED_AGENT_L]:
            assert 0.0 <= fraction <= 1.0, context
            residuals.record(
                "a fraction outside the opening state and the delivered concentrations",
                max(fraction - self.highest, self.lowest - fraction, 0.0),
                stepped * max(self.highest, SMALLEST_FULL_PRECISION_MAGNITUDE),
                context,
            )

        owed_l = self.opening_held_l + state[DELIVERED_AGENT_L]
        unaccounted_l = owed_l - state[EXHAUSTED_AGENT_L] - _held_agent_l(self.settings, state)
        residuals.record(
            "the agent balance",
            abs(unaccounted_l),
            max(
                (ACCOUNTING_RELATIVE_TOLERANCE + self.squarings_widening) * owed_l,
                ACCOUNTING_ABSOLUTE_TOLERANCE_L,
            ),
            context,
        )

        for total_l, amounts_l in (
            (state[DELIVERED_AGENT_L], self.delivered_l),
            (state[EXHAUSTED_AGENT_L], self.exhausted_l),
        ):
            exact_l = math.fsum(amounts_l)
            residuals.record(
                "a running total against the exact sum of its step amounts",
                abs(total_l - exact_l),
                RUNNING_TOTAL_ROUNDING * exact_l,
                context,
            )

        scales = self._scales(owed_l)
        exact = _exact_state(self.matrix, before, action.steps)
        over_the_action = run_rounding(
            _squarings(self.matrix, SIMULATION_STEP_S), StepCount(action.steps)
        )

        for value, reference, scale in zip(state, exact, scales, strict=True):
            residuals.record(
                "the stepped state against the 50-digit solution over the action",
                float(abs(Decimal(value) - reference)),
                over_the_action * scale,
                context,
            )

        # A prediction applies the same propagator once for each step, from
        # the same state, so it is held to the same rounding as the stepped
        # state. It is compared with the 50-digit solution and not with the
        # stepped state, so an error that both share cannot pass.
        opened_s = self.elapsed_s - action.steps * SIMULATION_STEP_S
        predicted = predicted_states(
            self.settings, before, CaseInstant(opened_s), CaseInstant(self.elapsed_s)
        )

        assert len(predicted) == action.steps + 1, context

        for value, reference, scale in zip(predicted[-1], exact, scales, strict=True):
            residuals.record(
                "the predicted state against the 50-digit solution over the action",
                float(abs(Decimal(value) - reference)),
                over_the_action * scale,
                context,
            )

        # A prediction at a chart's columns applies one propagator over each
        # gap between two columns. A longer gap's propagator takes more
        # squarings, so each gap is held to `propagator_rounding` of its own
        # squarings, and the prediction to their sum.
        columns = _column_seconds(opened_s, self.elapsed_s)
        at_columns = predicted_states_at(self.settings, before, CaseInstant(opened_s), columns)
        gaps_s = [later - earlier for earlier, later in pairwise((opened_s, *columns))]
        gap_rounding = {
            gap_s: propagator_rounding(_squarings(self.matrix, gap_s)) for gap_s in set(gaps_s)
        }
        over_the_columns = math.fsum(gap_rounding[gap_s] for gap_s in gaps_s)

        assert columns[-1] == self.elapsed_s, context

        for value, reference, scale in zip(at_columns[-1], exact, scales, strict=True):
            residuals.record(
                "the state predicted at a chart's columns against the 50-digit solution",
                float(abs(Decimal(value) - reference)),
                over_the_columns * scale,
                context,
            )

        if self.only_washes_in:
            reading = read_wash_in(state[ALVEOLAR_FRACTION], state[INSPIRED_FRACTION])

            assert reading.domain is not WashInDomain.ELIMINATION, (
                f"a run that only washes in is described as elimination; {context}"
            )


def _execute(plan: Plan, residuals: Residuals | None) -> tuple[str, ...]:
    """Run `plan`, checking after every action when `residuals` is given.

    Returns:
        The final state, each value written in hexadecimal so that two runs
        compare bit for bit.
    """

    run = _Run(plan)

    for action in plan.actions:
        run.change(action)
        before = run.state()

        run.step(action.steps)

        if residuals is not None:
            run.check(before, action, residuals)

    return tuple(value.hex() for value in run.state())


SMALLEST_CORNER = Corner(
    circuit_l=MINIMUM_VOLUME_L,
    alveolar_l=MINIMUM_VOLUME_L,
    venous_l=MINIMUM_VOLUME_L,
    tissue_l=MINIMUM_VOLUME_L,
    blood_gas=1e-3,
    tissue_blood=1.0,
)
"""Every volume at the envelope's 0.01 L floor, with the lowest blood:gas coefficient."""

STIFFEST_CORNER = SMALLEST_CORNER._replace(blood_gas=1e4, tissue_blood=1e-3)
"""Every volume at 0.01 L with a blood:gas coefficient of 1e4, where a step needs squarings."""

ONE_STEP = (Action(setting="hold", position=0.0, steps=1),)
FIFTY_STEPS = (Action(setting="hold", position=0.0, steps=50),)
A_DAY = (Action(setting="hold", position=0.0, steps=STEPS_IN_THE_LONGEST_RUN),)


# The plans below set up conditions that the drawn plans reached only after
# 300 to 1 000 draws (measured 2026-11-11, `PL-GJ1W`, when a plan also drew a
# step of 1 ms to 0.1 s). They are listed so that every pass of the suite covers
# them. What each one does at the one-second step was measured on 2026-11-21.
@example(
    # `PL-N559`: with no flow at all, the alveolar fraction reads one rounding
    # error above the inspired fraction, at the opening and after one step.
    Plan(None, SMALLEST_CORNER, 0.5 * CEILING, (0.0, 0.0, 0.0), 1.0, ONE_STEP)
)
@example(
    # `PL-9B1M`: every compartment at the input ceiling, at the corner where
    # one step with blood flow alone rounded a fraction upward.
    Plan(None, SMALLEST_CORNER, CEILING, (0.0, 0.0, 1.0), 0.0, ONE_STEP)
)
@example(
    # `PL-D88N`: the same opening at the stiffest corner. Its steps take 22
    # squarings each. The run halted on the agent balance at its third step
    # while the limit was a fixed 1e-9. With the limit widened by what the
    # squarings add (`PL-TLKY`), it takes all 50 steps, and its balance is
    # 2.5e-8 of the agent handled, against a limit of 4.7e-7 after 50 steps.
    Plan(None, STIFFEST_CORNER, CEILING, (0.0, 0.0, 1.0), 0.0, FIFTY_STEPS)
)
@example(
    # The stiffest corner holding little agent. The run does not halt, because
    # its balance is inside the absolute bound of 1e-12 L while outside the
    # relative one (found by the blind review of this test, 2026-11-11). After
    # 50 steps the balance is 2.5e-13 L out, which is 2.5e-8 of the agent held.
    # The run opens at 1e-7 of the ceiling. At 1e-6, where it opened while the
    # step was 0.1 s, a one-second step passes the absolute bound at step 21.
    Plan(None, STIFFEST_CORNER, 1e-7 * CEILING, (0.0, 0.0, 1.0), 0.0, FIFTY_STEPS)
)
@example(
    # One step that needs 5 squarings, whose state lands 3.4 leading terms from
    # the 50-digit solution. It failed while `PROPAGATOR_ROUNDING_UNITS` was a
    # measured margin of 3, with a difference 1.13 times its allowance (found by
    # the blind review of the rounding module, 2026-11-11).
    Plan(
        None,
        Corner(
            circuit_l=918.8696053890402,
            alveolar_l=1662.2739873313274,
            venous_l=0.013309137204588203,
            tissue_l=0.05379281056928648,
            blood_gas=775.1252855300395,
            tissue_blood=1.453520370492207,
        ),
        0.531887589207829,
        (0.4428973210177197, 0.42985577848716605, 1.0),
        0.4200385149876751,
        ONE_STEP,
    )
)
@settings(max_examples=EXAMPLES)
@given(_plans())
def test_a_generated_run_keeps_what_must_hold_after_every_action(plan: Plan) -> None:
    """Every check in the module docstring holds, and a replay of the plan gives the same bits.

    The expected values come from outside the stepped system: the opening state
    and the dial settings for the range each fraction must lie in, the settings
    for the agent held, an exact sum for each running total, and a 50-digit
    matrix exponential for the state. An error larger than a comparison's stated
    rounding allowance fails it. An error inside that allowance passes, so this
    test does not show that a value is right in its last digits.
    """

    _require_what_must_hold(plan)


@example(
    # The stiffest corner, at the input ceiling with blood flow alone, for the
    # supported length. Each step needs 22 squarings, so its agent balance is
    # held to the widest limit any corner reaches (`PL-TLKY`). While that limit
    # was a fixed 1e-9, this run halted on its third step (`PL-D88N`).
    Plan(None, STIFFEST_CORNER, CEILING, (0.0, 0.0, 1.0), 0.0, A_DAY)
)
@example(
    # Sevoflurane at its highest dial, with fresh gas at 0.5 L/min and
    # ventilation and cardiac output at their maximum. Its agent balance was the
    # worst of any shipped agent's over 24 h (2026-11-21, `PL-SZ6G`).
    Plan("sevoflurane", None, 0.0, (0.05, 1.0, 1.0), 1.0, A_DAY)
)
@settings(max_examples=DAY_EXAMPLES)
@given(_plans(_actions_of_a_day()))
def test_a_generated_run_of_the_supported_length_keeps_what_must_hold(plan: Plan) -> None:
    """The checks of the first test hold over 86 400 one-second steps, the longest run allowed.

    Rounding that grows with the number of steps shows only in a long run. The
    first test's runs take at most 8 000 steps, so this test takes the whole
    supported length, divided among up to four actions (`PL-GJ1W`). mutmut's
    runs leave this test out, and `[tool.mutmut]` in `pyproject.toml` says why.
    """

    _require_what_must_hold(plan)


def _require_what_must_hold(plan: Plan) -> None:
    """Run `plan` with every check enforced, then replay it and require the same bits."""

    residuals = Residuals(enforce=True)
    final = _execute(plan, residuals)

    target(
        max(residuals.worst.values(), default=0.0),
        label="the largest difference, as a multiple of its rounding allowance",
    )

    assert _execute(plan, None) == final
