"""The closed intervals the shipped model is supported over, and the guards that enforce them.

This module declares five intervals. Four of them bound a *setting*. Three of
those settings are flows, each with its own type below: fresh gas flow
(`FreshGasFlow`), alveolar ventilation (`AlveolarVentilation`) and cardiac
output (`CardiacOutput`). Each flow is checked against its interval once, when
it is built as its type. The fourth setting, the delivered concentration, is
checked when a caller changes it.

The fifth interval bounds the *run*: the span of elapsed simulated time over
which the model is claimed to represent a patient. It is checked as each step
is taken, because a run reaches its length rather than having it set. It is
also checked where a run is *handed* a point on that span instead of reaching
it: a state built part-way through a run, or a run definition's opening or
reach, the two instants that bound it. There, a refusal means that the value
handed in is wrong. Otherwise the run length is the same kind of statement as
the four settings, and it lives here for that reason.

**The model declares the intervals it is supported over, not the interface.**
`docs/INTERFACE.md` § "Supported input ranges" is the specification, and argues
each interval. This module holds the numbers so that every path that can change
a setting meets the same guard, and no path relies on the interface's sliders
to keep the setting inside its interval. Those paths are the core, the
controller, the interface, a notebook and a test. The sliders' maxima look like
presentation choices, and they once were. Until this module existed,
`app/simulation_view.py` was the only statement of the supported range, and
`AgentUptakeSystem.set_cardiac_output(1000.0)` was accepted and simulated.

**The intervals belong to the model because they are set by physiological
applicability, not by numerical error** (`PL-X9KD`). This module once gave a
numerical reason. The operator split it shipped with had a first-order error
coefficient that grew with the flows, so far enough outside these intervals a
displayed number was wrong by a margin the interface could not show. That method
is retired. The exact propagator solves the governing equations at any flow, so
a cardiac output of 1000 L/min now gives an arithmetically correct result to a
question that physiology does not ask. The intervals are the range over which
three parts of the model are claimed to represent a patient: the lumped
three-group compartment structure, the reference adult's fixed volumes, and the
constant-coefficient partition model. Outside them the equations still solve,
but their solution represents no patient.

The reference gates are driven at the corner of the envelope that these
intervals bound, because the envelope is declared here. Driving them there is
no evidence for the envelope: the gates' trajectories are built from this
module's constants, so they would follow an interval wherever it was put.

**A value outside an interval is refused, not clamped.** A silently clamped
setting would simulate, display and chart a value that the caller did not ask
for. The breathing circuit (`BreathingCircuit`) refuses a concentration above
the vaporizer maximum for the same reason.

**The delivered concentration has two upper limits.** Its real limit is the
vaporizer's calibrated maximum. That maximum is agent-specific, so it lives on
the breathing circuit as instance state rather than as a constant here. The
second limit is `MAXIMUM_INPUT_FRACTION`, below. It is a numerical limit, not a
physiological claim.

**The coupled model's inputs stop at 0.99 of the ambient pressure** (`PL-9B1M`).
The delivered concentration must be at or below `MAXIMUM_INPUT_FRACTION`, and so
must every fraction in the state that the coupled model starts from. A fraction
of the ambient pressure is checked to lie from 0 through 1 wherever it is
built, including every fraction that a step or an evaluation computes. Rounding
in the coupled step can carry a computed fraction a little above the largest
fraction that the step started from. So a state at the very top of the range,
with every compartment at 1, could not be stepped. A step rounded one fraction
to 1.0000000000349965, the check refused it, and the run halted for a rounding
error. The path that produces displayed values computed 1.000033 from the same
state. No shipped vaporizer's maximum comes near 100% of the ambient pressure,
so no supported run needs a state that close to 1. The fix is therefore to stop
the inputs short of 1 rather than to widen the check (project owner,
2026-10-31, ratified, over a fraction check that accepts a value slightly above
1).

The model conserves agent, so with every input at or below the 0.99 ceiling, no
computed fraction exceeds it by more than the propagator's error. That error
grows with the number of times the propagator is squared
(`core/matrix_exponential.py`) and with the number of steps. The largest
excess over 86 400 one-second steps across the envelope's corners was 1.0e-4,
and `docs/VERIFICATION.md` § "The numerical envelope" reports those runs.

**Fresh gas flow has a second bound, set by the machine and held outside this
module** (`PL-8PS6`). What a *machine* can deliver differs between machines: its
flowmeters, its minimum flow, and whether it supports minimal-flow or
closed-circuit flow. So that bound is read from a validated machine profile
under `data/machines/` into the breathing circuit
(`BreathingCircuit.deliverable_fresh_gas_flow_range`), for the same reason that
the vaporizer maximum lives there. The interval below belongs to the model
alone: it is the range over which the lumped compartment structure is claimed
to represent a patient. The effective limit on fresh gas flow is the
intersection of the two intervals, and a value outside either is refused with
that interval's own message.

The two bounds are kept apart for safety. If they were merged, a second profile
whose flowmeter goes up to 15 L/min would widen the envelope past the corner at
which the reference gates were driven, without any statement in this module
changing. The result would be a number produced outside everything that was
verified, and indistinguishable on screen from one inside it. The converse fails
the same way. Take a machine with no true off position, whose minimum flow is
0.5 L/min. It would either be impossible to represent, or it would move the
model's lower bound for every other machine. The shipped
`reference_circle_system` profile declares no range at all, so the model's
interval is the only bound today. `docs/INTERFACE.md` § "Supported input ranges"
gives both bounds and what separates them.

**Each flow is a type, built only through its guard** (`PL-0YYV`, slice 1 of
`PL-51B7`). The three flow types are `float` subclasses whose constructors call
the guards below. Once a flow is built, every signature and record field that
holds it takes the type, so no other code makes the check and no entry point
has to remember it. A subclass is used for two reasons: a `NewType` is erased
at run time and proves nothing about a range, and a frozen record would put a
field access into every equation. In the arithmetic, each
flow is the number itself. Arithmetic on a flow returns a plain `float`, so a
quantity derived from a flow does not claim a range check that it never
passed. The liters per second that the equations use is an example. A tissue
group's share of the cardiac output is not one: it is built as a `BloodFlow`,
a checked type of its own (`core/blood_flow.py`).

A record whose fields take the types cannot be built holding a flow
outside its interval. When the three flows were checked by hand at each entry
point, every compartment checked them and no settings record did. A run
definition (`RunDefinition`) built from a settings record that did not check
its flows ran a cardiac output of 1000 L/min (`PL-HSFV`).

Each place that *stores* a flow first calls that flow's type check, which
refuses a bare `float` as a programming error (`require_fresh_gas_flow`,
`require_alveolar_ventilation`, `require_cardiac_output`). The check is made at
run time because `mypy` checks `src/` and not `tests/`, and it accepts a value
typed `Any`. For a compartment, the place that stores a flow is the write to its
flow field, whoever makes it. The breathing circuit, the alveolar compartment
(`AlveolarCompartment`) and the patient compartments (`PatientCompartments`)
each refuse the write in `__setattr__` before the field changes. So the
constructor, the setter and an assignment that bypasses both all meet one
check, and no snapshot can copy a flow that was never built through its guard.
Such an assignment used to be caught only by the next step (`PL-LBQY`). The
settings record for the uptake equations (`UptakeEquationSettings`) checks its
three flows as it is built. The layers that forward a flow take the type and
check nothing: `AgentUptakeSystem` and `app/controller.py`.

**The case instant and the step count are types too** (`PL-CN5S`, slice 2 of
`PL-51B7`). A case instant is a point in a run's elapsed simulated time. Its
type, `CaseInstant`, is an `int` subclass built only through its guard
(`require_supported_case_instant`), for the same reasons as the flows. It is a
whole number of seconds, because a run moves forward only by the one-second
step (`core/simulation_step.py`, `PL-SZ6G`). So it accepts an `int` and nothing
else, as the step count does. Every operation takes a
`CaseInstant` if it opens, moves, marks or branches a run, or if it reads or
stores the state of one of the run's seconds. That covers `RunDefinition`'s
opening, reach and stretches, `StoredStates`, a `Keyframe`, the marks in
`app/bookmarks.py`, and the second at which a branch is taken. The simulation
state returns its elapsed time as one (`SimulationState.elapsed_s`). The
control record's instants are `CaseInstant` too: the instant of each change
(`app/control_record.py`) and the start and end of each adjustment
(`app/control_timeline.py`, `PL-RCYZ`).

The instants at which a run is only *read* are a `CaseInstant` too:
`RunDefinition.segment_at`, `reaching_segment_at` and `reaching_stretches`
take one. The run refuses such an instant when it falls outside the run's own
opening and reach, which are both checked instants. That check relates the
instant to the run, so it belongs to the run.

The step count's type, `StepCount`, is an `int` subclass. It checks what can be
known from the count alone: that the count is whole and nonnegative. How many
steps a run may complete is `MAXIMUM_STEP_COUNT`, and the simulation state
(`SimulationState`) checks the count against it at every write.

A bare number in place of a case instant or a step count is refused at run
time in two places. One check (`require_case_instant`) refuses it where
`Keyframe`, `TimeBookmark` or `BookmarkCrossing` stores an instant, or where a
run is opened at or moved to one. The other (`require_step_count`) refuses it
where the simulation state stores its count. Code that only passes either value
on checks nothing. A value built as another checked quantity is refused as a
swapped argument. Both the constructor and the stored-value check refuse it,
through the one list of checked types in `core/checked_number.py` (`PL-979Z`).

The simulation state counts the steps a run takes, and refuses a step that
would cross the run-length bound rather than raising after crossing it. So a
run that stops at the bound ends on a completed step, at a simulated time
inside the supported span. A compartment neither counts steps nor refuses one,
because a compartment advanced alone has no run length whose end it could pass.

Two more guards check a point on the span that is handed in rather than
reached. One covers a simulation state built part-way through a run
(`require_supported_step_count`). The other covers the instants at which a run
opens, to which it is moved, and at which it is marked
(`require_supported_case_instant`). A branch meets both guards, because it is
built where its parent stood. So the two guards refuse a branch taken past the
span before anything uses it (`PL-BMY5`, `PL-73ZN`).

The guard for a state built part-way through a run uses the same maximum step
count (`MAXIMUM_STEP_COUNT`) as the guard on each step. So the count on which a
run stops at the bound is exactly the last count at which a state may be built.
Each step is one second, so that count is the run length in seconds. The guard
on case instants therefore accepts the instant at which a run stops, and
refuses the instant one step later.

Widening any interval is a safety-critical change, not a convenience. Argue
that the compartment structure still represents a patient over the wider range.
Re-run the reference gates at the new corner. Revise
`docs/INTERFACE.md` § "Supported input ranges" and `docs/VERIFICATION.md`
§ "Independent-solution test" together. Widening no longer requires
re-deriving the displayed resolution or
the supported simulation step. Both used to depend on the splitting coefficient
measured over this envelope, and neither is now derived from anything measured
over it.
"""

