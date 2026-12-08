"""An amount of agent and a change in one are each checked once, where they are built.

`core/agent_amount.py` defines both types. These tests check what each
accepts and refuses, with the whole refusal message, and that each record
which stores one refuses a value not built as its type. The shared rule for
what any checked type may be built from is tested in
`tests/unit/test_checked_number.py`.
"""

import math
import re
import sys
from dataclasses import replace

import pytest

from anesthesia_sim.core.agent_amount import (
    AgentAmount,
    AgentChange,
    require_agent_amount,
    require_agent_change,
)
from anesthesia_sim.core.agent_simulation_validation import UNCOMPENSATED, AgentSimulationValidator
from anesthesia_sim.core.alveolar import AlveolarCompartmentState
from anesthesia_sim.core.blood import VenousBloodCompartmentState
from anesthesia_sim.core.concentration import Fraction, Percent
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.numerical_envelope import CompartmentVolume
from anesthesia_sim.core.tissue import TissueGroupState
from anesthesia_sim.core.uptake_system import AgentUptakeSystem


@pytest.mark.parametrize("amount_l", [0.0, -0.0, 5e-324, 0.25, sys.float_info.max])
def test_an_amount_from_none_to_the_largest_float_is_built(amount_l: float) -> None:
    """Every nonnegative finite amount is built, and minus zero is stored as zero.

    An amount on its own has no upper bound. How much one compartment can hold
    is a relation with its capacity, which the compartment checks.
    """

    built = AgentAmount(amount_l)

    require_agent_amount("agent_amount_l", built)
    assert built == amount_l
    assert math.copysign(1.0, built) == 1.0


@pytest.mark.parametrize(
    ("amount_l", "failure"),
    [
        (-5e-324, "-5e-324 is negative"),
        (-0.25, "-0.25 is negative"),
        (math.nan, "nan is not finite"),
        (math.inf, "inf is not finite"),
    ],
)
def test_an_amount_that_is_negative_or_not_finite_is_refused(amount_l: float, failure: str) -> None:
    """A negative amount is agent that does not exist, and one that is not finite is no amount."""

    message = f"agent_amount_l must be nonnegative and finite, and {failure}"

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(message)}$"):
        AgentAmount(amount_l)


def test_an_amount_refused_under_the_name_its_caller_gives() -> None:
    """A refusal names the compartment whose amount was refused, as its caller names it."""

    message = "fat agent_amount_l must be nonnegative and finite, and -1.0 is negative"

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(message)}$"):
        AgentAmount(-1.0, name="fat agent_amount_l")


@pytest.mark.parametrize(
    "change_l", [-sys.float_info.max, -0.25, -0.0, 0.0, 5e-324, sys.float_info.max]
)
def test_a_change_of_either_sign_is_built(change_l: float) -> None:
    """A change may be agent gained or agent lost, and minus zero is stored as zero."""

    built = AgentChange(change_l)

    require_agent_change("agent_change_l", built)
    assert built == change_l
    assert math.copysign(1.0, built) == math.copysign(1.0, change_l or 0.0)


@pytest.mark.parametrize("change_l", [math.nan, math.inf, -math.inf])
def test_a_change_that_is_not_finite_is_refused(change_l: float) -> None:
    """A NaN or an infinite change would void every balance it entered."""

    message = f"agent_change_l must be finite, and {change_l!r} is not"

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(message)}$"):
        AgentChange(change_l)

    named = f"patient_agent_change_l must be finite, and {change_l!r} is not"

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(named)}$"):
        AgentChange(change_l, name="patient_agent_change_l")


