"""One perfusion-limited tissue group, such as the vessel-rich group, muscle or fat.

The group exchanges agent with arterial blood in proportion to its own blood
flow, independently of every other tissue group.
"""

from dataclasses import dataclass
from math import inf
from typing import TYPE_CHECKING

from anesthesia_sim.core.agent_amount import AgentAmount, AgentChange, require_agent_amount
from anesthesia_sim.core.agent_capacity import (
    AgentCapacity,
    require_a_capacity_with_room_for_the_agent,
    require_within_the_capacity,
)
from anesthesia_sim.core.blood_flow import (
    BloodFlow,
    PerfusionFraction,
    require_blood_flow,
    require_perfusion_fraction,
)
from anesthesia_sim.core.checked_number import shown
from anesthesia_sim.core.checked_record import restored_through_checks
from anesthesia_sim.core.concentration import Fraction, require_fraction
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.exponential_approach import TimeConstant, exponential_approach
from anesthesia_sim.core.numerical_envelope import (
    CompartmentVolume,
    PartitionCoefficient,
    require_coefficient,
    require_compartment_volume,
    tissue_blood_partition_coefficient,
)
from anesthesia_sim.core.supported_ranges import CardiacOutput, TimeStep, require_time_step
from anesthesia_sim.core.units import SECONDS_PER_MINUTE


@restored_through_checks
@dataclass(frozen=True, slots=True)
class TissueGroupState:
    """One tissue group's run state: what a step can change.

    The name, volume, perfusion fraction and partition coefficients are left
    out, for the reason given on `BreathingCircuitState`: they are parameters,
    not part of the trajectory. A tissue group stores no blood flow at all. Its
    flow is its perfusion fraction of the patient's cardiac output, which
    `blood_flow_l_min_at` computes wherever the flow is read (`PL-HQF5`).

    Raises:
        TypeError: the amount was not built as an `AgentAmount`, which checks
            that it is nonnegative and finite (`core/agent_amount.py`).
    """

    agent_amount_l: AgentAmount

    def __post_init__(self) -> None:
        require_agent_amount("tissue agent_amount_l", self.agent_amount_l)