from __future__ import annotations

from typing import Final

from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.checked_number import (
    CheckedQuantity,
    negative_zero_as_zero,
    require_a_number,
    require_not_another_quantity,
    shown,
)
from anesthesia_sim.core.concentration import (
    Fraction,
    Percent,
    fraction_from_percent,
    percent_from_fraction,
)
from anesthesia_sim.core.exceptions import (
    SettingLimit,
    SettingOutsideRange,
    SimulationConfigurationError,
    SimulationDomainLimitError,
)
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.units import SECONDS_PER_HOUR
from anesthesia_sim.core.validation import require_positive_finite

# Fresh gas flow into the breathing circuit.
MINIMUM_FRESH_GAS_FLOW_L_MIN = 0.0
MAXIMUM_FRESH_GAS_FLOW_L_MIN = 10.0

# Alveolar (not minute) ventilation.
MINIMUM_ALVEOLAR_VENTILATION_L_MIN = 0.0
MAXIMUM_ALVEOLAR_VENTILATION_L_MIN = 12.0

# Cardiac output. Through their perfusion fractions, it also sets the blood
# flow of every tissue and of the venous compartment.
MINIMUM_CARDIAC_OUTPUT_L_MIN = 0.0
MAXIMUM_CARDIAC_OUTPUT_L_MIN = 10.0

MAXIMUM_INPUT_FRACTION = 0.99
"""The highest fraction of the ambient pressure that the coupled model starts from.

It bounds two inputs: the delivered concentration, and each fraction of the
state that the stepped system holds when it is built. The module docstring
gives the reason (`PL-9B1M`). The ceiling sits 0.01 below 1. That margin is
about 100 times the largest excess over the ceiling in runs that started at it.
The excess was measured at every corner of the numerical envelope, and the
largest was 1.0e-4, after 86 400 one-second steps (`docs/VERIFICATION.md` § "The
numerical envelope", 2026-11-21). The ceiling is above
every shipped vaporizer maximum, the highest of which is desflurane's 18%. It
is tied to the envelope rather than to one agent, so a later gas delivered at a
high fraction does not need a new ceiling.

A fraction that the model computes is not held to this ceiling, only to 0
through 1. A computed fraction may lie a rounding error above the ceiling, and
refusing it would bring back the halt that this ceiling exists to remove.
"""

