"""Shared numeric-range guards for the field writes and setters of every core compartment.

The guards reject invalid state at the same boundary everywhere, rather than
trusting it or coercing it silently. One guard checks a relation between two
values rather than a property of one value. It lives here for the same reason,
so that every record that holds the pair refuses it with the same message:
`require_within_vaporizer_maximum` keeps a dial at or below its vaporizer's
maximum (`PL-BBMG`). The guards that keep an agent amount within its
compartment's capacity are in `core/agent_capacity.py`, beside the type of the
capacity. The type of the amount is built on the sign-and-finiteness guards
here (`core/agent_amount.py`, `PL-LHCL`).

A concentration's own range is not checked here. Until `PL-4R3W`, guards in this
module checked that a fraction lay from 0 to 1 and a percent from 0 to 100, at
each of the twelve places where such a value entered. `PL-4R3W` made `Fraction`
and `Percent` types that can be built only through those checks
(`core/concentration.py`). What is left here is the check of sign and
finiteness that every other quantity shares, and the three relations above.

Every guard raises `SimulationConfigurationError` for a value it refuses, because
the value was rejected before it changed anything. A refusal partway through a step
means something different. It means the numerics broke down, not that the caller
passed a bad value. `AgentUptakeSystem.advance()` turns such a refusal into
`SimulationNumericalError`, because it is the only frame that knows a step was in
progress. It is also the only frame that can undo the step, and it does. The
refusal comes after earlier compartments have already been written, so `advance()`
rolls the step back before it raises the numerical error. Since `PL-4R3W`, that
refusal comes from a computed fraction that is refused when it is built as a
`Fraction`. The `Fraction` constructor raises the same exception for the same
reason. See `core/exceptions.py` for why the hierarchy is kept separate from
`ValueError`.

A value that is not a number at all, such as a `bool`, a `Decimal` or a string, is
refused before any of these checks. `require_a_number` raises a `TypeError` for it
(`core/checked_number.py`, `PL-3800`). Such a value is a programming error in the
caller rather than a refused value, so the error is not an
`AnesthesiaSimulationError`. `require_within_vaporizer_maximum` takes two
`Percent`s, and `require_a_number` already checked each of them when it was built.

**The `name` argument must say which value was refused.** Each guard raises a
message of the form `f"{name} ..."`, and nothing else in it identifies the
value. So `name` is all that a user is told about *which* value was refused.
That user may see a banner rather than a traceback.
`AgentUptakeSystem.advance()` wraps a refused step into the halted-run notice.
A dial's setting refused against the vaporizer maximum is the exception. It
raises a `SettingOutsideRange`, and the banner names the dial by its label from
that error's fields (`app/dashboard_frame.py`, `PL-8QFW`).
A bare parameter name identifies the value only where just one object can
raise that message. Where several objects can, the caller puts the owner's
name in front. It uses the instance's own `name` where the instance has one,
as in `f"{self.name} volume_l"`. `governing_equations.py`'s
`TissueGroupEquationSettings` does this for its volume and flow. Where the
instance has no `name`, the caller uses the compartment's domain word, as in
`"alveolar ..."` and `"venous ..."`. `PL-SPN6` records what the bare name
cost. After `PL-9SH6`, the alveolar compartment, the venous pool and all three
tissue groups raised the same message for a refused fraction. So when a
resumed run was refused, the message could not say which of the five had
refused it. The caller builds the prefix at the call site, rather than passing
it to a separate parameter here. Then the line that raises the error shows the
whole sentence that a user will see. `Fraction`'s `name` follows the same
convention where a fraction is built (`core/concentration.py`).
"""

import sys
from math import isfinite, isnan

from anesthesia_sim.core.checked_number import require_a_number, shown
from anesthesia_sim.core.concentration import Percent
from anesthesia_sim.core.exceptions import (
    SettingLimit,
    SettingOutsideRange,
    SimulationConfigurationError,
)