@restored_through_checks
@dataclass(slots=True)
class TissueGroup:
    """One ideal, perfusion-limited tissue group.

    The group stores no blood:gas partition coefficient (`PL-DQL9`). The
    coefficient belongs to the blood, so the venous pool holds the patient's one
    copy, read from the agent's parameter file when the patient is built. Each
    method that needs it takes it as an argument, as `blood_flow_l_min_at` takes
    the cardiac output. Until `PL-DQL9` each group stored a copy of its own. The
    solver read the venous pool's copy for the lung and each group's copy for
    that group's tissue:blood coefficient. Nothing checked that the four copies,
    the pool's and the three groups', agreed. A fat group built at 0.6565 beside
    a pool at 0.65 halted the sevoflurane run at step 4 with an accounting
    error. When the pool was replaced by one at 0.1 beside groups at 0.65, the
    run kept going, with uptake curves that looked plausible and were wrong.
    """

    name: str
    volume_l: CompartmentVolume
    perfusion_fraction: PerfusionFraction
    tissue_gas_partition_coefficient: PartitionCoefficient
    agent_amount_l: AgentAmount = AgentAmount(0.0)

    if not TYPE_CHECKING:  # pragma: no branch - TYPE_CHECKING is False at run time
        # These methods are hidden from `mypy` on purpose, as
        # `AlveolarCompartment.__setattr__` is. For a class that defines
        # `__setattr__`, `mypy` allows assignment to any attribute name, typed
        # by the method's `value`. So if `mypy` could see the guard, a misspelt
        # field written in `src/` would pass `--strict` and then fail at run
        # time against the slots. With the methods hidden, `mypy` checks the
        # dataclass's fields and their types as before. The guard is the
        # run-time check for the callers that `mypy` does not check. Its lines
        # are checked by their tests rather than by `mypy` (`PL-LBQY`, found at
        # review).

        def __setattr__(self, name: str, value: object) -> None:
            """Write a field, refusing a value that the tissue's constructor would refuse.

            Each field is stored in one place, its slot. So the field's check runs here,
            and it applies alike to the constructor, the setters, `advance` and any
            direct assignment that bypasses them. `BreathingCircuit.__setattr__` explains
            this (`PL-LBQY`, `PL-19Y0`). `restore_state` is the one write that bypasses
            this method, and its docstring says why. Nothing is written when a value is
            refused. The constructor makes no check of its own.

            The tissue's partial pressure is its agent amount divided by its capacity, and
            the capacity is the volume times the tissue:gas partition coefficient. So the
            three values are checked together. An amount above the capacity is refused.
            So is a volume or a coefficient too small for the amount the tissue already
            holds. Such a value would put the partial pressure above one atmosphere
            without the amount's own check ever running (`PL-544D`).
            `require_room_for_the_agent_held` makes this check. The constructor writes
            the amount last, after the volume and the coefficient have passed their own
            checks. So the volume and the coefficient are checked against the amount only
            once an amount exists.

            The volume and the tissue:gas coefficient are checked types, built only
            inside the numerical envelope (`core/numerical_envelope.py`). So the capacity
            is positive and finite by construction. Before, each factor was checked only
            as positive and finite, and that did not guarantee a positive and finite
            product (`PL-8LQZ`, `PL-FNH3`). The tissue:blood coefficient must lie inside
            the envelope too, because the quotient of two coefficients inside it can lie
            far outside it (`PL-QX2G`). The group stores no blood:gas coefficient, so it
            cannot compute that quotient. `PatientCompartments` checks the quotient when
            the patient is built and when a group is replaced (`PL-DQL9`). So the
            tissue:gas coefficient is written once, like the perfusion fraction below,
            and a later write is refused. A group that needs another coefficient is
            built new and put into the patient in place of the old group, and the
            patient then checks the quotient. Before this rule, a write straight onto a
            group in a built patient was accepted. The next step then halted with an
            error that blamed the numerics.

            Each refusal names the group as well as the field, as in `"muscle volume_l"`,
            because all three groups hold every field (`PL-2TZT`).

            The perfusion fraction is written once, when the group is built, and a later
            write is refused (`PL-Z0HN`). The patient checks that its three fractions sum
            to 1 when the patient is built and when a group is replaced, and a tissue group
            does not know which patient it belongs to. A fraction changed afterwards would
            change the group's blood flow, which is its fraction of the cardiac output.
            Nothing would then check that the flows still add up to the cardiac output. The
            fraction is a checked type, built only above 0 and at most 1
            (`core/blood_flow.py`), so this method checks its type and not its range. A
            later write checks the type first, so a bare number gets the same error as it
            does when the group is built. A copy and a pickle write the fraction onto a new
            group, which has none yet, so both still work.

            Raises:
                TypeError: the field written is `name` and `value` is not a `str`.
                    Also raised when the volume was not built as a
                    `CompartmentVolume`, a coefficient as a
                    `PartitionCoefficient`, or the perfusion fraction as a
                    `PerfusionFraction`, or the agent amount as an
                    `AgentAmount`, which checks that it is nonnegative and
                    finite (`core/agent_amount.py`).
                SimulationConfigurationError: the name is blank, or the
                    perfusion fraction or the tissue:gas coefficient is written
                    to a group that already has one. Also raised when the agent
                    amount would be more than the tissue holds at a partial
                    pressure of one atmosphere. That check runs when the
                    amount, the volume or the tissue:gas coefficient is
                    written.
            """

            if name == "name":
                if not isinstance(value, str):
                    raise TypeError(
                        f"name of {shown(value)} has type {type(value).__name__}, not str"
                    )

                if not value.strip():
                    raise SimulationConfigurationError("name must be a nonempty string")

                super().__setattr__(name, value)

                return

            # All three groups have every field below, so an error message names the
            # group as well as the field (`core/validation.py`, `PL-2TZT`). The
            # constructor writes the name first, so `self.name` is already set here.
            field = f"{self.name} {name}"
            compartment = f"{self.name} tissue"

            if name == "volume_l":
                require_compartment_volume(field, value)

                if hasattr(self, "tissue_gas_partition_coefficient"):
                    require_a_capacity_with_room_for_the_agent(
                        field,
                        value,
                        value,
                        self.tissue_gas_partition_coefficient,
                        getattr(self, "agent_amount_l", None),
                        compartment,
                    )
            elif name == "perfusion_fraction":
                require_perfusion_fraction(field, value)

                if hasattr(self, "perfusion_fraction"):
                    raise SimulationConfigurationError(
                        f"the {self.name} tissue group's perfusion fraction of "
                        f"{self.perfusion_fraction} cannot be written again, as {value}, once "
                        "the group is built, because the patient checks that its tissue "
                        "fractions sum to 1 when it is built and when a group is replaced, and "
                        "never when a fraction is written (see TissueGroup.__setattr__ in "
                        "core/tissue.py): build a new patient with the new fractions"
                    )
            elif name == "tissue_gas_partition_coefficient":
                require_coefficient(field, value)

                # The constructor, a copy and a pickle write the volume first, so it
                # is always there to multiply.
                require_a_capacity_with_room_for_the_agent(
                    field,
                    value,
                    self.volume_l,
                    value,
                    getattr(self, "agent_amount_l", None),
                    compartment,
                )

                if hasattr(self, "tissue_gas_partition_coefficient"):
                    raise SimulationConfigurationError(
                        f"the {self.name} tissue group's tissue:gas partition coefficient of "
                        f"{self.tissue_gas_partition_coefficient} cannot be written again, as "
                        f"{value}, once the group is built, because the patient checks the "
                        "group's tissue:blood coefficient only when the group is put in its "
                        'place (docs/VERIFICATION.md, "The numerical envelope"): replace the group '
                        "with one built with the new coefficient"
                    )
            elif name == "agent_amount_l":
                require_agent_amount(field, value)
                require_within_the_capacity(field, value, self.capacity_l, compartment)

            super().__setattr__(name, value)

        def __delattr__(self, name: str) -> None:
            """Refuse to delete any field.

            The write-once check above asks whether the group already has a
            fraction. A fraction deleted and written again would pass it
            (`PL-Z0HN`, found at review). No field of a built group is ever
            meant to be absent, so every deletion is refused.

            Raises:
                SimulationConfigurationError: always.
            """

            raise SimulationConfigurationError(
                f"the {self.name} tissue group's {name} cannot be deleted, because a value "
                "written after it would bypass the checks made when the group is built: "
                "build a new patient"
            )

    @property
    def capacity_l(self) -> AgentCapacity:
        """Equivalent gas capacity at a tissue fraction of one, $`V_i\\lambda_{i:g}`$.

        `docs/MODEL.md` § "How much agent each compartment holds" defines it. The stored
        coefficient is tissue:gas rather than tissue:blood, so the capacity is
        one multiplication. The tissue:blood coefficient is derived from the
        stored one below, rather than the other way round.
        """

        return AgentCapacity(self.volume_l, self.tissue_gas_partition_coefficient)

    def tissue_blood_partition_coefficient_for(
        self, blood_gas_partition_coefficient: PartitionCoefficient
    ) -> PartitionCoefficient:
        """Return the tissue:blood partition coefficient, $`\\lambda_{i:g}/\\lambda_{b:g}`$.

        The blood:gas coefficient $`\\lambda_{b:g}`$ is an argument, because the
        group stores none (`PL-DQL9`). For a group in a patient, it is the one that
        the patient's venous pool holds, `PatientCompartments.blood_gas_partition_coefficient`.
        `core/numerical_envelope.py` forms the quotient and builds it as a checked
        type.

        Raises:
            TypeError: `blood_gas_partition_coefficient` was not built as a
                `PartitionCoefficient`.
            SimulationConfigurationError: the quotient lies outside the numerical
                envelope.
        """

        return tissue_blood_partition_coefficient(
            self.tissue_gas_partition_coefficient,
            blood_gas_partition_coefficient,
            name=f"{self.name} tissue_blood_partition_coefficient",
        )

    @property
    def partial_pressure_fraction(self) -> Fraction:
        """Return the tissue partial-pressure-equivalent fraction.

        The group never holds more than its capacity, so the quotient is at most 1.
        """

        return Fraction(
            self.agent_amount_l / self.capacity_l, name=f"{self.name} partial_pressure_fraction"
        )

    @property
    def venous_outflow_partial_pressure_fraction(self) -> Fraction:
        """Return the partial-pressure fraction of the blood leaving this tissue.

        The value is `partial_pressure_fraction`, unchanged. It is kept as a
        separate name, instead of being folded into its one caller, because the
        equality of the two is an assumption rather than an identity.
        `docs/MODEL.md` § "Assumptions" states it as "tissue venous blood
        equilibrates with its tissue group", which holds because each group is
        perfusion-limited. A diffusion-limited group would need a real
        calculation here. So the place that relies on the assumption is the
        place that should name it.

        This property is a *second* quantity on this class rather than an
        alias. That is why its name has a prefix and the tissue's own fraction
        does not. The two agree only in partial pressure. The concentrations on
        either side of the tissue-blood boundary differ by the tissue-blood
        partition coefficient (`tissue_blood_partition_coefficient_for`). That
        difference is the whole reason this model states every compartment in
        partial-pressure-equivalent fractions, and this property is where that
        choice pays for itself. Written in concentrations, the same physiology
        would need the coefficient applied here.

        The one caller is
        `PatientCompartments.tissue_return_partial_pressure_fraction`, which
        weights this value by each group's share of cardiac output and sums it
        across the three groups.
        """

        return self.partial_pressure_fraction

    def blood_flow_l_min_at(self, cardiac_output_l_min: CardiacOutput) -> BloodFlow:
        """Return this group's blood flow $`Q_i = f_iQ`$ at a cardiac output, in L/min.

        The flow is the group's perfusion fraction of the cardiac output
        (`docs/MODEL.md` § "Blood flow to the tissue groups"). `BloodFlow` forms the product, and
        this is the only place in a run that builds one (`core/blood_flow.py`).
        The group stores no flow of its own, so no write can leave its flow out
        of step with the cardiac output (`PL-HQF5`). Its callers pass the
        cardiac output of the patient to which the group belongs.

        Raises:
            TypeError: `cardiac_output_l_min` was not built as a
                `CardiacOutput` (`core/supported_ranges.py`).
        """

        return BloodFlow(cardiac_output_l_min, self.perfusion_fraction)

    def time_constant_s(
        self, blood_flow_l_min: BloodFlow, blood_gas_partition_coefficient: PartitionCoefficient
    ) -> TimeConstant:
        """Return the perfusion-limited tissue time constant $`\\tau_i = V_i\\lambda_{i:b}/Q_i`$.

        `docs/MODEL.md` § "Tissue groups" defines it. `docs/MODEL.md` § "The four controls"
        gives the zero-flow case, for which this method returns `inf`. An
        unperfused tissue exchanges nothing, so it never reaches equilibrium.
        The method also returns `inf` where the flow is above zero but so small
        that the quotient is larger than any `float`. The largest tissue the
        numerical envelope admits needs a flow below about 3e-299 L/min for
        that. A tissue stepped alone at such a flow is left unchanged. The
        exact change over the longest supported step, 24 hours, is less than
        5e-296 L (`PL-GKG4`).

        The seconds-per-minute factor appears here because $`Q_i`$ is given in
        liters per minute, while every time in the model is in seconds.

        The simulation step does not call this method.
        `core/governing_equations.py` represents the same quantity as
        `washin_rate_s`, its reciprocal, which expresses the zero-flow case
        without a branch. This method gives the form that a reader of the
        specification looks for.

        The flow $`Q_i`$ and the blood:gas coefficient are arguments, because the
        group stores neither. For a group in a patient, the flow is what
        `blood_flow_l_min_at` returns for the patient's cardiac output, and the
        coefficient is the patient's `blood_gas_partition_coefficient`.

        Raises:
            TypeError: the flow was not built as a `BloodFlow`
                (`core/blood_flow.py`), or the blood:gas coefficient was not
                built as a `PartitionCoefficient`.
            SimulationConfigurationError: the tissue:blood coefficient lies
                outside the numerical envelope.
        """

        require_blood_flow(f"{self.name} blood_flow_l_min", blood_flow_l_min)
        tissue_blood = self.tissue_blood_partition_coefficient_for(blood_gas_partition_coefficient)

        if blood_flow_l_min == 0.0:
            return TimeConstant(inf)

        return TimeConstant(SECONDS_PER_MINUTE * self.volume_l * tissue_blood / blood_flow_l_min)

    def set_partial_pressure_fraction(self, partial_pressure_fraction: Fraction) -> None:
        """Set the tissue state from a partial-pressure-equivalent fraction.

        Raises:
            TypeError: `partial_pressure_fraction` was not built as a
                `Fraction`, which is what checks it against 0 to 1
                (`core/concentration.py`). Nothing is written when it is
                refused.
        """

        require_fraction(f"{self.name} partial_pressure_fraction", partial_pressure_fraction)
        self.agent_amount_l = AgentAmount(self.capacity_l * partial_pressure_fraction)

    def advance(
        self,
        arterial_partial_pressure_fraction: Fraction,
        simulation_step_s: TimeStep,
        blood_flow_l_min: BloodFlow,
        blood_gas_partition_coefficient: PartitionCoefficient,
    ) -> AgentChange:
        """Advance the tissue exactly for a constant arterial fraction and blood flow.

        This method is the tissue group's own closed-form solution. It is not how
        a run advances. In a run, the arterial fraction changes continuously, and
        `AgentUptakeSystem.advance()` is the step that tracks that change. The
        package docstring in `core/__init__.py` explains the distinction.
        `core/exponential_approach.py` holds the formula that advances the amount.
        That formula is exact at zero flow, so this method needs no separate branch
        for zero flow. `docs/MODEL.md` § "Tissue groups" gives the
        equation.

        The blood flow and the blood:gas coefficient are arguments, as they are for
        `time_constant_s`, because the group stores neither.

        Returns the signed change in tissue agent amount. A positive value
        represents uptake by the tissue. A negative value represents return
        from the tissue to blood.

        Raises:
            TypeError: the arterial fraction was not built as a `Fraction`,
                which is the type that checks it lies in the range 0 to 1
                (`core/concentration.py`), or the step was not built as a
                `TimeStep`, which checks it against the supported steps
                (`core/supported_ranges.py`, `PL-WP52`, `PL-YT3T`), or the blood
                flow was not built as a `BloodFlow`, or the blood:gas
                coefficient was not built as a `PartitionCoefficient`.
            SimulationConfigurationError: the tissue:blood coefficient lies
                outside the numerical envelope. These checks run
                before anything changes. The error is also raised when the amount
                held is already more than the capacity. Only a write that bypasses
                `__setattr__` can have stored such an amount. This method always
                writes the new amount through `__setattr__`, which refuses an
                amount greater than the capacity. It does so even at zero flow,
                where the new amount equals the amount held.
        """

        require_fraction(
            f"{self.name} arterial_partial_pressure_fraction", arterial_partial_pressure_fraction
        )
        require_time_step(f"{self.name} simulation_step_s", simulation_step_s)
        time_constant_s = self.time_constant_s(blood_flow_l_min, blood_gas_partition_coefficient)

        initial_amount_l = self.agent_amount_l
        self.agent_amount_l = exponential_approach(
            initial_amount_l,
            AgentAmount(self.capacity_l * arterial_partial_pressure_fraction),
            simulation_step_s,
            time_constant_s,
        )

        return AgentChange(self.agent_amount_l - initial_amount_l)

    def capture_state(self) -> TissueGroupState:
        """Record run state so a failed step can be rolled back."""

        return TissueGroupState(agent_amount_l=self.agent_amount_l)

    def restore_state(self, state: TissueGroupState) -> None:
        """Restore run state previously captured by `capture_state()`.

        It writes the slot directly, bypassing `__setattr__`, so that rolling
        back cannot itself raise. The reasons are those that
        `AlveolarCompartment.restore_state` gives. The amount was captured
        from this tissue, so a rollback must restore exactly that amount. A
        rollback refused partway would replace the step's own error, and
        would leave the compartments restored after this one still holding
        the failed step. The guard could refuse only if a volume or
        coefficient had been changed in the meantime so that the capacity is
        less than the stored amount. Since `PL-19Y0`, only a write that
        bypasses that value's own guard can make such a change. The quotient
        that the snapshot builds then rejects it, visibly (`PL-7DJK`;
        `PL-544D`, found at review).
        """

        object.__setattr__(self, "agent_amount_l", state.agent_amount_l)

    def reset(self) -> None:
        """Clear stored agent while preserving tissue parameters."""

        self.agent_amount_l = AgentAmount(0.0)