# How long a run may be, as elapsed simulated time. Unlike the three intervals
# above, this one bounds the *run* rather than a setting. A run reaches it
# mid-run, so nothing refuses it at entry. Instead,
# `require_supported_run_length` below refuses the step that would cross it,
# rather than a value that a caller passed. A caller can also pass a point on
# this span: a step count, or an instant at which a run opens, to which it is
# moved, or at which it is marked. Then `require_supported_step_count`, or
# `require_supported_case_instant` through `CaseInstant`, refuses that value.
#
# **It is a validity limit. It used to be a memory limit.** The 30-day figure
# it replaces was set on 2026-08-25 to size a concentration history that no
# longer exists. That figure was then carried forward as though it described
# the model, which it did not. What bounds a run is the question that the
# three intervals above answer for the flows: how far the shipped structure
# and parameter set are claimed to represent a patient. For elapsed time, what
# this model leaves out answers that question.
#
# **The omission that limits the run is metabolism.** `docs/MODEL.md`
# § "Known limitations" records it, and `docs/VERIFICATION.md`
# § "Published wash-in and elimination validation test"
# already draws its consequence: it rejects the Yasuda papers' own multi-day
# elimination curves as a comparison. Over days, the missing metabolism is no
# longer negligible, and neither is the fat group's flow. The same document
# weighs that flow against two human sources that disagree about which way it
# is wrong: it is about twice a resting depot measurement, and at or a little
# below what fits to human washout imply. Even inside the span, the tail
# already lacks its largest measured term. That term is the fourth
# compartment that human washout needs and this model lacks, and it is the
# largest term from about the third hour of elimination.
# `docs/INTERFACE.md` § "Supported run length" records this. It limits what the late tail is
# worth, not how long a run may be.
#
# Sevoflurane is the agent that sets the limit. Between 2% and 5% of its
# absorbed dose is metabolized, against far less for isoflurane and
# desflurane. Its metabolism also starts at once rather than late: fluoride
# and HFIP appear in plasma within minutes of the start of administration.
# The review cited below gives these figures. Omitting metabolism is safe
# over a case because the same review finds that metabolism "does not
# contribute to the termination of clinical drug effect". That holds while
# ventilation and perfusion dominate the trace. It becomes progressively false
# once the only thing still moving is the slow tail, for which this model has
# no sink.
#   Kharasch ED. Biotransformation of sevoflurane. Anesth Analg
#   1995;81(6 Suppl):S27-38. PMID 7486145,
#   doi:10.1097/00000539-199512001-00005.
# It is a review, so it is tier 2 under `docs/PARAMETERS.md` § "Source hierarchy".
# It is cited for the magnitude and timing of the omission, never as the
# authority for a value. Nothing here is computed from it. The 24 hours is a
# declared envelope argued against that omission, not a number derived from a
# metabolic rate.
#
# **Why 24 hours.** There are two reasons. First, 24 hours is longer than every
# anesthetic this simulator exists to model, by a wide margin. Second, it is
# about 0.6 of sevoflurane's fat time constant of roughly 42 h. After 0.6 of a
# time constant, a first-order compartment has gone a little over two fifths of
# the way to equilibrium. So the fat compartment is still visibly loading when
# the run stops, and the run can still demonstrate a slow compartment. A cap of
# a few hours would cut off the one thing the fat trace exists to show.
#
# **The 24-hour span is not inside the measured exposure range** (`PL-MLPT`).
# The studies of plasma fluoride that the review above summarizes gave
# sevoflurane doses from 0.35 to 9.5 MAC-hours. The cap limits elapsed time, not exposure. A
# MAC-hour is conventionally counted at the end-tidal concentration, which is
# this model's alveolar fraction. A run whose alveolar fraction is held near
# 1 MAC accumulates about one MAC-hour per hour. So such a run leaves the
# measured range at about 9.5 hours, and reaches about 24 MAC-hours at the cap.
# Every agent's dial starts at that agent's 1 MAC, and the alveolar fraction
# stays below the dial during uptake, so a run left at the dial accumulates
# somewhat less. A run held at a higher setting reaches more. Once a run leaves that range, nobody
# has measured even how large the omitted metabolism is. So the 24 hours does
# not rest on that range. It rests on the argument above, that the error from
# the omission grows progressively and has no cliff.
#
# **The fat time constant sets a lower bound on the cap here, not a unit to
# multiply.** This project already declines to validate the model over many
# multiples of its slowest mode. A cap argued as "several fat time constants"
# would therefore give most of the run to the late tail, the part of the trace
# that is most nearly all error from what the model omits. The lower bound is
# a fraction of the time constant, not a whole one. The cap must be long
# enough that the fat compartment is still visibly loading when the run stops.
# A 24-hour cap meets that bound. The bound says nothing about how far above
# it a run may go.
#
# **This is a declared envelope, not a discovered cliff**, exactly as
# `docs/INTERFACE.md` § "Why a setting outside the ranges is refused" says of
# the three intervals above. Nothing breaks at hour 25, and the equations solve as
# exactly there as anywhere else. What stops at the boundary is the claim that
# the solution represents a patient. Moving the boundary is a safety-critical
# change and takes the same work as widening those intervals: argue the wider
# span against what the model omits, and revise `docs/INTERFACE.md`
# § "Supported input ranges" with it.
#
# Volatile sedation in intensive care runs for days and is a real teaching
# target, but it is exactly the regime in which this model is wrong. Reaching
# it needs a model extension, starting with metabolism, not a larger value
# here.
MAXIMUM_ELAPSED_SIMULATION_TIME_S: Final = 86_400

# How many steps a run may complete: the supported run length in whole steps.
# A step is one second, so this is the run length in seconds, and the last
# step lands on `MAXIMUM_ELAPSED_SIMULATION_TIME_S` exactly. Both guards on a
# step count below read this one constant. So a run reached by stepping and a
# state built at the same count cannot disagree about whether they are inside
# the span.
MAXIMUM_STEP_COUNT: Final = MAXIMUM_ELAPSED_SIMULATION_TIME_S // SIMULATION_STEP_S

# The shortest `TimeStep`, in seconds: the shortest step that a compartment
# stepped on its own, or the coupled model's propagator, accepts (`PL-WP52`).
# A run never takes such a step: it moves only by `SIMULATION_STEP_S`.
#
# The bound is numerical. A compartment's own step is exact at any length, so
# what a finer step costs is rounding. Each step adds its change to the value
# already stored. The finer the step, the smaller that change is beside the
# stored value, so the same rounding error is a larger share of the change.
# This was measured on 2026-10-19 over 10 000 steps of each of three
# compartments: a tissue group (time constant 480 s), the venous pool (7.8 s)
# and the breathing circuit (60 s). The change in each compartment was wrong by
# at most 3e-13 of its own size at 1 ms, 3e-11 at 1 us and 3e-5 at 1e-10 s. At
# 1e-14 s it was 4% wrong for the pool and the circuit. The tissue did not move
# at all, so its whole change was lost. The growth has no knee, so this
# constant is declared rather than derived, at the finest step at which those
# figures were taken. The propagator's own error was measured from this step
# up (`SIMULATION_STEP_S`'s comment, `PL-X9KD`), so the same floor bounds the
# interval it is formed over.
MINIMUM_TIME_STEP_S: Final = 1e-3

