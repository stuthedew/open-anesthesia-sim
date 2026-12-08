"""The volumes and partition coefficients over which core's arithmetic has been checked.

Every compartment volume and every partition coefficient in `core/` is built as
one of the two types below. Each type refuses a value outside its declared
interval, the *numerical envelope*, when it is built. So a record or function
that takes one does not check it again (`.claude/rules/core-domain.md`
§ "A quantity with a check of its own is a type, checked once").

**The envelope is not a supported range.** A supported range in
`core/supported_ranges.py` states where the model is claimed to represent a
patient. The envelope states only where the arithmetic has been checked
against a high-precision evaluation, and how accurate it was found to be. It is
set far outside every shipped value, so no real parameter set comes near its
edges. A value inside it can still describe no patient: a 10 mL lung is not a
lung. `docs/VERIFICATION.md` § "The numerical envelope" states the two claims side by
side.

**What the envelope guarantees.** The intervals are closed, and every value in
them is positive and finite. So every product or quotient of two such values is
positive and finite too, and many decades inside the range of a `float`. Think
of the intervals as the sides of a box. A product or quotient of positive
inputs takes its extreme values at the box's corners, where each input is at
one end of its interval. A volume times a coefficient lies between 1e-5 and
1e8 L, and a volume divided by a coefficient lies between 1e-6 and 1e7 L.
Before `PL-QX2G` the inputs were bounded only as positive and finite. A tissue
of 1e-300 L with a tissue:blood coefficient of 1e-30 then raised a bare
`ZeroDivisionError` in `TissueGroupEquationSettings.washin_rate_s`. A tissue of
1e307 L with a tissue:gas coefficient of 1e-307 had an ordinary capacity of
1 L and an infinite time constant. So its own closed-form step,
`TissueGroup.advance`, never moved it.

**The bounds were set by the number of squarings that the step's propagator
needs.** `core/matrix_exponential.py` scales each interval down by repeated
halving, then squares the result back up. Each squaring can double the
rounding error, so the number of squarings sets the accuracy. The fastest rate
in the system matrix sets the number of squarings. That rate is largest when a
small volume meets a large flow. In the alveolar balance, a large blood:gas
coefficient also multiplies the cardiac output. At every corner of the
envelope, with every flow at zero or at the top of its supported range, the
one-second step needs at most 22 squarings. That was measured on 2026-11-21
over 2,560 corners. At the stiffest corner, the worst entry of the step's
propagator was then 1.3e-9 from a 70-digit evaluation, as a share of the
entry, and a wash-in stepped for 24 hours was 4.8e-5 from the exact state.

The bounds were chosen on 2026-10-25, when a run took a step of 0.1 s. That
step needed at most 19 squarings, the number that the shipped parameters need
for one propagator over the 24-hour horizon (`MAXIMUM_SQUARINGS` in
`core/matrix_exponential.py`). A volume floor of 1e-3 L was refused then,
because it needed 22 squarings and left a run 4.9e-4 from the exact state
after 24 hours. The one-second step needs the same 22 squarings at the floor
of 1e-2 L, but a day holds a tenth as many steps, so the error after 24 hours
is a tenth of the refused floor's. It is twice the 2.5e-5 that the 0.1 s step
left at this corner (`PL-SZ6G`).

The matrix exponential never refuses the step. Its 22 squarings are 10 fewer
than the cap of 32, so the fastest rate could grow by a factor of 2**10 before
the step needed more. The agent balance refuses a step that needs more than 22
(`MOST_STEP_SQUARINGS`), because its limit was derived for at most that many.
A long interval can be refused. At the stiffest corner, one stretch of
unchanged settings longer than about 1,610 s needs more than 32 squarings. So
`matrix_exponential` refuses that stretch rather than return a propagator for
it. No calculation of a run spans a stretch that long. A run takes one-second
steps, and a preview past its first hour forms one propagator for each chart
column, the widest of which is 579 s. A run at the stiffest corners completes
24 hours, because the mass-balance check's limit widens by what each step's
squarings add (`PL-TLKY`). `docs/VERIFICATION.md` § "The numerical envelope"
gives the measurement against a 70-digit evaluation, and § "The mass-balance
check at the hardest corners" gives those runs.

**The tissue:blood coefficient is a partition coefficient too, and is checked
where it is formed.** It is the quotient of the tissue:gas and blood:gas
coefficients, so two coefficients inside the envelope can form one far outside
it. A tissue:gas coefficient of 1e-3 over a blood:gas coefficient of 1e4 makes a
tissue:blood coefficient of 1e-7. In a 1e-3 L tissue receiving nearly all of the
cardiac output, the wash-in rate was then 1.6e9 per second, and the 0.1 s step
that a run took at the time needed the full 32 squarings (measured 2026-10-25).
`tissue_blood_partition_coefficient` below is the one place that forms the
quotient, and it builds the result as a `PartitionCoefficient`. Each record
that holds both factors calls it when either factor is written, because the
quotient is a relation between two fields.
"""