def require_positive_finite(name: str, value: float) -> None:
    """Require a finite numeric value greater than zero.

    The guard makes three checks in order. First, `require_a_number`
    (`core/checked_number.py`) requires the value to be a number, as every
    checked type requires of the value it is built from. Before `PL-3800`,
    Python treated `True` as 1, so `BreathingCircuit(circuit_volume_l=True)`
    held a 1 L circuit. A `Decimal` entered the arithmetic unconverted, and a
    `str` was refused in `math.isfinite`'s words, which named neither the
    field nor its constraint. Second, `_require_within_the_float_range`
    refuses by name an `int` too large for a `float`, where `isfinite` used
    to raise `OverflowError` while converting it. Third, the guard checks
    that the value is finite and greater than zero.

    Raises:
        TypeError: `value` is not an `int` or a `float`, or is a `bool`. A
            programming error in the caller rather than a refused setting, as
            `require_a_number` says.
        SimulationConfigurationError: `value` is an `int` outside the range a
            `float` holds, or is zero, negative, a NaN or an infinity. The
            message names the value. It also says whether the value is not
            finite or not greater than zero, because the two need different
            fixes (`PL-T137`).
    """

    require_a_number(name, value)
    _require_within_the_float_range(name, value)

    if not isfinite(value):
        raise SimulationConfigurationError(
            f"{name} must be positive and finite, and {shown(value)} is not finite"
        )

    if value <= 0.0:
        raise SimulationConfigurationError(
            f"{name} must be positive and finite, and {shown(value)} is not greater than zero"
        )


def require_positive_or_infinite(name: str, value: float) -> None:
    """Require a numeric value greater than zero, admitting positive infinity.

    This guard makes the same three checks as `require_positive_finite`, for
    the same reasons, except that it admits `inf`. It is for a time constant,
    which is `inf` where nothing flows (`TimeConstant` in
    `core/exponential_approach.py`).

    Raises:
        TypeError: `value` is not an `int` or a `float`, or is a `bool`, as
            `require_a_number` says.
        SimulationConfigurationError: `value` is an `int` outside the range a
            `float` holds, or is zero, negative, minus infinity or a NaN. The
            message names the value. It also says whether the value is not a
            number or not greater than zero.
    """

    require_a_number(name, value)
    _require_within_the_float_range(name, value)

    if isnan(value):
        raise SimulationConfigurationError(
            f"{name} must be greater than zero, and {shown(value)} is not a number"
        )

    if value <= 0.0:
        raise SimulationConfigurationError(
            f"{name} must be greater than zero, and {shown(value)} is not"
        )


def require_nonnegative_finite(name: str, value: float) -> None:
    """Require a finite numeric value greater than or equal to zero.

    This guard makes the same three checks as `require_positive_finite`, for
    the same reasons. It requires a number, refuses by name an `int` too
    large for a `float`, and then checks the value itself. It accepts zero,
    because zero is a supported value here: the fresh gas turned off, or no
    agent yet. It accepts minus zero too, which equals zero.

    Raises:
        TypeError: `value` is not an `int` or a `float`, or is a `bool`, as
            `require_a_number` says.
        SimulationConfigurationError: `value` is an `int` outside the range a
            `float` holds, or is negative, a NaN or an infinity. The message
            names the value. It also says whether the value is not finite or
            negative (`PL-T137`).
    """

    require_a_number(name, value)
    _require_within_the_float_range(name, value)

    if not isfinite(value):
        raise SimulationConfigurationError(
            f"{name} must be nonnegative and finite, and {shown(value)} is not finite"
        )

    if value < 0.0:
        raise SimulationConfigurationError(
            f"{name} must be nonnegative and finite, and {shown(value)} is negative"
        )


def require_finite(name: str, value: float) -> None:
    """Require a finite numeric value of either sign.

    This guard makes the first two checks of `require_nonnegative_finite`, for
    the same reasons, and then refuses only a NaN or an infinity. It is for a
    value that may be negative, such as a change in an amount of agent
    (`AgentChange` in `core/agent_amount.py`).

    Raises:
        TypeError: `value` is not an `int` or a `float`, or is a `bool`, as
            `require_a_number` says.
        SimulationConfigurationError: `value` is an `int` outside the range a
            `float` holds, or is a NaN or an infinity. The message names the
            value.
    """

    require_a_number(name, value)
    _require_within_the_float_range(name, value)

    if not isfinite(value):
        raise SimulationConfigurationError(f"{name} must be finite, and {shown(value)} is not")