# Every minimum is zero. Each is named separately because each is a separate
# decision that could change on its own: raising the cardiac output minimum
# above zero would not imply raising the ventilation minimum. Zero is
# supported for all three flows because each zero is a real clinical state
# that the simulator exists to model: apnoea, circulatory arrest, and the
# fresh gas turned off. `docs/INTERFACE.md` § "Supported input ranges" argues each
# (PL-629Z).
#
# This comment used to give a different reason, which was retired with the
# operator split (`PL-X9KD`). The reason was that the splitting coefficient's
# worst case was measured on a zero-cardiac-output trajectory, so raising the
# minimum would move the bound's worst case out of its own domain. There is no
# such coefficient now. The gate trajectory with the worst measurement is now
# the ventilator start, which needs no zero-perfusion phase.


def _require_supported(name: str, value: float, minimum: float, maximum: float) -> None:
    """Require a number inside one control's closed supported interval.

    First, `require_a_number` (`core/checked_number.py`) requires the value to
    be a number. So a `bool`, a `Decimal` or a `str` is refused in the
    simulator's own words before any comparison uses it (`PL-LLMN`). Then a
    single comparison follows, rather than a finiteness guard and then a range
    guard. So every rejection carries the same message, which names the
    interval the caller has to return to, whether the value is negative, NaN,
    infinite or merely too large. The closed-interval comparison refuses NaN on
    its own, because a NaN compares false against either bound. It also
    compares an `int` beyond the float range exactly, whereas `math.isfinite`
    would raise `OverflowError` while converting it. The message prints such an
    `int` through `shown`, as the refusal of a count does.

    Raises:
        TypeError: `value` is not an `int` or a `float`, or is a `bool`.
        SettingOutsideRange: `value` is not finite, or is outside `minimum`
            to `maximum`. The error carries the value and both bounds as
            fields.
    """

    require_a_number(name, value)

    if not minimum <= value <= maximum:
        raise SettingOutsideRange(
            f"{name} of {shown(value)} is outside the supported input range of "
            f"{minimum} to {maximum} L/min, which is the domain this "
            f"compartment model is claimed to represent a patient over "
            f'(docs/INTERFACE.md, "Supported input ranges")',
            quantity=name,
            requested=value,
            lowest=minimum,
            highest=maximum,
            limit=SettingLimit.SUPPORTED_INPUT_RANGE,
        )


def require_supported_fresh_gas_flow(fresh_gas_flow_l_min: float) -> None:
    """Require a fresh gas flow inside the range the model is claimed over.

    This function checks the *model's* claim and nothing else. What the
    machine in front of the patient can actually deliver is a separate
    statement. `BreathingCircuit` stores that statement and refuses a flow
    outside it separately. So a caller that calls this guard directly is
    bounded by the model's envelope alone (`PL-8PS6`).

    Raises:
        TypeError: the flow is not an `int` or a `float`, or is a `bool`
            (`core/checked_number.py`).
        SimulationConfigurationError: the flow is not finite, or is outside
            `MINIMUM_FRESH_GAS_FLOW_L_MIN` to `MAXIMUM_FRESH_GAS_FLOW_L_MIN`.
    """

    _require_supported(
        "fresh_gas_flow_l_min",
        fresh_gas_flow_l_min,
        MINIMUM_FRESH_GAS_FLOW_L_MIN,
        MAXIMUM_FRESH_GAS_FLOW_L_MIN,
    )


def require_supported_alveolar_ventilation(alveolar_ventilation_l_min: float) -> None:
    """Require an alveolar ventilation inside the range the model is claimed over.

    Raises:
        TypeError: the ventilation is not an `int` or a `float`, or is a
            `bool`, as `require_supported_fresh_gas_flow` says.
        SimulationConfigurationError: the ventilation is not finite, or is
            outside `MINIMUM_ALVEOLAR_VENTILATION_L_MIN` to
            `MAXIMUM_ALVEOLAR_VENTILATION_L_MIN`.
    """

    _require_supported(
        "alveolar_ventilation_l_min",
        alveolar_ventilation_l_min,
        MINIMUM_ALVEOLAR_VENTILATION_L_MIN,
        MAXIMUM_ALVEOLAR_VENTILATION_L_MIN,
    )


def _above_the_input_ceiling(name: str, written: str, ceiling: str) -> SimulationConfigurationError:
    """Build the refusal that both input-ceiling checks raise, in the value's own unit."""

    return SimulationConfigurationError(
        f"{name} of {written} is above {ceiling} of the ambient pressure, the highest partial "
        "pressure the coupled model starts from. It is kept below 1 so that no partial "
        "pressure the model computes exceeds the ambient pressure, which the model fixes at "
        'one atmosphere (docs/VERIFICATION.md, "The numerical envelope")'
    )


def require_within_input_ceiling(name: str, concentration: float) -> None:
    """Refuse a concentration too close to the ambient pressure for the coupled model to start from.

    `concentration` is either the delivered concentration, as a `Percent`, or
    the fraction that a part stores, as the circuit does. That fraction is the
    agent's partial pressure as a fraction of the ambient pressure. A `Percent`
    is converted to a fraction before the comparison,
    and the message quotes it in percent, the unit of the dial. The value's
    range and type were checked where it was built, so only the ceiling is
    checked here. A compartment that stores an amount of agent is checked by
    `require_held_within_input_ceiling` instead.

    Raises:
        SimulationConfigurationError: the concentration is above
            `MAXIMUM_INPUT_FRACTION`, or the same fraction written in percent.
    """

    if isinstance(concentration, Percent):
        if fraction_from_percent(concentration) > MAXIMUM_INPUT_FRACTION:
            raise _above_the_input_ceiling(
                name,
                f"{shown(concentration)}%",
                f"{percent_from_fraction(Fraction(MAXIMUM_INPUT_FRACTION)):g}%",
            )
    elif concentration > MAXIMUM_INPUT_FRACTION:
        raise _above_the_input_ceiling(name, shown(concentration), f"{MAXIMUM_INPUT_FRACTION:g}")


def require_held_within_input_ceiling(name: str, held_l: AgentAmount, capacity_l: float) -> None:
    """Refuse a compartment that holds more agent than it would at the input ceiling.

    A compartment that stores an amount of agent derives its fraction by
    dividing that amount by its capacity, the amount it holds at a fraction of
    1. The fraction it was set to is not stored, and the division does not
    always return it. A venous pool set to 0.99 read back as
    0.9900000000000001 in the envelope sweep (`PL-9B1M`). So the amount is
    compared with the amount at the ceiling, computed as the setter computes
    an amount, capacity times fraction. A fraction set at or below the
    ceiling then always passes, because a product of floats does not decrease
    when one factor grows.

    Raises:
        SimulationConfigurationError: `held_l` is more than `capacity_l` times
            `MAXIMUM_INPUT_FRACTION`. The message quotes the fraction held.
    """

    if held_l > capacity_l * MAXIMUM_INPUT_FRACTION:
        raise _above_the_input_ceiling(
            name, shown(held_l / capacity_l), f"{MAXIMUM_INPUT_FRACTION:g}"
        )