@pytest.mark.parametrize(
    ("built_as", "name"), [(AgentAmount, "agent_amount_l"), (AgentChange, "agent_change_l")]
)
@pytest.mark.parametrize(
    ("value", "type_name"), [(True, "bool"), ("0.5", "str"), (None, "NoneType")]
)
def test_each_is_built_only_from_a_number(
    built_as: type, name: str, value: object, type_name: str
) -> None:
    """A bool, a string or nothing is refused as a programming error, before its value is read."""

    message = (
        f"{name} of {value!r} has type {type_name}, not int or float: build it "
        "from an int or a float, which is then checked against its range "
        "(core/checked_number.py)"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        built_as(value)


@pytest.mark.parametrize(
    ("require", "named", "type_name"),
    [
        (require_agent_amount, "fat agent_amount_l", "AgentAmount"),
        (require_agent_change, "patient_agent_change_l", "AgentChange"),
    ],
)
@pytest.mark.parametrize("value", [0.0, 0.25, -1.0, math.nan])
def test_a_value_not_built_as_its_type_is_refused_whatever_its_value(
    require: object, named: str, type_name: str, value: float
) -> None:
    """A bare `float` is refused where an amount or a change is stored, even one in range."""

    message = (
        f"{named} of {value!r} was not built as {type_name}, it is float: build it as "
        f"{type_name}(...) where it is computed, which checks it once (core/agent_amount.py)"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        require(named, value)  # type: ignore[operator]


@pytest.mark.parametrize(
    ("other", "shown_as", "building", "require", "name"),
    [
        (Fraction(0.5), "0.5", AgentAmount, require_agent_amount, "agent_amount_l"),
        (CompartmentVolume(2.5), "2.5", AgentAmount, require_agent_amount, "agent_amount_l"),
        (AgentChange(0.5), "0.5", AgentAmount, require_agent_amount, "agent_amount_l"),
        (AgentAmount(0.5), "0.5", AgentChange, require_agent_change, "agent_change_l"),
    ],
    ids=["fraction-as-amount", "volume-as-amount", "change-as-amount", "amount-as-change"],
)
def test_another_quantity_is_not_taken_as_an_amount_or_a_change(
    other: object, shown_as: str, building: type, require: object, name: str
) -> None:
    """A fraction, a volume, or the other of the two is refused by name.

    A compartment's capacity is a volume, and its amount at one atmosphere
    equals that volume in liters. So a volume handed over as an amount would
    pass any check of its number. An amount handed over as a change, or a
    change as an amount, would lose the difference between what is held and
    what moved.
    """

    message = (
        f"{name} of {shown_as} was built as {type(other).__name__}, which is not "
        f"{building.__name__}: it is another quantity, so build {building.__name__} from the "
        f"value that {name} should hold, not from this one (core/checked_number.py)"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        building(other)

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        require(name, other)  # type: ignore[operator]


@pytest.mark.parametrize(
    ("record", "named"),
    [
        (TissueGroupState, "tissue agent_amount_l"),
        (AlveolarCompartmentState, "alveolar agent_amount_l"),
        (VenousBloodCompartmentState, "venous agent_amount_l"),
    ],
)
@pytest.mark.parametrize("amount_l", [math.nan, -0.25, 0.25])
def test_a_compartment_state_refuses_an_amount_not_built_as_one(
    record: type, named: str, amount_l: float
) -> None:
    """`PL-LHCL` step (e): a compartment's state record stored any amount it was handed.

    Before the amount was a type, `TissueGroupState(agent_amount_l=nan)` was
    built, and so was a state holding a negative amount. A run restores a
    compartment from such a record, and the compartment's own write was the
    first place a bad amount was refused. Each state record now refuses
    anything not built as an `AgentAmount`, so the amount it holds was
    checked when it was built. A bare number inside the range is refused too,
    because the check is of where the value came from.
    """

    message = (
        f"{named} of {amount_l!r} was not built as AgentAmount, it is float: build it as "
        "AgentAmount(...) where it is computed, which checks it once (core/agent_amount.py)"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        record(agent_amount_l=amount_l)

    assert record(agent_amount_l=AgentAmount(0.25)).agent_amount_l == 0.25


@pytest.mark.parametrize("field", ["circuit_to_alveolar_agent_l", "patient_agent_change_l"])
def test_a_step_result_refuses_a_transfer_not_built_as_a_change(field: str) -> None:
    """Each of the two transfers a step reports is a checked change, and a bare number is refused.

    A step builds both as an `AgentChange`, so a step that reported a NaN
    transfer would be refused where the transfer is computed, rather than
    passed on to whatever reads the result.
    """

    result = AgentUptakeSystem.for_agent("sevoflurane").advance()

    assert type(result.circuit_to_alveolar_agent_l) is AgentChange
    assert type(result.patient_agent_change_l) is AgentChange

    message = (
        f"{field} of 0.0 was not built as AgentChange, it is float: build it as "
        "AgentChange(...) where it is computed, which checks it once (core/agent_amount.py)"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        replace(result, **{field: 0.0})


def test_a_step_reports_the_transfers_that_the_circuit_and_patient_balances_give() -> None:
    """Each transfer that a step reports agrees with a balance that the step does not use.

    The step recovers the ventilatory transfer from the alveolar balance, as the
    patient's uptake plus the change in alveolar agent. The circuit's balance
    gives the same transfer another way: the agent delivered, less the agent
    exhausted, less the change in the circuit's own agent. The patient's uptake
    is checked against the changes in its venous blood and each tissue group,
    summed here. The run is a minute into a 2% wash-in, so the alveoli and the
    patient already hold agent. A transfer that added an amount it should
    subtract, or the reverse, would then miss its balance by at least twice
    the patient's uptake over the step, about 0.3 mL here, far outside the
    limits below.
    """

    system = AgentUptakeSystem.for_agent("sevoflurane")
    system.set_delivered_concentration_percent(Percent(2.0))
    for _ in range(59):
        system.advance()
    before = system.advance().agent_accounting
    patient = system.patient
    circuit_before_l = system.circuit.agent_amount_l
    held_before_l = [patient.venous_blood.agent_amount_l] + [
        tissue.agent_amount_l for tissue in patient.tissues
    ]

    result = system.advance()

    after = result.agent_accounting
    exchange = result.fresh_gas_exchange
    circuit_change_l = system.circuit.agent_amount_l - circuit_before_l
    from_the_circuit_l = exchange.delivered_agent_l - exchange.exhausted_agent_l - circuit_change_l
    held_after_l = [patient.venous_blood.agent_amount_l] + [
        tissue.agent_amount_l for tissue in patient.tissues
    ]
    from_each_compartment_l = sum(
        after_l - before_l for after_l, before_l in zip(held_after_l, held_before_l, strict=True)
    )

    # Numerical limits, from the rounding of the arithmetic. The circuit's
    # balance and the alveolar balance differ by the change over the step in
    # the agent that the accounting cannot place, and each end of the step
    # reports that agent. Every amount summed here or in the accounting is at
    # most the agent handled, and fewer than 32 of those sums round, each by
    # at most one spacing at that total.
    rounding_l = 32 * math.ulp(after.initial_agent_l + after.delivered_agent_l)
    unplaced_l = abs(before.unaccounted_agent_l) + abs(after.unaccounted_agent_l)

    assert before.passes_validation
    assert after.passes_validation
    assert result.patient_agent_change_l > 0.0
    assert result.patient_agent_change_l == pytest.approx(
        from_each_compartment_l, rel=0.0, abs=rounding_l
    )
    assert result.circuit_to_alveolar_agent_l == pytest.approx(
        from_the_circuit_l, rel=0.0, abs=unplaced_l + rounding_l
    )


def test_every_amount_a_step_leaves_is_built_as_an_amount() -> None:
    """Each compartment's amount, each total and each state record's amount is an `AgentAmount`.

    The amounts are computed by multiplying a capacity by a fraction, or by
    summing other amounts, and arithmetic on a `float` subclass returns a
    plain `float`. So each is built as an `AgentAmount` where it is computed,
    and this test checks that none was left a plain number.
    """

    system = AgentUptakeSystem.for_agent("sevoflurane")
    system.set_delivered_concentration_percent(Percent(2.0))
    system.advance()
    patient = system.patient
    state = system.capture_state()

    held = {
        "circuit": system.circuit.agent_amount_l,
        "alveoli": system.alveoli.agent_amount_l,
        "venous blood": patient.venous_blood.agent_amount_l,
        "vessel-rich group": patient.vessel_rich.agent_amount_l,
        "muscle": patient.muscle.agent_amount_l,
        "fat": patient.fat.agent_amount_l,
        "patient total": patient.total_agent_amount_l,
        "stored total": system.total_stored_agent_l,
        "circuit state": state.circuit.agent_amount_l,
        "alveolar state": state.alveoli.agent_amount_l,
        "venous state": state.patient.venous_blood.agent_amount_l,
        "fat state": state.patient.fat.agent_amount_l,
    }

    assert {name: type(amount).__name__ for name, amount in held.items()} == dict.fromkeys(
        held, "AgentAmount"
    )
    assert held["fat"] > 0.0


def _accounting_records() -> dict[str, object]:
    """Return each record of the accounting that holds an amount or a change, from a real step."""

    system = AgentUptakeSystem.for_agent("sevoflurane")
    system.set_delivered_concentration_percent(Percent(2.0))
    result = system.advance()

    return {
        "exchange": result.fresh_gas_exchange,
        "check": result.agent_accounting,
        "validator state": system.agent_simulation_validator.capture_state(),
        "compensation": UNCOMPENSATED,
    }


ACCOUNTING_FIELDS = [
    ("exchange", "delivered_agent_l", "AgentAmount"),
    ("exchange", "exhausted_agent_l", "AgentAmount"),
    ("check", "initial_agent_l", "AgentAmount"),
    ("check", "delivered_agent_l", "AgentAmount"),
    ("check", "exhausted_agent_l", "AgentAmount"),
    ("check", "currently_stored_agent_l", "AgentAmount"),
    ("check", "absolute_error_l", "AgentAmount"),
    ("check", "unaccounted_agent_l", "AgentChange"),
    ("validator state", "initial_agent_l", "AgentAmount"),
    ("validator state", "delivered_agent_l", "AgentAmount"),
    ("validator state", "exhausted_agent_l", "AgentAmount"),
    ("validator state", "delivered_compensation_l", "AgentChange"),
    ("validator state", "exhausted_compensation_l", "AgentChange"),
    ("compensation", "delivered_l", "AgentChange"),
    ("compensation", "exhausted_l", "AgentChange"),
]


@pytest.mark.parametrize(("record", "field", "built_as"), ACCOUNTING_FIELDS)
@pytest.mark.parametrize("value", [math.nan, -0.25, 0.25])
def test_an_accounting_record_refuses_a_value_not_built_as_its_type(
    record: str, field: str, built_as: str, value: float
) -> None:
    """`PL-LHCL` step (e): the accounting's records stored any number they were handed.

    The fresh gas exchange, the accounting check, the validator's saved state
    and the compensation that a run stores beside each second each took a
    bare `float`. So a NaN or a negative total could be built into a record
    that the interface shows or that a branch resumes from. Each record now
    refuses a value not built as its type, so its value was checked when it
    was built. A bare number inside the range is refused too, because the
    check is of where the value came from.
    """

    message = (
        f"{field} of {value!r} was not built as {built_as}, it is float: build it as "
        f"{built_as}(...) where it is computed, which checks it once (core/agent_amount.py)"
    )

    with pytest.raises(TypeError, match=f"^{re.escape(message)}$"):
        replace(_accounting_records()[record], **{field: value})  # type: ignore[type-var]


def test_every_amount_the_accounting_holds_is_built_as_its_type() -> None:
    """Each total, term, transfer and error that a step leaves in the accounting is typed.

    Each is computed by a sum or a difference, and arithmetic on a `float`
    subclass returns a plain `float`. So each is built as its type where it is
    computed, and this test checks that none was left a plain number.
    """

    records = _accounting_records()
    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=0.03, exhausted_agent_l=0.01)
    held = {
        f"{record} {field}": (type(getattr(records[record], field)).__name__, built_as)
        for record, field, built_as in ACCOUNTING_FIELDS
    } | {
        f"validator {name}": (type(getattr(validator, name)).__name__, built_as)
        for name, built_as in [
            ("initial_agent_l", "AgentAmount"),
            ("delivered_agent_l", "AgentAmount"),
            ("exhausted_agent_l", "AgentAmount"),
            ("delivered_compensation_l", "AgentChange"),
            ("exhausted_compensation_l", "AgentChange"),
        ]
    }

    assert {name: found for name, (found, _) in held.items()} == {
        name: built_as for name, (_, built_as) in held.items()
    }
    assert records["exchange"].delivered_agent_l > 0.0  # type: ignore[attr-defined]
