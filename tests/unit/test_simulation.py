import copy
import pickle
import re
from collections.abc import Callable
from dataclasses import replace

import pytest

from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.agent_simulation_validation import UNCOMPENSATED, TotalsCompensation
from anesthesia_sim.core.concentration import Percent
from anesthesia_sim.core.exceptions import (
    SimulationConfigurationError,
    SimulationDomainLimitError,
    SimulationExecutionError,
)
from anesthesia_sim.core.numerical_envelope import CompartmentVolume
from anesthesia_sim.core.rounding import SquaringAllowance
from anesthesia_sim.core.simulation import SimulationState
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.stored_states import StoredStates
from anesthesia_sim.core.supported_ranges import (
    MAXIMUM_ELAPSED_SIMULATION_TIME_S,
    MAXIMUM_STEP_COUNT,
    AlveolarVentilation,
    CardiacOutput,
    CaseInstant,
    FreshGasFlow,
    StepCount,
)
from anesthesia_sim.core.uptake_system import AgentUptakeSystem


def _advance_for(state: SimulationState, duration_s: int) -> None:
    """Advance the state by `duration_s`, a whole number of seconds, one step at a time.

    A simulated time is reached by taking the run's one step, not by asking
    for one large step. `SIMULATION_STEP_S` is the interval over which the
    settings are held constant. A caller that wants 10 s of simulated time
    takes 10 steps rather than one.
    """

    for _ in range(duration_s // SIMULATION_STEP_S):
        state.advance()


def test_advance_updates_time_and_complete_uptake_system() -> None:
    state = SimulationState()

    _advance_for(state, duration_s=3)

    assert state.elapsed_s == 3
    assert state.uptake_system.circuit.inspired_partial_pressure_fraction > 0.0
    assert state.uptake_system.alveoli.partial_pressure_fraction > 0.0
    assert state.uptake_system.patient.total_agent_amount_l > 0.0
    assert state.uptake_system.agent_simulation_validation.passes_validation


def test_reset_preserves_settings_and_clears_dynamic_state() -> None:
    system = AgentUptakeSystem.default()
    system.circuit.set_circuit_volume(CompartmentVolume(5.0))
    system.set_fresh_gas_flow(FreshGasFlow(3.0))
    system.set_delivered_concentration_percent(Percent(6.0))
    system.set_alveolar_ventilation(AlveolarVentilation(5.5))
    system.set_cardiac_output(CardiacOutput(6.0))

    state = SimulationState(uptake_system=system)
    _advance_for(state, duration_s=10)

    state.reset()

    assert state.elapsed_s == 0
    assert state.uptake_system.circuit.inspired_partial_pressure_fraction == 0.0
    assert state.uptake_system.alveoli.partial_pressure_fraction == 0.0
    assert state.uptake_system.patient.total_agent_amount_l == 0.0

    assert state.uptake_system.circuit.circuit_volume_l == 5.0
    assert state.uptake_system.circuit.fresh_gas_flow_l_min == 3.0
    assert state.uptake_system.circuit.delivered_concentration_percent == 6.0
    assert state.uptake_system.alveoli.alveolar_ventilation_l_min == 5.5
    assert state.uptake_system.patient.cardiac_output_l_min == 6.0


def test_a_run_cannot_be_asked_for_a_step_of_another_length() -> None:
    """`advance` takes no step, and a state has no step to write, so every step is one second.

    Until `PL-SZ6G` a caller chose the step, and the state refused a step
    outside the supported range and a second step of a different length. Now
    a caller cannot hand in a step at all. Elapsed time must not move for a
    step that was never simulated. `SimulationState` is the class that owns
    simulated time. So without the refusal, a caller that caught and ignored
    the exception and then read `elapsed_s` would be told that the run had
    advanced by a step for which nothing was calculated.
    """

    state = SimulationState()
    state.advance()
    stored_before = state.uptake_system.capture_state()

    with pytest.raises(TypeError, match="advance"):
        state.advance(0.5)  # type: ignore[call-arg]

    with pytest.raises(AttributeError, match="simulation_step_s"):
        state.simulation_step_s = 0.5  # type: ignore[attr-defined]

    assert state.step_count == 1
    assert state.elapsed_s == 1
    assert state.uptake_system.capture_state() == stored_before


def test_elapsed_time_is_the_count_of_steps_in_whole_seconds() -> None:
    """Simulated time is the number of steps taken, and each step is one second.

    Ten steps are 10 s, as a whole number. Before `PL-VM40`, this class added
    the step to a running total at each step. The step was then 0.1 s, and ten
    of those additions reach 0.9999999999999999, not 1.0. Such a total depends
    on the order and number of the additions, not on how far the run has gone.
    The gap was nanoseconds, and nothing displayed could show it. What it cost
    was the element-wise comparison of one run against another, which a
    replayed or forked run depends on. The expected time here is the count of
    steps that the test itself takes.
    """

    state = SimulationState()

    for _ in range(10):
        state.advance()

    assert state.step_count == 10
    assert state.elapsed_s == 10
    assert isinstance(state.elapsed_s, int)


def test_a_state_built_part_way_through_a_run_reads_its_count_as_seconds() -> None:
    """A state built at a count of 600 steps stands at 600 s, which is ten minutes.

    The state is constructed at the count rather than stepped 600 times,
    because the claim is about the clock and not about the model. Until
    `PL-SZ6G` such a state also had to say what step it took, and its time
    was the count times that step, a rounded product. It now needs only the
    count.
    """

    state = SimulationState(step_count=StepCount(600))

    assert state.elapsed_s == 600
    assert type(state.elapsed_s) is CaseInstant


def test_reset_returns_the_clock_to_zero_and_the_run_can_be_stepped_again() -> None:
    state = SimulationState()
    state.advance()

    state.reset()

    assert state.step_count == 0
    assert state.elapsed_s == 0

    state.advance()

    assert state.elapsed_s == 1


def test_a_reset_run_matches_a_fresh_run() -> None:
    """A reset run must reach the same state as a fresh run that takes the same steps.

    `reset()` clears the compartments but leaves the uptake system's cached
    propagator in place. So the reset run takes its steps with the propagator
    that it built before the reset, and the fresh run builds its own.

    The expected state is a fresh run, which was never reset. Both runs start
    from empty compartments with the same settings and take the same steps,
    so they must agree exactly.
    """

    reset_run = SimulationState()

    for _ in range(10):
        reset_run.advance()

    reset_run.reset()
    fresh_run = SimulationState()

    for _ in range(20):
        reset_run.advance()
        fresh_run.advance()

    assert reset_run.elapsed_s == fresh_run.elapsed_s == 20
    assert reset_run.uptake_system.capture_state() == fresh_run.uptake_system.capture_state()


def test_a_count_that_is_not_whole_and_nonnegative_cannot_be_built() -> None:
    """A bad count is refused when it is built, before any state holds it (`PL-CN5S`).

    A count below zero would be a time before the run began, so it is
    refused as an invalid setting is. A count that is not whole lands on a
    time that no sequence of steps reaches. `True` is an `int` to Python but
    is not a count of anything. Since `PL-LLMN`, both of these are refused as
    the programming errors they are. They raise a `TypeError` whose wording
    `tests/unit/test_supported_ranges.py` pins.
    """

    with pytest.raises(SimulationConfigurationError, match="whole, nonnegative number of steps"):
        StepCount(-1)

    for not_a_count in (2.5, True):
        with pytest.raises(TypeError, match="not int"):
            StepCount(not_a_count)  # type: ignore[arg-type]


@pytest.mark.parametrize("step_count", [0, 10, -1])
def test_a_state_refuses_a_count_not_built_as_a_step_count(step_count: int) -> None:
    """A plain integer is refused whatever its value, because nothing has checked it (`PL-CN5S`)."""

    with pytest.raises(TypeError, match="step_count of .* was not built as StepCount"):
        SimulationState(step_count=step_count)  # type: ignore[arg-type]


def test_a_state_keeps_the_checked_types_through_every_move() -> None:
    """`advance` and `reset` store a `StepCount`, and `elapsed_s` is a `CaseInstant`.

    Arithmetic on either type returns a plain number. A count one step on,
    or the product that gives the clock, therefore carries no proof of a
    check until the state builds it as the type again. A run that stored the
    plain number would hand an unchecked value to every reader of the state
    (`PL-CN5S`).
    """

    state = SimulationState()

    assert type(state.elapsed_s) is CaseInstant

    state.advance()

    assert type(state.step_count) is StepCount
    assert type(state.elapsed_s) is CaseInstant

    state.reset()

    assert type(state.step_count) is StepCount
    assert type(state.elapsed_s) is CaseInstant


# --- The supported run length (PL-Y5WR) -------------------------------------
#
# `core/supported_ranges.py` owns the number and the refusal. These tests
# check that the limit is enforced *here*, the only place where a run length
# exists. They start at the boundary rather than running up to it, because
# 86 400 steps is a real run but an unusable test. So each state is
# constructed part-way through a run and stepped across the edge.
# `SimulationState` supports that construction explicitly.


def test_a_run_may_be_advanced_up_to_the_supported_run_length() -> None:
    """The last supported step completes and lands on the declared boundary."""

    state = SimulationState(step_count=StepCount(MAXIMUM_STEP_COUNT - 1))

    state.advance()

    assert state.step_count == MAXIMUM_STEP_COUNT
    assert state.elapsed_s == MAXIMUM_ELAPSED_SIMULATION_TIME_S


def test_the_step_past_the_supported_run_length_is_refused() -> None:
    """Beyond the boundary the model is not claimed to represent a patient."""

    state = SimulationState(step_count=StepCount(MAXIMUM_STEP_COUNT))

    with pytest.raises(SimulationDomainLimitError, match="supported run length"):
        state.advance()


def test_a_refused_step_leaves_the_run_exactly_where_it_was() -> None:
    """The step is refused before anything advances, so the run can still be read.

    The interface depends on this property. A run stopped at the limit
    displays a completed step at a simulated time inside the supported span,
    not a partial step and not an extrapolated one. The test compares the
    compartment state as well as the clock. A step that ran and was then
    rejected would leave the clock unchanged and the compartments moved.
    """

    state = SimulationState(step_count=StepCount(MAXIMUM_STEP_COUNT))
    stored_before = state.uptake_system.total_stored_agent_l
    alveolar_before = state.uptake_system.alveoli.partial_pressure_fraction

    with pytest.raises(SimulationDomainLimitError):
        state.advance()

    assert state.step_count == MAXIMUM_STEP_COUNT
    assert state.elapsed_s == MAXIMUM_ELAPSED_SIMULATION_TIME_S
    assert state.uptake_system.total_stored_agent_l == stored_before
    assert state.uptake_system.alveoli.partial_pressure_fraction == alveolar_before


def test_reset_returns_a_run_stopped_at_the_limit_to_a_startable_one() -> None:
    """Reset is the way out, and it has to actually clear the count."""

    state = SimulationState(step_count=StepCount(MAXIMUM_STEP_COUNT))

    state.reset()
    state.advance()

    assert state.step_count == 1


# --- Built part-way through a run (PL-BMY5) ----------------------------------
#
# A branch is built at its parent's step count. So construction is where a run
# is handed a point on the span, rather than reaching that point by stepping.
# The limit is `MAXIMUM_STEP_COUNT` steps of one second, which is the supported
# run length exactly.


def test_a_state_may_be_built_standing_on_the_supported_run_length() -> None:
    """A run may stop on the last supported count, so a state may be built at that count.

    Refusing it would refuse a branch taken where its parent stopped at the
    limit. Only the next step from that count is refused, by `advance()`.
    """

    state = SimulationState(step_count=StepCount(MAXIMUM_STEP_COUNT))

    assert state.elapsed_s == MAXIMUM_ELAPSED_SIMULATION_TIME_S

    with pytest.raises(SimulationDomainLimitError):
        state.advance()


def test_a_state_past_the_supported_run_length_is_refused_at_construction() -> None:
    """One count past the limit is refused where it is built, not by its first advance.

    The error is a configuration error rather than the domain limit. The
    count handed in is what is wrong, because no run reaches it by stepping.
    """

    with pytest.raises(SimulationConfigurationError, match="supported run length"):
        SimulationState(step_count=StepCount(MAXIMUM_STEP_COUNT + 1))


def test_the_state_measured_past_the_limit_is_refused() -> None:
    """The regression case is a state standing at 100 000 s, which is 27.8 hours.

    On 2026-09-14 this state was measured being constructed without complaint
    and reporting an `elapsed_s` of 100 000 s. It was then 1 000 000 steps of
    0.1 s, and it is now 100 000 steps of one second. Every reader of the
    state, such as a snapshot, a readout or a chart axis, would have presented
    it as an ordinary run until something tried to step it. The test writes
    the count as its distance past the limit, 13 600 steps. That is the
    measured state while the limit is 24 hours, and it stays past the limit
    wherever the limit is set.
    """

    step_count = MAXIMUM_STEP_COUNT + 13_600

    with pytest.raises(SimulationConfigurationError, match="supported run length"):
        SimulationState(step_count=StepCount(step_count))


# --- Written onto a built state (PL-8W1W) --------------------------------------
#
# Nothing in `src/` writes the count outside `advance` and `reset`, and
# `mypy --strict` refuses such an assignment there. Only a caller that `mypy`
# does not check can make the write. The write must pass the same checks that
# the constructor applies.


def test_a_count_written_onto_a_built_state_is_refused_at_the_write() -> None:
    """The run's clock moves only to a count that the simulator checked (`PL-8W1W`).

    Until `PL-8W1W`, only the constructor checked the count. A fresh state
    accepted a bare count of 5 that was not built as a `StepCount`, and a
    bare count of -3 after it. The state's `__setattr__` now runs the
    constructor's checks at the write, with the constructor's messages. When
    it refuses, the field keeps its old value. Each refusal below is
    therefore the one that the constructor gives for the same count. A
    checked count inside the run length is accepted whoever writes it.
    `dataclasses.replace`, a copy and a pickle all write through the same
    path, because each of them runs the constructor (`SimulationState.__setstate__`).
    """

    state = SimulationState()
    fresh_count = state.step_count

    with pytest.raises(TypeError, match="step_count of 5 was not built as StepCount"):
        state.step_count = 5  # type: ignore[assignment]

    assert state.step_count is fresh_count
    assert state.elapsed_s == 0

    state.advance()
    held_count = state.step_count

    with pytest.raises(TypeError, match="step_count of -3 was not built as StepCount"):
        state.step_count = -3  # type: ignore[assignment]

    assert state.step_count is held_count
    assert state.elapsed_s == 1

    with pytest.raises(SimulationConfigurationError, match="supported run length"):
        state.step_count = StepCount(MAXIMUM_STEP_COUNT + 1)

    assert state.step_count is held_count
    assert state.elapsed_s == 1

    with pytest.raises(SimulationConfigurationError, match="stores one state for each second"):
        state.step_count = StepCount(2)

    assert state.step_count is held_count
    assert state.elapsed_s == 1

    state.advance()

    assert state.step_count == 2

    state.reset()

    assert state.step_count == 0

    with pytest.raises(TypeError, match="step_count of 5 was not built as StepCount"):
        replace(state, step_count=5)  # type: ignore[arg-type]

    smuggled = copy.deepcopy(state)
    object.__setattr__(smuggled, "step_count", 5)

    with pytest.raises(TypeError, match="step_count of 5 was not built as StepCount"):
        copy.deepcopy(smuggled)

    with pytest.raises(TypeError, match="step_count of 5 was not built as StepCount"):
        pickle.loads(pickle.dumps(smuggled))


def test_each_step_stores_the_state_it_wrote_for_the_second_it_reached() -> None:
    """The record holds one state per second, and each is the one its step returned.

    The amounts are the independent check. A compartment holds an amount, and
    the stored fraction is the one that was written to it. So the capacity
    times the stored fraction is the amount, bit for bit, where a fraction
    read back from the amount can differ in its last bit.
    """

    state = SimulationState()
    opening = state.uptake_system.case_state()
    returned = [state.advance().state for _ in range(120)]

    assert state.stored_states.opened_at_s == 0
    assert state.stored_states.reached_s == state.elapsed_s == 120
    assert state.stored_states.state_at(CaseInstant(0)) == opening
    assert [
        state.stored_states.state_at(CaseInstant(second)) for second in range(1, 121)
    ] == returned

    last = state.stored_states.state_at(CaseInstant(120))
    fat = state.uptake_system.patient.fat

    assert fat.agent_amount_l == fat.capacity_l * last[5]
    assert last[6] == state.uptake_system.agent_simulation_validation.delivered_agent_l
    assert last[7] == state.uptake_system.agent_simulation_validation.exhausted_agent_l
    assert last[6] > 0.0
    assert last[8] == 1.0


def test_a_reset_run_stores_only_its_new_opening() -> None:
    state = SimulationState()
    opening = state.stored_states.state_at(CaseInstant(0))
    _advance_for(state, duration_s=30)

    state.reset()

    assert state.stored_states.reached_s == 0
    assert state.stored_states.state_at(CaseInstant(0)) == opening

    with pytest.raises(SimulationConfigurationError, match="no state at 30 s"):
        state.stored_states.state_at(CaseInstant(30))


def _stepped_straight_through(duration_s: int) -> SimulationState:
    """A fresh run stepped for `duration_s` seconds, which no branch's code has touched."""

    run = SimulationState()
    _advance_for(run, duration_s=duration_s)

    return run


def _branch_of(parent: SimulationState, fork_s: int) -> SimulationState:
    """A run opened from `parent`'s stored states up to `fork_s`, on a system of its own."""

    record = parent.stored_states.through(CaseInstant(fork_s))
    system = AgentUptakeSystem.default()
    system.resume_at(
        record.state_at(CaseInstant(fork_s)),
        initial_agent_l=AgentAmount(0.0),
        compensation=record.compensation_at(CaseInstant(fork_s)),
    )

    return SimulationState(
        uptake_system=system, step_count=StepCount(fork_s), opening_record=record
    )


@pytest.mark.parametrize("fork_s", [1, 60, 599, 600, 601])
def test_a_branch_holds_its_parents_states_up_to_the_fork_and_repeats_the_later_ones(
    fork_s: int,
) -> None:
    """With no setting changed, every state a branch stores is the state its parent stored.

    The parent is a fresh run stepped straight through, so the expected
    states never pass through the branch's code. All nine numbers of each
    state are equal bit for bit, and so are the compensation terms of the two
    running totals. A fork needs no setting change, mark or pause: seconds
    599 and 601 are ordinary seconds of the run.

    Before `PL-FST0`, a branch restarted the two totals' compensation terms
    at zero. On this run, a branch at second 600 then stored a delivered or
    exhausted total that differed from its parent's in the last bit at 245 of
    the next 1 200 seconds, and a branch at second 60 at 154 of the next
    1 740 (measured 2026-11-21).
    """

    parent = _stepped_straight_through(duration_s=900)
    branch = _branch_of(parent, fork_s)

    assert branch.stored_states.opened_at_s == 0
    assert branch.stored_states.reached_s == fork_s
    assert branch.elapsed_s == fork_s

    _advance_for(branch, duration_s=900 - fork_s)

    assert branch.stored_states.reached_s == 900

    for second in range(901):
        instant_s = CaseInstant(second)

        assert branch.stored_states.state_at(instant_s) == parent.stored_states.state_at(instant_s)
        assert branch.stored_states.compensation_at(
            instant_s
        ) == parent.stored_states.compensation_at(instant_s)


def test_a_branch_does_not_change_its_parents_stored_states() -> None:
    """The branch keeps a copy of the record, so its steps are stored in the copy only."""

    parent = _stepped_straight_through(duration_s=90)
    untouched = _stepped_straight_through(duration_s=90)
    record = parent.stored_states.through(CaseInstant(60))
    system = AgentUptakeSystem.default()
    system.resume_at(
        record.state_at(CaseInstant(60)),
        initial_agent_l=AgentAmount(0.0),
        compensation=record.compensation_at(CaseInstant(60)),
    )
    system.set_delivered_concentration_percent(Percent(8.0))
    branch = SimulationState(uptake_system=system, step_count=StepCount(60), opening_record=record)

    _advance_for(branch, duration_s=30)

    # The record that was passed in still ends at the fork, so a second
    # branch can open from it.
    assert record.reached_s == 60
    assert parent.stored_states.reached_s == 90

    for second in (0, 59, 60, 61, 90):
        assert parent.stored_states.state_at(
            CaseInstant(second)
        ) == untouched.stored_states.state_at(CaseInstant(second))

    # The branch ran under another delivered concentration, so its later
    # states are its own.
    assert branch.stored_states.state_at(CaseInstant(90)) != parent.stored_states.state_at(
        CaseInstant(90)
    )


def test_an_opening_record_the_system_does_not_stand_at_is_refused() -> None:
    parent = _stepped_straight_through(duration_s=60)
    record = parent.stored_states.through(CaseInstant(60))
    earlier = parent.stored_states.through(CaseInstant(59))

    system = AgentUptakeSystem.default()
    system.resume_at(
        record.state_at(CaseInstant(60)),
        initial_agent_l=AgentAmount(0.0),
        compensation=record.compensation_at(CaseInstant(60)),
    )

    with pytest.raises(SimulationConfigurationError, match="stores states up to 59 s"):
        SimulationState(uptake_system=system, step_count=StepCount(60), opening_record=earlier)

    with pytest.raises(SimulationConfigurationError, match="does not stand at the state"):
        SimulationState(uptake_system=system, step_count=StepCount(59), opening_record=earlier)

    accepted = SimulationState(
        uptake_system=system, step_count=StepCount(60), opening_record=record
    )

    assert accepted.stored_states.state_at(CaseInstant(60)) == record.state_at(CaseInstant(60))


def test_an_opening_record_is_refused_where_the_system_holds_other_compensation_terms() -> None:
    """A system placed at the stored state alone would add to the totals differently.

    The system is placed at the state the record stores for second 60, with
    the terms at zero. Its fractions and totals are the record's, and its
    next step could still store a total that differs from the parent's in
    the last bit. So the run is refused.
    """

    parent = _stepped_straight_through(duration_s=60)
    record = parent.stored_states.through(CaseInstant(60))

    # The stored terms are not zero at this second, or the refusal below
    # would have nothing to detect.
    assert record.compensation_at(CaseInstant(60)) != UNCOMPENSATED

    system = AgentUptakeSystem.default()
    system.resume_at(record.state_at(CaseInstant(60)), initial_agent_l=AgentAmount(0.0))

    with pytest.raises(SimulationConfigurationError, match="does not stand at the state"):
        SimulationState(uptake_system=system, step_count=StepCount(60), opening_record=record)


def test_an_opening_record_is_refused_where_the_system_holds_another_squaring_allowance() -> None:
    """A system with the record's terms but a smaller allowance would hold a tighter limit.

    The system is placed at the state the record stores for second 60, with the
    two compensation terms the record stores and an allowance of zero. Only the
    allowance differs, so the next step would be held to a narrower limit than
    the parent's next step, and the run is refused, naming the allowance
    (`PL-TLKY`).
    """

    parent = _stepped_straight_through(duration_s=60)
    record = parent.stored_states.through(CaseInstant(60))
    stored = record.compensation_at(CaseInstant(60))

    # The stored allowance is not zero at this second, or the refusal below
    # would have nothing to detect.
    assert stored.squaring_allowance > 0.0

    system = AgentUptakeSystem.default()
    system.resume_at(
        record.state_at(CaseInstant(60)),
        initial_agent_l=AgentAmount(0.0),
        compensation=TotalsCompensation(
            delivered_l=stored.delivered_l,
            exhausted_l=stored.exhausted_l,
            squaring_allowance=SquaringAllowance(0.0),
        ),
    )

    message = (
        "the uptake system does not stand at the state the opening record stores for 60 s, "
        "so the run's next step would not continue that record. A branch places its system "
        "there with AgentUptakeSystem.resume_at, passing the record's last state, its "
        "compensation terms and its squaring allowance (StoredStates.compensation_at). A run "
        "that is copied or loaded is checked the same way, and it fails when its state changed "
        "after its last step, for example when its circuit volume, its alveolar gas volume or "
        "a compartment's contents changed"
    )

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(message)}$"):
        SimulationState(uptake_system=system, step_count=StepCount(60), opening_record=record)