def require_supported_cardiac_output(cardiac_output_l_min: float) -> None:
    """Require a cardiac output inside the range the model is claimed over.

    Raises:
        TypeError: the output is not an `int` or a `float`, or is a `bool`,
            as `require_supported_fresh_gas_flow` says.
        SimulationConfigurationError: the output is not finite, or is outside
            `MINIMUM_CARDIAC_OUTPUT_L_MIN` to `MAXIMUM_CARDIAC_OUTPUT_L_MIN`.
    """

    _require_supported(
        "cardiac_output_l_min",
        cardiac_output_l_min,
        MINIMUM_CARDIAC_OUTPUT_L_MIN,
        MAXIMUM_CARDIAC_OUTPUT_L_MIN,
    )


class FreshGasFlow(float, CheckedQuantity):
    """A fresh gas flow in L/min, checked against the supported range when built.

    It compares and computes as the `float` it was built from, with one
    exception. Built from minus zero, it stores zero, which is the flow it
    represents, so no readout prints a flow with a sign
    (`core/checked_number.py`). A product or quotient of it is a plain
    `float`. The liters per second that the circuit balance uses, or the
    circuit's wash-in time constant, is not a flow and is not presented as a
    checked one. The machine's own bound on this control is not checked here,
    because that bound belongs to the device and not to the model.
    `BreathingCircuit` checks it where the flow is set (`PL-8PS6`).

    Raises:
        TypeError: the flow was built as another checked quantity, such as a
            cardiac output, an instant or a step. That is a swapped argument,
            and it is refused before the range is checked. Or the flow is not
            an `int` or a `float`, or is a `bool`. Either case is a
            programming error in the caller rather than a refused setting
            (`core/checked_number.py`).
        SimulationConfigurationError: the flow is not finite, or is outside
            `MINIMUM_FRESH_GAS_FLOW_L_MIN` to `MAXIMUM_FRESH_GAS_FLOW_L_MIN`,
            the model's envelope (`docs/INTERFACE.md`, "Supported input ranges").
    """

    __slots__ = ()

    def __new__(cls, fresh_gas_flow_l_min: float) -> FreshGasFlow:
        require_not_another_quantity("fresh_gas_flow_l_min", fresh_gas_flow_l_min, cls)
        require_supported_fresh_gas_flow(fresh_gas_flow_l_min)

        return super().__new__(cls, negative_zero_as_zero(fresh_gas_flow_l_min))


class AlveolarVentilation(float, CheckedQuantity):
    """An alveolar ventilation in L/min, checked against the supported range when built.

    It compares and computes as the `float` it was built from, and it stores
    minus zero as zero. A product or quotient of it is a plain `float`.
    `FreshGasFlow` explains all three points.

    Raises:
        TypeError: the ventilation was built as another checked quantity, or
            is not an `int` or a `float`, or is a `bool`, as `FreshGasFlow`
            says.
        SimulationConfigurationError: the ventilation is not finite, or is
            outside `MINIMUM_ALVEOLAR_VENTILATION_L_MIN` to
            `MAXIMUM_ALVEOLAR_VENTILATION_L_MIN`, the model's envelope
            (`docs/INTERFACE.md`, "Supported input ranges").
    """

    __slots__ = ()

    def __new__(cls, alveolar_ventilation_l_min: float) -> AlveolarVentilation:
        require_not_another_quantity("alveolar_ventilation_l_min", alveolar_ventilation_l_min, cls)
        require_supported_alveolar_ventilation(alveolar_ventilation_l_min)

        return super().__new__(cls, negative_zero_as_zero(alveolar_ventilation_l_min))


class CardiacOutput(float, CheckedQuantity):
    """A cardiac output in L/min, checked against the supported range when built.

    It compares and computes as the `float` it was built from, and it stores
    minus zero as zero, as `FreshGasFlow` explains. Every tissue's blood flow
    is a perfusion fraction of it, built as a `BloodFlow` from a value of this
    type and a `PerfusionFraction` (`core/blood_flow.py`). The venous pool's
    blood flow is all of it, so the pool takes a value of this type. Neither
    flow has a supported-range guard of its own. None is needed: a tissue
    cannot receive more than a checked cardiac output, and
    `UptakeEquationSettings` enforces that the three tissue flows sum to it.

    Raises:
        TypeError: the output was built as another checked quantity, or is
            not an `int` or a `float`, or is a `bool`, as `FreshGasFlow` says.
        SimulationConfigurationError: the output is not finite, or is outside
            `MINIMUM_CARDIAC_OUTPUT_L_MIN` to `MAXIMUM_CARDIAC_OUTPUT_L_MIN`,
            the model's envelope (`docs/INTERFACE.md`, "Supported input ranges").
    """

    __slots__ = ()

    def __new__(cls, cardiac_output_l_min: float) -> CardiacOutput:
        require_not_another_quantity("cardiac_output_l_min", cardiac_output_l_min, cls)
        require_supported_cardiac_output(cardiac_output_l_min)

        return super().__new__(cls, negative_zero_as_zero(cardiac_output_l_min))


def _require_built(name: str, value: object, flow_type: type[CheckedQuantity]) -> None:
    """Refuse a flow that was not built as `flow_type`, naming what to do instead.

    The three flows share this one message, as they share
    `_require_supported`'s one message for their ranges. The refusal names
    the parameter, the value and its type, the type it should have been built
    as, and where the range it would then be checked against is argued.

    `require_not_another_quantity` (`core/checked_number.py`) runs before
    this refusal, as it runs first in each flow's constructor. It names a
    value built as another checked quantity as that quantity, and does not
    tell the caller to rebuild it. Such a quantity is one of the other two flows, the step, a
    count, an instant or a concentration. A fresh gas flow arriving where a
    cardiac output belongs is a swapped argument. Rebuilding it as a
    `CardiacOutput` would check and store the wrong quantity under the right
    type. Until `PL-848D`, only the other two flows were named, and a
    `StepCount` handed in as a flow was told to build the flow from it.

    The value prints through `shown`. So a bare `int` too long for `repr` is
    named by its length, rather than escaping as `ValueError` while the
    refusal is written.
    """

    if isinstance(value, flow_type):
        return

    require_not_another_quantity(name, value, flow_type)

    raise TypeError(
        f"{name} of {shown(value)} was not built as {flow_type.__name__}, it is "
        f"{type(value).__name__}: build it as {flow_type.__name__}(...) where it is set, "
        'which checks it against the supported range once (docs/INTERFACE.md, "Supported input '
        'ranges")'
    )