from __future__ import annotations

from anesthesia_sim.core.checked_number import (
    CheckedQuantity,
    require_a_number,
    require_not_another_quantity,
    shown,
)
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.matrix_exponential import SquaringCount

# The smallest compartment volume, in liters, that core accepts.
#
# The measurement in the module docstring sets this lower bound. With the alveolar
# volume at this bound, a blood:gas coefficient of `MAXIMUM_PARTITION_COEFFICIENT` and
# a cardiac output of 10 L/min, the fastest rate is 1.67e5 per second. The one-second
# step then needs 22 squarings. The module docstring says why the first bound
# considered, 1e-3 L, was refused. The bound is 122 times smaller
# than the smallest shipped volume, the reference adult's venous pool of 1.222 L. A
# patient profile with smaller volumes would bring smaller flows with it, which this
# measurement does not include. A profile within a decade of this bound would need
# the measurement taken again at its own flows.
MINIMUM_VOLUME_L = 1e-2

# The largest compartment volume, in liters, that core accepts.
#
# A large volume slows the system, and no squaring count depends on it. So this
# ceiling bounds only the products and quotients. It is about 300 times above
# the largest shipped volume, the reference adult's muscle group of 33 L.
MAXIMUM_VOLUME_L = 1e4

# The smallest partition coefficient that core accepts.
#
# It applies to a blood:gas, a tissue:gas and a tissue:blood coefficient alike.
# The smallest tissue:blood coefficient makes the fastest tissue wash-in rate.
# At this floor and a 1e-2 L tissue, the one-second step needs 18 squarings, four
# fewer than the alveolar corner that sets `MINIMUM_VOLUME_L`. The floor is 420
# times below the smallest shipped coefficient, desflurane's blood:gas
# coefficient of 0.42.
MINIMUM_PARTITION_COEFFICIENT = 1e-3

# The largest partition coefficient that core accepts.
#
# A large blood:gas coefficient makes the fastest alveolar rate, which is why
# this ceiling and `MINIMUM_VOLUME_L` were chosen together. The ceiling is about
# 140 times above the largest shipped coefficient, isoflurane's fat:gas
# coefficient of 70.0.
MAXIMUM_PARTITION_COEFFICIENT = 1e4

# The most squarings that the one-second step's propagator needs inside the envelope.
#
# The module docstring gives the measurement, taken at every corner. The agent
# balance's limit widens by what each step's squarings add, and the largest
# widening a run can carry is derived from this count (`MAXIMUM_SQUARING_ALLOWANCE`
# in `core/rounding.py`). So `AgentSimulationValidator.record_step_squarings`
# refuses a step that needs more (`PL-TLKY`).
MOST_STEP_SQUARINGS = SquaringCount(22)

_ENVELOPE_SECTION = '(docs/VERIFICATION.md, "The numerical envelope")'