def _require_within_the_float_range(name: str, value: float) -> None:
    """Refuse an `int` outside the closed range that a `float` can hold, and name it.

    `math.isfinite` converts an `int` to a `float` before it returns, and
    raises `OverflowError` for an `int` it cannot convert. So an `int` beyond
    the float range used to escape both guards above as Python's own
    exception, which named neither the field nor the bound.
    A step of `10**400` s was refused that way rather than as a step
    (`PL-3800`, which folded in the step half of `PL-21V4`). The other guards
    in `core/` have a supported range to refuse such an `int` against
    (`core/supported_ranges.py`). These two guards check only the sign, so
    their bound is the `float`'s own: `sys.float_info.max` on either side of
    zero.

    Python compares an `int` with a `float` exactly, so the interval test here
    converts nothing. A `float` is either inside the interval or is an
    infinity or a NaN, which the calling guard's own finiteness test refuses.
    So this function lets every `float` through without examining it. An
    `int` at or inside the bound passes, as it always did. A few `int`s just
    above the bound would round down to it as a `float`. `isfinite` admitted
    them, but they are refused here with the rest, because they are `int`s
    beyond the largest float. The rule is the closed interval, with no
    rounding in it.
    """

    if isinstance(value, int) and not -sys.float_info.max <= value <= sys.float_info.max:
        raise SimulationConfigurationError(
            f"{name} of {shown(value)} is outside the range a float holds, "
            f"-{sys.float_info.max!r} to {sys.float_info.max!r}"
        )


def require_within_vaporizer_maximum(
    name: str,
    delivered_concentration_percent: Percent,
    max_delivered_concentration_percent: Percent,
    *,
    maximum_written: bool = False,
) -> None:
    """Require a vaporizer dial at or below the maximum the vaporizer in use delivers.

    This guard checks a relation between two values rather than a property of one
    number. Whether a dial setting can be delivered depends on a maximum, and that
    maximum belongs to the agent's vaporizer rather than to the model. So no type can
    carry the bound in the way `core/supported_ranges.py` carries the model's own
    bounds. The bound is checked where a record holds the dial and the maximum side by
    side. Two records hold both: `BreathingCircuit`, which owns the dial, and
    `UptakeEquationSettings`, from which a run is built. Both call this function, so
    both refuse with the same sentence and the relation is written once (`PL-BBMG`).

    Rejecting rather than clamping is deliberate. A silently clamped dial
    position would simulate, display and chart a concentration the caller did
    not ask for. That is the plausible but wrong clinical value that
    `CLAUDE.md` forbids. Zero is always allowed, because it is the vaporizer
    turned off, which is how washout begins. The maximum itself is also
    allowed.

    Both arguments are `Percent`s. The `Percent` constructor is what refuses a `nan`,
    because no comparison refuses it. Callers check that each argument was built as a
    `Percent` (`require_percent`, `core/concentration.py`) before they call this
    function. This function compares the two values and checks nothing else.

    The refusal is worded for whichever value was written, and `name` is that value's
    name. Pass `maximum_written=True` when the value written was the maximum. Then a
    maximum lowered below the dial is refused as the maximum, not as a dial that nobody
    moved (`PL-XVCV`). A record that holds both values and checks them together, as
    `UptakeEquationSettings` does, leaves `maximum_written` as `False`. Its refusal is
    then worded for the dial.

    Raises:
        SimulationConfigurationError: the maximum written is below the dial.
        SettingOutsideRange: the dial is above the maximum. The message quotes
            both values in percent, the unit the dial shows, and the error
            carries them as fields.
    """

    if delivered_concentration_percent <= max_delivered_concentration_percent:
        return

    if maximum_written:
        raise SimulationConfigurationError(
            f"{name} of {max_delivered_concentration_percent:g}% is below the "
            f"{delivered_concentration_percent:g}% the dial is set to, and a vaporizer maximum "
            "must be at or above its dial"
        )

    raise SettingOutsideRange(
        f"{name} exceeds the vaporizer maximum "
        f"({delivered_concentration_percent:g}% requested, "
        f"{max_delivered_concentration_percent:g}% maximum)",
        quantity=name,
        requested=delivered_concentration_percent,
        lowest=0.0,
        highest=max_delivered_concentration_percent,
        limit=SettingLimit.VAPORIZER_MAXIMUM,
    )