def require_fresh_gas_flow(fresh_gas_flow_l_min: object) -> None:
    """Require a fresh gas flow that was built as a `FreshGasFlow`, and so checked.

    This is the runtime half of the type, for the callers that `mypy` does
    not check: a test, a notebook, or a value typed `Any`. It checks the type
    and not the range, which the constructor has already checked. It runs
    where a flow is stored, rather than at each layer that forwards one, so a
    bare `float` is refused once, before anything changes. A flow is stored
    in three places. The first is every write to
    `BreathingCircuit.fresh_gas_flow_l_min`, where the circuit's
    `__setattr__` refuses a bare value before the field changes. That holds
    whether the constructor, `set_fresh_gas_flow` or an assignment that
    bypasses both makes the write (`PL-LBQY`). The second is
    `UptakeEquationSettings`, as it is built. The third is the machine
    profile read from a data file, `BreathingCircuitParameters`, as it is
    built (`PL-LHCL`).

    Raises:
        TypeError: `fresh_gas_flow_l_min` is not a `FreshGasFlow` - a bare
            `float` included, whatever its value. This is a programming error
            in the caller rather than a rejected setting, so it is not an
            `AnesthesiaSimulationError` (`core/exceptions.py`).
    """

    _require_built("fresh_gas_flow_l_min", fresh_gas_flow_l_min, FreshGasFlow)


def require_alveolar_ventilation(alveolar_ventilation_l_min: object) -> None:
    """Require an alveolar ventilation built as an `AlveolarVentilation`, and so checked.

    This is the runtime half of the type, as `require_fresh_gas_flow`
    explains. It runs where a ventilation is stored. That is every write to
    `AlveolarCompartment.alveolar_ventilation_l_min`, where the compartment's
    `__setattr__` refuses a bare value before the field changes,
    `UptakeEquationSettings`, and the patient profile read from a data file,
    `ReferenceAdultParameters` (`PL-LHCL`).

    Raises:
        TypeError: `alveolar_ventilation_l_min` is not an
            `AlveolarVentilation` - a bare `float` included, whatever its
            value.
    """

    _require_built("alveolar_ventilation_l_min", alveolar_ventilation_l_min, AlveolarVentilation)


def require_cardiac_output(cardiac_output_l_min: object) -> None:
    """Require a cardiac output that was built as a `CardiacOutput`, and so checked.

    This is the runtime half of the type, as `require_fresh_gas_flow`
    explains. It runs where a cardiac output is stored. That is every write
    to `PatientCompartments.cardiac_output_l_min`, where the patient's
    `__setattr__` refuses a bare value before the field changes,
    `UptakeEquationSettings`, and the patient profile read from a data file,
    `ReferenceAdultParameters` (`PL-LHCL`).

    Raises:
        TypeError: `cardiac_output_l_min` is not a `CardiacOutput` - a bare
            `float` included, whatever its value.
    """

    _require_built("cardiac_output_l_min", cardiac_output_l_min, CardiacOutput)


def describe_count(count: int) -> str:
    """Return a count in the form a refusal message gives it.

    The count is given in digits. Beyond the number of digits that CPython
    will print (`sys.get_int_max_str_digits`, 4,300 unless set otherwise), it
    is given as more than that many digits.

    Printing such a count raises `ValueError`. So a refusal that printed it
    escaped the simulator's own exceptions while the refusal was being
    written (`PL-5F76`). `shown` in `core/checked_number.py` is the rule for
    every refused value, including the concentrations. This function is its
    name for a count.
    """

    return shown(count)


class StepCount(int, CheckedQuantity):
    """How many steps a run has completed, checked whole and nonnegative when built.

    Whole and nonnegative is what a count can be checked for on its own. How
    many steps a run may complete is the run's limit rather than the count's,
    so `SimulationState`, which holds the run's clock, checks the count
    against it through `require_supported_step_count`.

    It compares and computes as the `int` it was built from. Arithmetic on it
    returns a plain `int`, so the count after one more step is built as a
    `StepCount` again where it is stored (`SimulationState.advance`).

    A value that is not an `int` at all is refused with a `TypeError`, as the
    flows refuse a value that is not a number (`core/checked_number.py`). A
    `float`, a `str` or a `bool` where a count belongs is a programming error
    in the caller, not a count that the simulator declined. `2.0` is whole but
    is refused with them, because a `float` handed in is a sign that something
    computed it as a time. A `bool` is an `int` to Python, and it is refused
    all the same, because `True` is not a count of steps. `PL-LLMN` moved the
    `bool` case from the configuration error below to this `TypeError`.

    Raises:
        TypeError: `step_count` is not an `int`, or is a `bool`. A value built
            as another checked quantity is named as a swapped argument, even
            where it is an `int`, as a `CaseInstant` is. Every checked type
            names such a value that way (`core/checked_number.py`, `PL-979Z`).
        SimulationConfigurationError: `step_count` is negative.
    """

    __slots__ = ()

    def __new__(cls, step_count: int) -> StepCount:
        require_not_another_quantity("step_count", step_count, cls)

        if isinstance(step_count, bool) or not isinstance(step_count, int):
            raise TypeError(
                f"step_count of {shown(step_count)} has type {type(step_count).__name__}, not "
                "int: build it from the count itself, which is then checked whole and nonnegative"
            )

        if step_count < 0:
            raise SimulationConfigurationError(
                f"step_count must be a whole, nonnegative number of steps, not {shown(step_count)}"
            )

        return super().__new__(cls, step_count)


def require_step_count(step_count: object) -> None:
    """Require a count that was built as a `StepCount`, and so checked.

    This is the runtime half of the type, for the callers that `mypy` does
    not check, as `require_fresh_gas_flow` explains. It runs where a count is
    stored, which is at every write to `SimulationState`'s count field
    (`PL-8W1W`). The state builds every count it stores as a `StepCount`
    itself. `require_not_another_quantity` (`core/checked_number.py`) runs
    before this refusal, as it runs first in the constructor. It names a value built as another
    checked quantity as that quantity, and does not tell the caller to
    rebuild it. A flow or an instant arriving where a count belongs is a
    swapped argument, and no `StepCount` built from it would correct that.

    Raises:
        TypeError: `step_count` is not a `StepCount` - a bare `int` included,
            whatever its value. This is a programming error in the caller
            rather than a rejected setting, so it is not an
            `AnesthesiaSimulationError` (`core/exceptions.py`).
    """

    if isinstance(step_count, StepCount):
        return

    require_not_another_quantity("step_count", step_count, StepCount)

    raise TypeError(
        f"step_count of {shown(step_count)} was not built as StepCount, it is "
        f"{type(step_count).__name__}: build it as StepCount(...) where the count is taken, "
        "which checks once that it is a whole, nonnegative number of steps"
    )