def _require_within_envelope(
    name: str, value: float, minimum: float, maximum: float, unit: str
) -> None:
    """Require a number inside one closed numerical envelope.

    `require_a_number` runs first, so a `bool`, a `Decimal` or a `str` is
    refused in the simulator's own words. Then a single closed-interval
    comparison refuses NaN, both infinities, zero, a negative value and a value
    outside the interval, all with one message. `_require_supported` in
    `core/supported_ranges.py` works the same way, and its docstring says why.

    Raises:
        TypeError: `value` is not an `int` or a `float`, or is a `bool`.
        SimulationConfigurationError: `value` is outside `minimum` to
            `maximum`, or is not finite.
    """

    require_a_number(name, value)

    if not minimum <= value <= maximum:
        raise SimulationConfigurationError(_outside(name, value, minimum, maximum, unit))


def _outside(name: str, value: float, minimum: float, maximum: float, unit: str) -> str:
    """Return the refusal of a value outside one envelope, which every refusal here shares."""

    return (
        f"{name} of {shown(value)} is outside the numerical envelope of {minimum:g} to "
        f"{maximum:g}{unit}, the range over which core's arithmetic has been checked "
        f"against a high-precision evaluation {_ENVELOPE_SECTION}"
    )


class CompartmentVolume(float, CheckedQuantity):
    """The volume of one modeled compartment, in liters, checked against the envelope when built.

    It holds the breathing circuit's volume, the alveolar gas volume, the venous
    pool's volume and each tissue group's volume. It compares and computes as
    the `float` it was built from. A product or quotient of it is a plain
    `float`, which carries no proof of any range.

    `name` is what an error message calls the value. Several compartments each
    hold a volume, so the caller that builds one supplies the name. `Fraction`
    takes a name in the same way (`core/concentration.py`). A pickle rebuilds
    the value under the default name, as `CheckedQuantity.__reduce__` explains.

    Raises:
        TypeError: the volume was built as another checked quantity, such as a
            partition coefficient or a flow. That is a swapped argument. Also
            raised when the volume is not an `int` or a `float`, or is a `bool`
            (`core/checked_number.py`).
        SimulationConfigurationError: the volume is outside `MINIMUM_VOLUME_L`
            to `MAXIMUM_VOLUME_L`, or is not finite.
    """

    __slots__ = ()

    def __new__(cls, volume_l: float, *, name: str = "volume_l") -> CompartmentVolume:
        require_not_another_quantity(name, volume_l, cls)
        _require_within_envelope(name, volume_l, MINIMUM_VOLUME_L, MAXIMUM_VOLUME_L, " L")

        return super().__new__(cls, volume_l)


class PartitionCoefficient(float, CheckedQuantity):
    """A dimensionless partition coefficient, checked against the envelope when built.

    It holds a blood:gas, a tissue:gas or a tissue:blood coefficient. The three
    share one envelope, because each multiplies or divides a volume or a flow in
    the same way. It compares and computes as the `float` it was built from,
    and a product or quotient of it is a plain `float`. `name` works as it does
    for `CompartmentVolume`.

    Raises:
        TypeError: the coefficient was built as another checked quantity, or is
            not an `int` or a `float`, or is a `bool`, as `CompartmentVolume`
            says.
        SimulationConfigurationError: the coefficient is outside
            `MINIMUM_PARTITION_COEFFICIENT` to `MAXIMUM_PARTITION_COEFFICIENT`,
            or is not finite.
    """

    __slots__ = ()

    def __new__(
        cls, coefficient: float, *, name: str = "partition_coefficient"
    ) -> PartitionCoefficient:
        require_not_another_quantity(name, coefficient, cls)
        _require_within_envelope(
            name, coefficient, MINIMUM_PARTITION_COEFFICIENT, MAXIMUM_PARTITION_COEFFICIENT, ""
        )

        return super().__new__(cls, coefficient)