def test_an_opening_record_of_the_wrong_type_is_refused() -> None:
    parent = _stepped_straight_through(duration_s=5)
    state = parent.stored_states.state_at(CaseInstant(5))

    with pytest.raises(TypeError, match="^opening_record has type StateVector, not StoredStates"):
        SimulationState(
            uptake_system=parent.uptake_system,
            step_count=StepCount(5),
            opening_record=state,  # type: ignore[arg-type]
        )


def test_a_step_whose_state_the_record_refuses_is_rolled_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The clock, the system and the record all stay on the last completed step."""

    state = SimulationState()
    _advance_for(state, duration_s=5)
    before = state.uptake_system.capture_state()

    def refuse(_: StoredStates, __: tuple[float, ...], ___: TotalsCompensation) -> None:
        raise SimulationConfigurationError("refused for the test")

    monkeypatch.setattr(StoredStates, "append", refuse)

    with pytest.raises(SimulationConfigurationError, match="refused for the test"):
        state.advance()

    assert state.elapsed_s == 5
    assert state.stored_states.reached_s == 5
    assert state.uptake_system.capture_state() == before


def test_a_record_that_is_not_stored_states_is_refused_before_the_state_holds_one() -> None:
    """A state not yet given its record refuses a value of another type as that record.

    Only the constructor writes the record of a built state, and it always
    writes a `StoredStates`. A state made without the constructor has no
    record, so the type check is the one that applies to it.
    """

    unbuilt = SimulationState.__new__(SimulationState)

    with pytest.raises(TypeError, match=r"^stored_states has type list, not StoredStates"):
        unbuilt.stored_states = []  # type: ignore[assignment]


def test_the_stored_states_cannot_be_replaced_or_copied_out_of_step() -> None:
    state = SimulationState()
    _advance_for(state, duration_s=3)

    with pytest.raises(SimulationConfigurationError, match="stored states cannot be replaced"):
        state.stored_states = StoredStates(
            state.stored_states.state_at(CaseInstant(0)), CaseInstant(0), UNCOMPENSATED
        )

    duplicate = copy.deepcopy(state)
    restored = pickle.loads(pickle.dumps(state))

    for other in (duplicate, restored):
        assert other.elapsed_s == 3
        assert other.stored_states.state_at(CaseInstant(2)) == state.stored_states.state_at(
            CaseInstant(2)
        )

    duplicate.advance()

    assert duplicate.stored_states.reached_s == 4
    assert state.stored_states.reached_s == 3


# The whole refusal a run gives when its state changed after it stopped at
# 20 s. It is compared whole, so a change to any part of what the user reads,
# such as how to recover, fails a test.
_CHANGED_BETWEEN_STEPS = (
    "the run's state or its agent accounting has changed since it stored its "
    "state for 20 s, so the next step would not continue the record. A volume "
    "changed while its compartment held agent, a write to a compartment's "
    "contents, or a step taken on the uptake system directly does this. Reset "
    "the run or build a new one"
)


def _refuses_the_next_step_and_stays_put(state: SimulationState, read_found: str = "") -> None:
    """Check that the next step is refused, again at the one after, and that nothing moves.

    `read_found` is what reading the state found, for a state that can no
    longer be read. The run adds it to the refusal.
    """

    held = state.uptake_system.capture_state()
    expected = _CHANGED_BETWEEN_STEPS
    if read_found:
        expected += f". Reading the state found that {read_found}"

    for _ in range(2):
        with pytest.raises(SimulationExecutionError) as refused:
            state.advance()
        assert str(refused.value) == expected

    assert state.elapsed_s == 20
    assert state.stored_states.reached_s == 20
    assert state.uptake_system.capture_state() == held


def test_a_circuit_volume_changed_between_two_steps_refuses_the_next_step() -> None:
    """The circuit keeps its agent, so its fraction changes and leaves the record (`PL-DQWL`).

    Before the fix the run stepped on from the changed system. Its record
    still held the 20 s state from before the change, so a branch or a copy
    opened at 20 s started from a state the run did not go on from.
    """

    state = SimulationState(uptake_system=AgentUptakeSystem.for_agent("sevoflurane"))
    _advance_for(state, duration_s=20)
    fraction_before = state.uptake_system.circuit.inspired_partial_pressure_fraction

    state.uptake_system.circuit.set_circuit_volume(
        CompartmentVolume(state.uptake_system.circuit.circuit_volume_l * 1.5)
    )

    # The change moved the circuit's fraction, which is what the record holds.
    assert state.uptake_system.circuit.inspired_partial_pressure_fraction != fraction_before

    _refuses_the_next_step_and_stays_put(state)


def test_an_alveolar_gas_volume_changed_between_two_steps_refuses_the_next_step() -> None:
    state = SimulationState(uptake_system=AgentUptakeSystem.for_agent("sevoflurane"))
    _advance_for(state, duration_s=20)

    state.uptake_system.alveoli.gas_volume_l = CompartmentVolume(
        state.uptake_system.alveoli.gas_volume_l * 1.5
    )

    _refuses_the_next_step_and_stays_put(state)


def test_contents_put_back_to_an_earlier_second_refuse_the_next_step() -> None:
    state = SimulationState(uptake_system=AgentUptakeSystem.for_agent("sevoflurane"))
    _advance_for(state, duration_s=10)
    at_10_s = state.uptake_system.capture_state()
    _advance_for(state, duration_s=10)

    state.uptake_system.restore_state(at_10_s)

    _refuses_the_next_step_and_stays_put(state)


def test_a_compartment_put_over_its_capacity_between_two_steps_refuses_the_next_step() -> None:
    """The run says that its state changed and must be reset, and names what the read found.

    A compartment's fraction cannot be read while the compartment holds more
    agent than its capacity, which only a write that bypasses the capacity
    guard can make. The run reads every fraction to compare its state with the
    one it stored, so that refusal means the state changed. Reported as it was
    raised, it said that a value was out of range and could be corrected,
    though the run had to stop (found at review of `PL-LHCL` step (e) slice 4c).
    """

    state = SimulationState(uptake_system=AgentUptakeSystem.for_agent("sevoflurane"))
    _advance_for(state, duration_s=20)
    fat = state.uptake_system.patient.fat
    object.__setattr__(fat, "agent_amount_l", AgentAmount(2 * fat.capacity_l))

    _refuses_the_next_step_and_stays_put(
        state,
        read_found=(
            "fat partial_pressure_fraction of 2.0 is outside 0 to 1, the range a "
            'fraction of one atmosphere takes (docs/VERIFICATION.md, "Concentrations")'
        ),
    )

    with pytest.raises(SimulationExecutionError) as refused:
        state.advance()

    assert isinstance(refused.value.__cause__, SimulationConfigurationError)


def test_a_setting_changed_between_two_steps_still_takes_effect_at_the_next_step() -> None:
    """A control moves the inputs of the next step and leaves the state the record holds alone."""

    state = SimulationState(uptake_system=AgentUptakeSystem.for_agent("sevoflurane"))
    _advance_for(state, duration_s=20)

    state.uptake_system.set_fresh_gas_flow(FreshGasFlow(1.0))
    state.uptake_system.set_delivered_concentration_percent(Percent(4.0))
    state.uptake_system.set_alveolar_ventilation(AlveolarVentilation(3.0))
    state.uptake_system.set_cardiac_output(CardiacOutput(3.5))
    state.advance()

    assert state.stored_states.reached_s == 21


def test_a_reset_applies_a_changed_circuit_volume_as_a_fresh_run_would() -> None:
    changed = CompartmentVolume(9.0)
    state = SimulationState(uptake_system=AgentUptakeSystem.for_agent("sevoflurane"))
    _advance_for(state, duration_s=20)
    state.uptake_system.circuit.set_circuit_volume(changed)

    state.reset()
    _advance_for(state, duration_s=5)

    system = AgentUptakeSystem.for_agent("sevoflurane")
    system.circuit.set_circuit_volume(changed)
    fresh = SimulationState(uptake_system=system)
    _advance_for(fresh, duration_s=5)

    for second in range(6):
        assert state.stored_states.state_at(CaseInstant(second)) == fresh.stored_states.state_at(
            CaseInstant(second)
        )


@pytest.mark.parametrize(
    "rebuild",
    [copy.deepcopy, lambda run: pickle.loads(pickle.dumps(run))],
    ids=["deepcopy", "pickle"],
)
def test_a_run_whose_circuit_volume_changed_after_its_last_step_cannot_be_copied(
    rebuild: Callable[[SimulationState], SimulationState],
) -> None:
    """The copy's message names the change, not only the branch's way of placing a system."""

    state = SimulationState(uptake_system=AgentUptakeSystem.for_agent("sevoflurane"))
    _advance_for(state, duration_s=20)
    state.uptake_system.circuit.set_circuit_volume(CompartmentVolume(9.0))

    with pytest.raises(
        SimulationConfigurationError, match="its circuit volume, its alveolar gas volume"
    ):
        rebuild(state)


def test_a_volume_changed_while_its_compartment_holds_no_agent_leaves_the_record_true() -> None:
    """An empty compartment's fraction is 0 at any volume, so the record still holds the state.

    The step is accepted, and it runs under the new volume. The controller,
    not the run, refuses a step after a setting it did not record (`PL-XRN8`).
    """

    state = SimulationState(uptake_system=AgentUptakeSystem.for_agent("sevoflurane"))
    state.uptake_system.circuit.set_circuit_volume(CompartmentVolume(9.0))

    state.advance()

    system = AgentUptakeSystem.for_agent("sevoflurane")
    system.circuit.set_circuit_volume(CompartmentVolume(9.0))
    fresh = SimulationState(uptake_system=system)
    fresh.advance()

    assert state.stored_states.state_at(CaseInstant(1)) == fresh.stored_states.state_at(
        CaseInstant(1)
    )


def test_a_run_opened_from_a_system_already_holding_agent_steps_and_copies() -> None:
    """The run's first step starts from the state it read at its opening, so nothing is refused."""

    system = AgentUptakeSystem.for_agent("sevoflurane")

    for _ in range(30):
        system.advance()

    # The run's clock counts the 30 steps, because the squaring allowance the
    # system carries has 30 steps behind it, and a record refuses an allowance
    # that more steps than its second could have added (`PL-TLKY`).
    state = SimulationState(uptake_system=system, step_count=StepCount(30))
    duplicate = copy.deepcopy(state)
    state.advance()
    duplicate.advance()

    assert state.stored_states.state_at(CaseInstant(31)) == duplicate.stored_states.state_at(
        CaseInstant(31)
    )