def require_supported_run_length(step_count: StepCount) -> None:
    """Require room for one more step inside the supported run length.

    It refuses the step that would carry the run past
    `MAXIMUM_ELAPSED_SIMULATION_TIME_S`. The run is left at the last
    simulated time at which the model is claimed to represent a patient.

    It raises `SimulationDomainLimitError` rather than
    `SimulationConfigurationError`. No value handed in is wrong, and there is
    nothing for the caller to correct, so "fix it and carry on" is not
    available: the run has to stop. For that reason the error is a
    `SimulationExecutionError` subclass, so a caller that knows only the base
    class stops the run, which is the safe default. A caller that catches
    this type specifically knows that the run stopped because the model
    declined to extrapolate, not because a step failed. `docs/INTERFACE.md`
    § "Supported run length" requires that the two cases not be presented
    alike: nothing was miscalculated here, and every displayed value comes
    from a completed step.

    Raises:
        SimulationDomainLimitError: `step_count` is `MAXIMUM_STEP_COUNT` or
            more, so the run has no supported step left to take.
    """

    if step_count >= MAXIMUM_STEP_COUNT:
        raise SimulationDomainLimitError(
            f"this run has reached {describe_count(step_count * SIMULATION_STEP_S)} s of "
            f"simulated time, "
            f"which is the supported run length of {MAXIMUM_ELAPSED_SIMULATION_TIME_S:g} s "
            f"({MAXIMUM_ELAPSED_SIMULATION_TIME_S / SECONDS_PER_HOUR:g} h); this model "
            f"leaves out metabolism and its fat flow is uncertain, so how far the slow "
            f"part of the trace can stray from a patient grows as a run goes on, and the "
            f"model is not claimed to represent a patient past this length (docs/INTERFACE.md, "
            f'"Supported run length")'
        )


def require_supported_step_count(step_count: StepCount) -> None:
    """Require `step_count` to be no more steps than the supported run length allows.

    This guard checks a run that is *handed* a position, and
    `require_supported_run_length` checks a run that is *taking* a step. The
    two differ at exactly one count, `MAXIMUM_STEP_COUNT`: a run may stand
    there but may not step from there. Both guards read that one constant. So
    a state built at the count on which a run stops at the limit is accepted,
    and the next count is not. A run reached by stepping and a run built at
    the same count therefore cannot disagree about whether they are inside
    the span. Because this guard agrees with the step's guard, a branch taken
    where its parent stopped is not refused. A step is one second, so this
    guard accepts a count exactly when `require_supported_case_instant`
    accepts that many seconds.

    It raises `SimulationConfigurationError` rather than
    `SimulationDomainLimitError`. That is the reverse of the step's guard, and
    for the reason that guard gives: here a value handed in is wrong. No
    supported run ever stood past the span, so a state built there is refused
    before a snapshot, a readout or a chart axis can present it as a
    supported run (`PL-BMY5`).

    It takes the count as a `StepCount`, which was checked as whole and
    nonnegative when it was built. So only the run length is left to check
    here.

    Raises:
        SimulationConfigurationError: `step_count` is more than
            `MAXIMUM_STEP_COUNT`.
    """

    if step_count > MAXIMUM_STEP_COUNT:
        raise SimulationConfigurationError(
            f"a run of {describe_count(step_count)} steps of {SIMULATION_STEP_S} s is past the "
            f"supported run length of {MAXIMUM_ELAPSED_SIMULATION_TIME_S:g} s "
            f"({MAXIMUM_ELAPSED_SIMULATION_TIME_S / SECONDS_PER_HOUR:g} h), which allows "
            f"at most {MAXIMUM_STEP_COUNT} steps of that size; past it this model is not "
            f'claimed to represent a patient (docs/INTERFACE.md, "Supported run length")'
        )


class TimeStep(float, CheckedQuantity):
    """A span of simulated time that one step of a closed form covers, in seconds.

    A compartment stepped on its own advances by a step of this type, and so
    does the first-order approach that each compartment's closed form computes
    (`core/exponential_approach.py`). The coupled model's propagator is formed
    over an interval of this type (`core/matrix_exponential.py`). A run takes
    only one step, `SIMULATION_STEP_S`, and builds it as this type where it
    forms the propagator.

    It is checked against two bounds when it is built. The floor is
    `MINIMUM_TIME_STEP_S`. Below it, rounding error is a growing share of the
    change in each step (`PL-WP52`), and the propagator's error was measured
    only from there up (`PL-X9KD`). The ceiling is
    `MAXIMUM_ELAPSED_SIMULATION_TIME_S`, the supported run length. One step
    cannot stand for more simulated time than the longest span over which the
    model is claimed to represent a patient. The ceiling also keeps every
    quantity computed from the step finite (`PL-YT3T`). Before the ceiling
    existed, a step of about 1e308 s made a circuit's count of elapsed time
    constants overflow to `inf`. `BreathingCircuit.advance_fresh_gas` then
    returned an exhaust of `inf` or `nan` without raising an error. Take the
    smallest circuit that the numerical envelope allows, at the largest
    supported fresh gas flow. A step at the ceiling spans about 1.4e6 of its
    time constants. That count is about 300 orders of magnitude below the
    largest `float`.

    `name` is the label that an error message gives the step. Where several
    objects can raise the error, `name` starts with the name of the object
    that owns the step, as `core/validation.py` explains for `name`. The type
    stores no name, so a copy or a pickle rebuilds the step under the default
    name. It compares and computes as the `float` it was built from. A sum or
    a quotient of it is a plain `float`.

    Raises:
        TypeError: the step was built as another checked quantity, such as a
            case instant or a flow. That is a swapped argument, and it is
            refused before the step is checked (`core/checked_number.py`). Or
            the step is not an `int` or a `float`, or is a `bool`, as
            `require_a_number` says.
        SimulationConfigurationError: the step is not positive and finite, is
            an `int` outside the range a `float` holds, is shorter than
            `MINIMUM_TIME_STEP_S`, or is longer than
            `MAXIMUM_ELAPSED_SIMULATION_TIME_S`.
    """

    __slots__ = ()

    def __new__(cls, step_s: float, *, name: str = "step_s") -> TimeStep:
        require_not_another_quantity(name, step_s, cls)
        require_positive_finite(name, step_s)

        if step_s < MINIMUM_TIME_STEP_S:
            raise SimulationConfigurationError(
                f"{name} of {step_s} s is shorter than the "
                f"smallest supported step of {MINIMUM_TIME_STEP_S} s, below which "
                "rounding is a growing share of what each step changes "
                '(docs/VERIFICATION.md, "Supported simulation step")'
            )

        if step_s > MAXIMUM_ELAPSED_SIMULATION_TIME_S:
            raise SimulationConfigurationError(
                f"{name} of {step_s} s is longer than the supported run length of "
                f"{MAXIMUM_ELAPSED_SIMULATION_TIME_S:g} s "
                f"({MAXIMUM_ELAPSED_SIMULATION_TIME_S / SECONDS_PER_HOUR:g} h), the most "
                "simulated time this model is claimed to represent a patient over, so no "
                'single step may be longer (docs/VERIFICATION.md, "Supported simulation step")'
            )

        return super().__new__(cls, step_s)