def tissue_blood_partition_coefficient(
    tissue_gas: PartitionCoefficient, blood_gas: PartitionCoefficient, *, name: str
) -> PartitionCoefficient:
    """Return $`\\lambda_{i:b} = \\lambda_{i:g}/\\lambda_{b:g}`$, built as a `PartitionCoefficient`.

    This is the one place in `core/` that forms the quotient. `TissueGroup`
    and `AgentParameters` both call this function, so the two cannot form the
    quotient differently. The quotient of two coefficients inside the envelope
    can lie outside it, and the module docstring says why that matters. So the
    result is built as a `PartitionCoefficient`, and a quotient outside the
    envelope is refused with both factors named.

    Raises:
        TypeError: either factor was not built as a `PartitionCoefficient`.
        SimulationConfigurationError: the quotient is outside the envelope.
    """

    # A run reads this quotient three times a step (`AgentUptakeSystem.settings_key`),
    # so each refusal's name is written only when a factor is refused.
    if not isinstance(tissue_gas, PartitionCoefficient):
        require_coefficient(f"{name} tissue:gas factor", tissue_gas)

    if not isinstance(blood_gas, PartitionCoefficient):
        require_coefficient(f"{name} blood:gas factor", blood_gas)

    quotient = tissue_gas / blood_gas

    if not MINIMUM_PARTITION_COEFFICIENT <= quotient <= MAXIMUM_PARTITION_COEFFICIENT:
        refusal = _outside(
            name, quotient, MINIMUM_PARTITION_COEFFICIENT, MAXIMUM_PARTITION_COEFFICIENT, ""
        )

        raise SimulationConfigurationError(
            f"{refusal}; it is the tissue:gas coefficient of {tissue_gas!r} divided by the "
            f"blood:gas coefficient of {blood_gas!r}"
        )

    # The range check above is the only check that the `PartitionCoefficient`
    # constructor could fail here. A quotient of two floats is a plain float, so it is
    # a number and was not built as another checked quantity. Skipping those two checks
    # makes each read about five times cheaper (measured 2026-10-25). That matters
    # because a run reads the quotient three times a step.
    return float.__new__(PartitionCoefficient, quotient)


def _require_built(name: str, value: object, envelope_type: type[CheckedQuantity]) -> None:
    """Refuse a value that was not built as `envelope_type`, naming what to do instead.

    This does what `_require_built` in `core/supported_ranges.py` does, for the
    two types in this module. A value built as another checked quantity is
    named as that quantity, and the caller is not told to rebuild it.
    """

    if isinstance(value, envelope_type):
        return

    require_not_another_quantity(name, value, envelope_type)

    raise TypeError(
        f"{name} of {shown(value)} was not built as {envelope_type.__name__}, it is "
        f"{type(value).__name__}: build it as {envelope_type.__name__}(...) where it is "
        f"set, which checks it against the numerical envelope once {_ENVELOPE_SECTION}"
    )


def require_compartment_volume(name: str, volume_l: object) -> None:
    """Require a volume that was built as a `CompartmentVolume`, and so checked.

    `mypy` checks the type before the code runs. This function checks it at run
    time, for the callers that `mypy` does not check: a test, a notebook, or a
    value typed `Any`. It checks the type and not the range, which the
    constructor has already checked. It runs wherever a volume is stored. That
    is in each compartment's `__setattr__` and in
    `BreathingCircuit.set_circuit_volume`. It also runs as each of these is
    built: the two equation-settings records in `core/governing_equations.py`,
    and `ReferenceAdultParameters` and `BreathingCircuitParameters` in
    `core/parameters.py`.

    Raises:
        TypeError: `volume_l` is not a `CompartmentVolume`. A bare `float` is
            refused too, whatever its value.
    """

    _require_built(name, volume_l, CompartmentVolume)


def require_coefficient(name: str, coefficient: object) -> None:
    """Require a coefficient that was built as a `PartitionCoefficient`, and so checked.

    It is the run-time check of the type, and it runs wherever a coefficient
    is stored. `require_compartment_volume` explains both points for a volume.

    Raises:
        TypeError: `coefficient` is not a `PartitionCoefficient`. A bare
            `float` is refused too, whatever its value.
    """

    _require_built(name, coefficient, PartitionCoefficient)