def test_a_run_opened_at_0_s_from_a_system_that_has_stepped_is_refused() -> None:
    """A system that stepped before the run opened carries an allowance no second-0 record holds.

    Opening it at 0 s would put steps behind the case's first second that its
    clock does not count, so the record refuses it, naming the allowance
    (`PL-TLKY`).
    """

    system = AgentUptakeSystem.for_agent("sevoflurane")

    for _ in range(30):
        system.advance()

    with pytest.raises(
        SimulationConfigurationError,
        match=r"^the squaring allowance stored for 0 s must be at most 0\.0, what 0 steps",
    ):
        SimulationState(uptake_system=system)


_DIRECTLY_WRITTEN_ALVEOLAR_AMOUNTS_L = [0.001 + step * 0.0049 for step in range(40)]


@pytest.mark.parametrize(
    "rebuild",
    [copy.deepcopy, lambda run: pickle.loads(pickle.dumps(run))],
    ids=["deepcopy", "pickle"],
)
def test_a_run_opened_from_directly_written_amounts_copies_before_its_first_step(
    rebuild: Callable[[SimulationState], SimulationState],
) -> None:
    """A copy accepts a system that reads back exactly the state the run stored (`PL-P5W1`).

    The run stores the fraction it reads, amount divided by volume. Writing
    that fraction back multiplies by the volume, and for about one amount in
    eight the product differs from the amount in the last bit. Before the fix
    the copy's check wrote the fraction back, so those copies were refused.
    Forty amounts across 0.001 to 0.19 L include several such amounts. Each
    copy must also take the same first step as the run it was copied from.
    """

    for amount_l in _DIRECTLY_WRITTEN_ALVEOLAR_AMOUNTS_L:
        system = AgentUptakeSystem.for_agent("sevoflurane")
        system.alveoli.agent_amount_l = AgentAmount(amount_l)
        system.agent_simulation_validator.initial_agent_l = AgentAmount(amount_l)
        state = SimulationState(uptake_system=system)

        duplicate = rebuild(state)
        state.advance()
        duplicate.advance()

        assert duplicate.stored_states.state_at(CaseInstant(1)) == state.stored_states.state_at(
            CaseInstant(1)
        ), amount_l