def require_time_step(name: str, step_s: object) -> None:
    """Require a step that was built as a `TimeStep`, and so checked.

    This is the runtime half of the type, as `require_fresh_gas_flow`
    explains. It runs in each compartment's `advance`, under the compartment's
    name, and where a propagator is formed over a step
    (`core/matrix_exponential.py`). The first-order approach only computes
    with a step, so it takes the type and checks nothing, and each
    compartment runs this check before it calls the approach.

    Raises:
        TypeError: `step_s` is not a `TimeStep` - a bare `float` included,
            whatever its value. This is a programming error in the caller
            rather than a rejected setting, so it is not an
            `AnesthesiaSimulationError` (`core/exceptions.py`).
    """

    if isinstance(step_s, TimeStep):
        return

    require_not_another_quantity(name, step_s, TimeStep)

    raise TypeError(
        f"{name} of {shown(step_s)} was not built as TimeStep, it is "
        f"{type(step_s).__name__}: build it as TimeStep(...) where the step is chosen, which "
        'checks it against the supported steps once (docs/VERIFICATION.md, "Supported '
        'simulation step")'
    )


def require_supported_case_instant(instant_s: int) -> None:
    """Require a whole second on the case's axis inside the supported run length.

    The case's axis is simulated time since induction, and a branch shares it
    with its parent. So this guard bounds where an instant falls, not how
    long whatever holds the instant has lasted. As `docs/INTERFACE.md`
    § "Supported run length" says, a branch spends what is left of its
    parent's span rather than a span of its own. Like every interval here,
    this one is closed at both ends. So an instant of exactly
    `MAXIMUM_ELAPSED_SIMULATION_TIME_S` is accepted, and that is where a run
    stops. The instant one step later is refused.

    Every `CaseInstant` is built through this function. So it guards each
    instant that a run is handed rather than reaches, once, where the instant
    is built. These instants are a `RunDefinition`'s opening, the reach to
    which it is moved, a marked instant, and the instant at which a branch is
    taken. A branch takes its opening from its parent. The function raises
    `SimulationConfigurationError` for the reason
    `require_supported_step_count` gives (`PL-73ZN`).

    **An instant is an `int`, and a `float` is refused whatever its value**
    (`PL-SZ6G`). A run moves only by the one-second step, so every instant it
    reaches is a whole number of seconds. `2.0` is whole but is refused with
    every other `float`, because a `float` handed in is a sign that something
    computed the instant by arithmetic that can round. `StepCount` refuses a
    `float` for the same reason. A `bool` is an `int` to Python, and it is
    refused all the same, because `True` is not an instant. An `int` too long
    to print is named by its length, through `shown`.

    Raises:
        TypeError: `instant_s` is not an `int`, or is a `bool`. This is a
            programming error in the caller rather than a refused instant.
        SimulationConfigurationError: `instant_s` is outside 0 to
            `MAXIMUM_ELAPSED_SIMULATION_TIME_S`.
    """

    if isinstance(instant_s, bool) or not isinstance(instant_s, int):
        raise TypeError(
            f"instant_s of {shown(instant_s)} has type {type(instant_s).__name__}, not int: "
            "an instant of the case is a whole number of seconds, because a run moves only "
            f"by the {SIMULATION_STEP_S} s step (core/simulation_step.py)"
        )

    if not 0 <= instant_s <= MAXIMUM_ELAPSED_SIMULATION_TIME_S:
        raise SimulationConfigurationError(
            f"a case instant of {shown(instant_s)} s is outside the supported run length of "
            f"0 to {MAXIMUM_ELAPSED_SIMULATION_TIME_S:g} s "
            f"({MAXIMUM_ELAPSED_SIMULATION_TIME_S / SECONDS_PER_HOUR:g} h), the span this "
            f'model is claimed to represent a patient over (docs/INTERFACE.md, "Supported run '
            f'length")'
        )


class CaseInstant(int, CheckedQuantity):
    """An instant of the case in whole seconds, checked against the supported run length when built.

    The instant is simulated time since induction. A branch shares that axis
    with its parent, so one number means the same instant on every run of a
    case. It compares and computes as the `int` it was built from. A sum or
    a difference of it is a plain `int`. So the instant one step later, or
    the width of a window, does not claim a range check that it never passed.
    It is built as a `CaseInstant` again where something stores it as an instant
    (`SimulationState.elapsed_s`).

    It is built from an `int` and nothing else, never from a value built as
    another checked quantity (`core/checked_number.py`, `PL-979Z`).

    Raises:
        TypeError: the instant was built as another checked quantity, such as
            a count of steps or a flow. That is a swapped argument,
            and it is refused before the run length is checked
            (`core/checked_number.py`). Or the instant is not an `int`, or is
            a `bool`, as `require_supported_case_instant` states.
        SimulationConfigurationError: the instant is outside 0 to
            `MAXIMUM_ELAPSED_SIMULATION_TIME_S`, as
            `require_supported_case_instant` states.
    """

    __slots__ = ()

    def __new__(cls, instant_s: int) -> CaseInstant:
        require_not_another_quantity("instant_s", instant_s, cls)
        require_supported_case_instant(instant_s)

        return super().__new__(cls, instant_s)


def require_case_instant(name: str, instant_s: object) -> None:
    """Require an instant that was built as a `CaseInstant`, and so checked.

    This is the runtime half of the type, for the callers that `mypy` does
    not check, as `require_fresh_gas_flow` explains. It runs where an instant
    is stored, in `Keyframe`, `TimeBookmark` and `BookmarkCrossing`. It also
    runs where a run is opened at or moved to an instant: in `RunDefinition`,
    when it is built or advanced, and in the branch that
    `SimulationController.resumed_at` takes. A function that only compares an
    instant, or forwards one, takes the type and checks nothing.

    `require_not_another_quantity` (`core/checked_number.py`) runs before
    this refusal, as it runs first in the constructor. It names a value built
    as another checked quantity as that quantity, and does not tell the
    caller to rebuild it. A count of 600 steps arriving where an instant belongs is a swapped
    argument, and a `CaseInstant` built from it would hold an instant of
    600 s.

    Args:
        name: The name of the parameter through which the instant was handed
            in, for the message. Whether an instant is an opening, a reach, a
            mark or a fork depends on where it is handed in, not on its type,
            so the caller supplies the name.
        instant_s: The value that was handed in.

    Raises:
        TypeError: `instant_s` is not a `CaseInstant` - a bare `int`
            included, whatever its value. This is a programming error in the
            caller rather than a rejected setting, so it is not an
            `AnesthesiaSimulationError` (`core/exceptions.py`).
    """

    if isinstance(instant_s, CaseInstant):
        return

    require_not_another_quantity(name, instant_s, CaseInstant)

    raise TypeError(
        f"{name} of {shown(instant_s)} was not built as CaseInstant, it is "
        f"{type(instant_s).__name__}: "
        "build it as CaseInstant(...) where the instant is chosen, which checks it against "
        'the supported run length once (docs/INTERFACE.md, "Supported run length")'
    )
