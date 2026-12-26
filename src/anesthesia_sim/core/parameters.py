"""Load and validate agent, reference-patient and breathing-system parameter files.

The public types (`AgentParameters`, `ReferenceAdultParameters`,
`BreathingCircuitParameters`) are plain, frozen dataclasses with no dependency
on the validation library, so the rest of the core never imports Pydantic. The
`_AgentPayload`/`_ReferenceAdultPayload`/`_BreathingCircuitPayload` Pydantic
models exist only to validate `data/agents/*.json`, `data/patients/*.json` and
`data/machines/*.json` when those files are loaded. They are never exposed
outside this module. `parse_agent_parameters()`,
`parse_reference_adult_parameters()` and
`parse_breathing_circuit_parameters()` form the boundary between the two: each
converts a validated payload into its public type.

Every payload model is strict: it inherits `_StrictPayload`, which forbids
keys the schema does not declare, so a misspelled or obsolete key in a data
file fails the load instead of being silently discarded.

The Pydantic validators below deliberately raise bare `ValueError`s. Pydantic
collects those into a `ValidationError`, and it would not collect a project
exception raised there in the same way. Every exception this module raises to
a *caller* is a `SimulationConfigurationError`, so `core/` presents one
exception hierarchy at its boundary.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from importlib.resources import files
from math import isfinite
from typing import Annotated, Any, Final, Self

from pydantic import BaseModel, BeforeValidator, ConfigDict, field_validator, model_validator
from pydantic import ValidationError as PydanticValidationError

from anesthesia_sim.core.blood_flow import PerfusionFraction, require_perfusion_fraction
from anesthesia_sim.core.checked_number import CheckedQuantity, shown
from anesthesia_sim.core.checked_record import require_state_by_name, restored_through_checks
from anesthesia_sim.core.circuit import DeliverableFreshGasFlowRange, require_a_machine_range
from anesthesia_sim.core.concentration import (
    MINIMUM_MAC_PERCENT,
    MacMultiple,
    MacPercent,
    Percent,
    require_mac_percent,
    require_percent,
)
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.liquid_agent import (
    LiquidDensity,
    VapourPerLiquid,
    vapour_volume_per_liquid_volume,
)
from anesthesia_sim.core.numerical_envelope import (
    CompartmentVolume,
    PartitionCoefficient,
    require_coefficient,
    require_compartment_volume,
    tissue_blood_partition_coefficient,
)
from anesthesia_sim.core.rounding import FLOW_FRACTION_TOLERANCE
from anesthesia_sim.core.supported_ranges import (
    AlveolarVentilation,
    CardiacOutput,
    FreshGasFlow,
    require_alveolar_ventilation,
    require_cardiac_output,
    require_fresh_gas_flow,
)
from anesthesia_sim.core.validation import require_nonnegative_finite, require_positive_finite


@restored_through_checks
@dataclass(frozen=True, slots=True)
class SupportedSchemaVersions:
    """The `schema_version` values that one family of data files may declare.

    Each family (agents, patients and machines) has its own window of accepted
    versions, so a schema change to one family affects only that family's
    files. Until `PL-HNWX`, one module-level integer, checked by exact
    equality, served all three families. A version bump for machines alone
    would then have refused the three agent files and the patient file until
    each was edited for a change that had nothing to do with it.

    The window is inclusive. `minimum` is the oldest version still accepted,
    and `current` is the version that a file written today declares. A window
    whose two ends are equal amounts to exact equality. A window widens only
    on purpose.

    **Widening is a claim about meaning, so it has to be stated.** A file
    older than `current` is validated against today's payload model. It is
    not translated into that model, because nothing here converts one version
    into another. Such a file is therefore interpreted correctly only while
    every key it can hold still means what it meant at the file's own
    version. If a key keeps its name but changes its meaning, the older file
    loads without error and is then misinterpreted. So a window whose
    `minimum` is below `current` must say in `widened_because` why the older
    files are still interpreted correctly. A window that gives no reason is
    refused at import. The check confirms that a reason is written, not that
    it is right. Whether the reason is right remains the judgment of whoever
    reviews the version bump. What the check guarantees is that raising
    `current` alone fails loudly, rather than admitting every older file by
    default.

    Raises:
        SimulationConfigurationError: the minimum is above the current
            version, which would admit no file at all, or the window admits a
            version below `current` without saying why.
    """

    data_files: str
    minimum: int
    current: int
    widened_because: str | None = None

    def __post_init__(self) -> None:
        if self.minimum > self.current:
            raise SimulationConfigurationError(
                f"{self.data_files}: schema_version minimum {self.minimum} is above "
                f"current {self.current}, so the window admits no file"
            )

        if self.minimum < self.current and not (self.widened_because or "").strip():
            raise SimulationConfigurationError(
                f"{self.data_files}: the window admits schema_version {self.minimum} to "
                f"{self.current} without widened_because; an older file is validated "
                "against the current schema rather than translated into it, so state why "
                f"it still reads correctly, or raise minimum to {self.current} "
                "(see SupportedSchemaVersions)"
            )


#: The age, in years, at which every agent file states its MAC. The key that
#: holds it, `mac_at_age_40_percent`, names the same age, and
#: `test_the_stored_mac_key_names_the_age_it_holds` holds the two equal.
#: Mapleson 1996 gives each agent's MAC at this age (Br J Anaesth
#: 1996;76:179-185), and the agent files adopt its figures on the project
#: owner's decision of 2026-11-14 (`PL-LBVN`). Version 5 of the agent files
#: renamed the key from `mac_percent`, which named no age.
MAC_STORED_AT_AGE_YEARS: Final = 40

#: The first version of each family whose every `sources` entry must give
#: `read_depth`. That version changed nothing else (`PL-Q4B2`).
_AGENT_READ_DEPTH_FROM: Final = 6
_PATIENT_READ_DEPTH_FROM: Final = 4
_MACHINE_READ_DEPTH_FROM: Final = 4

_WIDENED_FOR_READ_DEPTH: Final = (
    "the version before this one lacks only `read_depth` in its `sources` entries, which "
    "then loads as None, meaning that the file does not say; every other key means the same"
)

AGENT_SCHEMA_VERSIONS = SupportedSchemaVersions(
    data_files="agent files (data/agents/)",
    minimum=5,
    current=6,
    widened_because=_WIDENED_FOR_READ_DEPTH,
)
PATIENT_SCHEMA_VERSIONS = SupportedSchemaVersions(
    data_files="patient files (data/patients/)",
    minimum=3,
    current=4,
    widened_because=_WIDENED_FOR_READ_DEPTH,
)
MACHINE_SCHEMA_VERSIONS = SupportedSchemaVersions(
    data_files="machine profiles (data/machines/)",
    minimum=3,
    current=4,
    widened_because=_WIDENED_FOR_READ_DEPTH,
)

# Two places enforce the rule that the tissue perfusion fractions sum to 1, and
# both should keep doing so, because defense in depth is the point. This module
# checks the data file. `PatientCompartments` checks direct construction and
# each write of a fraction. Both call `require_perfusion_fractions_sum_to_one`
# below, so the error it raises is written once (`PL-TCW5`, `PL-YHWH`). The
# allowance, `FLOW_FRACTION_TOLERANCE`, is defined in `core/rounding.py`.


def require_perfusion_fractions_sum_to_one(total_perfusion_fraction: float) -> None:
    """Refuse tissue perfusion fractions whose sum is not 1.

    The comparison is written so that a sum of NaN fails it. Written as a
    test of whether the difference exceeds the tolerance, it passed NaN,
    because every comparison with NaN is false (found at review).

    Raises:
        SimulationConfigurationError: the sum differs from 1 by more than
            `FLOW_FRACTION_TOLERANCE`, or is NaN.
    """

    if not abs(total_perfusion_fraction - 1.0) <= FLOW_FRACTION_TOLERANCE:
        raise SimulationConfigurationError(
            f"tissue perfusion fractions must sum to 1, and these sum to "
            f"{shown(total_perfusion_fraction)}"
        )


def require_one_mac_deliverable(
    mac_at_age_40_percent: Percent, max_delivered_concentration_percent: Percent
) -> None:
    """Refuse an agent whose own vaporizer cannot deliver 1 MAC, the dial a run opens at.

    `AgentUptakeSystem.from_parameters()` opens every run with the dial at 1 MAC
    for the reference adult, which is the agent's MAC at age 40
    (`core/mac.py`). So that MAC must be at or below the vaporizer's maximum.
    `AgentParameters` and the agent file's schema both call this function, so
    the record and the file must meet the same rule (`PL-YHWH`). The message
    names the MAC as the agent's own value. It does not use
    `require_within_vaporizer_maximum`'s wording, which is written for a dial
    setting that someone asked for (found at review).

    Raises:
        SimulationConfigurationError: `mac_at_age_40_percent` is above
            `max_delivered_concentration_percent`.
    """

    if mac_at_age_40_percent > max_delivered_concentration_percent:
        raise SimulationConfigurationError(
            f"mac_at_age_40_percent of {mac_at_age_40_percent:g}% is above the vaporizer "
            "maximum of "
            f"{max_delivered_concentration_percent:g}%: the agent's own vaporizer could not "
            "deliver 1 MAC, which is where a run opens"
        )


@contextmanager
def _collected_by_pydantic() -> Iterator[None]:
    """Re-raise a guard's error as the `ValueError` that Pydantic collects.

    A validator below calls the same guard as the record that the file loads
    into, so the file and the record must meet one rule. The guard raises
    `SimulationConfigurationError`, which Pydantic would not collect into its
    `ValidationError`, as the module docstring explains. So the validator
    raises the guard's message as a `ValueError` instead.
    """

    try:
        yield
    except SimulationConfigurationError as error:
        raise ValueError(str(error)) from error


#: The closed set of values that a `sources` entry's `tier` may take. They are
#: listed in the order that `docs/PARAMETERS.md` § "Source hierarchy" defines them:
#: a study that measured the quantity, a review that collected such
#: measurements without making one, and another simulator's parameter set.
#:
#: An entry carries three provenance fields, and each answers one question.
#: `tier` classifies the document. `adopted` says whether this file takes the
#: document as an authority. `authority_for` names the stored values that the
#: document is the authority for, as dotted key paths into the same file. That
#: list is the recorded link between a stored value and its source, a link
#: that only prose used to carry (`PL-9LXK`). The tier and the adoption are
#: independent, and keeping them separate is the reason for recording either.
#: Every agent file cites primary measurements that it has *not* adopted. A
#: check that looked at the tier alone would report each of those files as
#: primary-sourced, while its stored coefficients came from Gas Man. That
#: failure is what the second of that section's three rules exists to prevent.
#:
#: Where a file adopts no primary source at all, it says so in a top-level
#: `provenance_gap`, instead of leaving the silence to be mistaken for an
#: oversight. That is the third of the same three rules, and
#: `check_source_tiers` in `tools/doc_check.py` enforces it.
#:
#: `tools/doc_check.py` keeps a second copy of these values, because it must
#: run in a checkout with no virtualenv and so cannot import this package.
#: `tests/unit/test_parameters.py` fails if the two copies ever disagree.
SOURCE_TIERS: tuple[str, ...] = ("primary", "secondary", "reference-implementation")

#: How much of a source the project's reader had when the reader wrote its
#: entry (`PL-Q4B2`). The entry's note says when and by what route, and which
#: passages the reader read.
#:
#: - `full-text`: the whole document.
#: - `part`: some pages only, which the note names.
#: - `abstract`: the abstract, and none of the paper's methods or tables.
#: - `database-record`: a database's own record, which is the whole source.
#:
#: A figure taken from an abstract cannot be checked against the conditions
#: under which it was measured, so a reader who weighs a value needs to see
#: which of these the entry rests on.
READ_DEPTHS: tuple[str, ...] = ("full-text", "part", "abstract", "database-record")


@restored_through_checks
@dataclass(frozen=True, slots=True)
class SourceReference:
    """Provenance for one scientific or physiologic parameter set.

    Three fields answer three questions. `tier` classifies the *document*
    against `docs/PARAMETERS.md` § "Source hierarchy". `adopted` says whether the
    citing file takes the document as an authority. `authority_for` names the
    stored values that the document is the authority for, as dotted key paths
    into the file that cites it, such as `"tissue_groups.fat.volume_l"`. That
    list is the recorded link between a stored value and its source, a link
    that only prose used to carry (`PL-9LXK`).

    `tier` and `adopted` are independent, and neither implies the other. A
    primary measurement cited beside a stored number that it did not produce
    is `("primary", False)`. Treating it as the provenance for that number is
    the specific error that the source hierarchy exists to prevent. `adopted`
    and `authority_for`, by contrast, are required to agree. The loader
    refuses an adopted entry that names no stored value, and it refuses an
    entry that names a stored value but is not adopted. Every path must name a
    numeric value that the same file stores and that no other entry names.

    `read_depth` says how much of the document the project's reader had, as
    `READ_DEPTHS` defines it. It is None only for a file of an older version,
    which has no such field.
    """

    citation: str
    url: str
    tier: str
    adopted: bool
    authority_for: tuple[str, ...]
    note: str
    read_depth: str | None = None


@restored_through_checks
@dataclass(frozen=True, slots=True)
class MacAwakeReference:
    """Population MAC-awake for one agent, as a fraction of that agent's MAC.

    MAC-awake is the concentration at which half of a population responds to
    verbal command. That is a different endpoint from MAC's, which is
    immobility in response to surgical incision. So this is a second, lower
    reference and never a restatement of the first.

    **Stored as a fraction, never as a percent of one atmosphere.** The
    published sources express MAC-awake as a ratio to MAC. Katoh 1993 does so
    explicitly, "as a ratio to age-adjusted MAC". The fraction is the only
    form that stays correct when the MAC it multiplies changes, as it does
    with the patient's age (`core/mac.py`). Recording the absolute percent
    instead would silently tie the value to whichever MAC its own population
    was measured against. Desflurane's 2.60% is anchored to a MAC of 7.25%,
    and this project stores 6.6% at age 40. The absolute figure divided by
    the stored MAC would therefore give 0.394, against a published 0.36.
    `docs/PARAMETERS.md` § "The MAC-awake fractions" records that
    comparison.

    `mac_reference_basis` is prose rather than a number, because the two
    denominators are not the same kind of thing. Katoh's denominator is each
    patient's own age-adjusted MAC, and Chortkoff's is a single population
    figure. A fraction with no stated denominator is the "correct number with
    the wrong context" failure that `CLAUDE.md` names. So the record refuses
    a basis that is empty or only spaces, as the loader does.

    The record checks its band when it is built, by the rule that
    `mac_awake_band_fractions` states, so a record that holds a band that
    cannot be drawn does not exist. The loader checks the same rule when it
    reads a data file, and the record checks it again for a record built
    directly or restored from a copy (`PL-LHCL`). `MacMultiple` checks
    nothing, so the record also refuses a value that was built as another
    checked quantity. Sevoflurane's MAC-awake built as a `Fraction` of one
    atmosphere, 0.0061, would otherwise pass as 0.0061 of MAC, and the band
    would be drawn at 0.011% instead of 0.61% (`PL-BQ46`).

    Raises:
        TypeError: the fraction or its standard deviation was built as a
            checked quantity, such as a `Fraction`, or is not an `int` or a
            `float`, or is a `bool`, as `require_a_number` says.
        SimulationConfigurationError: the fraction is not positive and
            finite, the standard deviation is negative or not finite, either
            is an `int` too large for a `float`, the band cannot be drawn, or
            the reference basis is not a nonempty string. The band cannot be
            drawn when its lower edge is not above zero, its upper edge is not
            above its lower edge, or its upper edge is not below 1 MAC.
    """

    fraction_of_mac: MacMultiple
    standard_deviation_fraction_of_mac: MacMultiple
    mac_reference_basis: str

    def __post_init__(self) -> None:
        for name, value in (
            ("MAC-awake fraction_of_mac", self.fraction_of_mac),
            (
                "MAC-awake standard_deviation_fraction_of_mac",
                self.standard_deviation_fraction_of_mac,
            ),
        ):
            if isinstance(value, CheckedQuantity):
                raise TypeError(
                    f"{name} of {shown(value)} was built as {type(value).__name__}, and a "
                    "MAC-awake value is a multiple of MAC: give the fraction of MAC itself, "
                    "not a value checked as another quantity (core/concentration.py, "
                    "MacMultiple)"
                )

        require_positive_finite("MAC-awake fraction_of_mac", self.fraction_of_mac)
        require_nonnegative_finite(
            "MAC-awake standard_deviation_fraction_of_mac", self.standard_deviation_fraction_of_mac
        )

        try:
            mac_awake_band_fractions(
                fraction_of_mac=self.fraction_of_mac,
                standard_deviation_fraction_of_mac=self.standard_deviation_fraction_of_mac,
            )
        except ValueError as refused:
            raise SimulationConfigurationError(str(refused)) from refused

        try:
            _validate_nonempty_string(self.mac_reference_basis)
        except ValueError as refused:
            raise SimulationConfigurationError(
                f"MAC-awake mac_reference_basis {refused}, and "
                f"{shown(self.mac_reference_basis)} is not one: say which MAC the fraction is "
                'a fraction of (docs/PARAMETERS.md, "The MAC-awake fractions")'
            ) from refused


def mac_awake_band_fractions(
    *, fraction_of_mac: float, standard_deviation_fraction_of_mac: float
) -> tuple[float, float]:
    """Return the MAC-awake band's edges as fractions of MAC, lower first, or refuse the band.

    The band is the mean one standard deviation either side, so its edges are
    `fraction_of_mac - standard_deviation_fraction_of_mac` and
    `fraction_of_mac + standard_deviation_fraction_of_mac`. Both edges are
    drawn, so both are values a user acts on. This function is the one
    statement of which bands can be drawn. The loader's `_MacAwakePayload`
    calls it when it reads a data file, `MacAwakeReference` calls it whenever
    a record is built, and `mac_awake_band_percent` in `app/formatting.py`
    calls it before it places the band on the chart. So a band that one
    accepts cannot be refused by another (`PL-WRVX`, `PL-LHCL`).

    Every argument is keyword-only. The mean and its standard deviation are
    two dimensionless numbers of the same magnitude, so a positional call is
    one transposition away from a band centered on the spread.

    Raises:
        ValueError: If either number is not finite, if the lower edge is not
            strictly above zero, if the upper edge is not strictly above the
            lower edge, or if the upper edge is not strictly below 1 MAC. A
            lower edge at or below zero is not a concentration. A negative
            standard deviation would put the upper edge first. A standard
            deviation too small to separate the two edges in floating point
            leaves no band to draw. An upper edge at or above 1 MAC would put
            the awakening reference on top of the anesthetizing one. That
            contradicts what MAC-awake is, and it would hide the decrease
            from MAC to MAC-awake that the two references exist to show.
    """

    if not (isfinite(fraction_of_mac) and isfinite(standard_deviation_fraction_of_mac)):
        raise ValueError(
            "the MAC-awake band's fraction and standard deviation must be finite, got "
            f"{shown(fraction_of_mac)} and {shown(standard_deviation_fraction_of_mac)}"
        )

    lower = fraction_of_mac - standard_deviation_fraction_of_mac
    upper = fraction_of_mac + standard_deviation_fraction_of_mac

    if not lower > 0.0:
        raise ValueError(
            "the MAC-awake band's lower edge must be strictly positive, got "
            f"{shown(fraction_of_mac)} - {shown(standard_deviation_fraction_of_mac)}"
        )

    if not upper > lower:
        raise ValueError(
            "the MAC-awake band's upper edge must lie above its lower edge, got "
            f"{shown(fraction_of_mac)} ± {shown(standard_deviation_fraction_of_mac)}"
        )

    if not upper < 1.0:
        raise ValueError(
            "the MAC-awake band's upper edge must lie below 1 MAC, got "
            f"{shown(fraction_of_mac)} + {shown(standard_deviation_fraction_of_mac)}, "
            f"which is {upper:.3g} MAC"
        )

    return lower, upper


@restored_through_checks
@dataclass(frozen=True, slots=True)
class AgentParameters:
    """Validated partition parameters for one volatile anesthetic.

    `parse_agent_parameters()` builds this record from `_AgentPayload`, which
    validates the file and is then discarded. The two types share some field
    names on purpose. `_StrictPayload` explains why that is a boundary rather
    than duplication.

    The four partition coefficients are `PartitionCoefficient`s. A
    `PartitionCoefficient` can be built only from a value inside the numerical
    envelope that `core/numerical_envelope.py` defines. The three tissue:blood
    coefficients derived from the four are `PartitionCoefficient`s too. Two
    coefficients inside the envelope can form a quotient outside it. So each
    quotient is formed and checked when the record is built, as well as
    wherever it is read (`PL-QX2G`).

    `molar_mass_g_mol` and `liquid_density` describe the agent as a liquid.
    No uptake equation uses them. `vapour_volume_per_liquid_volume` is
    derived from them, and it converts an amount of agent vapor into the
    milliliters of liquid it came from (`core/liquid_agent.py`, `PL-KZ99`).

    Raises:
        TypeError: a partition coefficient was not built as a
            `PartitionCoefficient`. Also raised when
            `max_delivered_concentration_percent` was not built as a
            `Percent`, or `mac_at_age_40_percent` was not built as a
            `MacPercent`. A
            `Fraction` and a bare `float` are both refused
            (`core/concentration.py`'s `require_percent` and
            `require_mac_percent`). Each value's range was checked when it was
            built, so nothing here checks it again. A MAC passed in as a
            fraction would be a hundred times too small, and every MAC multiple
            shown divides by it (`PL-4R3W`). Also raised when `liquid_density`
            is not a `LiquidDensity`, or `mac_awake` is not a
            `MacAwakeReference`. Each of the two checks its own fields when it
            is built.
        SimulationConfigurationError: `max_delivered_concentration_percent`
            is zero. A vaporizer that delivers nothing has no dial to set. A
            `Percent` refuses a negative value when it is built, so zero is the
            only non-positive value it can hold. Also raised when
            `mac_at_age_40_percent` is above the vaporizer maximum. A run
            opens at 1 MAC
            (`AgentUptakeSystem.for_agent`), and a dial cannot be set above the
            vaporizer maximum. So such a run would open at a dial setting that
            the vaporizer cannot deliver (`PL-HPKK`). The loader's
            `_mac_at_age_40_must_not_exceed_vaporizer_max` refuses such a MAC in
            a file, and this check refuses it in a record built any other way.
            Also raised when a tissue:blood coefficient is outside the
            numerical envelope, when `molar_mass_g_mol` is not positive and
            finite, or when the density and the molar mass give a
            vapor-to-liquid ratio that is not a positive finite number. A zero
            MAC cannot reach this record, because a `MacPercent` refuses zero
            when it is built. For a shipped file, the loader's
            `PositivePercent` refuses a zero MAC before that. Every MAC multiple
            shown is a concentration divided by the MAC, and the MAC is the
            number in the `1 MAC = x%` reference beside the chart (`PL-0FJ8`,
            `PL-F9TC`).
    """

    schema_version: int
    id: str
    display_name: str
    blood_gas_partition_coefficient: PartitionCoefficient
    vessel_rich_tissue_gas_partition_coefficient: PartitionCoefficient
    muscle_tissue_gas_partition_coefficient: PartitionCoefficient
    fat_tissue_gas_partition_coefficient: PartitionCoefficient
    max_delivered_concentration_percent: Percent
    mac_at_age_40_percent: MacPercent
    """The agent's MAC at age 40, as a percent of one atmosphere (Mapleson 1996).

    It is not the MAC a run divides by. `core/mac.py`'s `mac_for_patient`
    builds that one from this value and the patient, so that a MAC for
    another age changes that one function and no reader of it.
    """
    mac_awake: MacAwakeReference
    molar_mass_g_mol: float
    liquid_density: LiquidDensity
    sources: tuple[SourceReference, ...]
    # The reason no primary source is adopted, if none is, or `None` if one is.
    # See `SOURCE_TIERS` above for what the pair of fields is separating.
    provenance_gap: str | None

    def __post_init__(self) -> None:
        require_coefficient("blood_gas_partition_coefficient", self.blood_gas_partition_coefficient)
        require_coefficient(
            "vessel_rich_tissue_gas_partition_coefficient",
            self.vessel_rich_tissue_gas_partition_coefficient,
        )
        require_coefficient(
            "muscle_tissue_gas_partition_coefficient", self.muscle_tissue_gas_partition_coefficient
        )
        require_coefficient(
            "fat_tissue_gas_partition_coefficient", self.fat_tissue_gas_partition_coefficient
        )
        # Each quotient is formed once here, so that a record whose coefficients make a
        # tissue:blood coefficient outside the envelope is refused when it is built.
        _ = (
            self.vessel_rich_tissue_blood_partition_coefficient,
            self.muscle_tissue_blood_partition_coefficient,
            self.fat_tissue_blood_partition_coefficient,
        )
        require_percent(
            "max_delivered_concentration_percent", self.max_delivered_concentration_percent
        )
        require_mac_percent("mac_at_age_40_percent", self.mac_at_age_40_percent)
        require_positive_finite(
            "max_delivered_concentration_percent", self.max_delivered_concentration_percent
        )
        require_one_mac_deliverable(
            self.mac_at_age_40_percent, self.max_delivered_concentration_percent
        )

        if not isinstance(self.liquid_density, LiquidDensity):
            raise TypeError(
                "liquid_density must be a LiquidDensity, which checks its own fields, and "
                f"{shown(self.liquid_density)} has type {type(self.liquid_density).__name__}"
            )

        if not isinstance(self.mac_awake, MacAwakeReference):
            raise TypeError(
                "mac_awake must be a MacAwakeReference, which checks its own band, and "
                f"{shown(self.mac_awake)} has type {type(self.mac_awake).__name__}"
            )

        # Compute the vapor-per-liquid volume ratio once here, just as the tissue:blood
        # quotients are computed above. A density and a molar mass whose ratio is not a
        # positive finite number are then rejected when this record is built, not at
        # the first conversion that uses the ratio. Computing the ratio also checks that
        # the molar mass is positive and finite.
        _ = self.vapour_volume_per_liquid_volume

    @property
    def vapour_volume_per_liquid_volume(self) -> VapourPerLiquid:
        """Derive the milliliters of vapor that one milliliter of this liquid agent gives."""

        return vapour_volume_per_liquid_volume(self.liquid_density, self.molar_mass_g_mol)

    @property
    def vessel_rich_tissue_blood_partition_coefficient(self) -> PartitionCoefficient:
        """Derive tissue:blood as tissue:gas / blood:gas, rather than storing it redundantly."""

        return tissue_blood_partition_coefficient(
            self.vessel_rich_tissue_gas_partition_coefficient,
            self.blood_gas_partition_coefficient,
            name="vessel_rich_tissue_blood_partition_coefficient",
        )

    @property
    def muscle_tissue_blood_partition_coefficient(self) -> PartitionCoefficient:
        """Derive tissue:blood as tissue:gas / blood:gas, rather than storing it redundantly."""

        return tissue_blood_partition_coefficient(
            self.muscle_tissue_gas_partition_coefficient,
            self.blood_gas_partition_coefficient,
            name="muscle_tissue_blood_partition_coefficient",
        )

    @property
    def fat_tissue_blood_partition_coefficient(self) -> PartitionCoefficient:
        """Derive tissue:blood as tissue:gas / blood:gas, rather than storing it redundantly."""

        return tissue_blood_partition_coefficient(
            self.fat_tissue_gas_partition_coefficient,
            self.blood_gas_partition_coefficient,
            name="fat_tissue_blood_partition_coefficient",
        )


@restored_through_checks
@dataclass(frozen=True, slots=True)
class ReferenceAdultParameters:
    """Validated physiologic defaults for the v0.1.0 reference adult.

    `parse_reference_adult_parameters()` builds this record from
    `_ReferenceAdultPayload`, which validates the file and is then discarded.
    See `_StrictPayload` for why the pair of types exists.

    The five volumes are `CompartmentVolume`s, built only inside the
    numerical envelope (`core/numerical_envelope.py`, `PL-QX2G`). The three
    perfusion fractions are `PerfusionFraction`s, built only above 0 and at
    most 1 (`core/blood_flow.py`, `PL-GKG4`). The default alveolar ventilation
    and cardiac output are an `AlveolarVentilation` and a `CardiacOutput`,
    built only inside their supported ranges when the file is read
    (`core/supported_ranges.py`, `PL-LHCL`). Both supported ranges start at
    zero, so the two types accept a default of zero. The record therefore
    checks the weight and both default flows as positive and finite, as the
    loader does.

    Raises:
        TypeError: a volume was not built as a `CompartmentVolume`, a
            perfusion fraction as a `PerfusionFraction`, or a default flow as
            its checked type, or the weight is not an `int` or a `float`.
        SimulationConfigurationError: the weight or a default flow is not
            positive and finite.
    """

    schema_version: int
    id: str
    display_name: str
    weight_kg: float
    alveolar_gas_volume_l: CompartmentVolume
    venous_pool_volume_l: CompartmentVolume
    default_alveolar_ventilation_l_min: AlveolarVentilation
    default_cardiac_output_l_min: CardiacOutput
    vessel_rich_volume_l: CompartmentVolume
    vessel_rich_perfusion_fraction: PerfusionFraction
    muscle_volume_l: CompartmentVolume
    muscle_perfusion_fraction: PerfusionFraction
    fat_volume_l: CompartmentVolume
    fat_perfusion_fraction: PerfusionFraction
    sources: tuple[SourceReference, ...]
    # The reason no primary source is adopted, if none is, or `None` if one is.
    # See `SOURCE_TIERS` above for what the pair of fields is separating.
    provenance_gap: str | None

    def __post_init__(self) -> None:
        for field in (
            "alveolar_gas_volume_l",
            "venous_pool_volume_l",
            "vessel_rich_volume_l",
            "muscle_volume_l",
            "fat_volume_l",
        ):
            require_compartment_volume(field, getattr(self, field))

        for field in (
            "vessel_rich_perfusion_fraction",
            "muscle_perfusion_fraction",
            "fat_perfusion_fraction",
        ):
            require_perfusion_fraction(field, getattr(self, field))

        require_positive_finite("weight_kg", self.weight_kg)
        require_alveolar_ventilation(self.default_alveolar_ventilation_l_min)
        require_positive_finite(
            "default_alveolar_ventilation_l_min", self.default_alveolar_ventilation_l_min
        )
        require_cardiac_output(self.default_cardiac_output_l_min)
        require_positive_finite("default_cardiac_output_l_min", self.default_cardiac_output_l_min)

    @property
    def total_perfusion_fraction(self) -> float:
        """Sum the tissue-group perfusion fractions, which must equal 1 within tolerance."""

        return (
            self.vessel_rich_perfusion_fraction
            + self.muscle_perfusion_fraction
            + self.fat_perfusion_fraction
        )


@restored_through_checks
@dataclass(frozen=True, slots=True)
class BreathingCircuitParameters:
    """Validated breathing-system parameters: what is in front of the patient.

    This is a third kind of parameter set beside `AgentParameters` and
    `ReferenceAdultParameters`, because circuit volume and fresh gas flow
    belong to neither. They describe the breathing system in front of the
    patient: its volume, and the flow a run opens at, which a profile may leave
    to the run to choose (`PL-QW19`). A file that stored them with either of
    the other two would say something false about where they came from. The
    reference adult's eleven values are one product's default *patient*, and
    these are that product's default *breathing system*.

    Both values were hardcoded as `BreathingCircuit` field defaults until
    `PL-4YY1`. That put them beyond what `check_provenance` in
    `tools/doc_check.py` could check. That check walks data files in both
    directions, so it cannot see a constant that never entered one. The only
    tool built to catch a missing citation therefore could not see the two
    constants that set the machine's own wash-in time constant.
    """

    schema_version: int
    id: str
    display_name: str
    # The whole circuit volume V_C: apparatus plus patient circuit. It is never
    # a manufacturer's published apparatus volume, which leaves out the patient
    # circuit. `_BreathingCircuitPayload` says what a profile author adds to
    # such a figure, and why nothing in the tree could tell the two apart
    # (`PL-TBMX`). It is a `CompartmentVolume`, built only inside the numerical
    # envelope (`core/numerical_envelope.py`, `PL-QX2G`).
    circuit_volume_l: CompartmentVolume
    # The flow this profile opens a run at, or `None` if it states none.
    # `None` means *this profile states no startup flow*, never *this machine
    # has none*. No source the machine survey reached gives a startup flow,
    # and it read no manufacturer's manual. A run built
    # from a profile that states none opens instead at
    # `TEACHING_DEFAULT_FRESH_GAS_FLOW_L_MIN` in `core/circuit.py`, whose
    # docstring gives its authority (`PL-QW19`). A flow it states is a
    # `FreshGasFlow`, built only inside the supported range when the file is
    # read (`core/supported_ranges.py`, `PL-LHCL`).
    default_fresh_gas_flow_l_min: FreshGasFlow | None
    # The range this machine's flowmeters can actually set, or `None` if the
    # profile declares no range. `None` means the profile makes no claim, not
    # that the machine is known to be unlimited. With `None`, the model's
    # envelope in `core/supported_ranges.py` is the only bound. The shipped
    # profile records exactly that, with its reason (`PL-8PS6`).
    deliverable_fresh_gas_flow_range: DeliverableFreshGasFlowRange | None
    sources: tuple[SourceReference, ...]
    # The reason no primary source is adopted, if none is, or `None` if one is.
    # No source of any tier is adopted for either value here, as the file's
    # own entry says.
    provenance_gap: str | None

    def __post_init__(self) -> None:
        """Require the circuit volume and any opening flow as their checked types.

        Raises:
            TypeError: `circuit_volume_l` was not built as a
                `CompartmentVolume` (`core/numerical_envelope.py`), a stated
                `default_fresh_gas_flow_l_min` was not built as a
                `FreshGasFlow` (`core/supported_ranges.py`), or a declared
                `deliverable_fresh_gas_flow_range` is not a
                `DeliverableFreshGasFlowRange`, which checks its own bounds.
                `require_a_machine_range` in `core/circuit.py` makes that
                last check for the record and for a run.
            SimulationConfigurationError: a stated default flow is not
                positive and finite, as the loader also requires. The
                supported range starts at zero, so a `FreshGasFlow` alone
                accepts a default of zero.
        """

        require_compartment_volume("circuit_volume_l", self.circuit_volume_l)

        if self.default_fresh_gas_flow_l_min is not None:
            require_fresh_gas_flow(self.default_fresh_gas_flow_l_min)
            require_positive_finite(
                "default_fresh_gas_flow_l_min", self.default_fresh_gas_flow_l_min
            )

        require_a_machine_range(self.deliverable_fresh_gas_flow_range)


def _validate_nonempty_string(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("must be a nonempty string")

    return value


def _validate_source_tier(value: object) -> str:
    text = _validate_nonempty_string(value)

    if text not in SOURCE_TIERS:
        raise ValueError(f"tier must be one of {list(SOURCE_TIERS)}, not {text!r}")

    return text


def _validate_read_depth(value: object) -> str:
    if not isinstance(value, str) or value not in READ_DEPTHS:
        raise ValueError(f"read_depth must be one of {list(READ_DEPTHS)}, not {value!r}")

    return value


def _validate_bool(value: object) -> bool:
    """Reject anything but a JSON boolean, including 0, 1 and \"true\".

    Pydantic would coerce all three. A source entry that declares
    `"adopted": "false"` and loads as *true* would silently invert a
    provenance claim. `_StrictPayload` exists to prevent that class of failure.
    """

    if not isinstance(value, bool):
        raise ValueError("must be true or false")

    return value


def _validate_optional_nonempty_string(value: object) -> str | None:
    if value is None:
        return None

    return _validate_nonempty_string(value)


def _validate_schema_version(value: object, supported: SupportedSchemaVersions) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("schema_version must be an integer")

    if not supported.minimum <= value <= supported.current:
        accepted = (
            f"{supported.current}"
            if supported.minimum == supported.current
            else f"{supported.minimum} to {supported.current}"
        )
        raise ValueError(
            f"unsupported schema_version: {value}; this build reads "
            f"{supported.data_files} at schema_version {accepted} "
            "(see SupportedSchemaVersions in core/parameters.py)"
        )

    return value


# One function per family. Each names its window in its body, so the window is
# looked up when a file is validated rather than captured when this module loads.
def _validate_agent_schema_version(value: object) -> int:
    return _validate_schema_version(value, AGENT_SCHEMA_VERSIONS)


def _validate_patient_schema_version(value: object) -> int:
    return _validate_schema_version(value, PATIENT_SCHEMA_VERSIONS)


def _validate_machine_schema_version(value: object) -> int:
    return _validate_schema_version(value, MACHINE_SCHEMA_VERSIONS)


def _validate_positive_finite(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("must be a number")

    numeric_value = float(value)

    if not isfinite(numeric_value) or numeric_value <= 0.0:
        raise ValueError("must be positive and finite")

    return numeric_value


def _validate_nonnegative_finite(value: object) -> float:
    """Like `_validate_positive_finite`, but also accept zero.

    This is a separate function rather than a flag, because zero is
    meaningful for exactly one kind of value here and meaningless for the
    rest. A machine whose common gas outlet has a true off position declares
    a minimum deliverable flow of 0.0. A volume or a partition coefficient of
    zero, by contrast, means the file is broken.
    """

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("must be a number")

    numeric_value = float(value)

    if not isfinite(numeric_value) or numeric_value < 0.0:
        raise ValueError("must be nonnegative and finite")

    return numeric_value


def _validate_finite(value: object) -> float:
    """Like `_validate_positive_finite`, but accept any sign, as a Celsius temperature may have."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("must be a number")

    numeric_value = float(value)

    if not isfinite(numeric_value):
        raise ValueError("must be finite")

    return numeric_value


def _validate_positive_fraction(value: object) -> float:
    numeric_value = _validate_positive_finite(value)

    if numeric_value > 1.0:
        raise ValueError("must not exceed 1")

    return numeric_value


def _validate_positive_percent(value: object) -> float:
    numeric_value = _validate_positive_finite(value)

    if numeric_value > 100.0:
        raise ValueError("must not exceed 100")

    return numeric_value


def _validate_mac_percent(value: object) -> float:
    numeric_value = _validate_positive_percent(value)

    if numeric_value < MINIMUM_MAC_PERCENT:
        raise ValueError(
            f"must be at least {MINIMUM_MAC_PERCENT:.2g}, because 100 divided by a smaller "
            "MAC is larger than any number the simulator holds"
        )

    return numeric_value


NonEmptyString = Annotated[str, BeforeValidator(_validate_nonempty_string)]
OptionalNonEmptyString = Annotated[str | None, BeforeValidator(_validate_optional_nonempty_string)]
SourceTier = Annotated[str, BeforeValidator(_validate_source_tier)]
ReadDepth = Annotated[str | None, BeforeValidator(_validate_read_depth)]
DeclaredBool = Annotated[bool, BeforeValidator(_validate_bool)]
AgentSchemaVersion = Annotated[int, BeforeValidator(_validate_agent_schema_version)]
PatientSchemaVersion = Annotated[int, BeforeValidator(_validate_patient_schema_version)]
MachineSchemaVersion = Annotated[int, BeforeValidator(_validate_machine_schema_version)]
PositiveFinite = Annotated[float, BeforeValidator(_validate_positive_finite)]
Finite = Annotated[float, BeforeValidator(_validate_finite)]
NonNegativeFinite = Annotated[float, BeforeValidator(_validate_nonnegative_finite)]
PositiveFraction = Annotated[float, BeforeValidator(_validate_positive_fraction)]
MacPercentInFile = Annotated[float, BeforeValidator(_validate_mac_percent)]
PositivePercent = Annotated[float, BeforeValidator(_validate_positive_percent)]
"""**A new field in this file takes its type from its layer, not from its quantity** (`PL-KL2Q`).

Two overlapping sets of types meet here, and they do different halves of one
job. The `Positive*` aliases above are Pydantic `BeforeValidator`s. They check
a range at parse time, and `mypy` sees them as plain `float`.
`core/concentration.py`'s `Fraction`, `Percent` and `MacMultiple` keep the
dimensionless conventions apart at every call site. `Fraction` and `Percent`
are also checked when built, against the whole of their range (0 through 1,
0 through 100, zero included). `MacMultiple` is a `NewType` that checks nothing
at runtime (`PL-4R3W`). Which type a field takes depends on its layer, not on
its quantity:

- **A `_...Payload` field takes a `Positive*` alias.** The payload's job is to
  refuse a bad file, and the payload is discarded immediately afterwards. A
  type that marks a boundary therefore gains nothing on a value that is about
  to be thrown away.
- **A public dataclass field takes a type from `core/concentration.py`.** A
  volume or a partition coefficient takes the numerical envelope's type
  instead (`core/numerical_envelope.py`, `PL-QX2G`). The public types are what
  the rest of the application holds. They are therefore where a conversion can
  be missed, and where a marked boundary is worth having.
  `parse_agent_parameters` and `parse_reference_adult_parameters` are the only
  places where a value crosses from one layer to the other. They wrap each
  value explicitly, as in `MacPercent(model.mac_at_age_40_percent)` and
  `MacMultiple(model.mac_awake.fraction_of_mac)`. A `Percent` built there
  cannot refuse a value that `PositivePercent` accepted, because the range of
  `PositivePercent` lies inside the range of `Percent`. A `MacPercent` also
  refuses a MAC below `MINIMUM_MAC_PERCENT`, so the file's MAC takes
  `MacPercentInFile`, which refuses the same values. The payload's check is
  the stricter one, and it is the one whose error names the file.
- **A perfusion fraction takes `PositiveFraction` in the payload and
  `PerfusionFraction` on the public side** (`core/blood_flow.py`, `PL-GKG4`).
  A tissue group's blood flow is built only from a cardiac output and a
  `PerfusionFraction`, so the fraction is checked once, where it is built. It
  has a type of its own because every number in `core/` is to get one
  (`PL-LHCL`).

**Merging the two sets would remove the boundary between them.**
`Annotated[Fraction, BeforeValidator(_validate_positive_fraction)]` would
validate and keep conventions apart in one annotation. But the payload would
then carry the public type, so nothing would distinguish a value that has
passed through `parse_*` from one that has not. `_StrictPayload`'s docstring
calls that boundary deliberate.
"""


class _StrictPayload(BaseModel):
    """Base class for every parameter-file schema, which is used only while a file loads.

    **Why a `_...Payload` exists beside a public dataclass.** Each payload
    model below is paired with a public, frozen type that does not depend on
    Pydantic: `_AgentPayload` with `AgentParameters`, and
    `_ReferenceAdultPayload` with `ReferenceAdultParameters`. The pairing is
    deliberate. It is not duplication that nobody got round to removing
    (PL-007). Two benefits follow from it, and merging the pair would lose
    both:

    - *The rest of `core/` never imports Pydantic.* A payload exists only
      while a file loads. It validates one JSON document.
      `parse_agent_parameters()` or `parse_reference_adult_parameters()` then
      converts it into the public type and discards it. Every other module
      holds the plain dataclass. If the validators were put on the public type
      instead, the validation library would become a dependency of the
      compartments, the controller and the tests.
    - *The two types do not have the same shape.* A payload mirrors the file,
      and the public type has the form the model wants. `_AgentPayload` nests
      three coefficients under `tissue_gas_partition_coefficients`, where
      `AgentParameters` carries them flat and adds the tissue:blood ratios it
      derives from them. `_ReferenceAdultPayload` nests six values under
      `tissue_groups`, where `ReferenceAdultParameters` carries them flat. The
      `parse_*` functions perform that mapping. Fields that look copied are
      the ones where the file's shape and the model's happen to agree.

    So a change that merges a pair is not a simplification. It couples
    `core/` to the validation library, and it lets the JSON layout dictate
    the type the simulation reads.

    **Strictness.** By default, Pydantic silently discards an unknown key. In
    this repository that would let a data file document one model while the
    app runs another. A renamed field, a variant with a units suffix, a
    misspelled duplicate, or a field from a schema version this loader does
    not implement would all load without error and have no effect. A
    misspelling that *removes* a required key is already caught as a missing
    field. Forbidding unknown keys catches the other half.

    **Frozen.** Several payloads check a rule across their fields, such as
    the tissue perfusion fractions summing to 1. Pydantic runs those checks
    when the payload is built and, by default, not when a field is written
    afterwards. A payload is read once and never written, so a later write is
    refused outright rather than checked (`PL-N7MM`).

    Every payload model below inherits from this class rather than setting
    `model_config` itself. A model added later is therefore strict by
    default, rather than only if someone remembers. Two tests in
    `tests/unit/test_parameters.py` walk this class's subclasses. One
    enforces that strictness. The other enforces that each subclass has a
    docstring, so a payload added later arrives explained rather than
    looking like duplication to whoever meets it next.

    The first bullet above is enforced by a check, not only stated.
    `tools/import_boundary_check.py`, which runs in `make check`, fails the
    build on a `pydantic` import anywhere under `src/anesthesia_sim/` other
    than this module, and names this module as the only exception. Before
    that check existed, the claim was prose that nothing checked after it was
    written. A Pydantic import in a compartment module would have made this
    paragraph false while it still looked verified. A false claim that looks
    verified is worse than the coupling it describes (PL-Y0RZ).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    def __getstate__(self) -> dict[Any, Any]:
        """Return the payload's fields by name, as plain data, for a pickle (`PL-HXNL`)."""

        return self.model_dump()

    def __setstate__(self, state: object) -> None:
        """Rebuild an unpickled payload by validating its saved fields again.

        Pydantic's own `__setstate__` writes the saved fields straight into
        the payload, so no validator runs. This one validates the saved fields
        as a new payload, which runs every check that loading a file runs, and
        then takes that payload's state.

        Raises:
            TypeError: `state` is not a dict holding exactly the payload's
                field names (`require_state_by_name`).
            pydantic.ValidationError: a validator refuses a saved value.
        """

        by_name = require_state_by_name(self, state, tuple(type(self).model_fields))
        validated = type(self).model_validate(by_name)

        super().__setstate__(BaseModel.__getstate__(validated))

    def __copy__(self) -> Self:
        """Return a copy built by validating this payload's fields again.

        Pydantic's own `__copy__` and `__deepcopy__` copy the fields without
        running a validator, and neither calls `__setstate__`.
        """

        return type(self).model_validate(self.model_dump())

    def __deepcopy__(self, memo: dict[int, Any] | None = None) -> Self:
        """Return a copy built by validating this payload's fields again, as `__copy__` does."""

        return self.__copy__()


class _SourcePayload(_StrictPayload):
    """Load-time schema for one `sources` entry, converted to `SourceReference`.

    `tier`, `adopted` and `authority_for` are required rather than given
    defaults. A default would let a source added later be classified silently
    by whoever wrote this line, rather than by whoever read the paper. Any
    value a default could pick ("primary", "not adopted", or the authority for
    nothing) would be wrong in one direction or the other. All three are cheap
    to state and none can be guessed, so the schema requires them.

    `adopted` is kept beside `authority_for` even though the list alone
    implies it, and the two must agree. An adopted entry must name at least
    one stored value, and an entry that names one must be adopted. An edit
    that changes one field without the other then fails the load, rather than
    leaving the two in disagreement. Checking whether each path names a value
    the file stores, and whether another entry names it too, needs the whole
    file, so `_validate_authority_for_paths` makes those checks.

    `read_depth` has a default because an older version of each family has no
    such field. Its default, None, claims nothing about the source. Whether the
    entry must give it depends on the file's version, so
    `_validate_read_depths_given` checks that.
    """

    citation: NonEmptyString
    url: NonEmptyString
    tier: SourceTier
    adopted: DeclaredBool
    authority_for: list[NonEmptyString]
    read_depth: ReadDepth = None
    note: NonEmptyString

    @model_validator(mode="after")
    def _adopted_must_agree_with_authority_for(self) -> _SourcePayload:
        """Reject an adopted entry that names no stored value, and an unadopted one that does."""

        if self.adopted and not self.authority_for:
            raise ValueError(
                f"sources entry {_short_citation(self.citation)!r} is adopted but its "
                "authority_for names no stored value; name the values it is the authority "
                "for, or set adopted to false (see SourceReference in core/parameters.py)"
            )

        if self.authority_for and not self.adopted:
            raise ValueError(
                f"sources entry {_short_citation(self.citation)!r} is not adopted but its "
                f"authority_for names {self.authority_for}; the authority for a stored value "
                "is adopted, so set adopted to true or empty the list "
                "(see SourceReference in core/parameters.py)"
            )

        return self

    @model_validator(mode="after")
    def _authority_for_must_not_repeat_a_path(self) -> _SourcePayload:
        repeated = sorted(path for path, count in Counter(self.authority_for).items() if count > 1)

        if repeated:
            raise ValueError(
                f"sources entry {_short_citation(self.citation)!r} names {repeated} more than "
                "once in authority_for"
            )

        return self


#: Top-level keys of a data file that store no parameter value: its format
#: version, its identity and its provenance. An `authority_for` path names a
#: stored value, so none of these can be one.
_NON_PARAMETER_KEYS = frozenset(
    {"schema_version", "id", "display_name", "sources", "provenance_gap"}
)

#: How much of a citation an error message quotes to name a `sources` entry.
#: Forty characters, cut back to the end of a word, give a name that is unique
#: within every shipped file.
_SHORT_CITATION_LENGTH = 40


def _short_citation(citation: str) -> str:
    """Name a `sources` entry by the opening words of its citation."""

    if len(citation) <= _SHORT_CITATION_LENGTH:
        return citation

    return citation[:_SHORT_CITATION_LENGTH].rsplit(" ", 1)[0].rstrip(",.;:") + "..."


def _stored_value_paths(payload: BaseModel, prefix: str = "") -> Iterator[str]:
    """Yield every numeric value a validated data file stores, as a dotted key path.

    Paths are written the way `authority_for` writes them, for example
    `tissue_groups.fat.volume_l`. They are taken from the validated payload
    rather than the raw JSON. The two have the same keys, because
    `extra="forbid"` admits no key that the schema does not declare. An
    optional value that the file omits or writes as `null` stores nothing and
    is not yielded.
    """

    for name in type(payload).model_fields:
        if not prefix and name in _NON_PARAMETER_KEYS:
            continue

        value = getattr(payload, name)
        path = f"{prefix}.{name}" if prefix else name

        if isinstance(value, BaseModel):
            yield from _stored_value_paths(value, path)
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            yield path


def _validate_authority_for_paths(
    payload: _AgentPayload | _ReferenceAdultPayload | _BreathingCircuitPayload, data_files: str
) -> None:
    """Reject an `authority_for` path that names no stored value, or one named twice.

    This function checks the file-level half of the rules that `_SourcePayload`
    states, and every family of data file uses it. A path must name a numeric
    value that this same file stores. It must never name one of
    `_NON_PARAMETER_KEYS`, or a group such as `mac_awake`, because each value
    in a group can have a different authority. No value may be named by two
    entries, because a stored number was taken from one source.

    Raises:
        ValueError: a path names nothing this file stores as a number, or two
            entries name the same path. Pydantic collects it, and the
            `parse_*` function reraises it as `SimulationConfigurationError`.
    """

    stored = tuple(_stored_value_paths(payload))
    claimed_by: dict[str, str] = {}

    for index, source in enumerate(payload.sources):
        # Name the entry by its index as well as its citation, because two
        # papers by one group can share every word that a short citation keeps.
        entry = f"sources[{index}] ({_short_citation(source.citation)!r})"

        for path in source.authority_for:
            if path not in stored:
                raise ValueError(
                    f"{payload.id!r} in {data_files}: {entry} names {path!r} "
                    "in authority_for, which is not a numeric parameter value this file "
                    f"stores; expected one of {list(stored)}"
                )

            if path in claimed_by:
                raise ValueError(
                    f"{payload.id!r} in {data_files}: {path!r} is named in authority_for by "
                    f"both {claimed_by[path]} and {entry}; a stored value has one "
                    "authority (see SourceReference in core/parameters.py)"
                )

            claimed_by[path] = entry


def _validate_read_depths_given(
    payload: _AgentPayload | _ReferenceAdultPayload | _BreathingCircuitPayload,
    data_files: str,
    required_from: int,
) -> None:
    """Reject a source with no `read_depth` in a file whose version requires one.

    Raises:
        ValueError: the file's `schema_version` is `required_from` or later and
            an entry does not say how much of its source was read. Pydantic
            collects it, and the `parse_*` function reraises it as
            `SimulationConfigurationError`.
    """

    if payload.schema_version < required_from:
        return

    for index, source in enumerate(payload.sources):
        if source.read_depth is None:
            raise ValueError(
                f"{payload.id!r} in {data_files}: sources[{index}] "
                f"({_short_citation(source.citation)!r}) has no read_depth, which "
                f"schema_version {required_from} and later require; expected one of "
                f"{list(READ_DEPTHS)}"
            )


def _validate_sources_nonempty(value: list[_SourcePayload]) -> list[_SourcePayload]:
    if not value:
        raise ValueError("sources must contain at least one reference")

    return value


Sources = Annotated[list[_SourcePayload], BeforeValidator(_validate_sources_nonempty)]


class _TissueGasPartitionCoefficientsPayload(_StrictPayload):
    """The file's nested form of three coefficients that `AgentParameters` stores flat."""

    vessel_rich: PositiveFinite
    muscle: PositiveFinite
    fat: PositiveFinite


class _MacAwakePayload(_StrictPayload):
    """Load-time schema for one agent's `mac_awake`, converted to `MacAwakeReference`.

    The payload is discarded after the conversion.
    """

    fraction_of_mac: PositiveFraction
    standard_deviation_fraction_of_mac: PositiveFraction
    mac_reference_basis: NonEmptyString

    @model_validator(mode="after")
    def _band_must_lie_strictly_between_zero_and_one_mac(self) -> _MacAwakePayload:
        """Reject a band that cannot be drawn, by the rule `mac_awake_band_fractions` states.

        The rule is that function's, so the chart and the loader cannot
        disagree about which bands can be drawn (`PL-WRVX`).
        """

        mac_awake_band_fractions(
            fraction_of_mac=self.fraction_of_mac,
            standard_deviation_fraction_of_mac=self.standard_deviation_fraction_of_mac,
        )

        return self


class _LiquidDensityPayload(_StrictPayload):
    """Load-time schema for one agent's `liquid_density`, converted to `LiquidDensity`.

    The payload builds the `LiquidDensity` record once, while it validates the
    file. So one rule checks both the file and the record. A density measured
    at a temperature other than the model's reference temperature is refused,
    and the error names the file's key.
    """

    g_ml: PositiveFinite
    standard_deviation_g_ml: NonNegativeFinite
    measured_at_celsius: Finite

    @model_validator(mode="after")
    def _must_be_measured_at_the_reference_temperature(self) -> _LiquidDensityPayload:
        with _collected_by_pydantic():
            LiquidDensity(
                g_ml=self.g_ml,
                standard_deviation_g_ml=self.standard_deviation_g_ml,
                measured_at_celsius=self.measured_at_celsius,
            )

        return self


class _AgentPayload(_StrictPayload):
    """Load-time schema for `data/agents/*.json`, converted to `AgentParameters`.

    The payload is discarded after the conversion. See `_StrictPayload` for
    why the pair exists and is not duplication.
    """

    schema_version: AgentSchemaVersion
    id: NonEmptyString
    display_name: NonEmptyString
    blood_gas_partition_coefficient: PositiveFinite
    tissue_gas_partition_coefficients: _TissueGasPartitionCoefficientsPayload
    max_delivered_concentration_percent: PositivePercent
    mac_at_age_40_percent: MacPercentInFile
    mac_awake: _MacAwakePayload
    molar_mass_g_mol: PositiveFinite
    liquid_density: _LiquidDensityPayload
    sources: Sources
    provenance_gap: OptionalNonEmptyString = None

    @model_validator(mode="after")
    def _mac_at_age_40_must_not_exceed_vaporizer_max(self) -> _AgentPayload:
        """Reject an agent whose own vaporizer cannot deliver 1 MAC.

        This is a `model_validator`, not a `field_validator` that reads
        `info.data`. A field validator sees only the fields declared before
        it, so reordering the two fields above would silently turn the check
        into a no-op. `AgentUptakeSystem.from_parameters()` opens each run at 1 MAC,
        and that depends on this rule being met.
        """

        with _collected_by_pydantic():
            require_one_mac_deliverable(
                Percent(self.mac_at_age_40_percent),
                Percent(self.max_delivered_concentration_percent),
            )

        return self

    @model_validator(mode="after")
    def _authority_for_must_name_stored_values_once(self) -> _AgentPayload:
        _validate_authority_for_paths(self, AGENT_SCHEMA_VERSIONS.data_files)

        return self

    @model_validator(mode="after")
    def _read_depths_must_be_given(self) -> _AgentPayload:
        _validate_read_depths_given(
            self, AGENT_SCHEMA_VERSIONS.data_files, required_from=_AGENT_READ_DEPTH_FROM
        )

        return self


class _TissueGroupPayload(_StrictPayload):
    """The file's nested form of one tissue group, which `ReferenceAdultParameters` stores flat."""

    volume_l: PositiveFinite
    perfusion_fraction: PositiveFraction


class _TissueGroupsPayload(_StrictPayload):
    """The file's nested form of the three tissue groups, flattened when parsed."""

    vessel_rich: _TissueGroupPayload
    muscle: _TissueGroupPayload
    fat: _TissueGroupPayload


class _ReferenceAdultPayload(_StrictPayload):
    """Load-time schema for `data/patients/*.json`, converted to `ReferenceAdultParameters`.

    The payload is discarded after the conversion. See `_StrictPayload` for
    why the pair exists and is not duplication.
    """

    schema_version: PatientSchemaVersion
    id: NonEmptyString
    display_name: NonEmptyString
    weight_kg: PositiveFinite
    alveolar_gas_volume_l: PositiveFinite
    venous_pool_volume_l: PositiveFinite
    default_alveolar_ventilation_l_min: PositiveFinite
    default_cardiac_output_l_min: PositiveFinite
    tissue_groups: _TissueGroupsPayload
    sources: Sources
    provenance_gap: OptionalNonEmptyString = None

    @field_validator("tissue_groups")
    @classmethod
    def _perfusion_fractions_must_sum_to_one(
        cls, value: _TissueGroupsPayload
    ) -> _TissueGroupsPayload:
        with _collected_by_pydantic():
            require_perfusion_fractions_sum_to_one(
                value.vessel_rich.perfusion_fraction
                + value.muscle.perfusion_fraction
                + value.fat.perfusion_fraction
            )

        return value

    @model_validator(mode="after")
    def _authority_for_must_name_stored_values_once(self) -> _ReferenceAdultPayload:
        _validate_authority_for_paths(self, PATIENT_SCHEMA_VERSIONS.data_files)

        return self

    @model_validator(mode="after")
    def _read_depths_must_be_given(self) -> _ReferenceAdultPayload:
        _validate_read_depths_given(
            self, PATIENT_SCHEMA_VERSIONS.data_files, _PATIENT_READ_DEPTH_FROM
        )

        return self


class _DeliverableFreshGasFlowRangePayload(_StrictPayload):
    """Load-time schema for one machine's flow range, converted to `DeliverableFreshGasFlowRange`.

    The payload is discarded after the conversion. Each end carries its own
    unit in its key, rather than inheriting one from the enclosing key, so
    that a reader of the file sees L/min beside every number.
    `circuit_volume_l` and `default_fresh_gas_flow_l_min` spell out their
    units for the same reason.

    The order of the two ends is not checked here.
    `DeliverableFreshGasFlowRange` refuses an inverted range in its own
    `__post_init__`. The rule is therefore written in one place.
    `parse_breathing_circuit_parameters()` below builds that type, so it raises
    the same error for a data file as a direct construction does.
    """

    minimum_l_min: NonNegativeFinite
    maximum_l_min: NonNegativeFinite


class _BreathingCircuitPayload(_StrictPayload):
    """Load-time schema for `data/machines/*.json`, converted to `BreathingCircuitParameters`.

    See `_StrictPayload` for why the pair exists and is not duplication. This
    is the one payload whose shape matches its public type's shape, because it
    has nothing nested to flatten. The pair is kept anyway, because it exists
    for the Pydantic boundary, not for the reshaping.

    `circuit_volume_l` is the assembled total: apparatus plus patient circuit
    (`PL-TBMX`). The model has one well-mixed gas compartment in front of the
    patient, so the corrugated limbs and the Y-piece can only be inside it. A
    manufacturer's apparatus volume includes the absorber and excludes the
    disposable patient circuit. Every figure found by `docs/machine-survey.md`
    § "(a1) Apparatus gas volume" is of that kind. So an author holding such a
    figure adds a patient-circuit volume before storing it. The volume to add
    is 1.2 L, the Hudson RCI circuit that Shin et al. added to each Dräger
    machine's figure (BMC Anesthesiol 2017;17(1):10; their sums leave out the
    circuit's 3 L reservoir bag). The exception is a profile that assumes a
    circuit whose own volume is stated. Stored bare, a Perseus A500's 2.1 L gives a circuit time
    constant of 31.5 s at 4.0 L/min, where its assembled 3.3 L gives 49.5 s.
    Nothing here can tell the two apart. Both are positive finite volumes, and
    `check_provenance` asks only that a stored number has a row in the table of
    `docs/PARAMETERS.md` § "The stored values, by data file and key".
    `docs/MODEL.md` § "Breathing circuit" states the rule.

    `default_fresh_gas_flow_l_min` is checked here only as positive and
    finite. `parse_breathing_circuit_parameters` then builds it as a
    `FreshGasFlow`, which checks it against its supported range, and the
    reference patient's flows are built as their types the same way. A data
    file that names an unsupported flow is therefore refused when it is read,
    with the message that names the interval, and no second copy of the
    interval is kept here (`PL-0YYV`, `PL-LHCL`).

    The field is also optional. Omitting it or writing `null` means *this
    profile states no startup flow*, never *this machine has none*
    (`PL-QW19`). No source the machine survey reached gives a startup flow
    for any machine (`docs/machine-survey.md` § "(a2) Default fresh gas
    flow"). A required
    field therefore left the author of a real profile three choices: invent a
    flow and a provenance row that cites nothing, copy this project's teaching
    default as if the manufacturer had stated it, or not add the machine. A
    run built from a profile that states no flow opens at
    `TEACHING_DEFAULT_FRESH_GAS_FLOW_L_MIN` in `core/circuit.py`. The
    authority for that value is the teaching-default rationale in
    `data/machines/reference_circle_system.json`'s `provenance_gap`, not any
    source. Optional does not mean lenient. `extra="forbid"` still refuses a
    misspelled key, so `fresh_gas_flow_l_min` written in place of this field
    is an error, not a silence that the run fills in. A profile that states no
    flow, but whose declared deliverable range excludes the teaching default,
    is refused when the run is built. `BreathingCircuit` refuses it in its own
    words, just as it would refuse a stated flow outside the range.

    `deliverable_fresh_gas_flow_range` is optional and defaults to `None`,
    which means *this profile declares no range*, not *this machine is
    unlimited*. A profile written before the field existed declared no range,
    and that is the honest interpretation of its silence. The shipped profile
    writes `null` explicitly anyway, so the absence is a statement its author
    made rather than one a schema default made for them. Nothing here compares
    the range against `core/supported_ranges.py` either. `BreathingCircuit`
    refuses a machine whose range does not overlap the model's envelope,
    whenever the range is set. It is the one place that has both the
    machine's range and the model's envelope (`PL-8PS6`, `PL-19Y0`).
    """

    schema_version: MachineSchemaVersion
    id: NonEmptyString
    display_name: NonEmptyString
    circuit_volume_l: PositiveFinite
    default_fresh_gas_flow_l_min: PositiveFinite | None = None
    deliverable_fresh_gas_flow_range: _DeliverableFreshGasFlowRangePayload | None = None
    sources: Sources
    provenance_gap: OptionalNonEmptyString = None

    @model_validator(mode="after")
    def _authority_for_must_name_stored_values_once(self) -> _BreathingCircuitPayload:
        _validate_authority_for_paths(self, MACHINE_SCHEMA_VERSIONS.data_files)

        return self

    @model_validator(mode="after")
    def _read_depths_must_be_given(self) -> _BreathingCircuitPayload:
        _validate_read_depths_given(
            self, MACHINE_SCHEMA_VERSIONS.data_files, _MACHINE_READ_DEPTH_FROM
        )

        return self


def _sources_to_tuple(sources: list[_SourcePayload]) -> tuple[SourceReference, ...]:
    return tuple(
        SourceReference(
            citation=source.citation,
            url=source.url,
            tier=source.tier,
            adopted=source.adopted,
            authority_for=tuple(source.authority_for),
            note=source.note,
            read_depth=source.read_depth,
        )
        for source in sources
    )


def parse_agent_parameters(payload: object) -> AgentParameters:
    """Validate an agent-data payload and return immutable parameters.

    Raises:
        SimulationConfigurationError: the payload is not a valid agent file.
            That covers a missing or misspelled key, an unsupported
            `schema_version`, and a value outside its validated range or the
            numerical envelope. It also covers a `sources` entry whose
            `authority_for` disagrees with `adopted`, or names something other
            than one of this file's stored numeric values. It also covers a
            stored value that two `sources` entries both name, and coefficients
            whose tissue:blood quotient is outside the numerical envelope. It
            also covers a liquid density measured at a temperature other than
            the model's reference temperature, 20 °C (`core/liquid_agent.py`).
    """

    try:
        model = _AgentPayload.model_validate(payload)
    except PydanticValidationError as error:
        raise SimulationConfigurationError(str(error)) from error

    coefficients = model.tissue_gas_partition_coefficients

    return AgentParameters(
        schema_version=model.schema_version,
        id=model.id,
        display_name=model.display_name,
        blood_gas_partition_coefficient=PartitionCoefficient(
            model.blood_gas_partition_coefficient, name="blood_gas_partition_coefficient"
        ),
        vessel_rich_tissue_gas_partition_coefficient=PartitionCoefficient(
            coefficients.vessel_rich, name="tissue_gas_partition_coefficients.vessel_rich"
        ),
        muscle_tissue_gas_partition_coefficient=PartitionCoefficient(
            coefficients.muscle, name="tissue_gas_partition_coefficients.muscle"
        ),
        fat_tissue_gas_partition_coefficient=PartitionCoefficient(
            coefficients.fat, name="tissue_gas_partition_coefficients.fat"
        ),
        max_delivered_concentration_percent=(Percent(model.max_delivered_concentration_percent)),
        mac_at_age_40_percent=MacPercent(model.mac_at_age_40_percent, name="mac_at_age_40_percent"),
        mac_awake=MacAwakeReference(
            fraction_of_mac=MacMultiple(model.mac_awake.fraction_of_mac),
            standard_deviation_fraction_of_mac=MacMultiple(
                model.mac_awake.standard_deviation_fraction_of_mac
            ),
            mac_reference_basis=model.mac_awake.mac_reference_basis,
        ),
        molar_mass_g_mol=model.molar_mass_g_mol,
        liquid_density=LiquidDensity(
            g_ml=model.liquid_density.g_ml,
            standard_deviation_g_ml=model.liquid_density.standard_deviation_g_ml,
            measured_at_celsius=model.liquid_density.measured_at_celsius,
        ),
        sources=_sources_to_tuple(model.sources),
        provenance_gap=model.provenance_gap,
    )


def parse_reference_adult_parameters(payload: object) -> ReferenceAdultParameters:
    """Validate a reference-adult payload and return immutable parameters.

    Raises:
        SimulationConfigurationError: the payload is not a valid patient file.
            That covers a missing or misspelled key, an unsupported
            `schema_version`, a value outside its validated range or the
            numerical envelope, and perfusion fractions that do not sum to 1.
            It also covers a `sources` entry whose `authority_for` disagrees
            with `adopted`, or names something other than one of this file's
            stored numeric values. It also covers a stored value that two
            entries both name.
    """

    try:
        model = _ReferenceAdultPayload.model_validate(payload)
    except PydanticValidationError as error:
        raise SimulationConfigurationError(str(error)) from error

    tissue_groups = model.tissue_groups

    # The payload has already held each perfusion fraction to the range that
    # `PerfusionFraction` checks, so none can be refused below and none is named.
    return ReferenceAdultParameters(
        schema_version=model.schema_version,
        id=model.id,
        display_name=model.display_name,
        weight_kg=model.weight_kg,
        alveolar_gas_volume_l=CompartmentVolume(
            model.alveolar_gas_volume_l, name="alveolar_gas_volume_l"
        ),
        venous_pool_volume_l=CompartmentVolume(
            model.venous_pool_volume_l, name="venous_pool_volume_l"
        ),
        default_alveolar_ventilation_l_min=AlveolarVentilation(
            model.default_alveolar_ventilation_l_min
        ),
        default_cardiac_output_l_min=CardiacOutput(model.default_cardiac_output_l_min),
        vessel_rich_volume_l=CompartmentVolume(
            tissue_groups.vessel_rich.volume_l, name="tissue_groups.vessel_rich.volume_l"
        ),
        vessel_rich_perfusion_fraction=PerfusionFraction(
            tissue_groups.vessel_rich.perfusion_fraction
        ),
        muscle_volume_l=CompartmentVolume(
            tissue_groups.muscle.volume_l, name="tissue_groups.muscle.volume_l"
        ),
        muscle_perfusion_fraction=PerfusionFraction(tissue_groups.muscle.perfusion_fraction),
        fat_volume_l=CompartmentVolume(
            tissue_groups.fat.volume_l, name="tissue_groups.fat.volume_l"
        ),
        fat_perfusion_fraction=PerfusionFraction(tissue_groups.fat.perfusion_fraction),
        sources=_sources_to_tuple(model.sources),
        provenance_gap=model.provenance_gap,
    )


def parse_breathing_circuit_parameters(payload: object) -> BreathingCircuitParameters:
    """Validate a breathing-circuit payload and return immutable parameters.

    Raises:
        SimulationConfigurationError: the payload is not a valid machine
            profile. That covers a missing or misspelled key, an unsupported
            `schema_version`, a value outside its validated range or the
            numerical envelope, and a `deliverable_fresh_gas_flow_range` whose
            minimum is above its maximum. It also covers a `sources` entry
            whose `authority_for` disagrees with `adopted`, or names something
            other than one of this file's stored numeric values. It also
            covers a stored value that two entries both name.
    """

    try:
        model = _BreathingCircuitPayload.model_validate(payload)
    except PydanticValidationError as error:
        raise SimulationConfigurationError(str(error)) from error

    declared_range = model.deliverable_fresh_gas_flow_range

    return BreathingCircuitParameters(
        schema_version=model.schema_version,
        id=model.id,
        display_name=model.display_name,
        circuit_volume_l=CompartmentVolume(model.circuit_volume_l, name="circuit_volume_l"),
        default_fresh_gas_flow_l_min=(
            None
            if model.default_fresh_gas_flow_l_min is None
            else FreshGasFlow(model.default_fresh_gas_flow_l_min)
        ),
        deliverable_fresh_gas_flow_range=(
            None
            if declared_range is None
            else DeliverableFreshGasFlowRange(
                minimum_l_min=declared_range.minimum_l_min,
                maximum_l_min=declared_range.maximum_l_min,
            )
        ),
        sources=_sources_to_tuple(model.sources),
        provenance_gap=model.provenance_gap,
    )


def _load_packaged_json(package: str, filename: str) -> object:
    """Read one packaged JSON data file, raising only at this module's boundary.

    The wrapping is needed for correctness, not for tidiness. This module's
    docstring states that every exception it raises to a caller is a
    `SimulationConfigurationError`, and callers rely on that. For example,
    `app/run_view.py`'s `_apply_setting` catches the project hierarchy and
    reports a refused setting. Without the wrapping, `resource.open()` raises
    `OSError`, and `json.load()` raises `UnicodeDecodeError` or
    `JSONDecodeError`. None of them is an `AnesthesiaSimulationError`. So a
    missing, unreadable or truncated data file used to escape as though it
    were a programming error, and the stated boundary was false for each of
    those cases (`PL-B32L`).

    The function catches three types rather than the two that the audit
    named. The file is opened as text, so a data file containing bytes that
    are not UTF-8 fails during the read inside `json.load()` with a
    `UnicodeDecodeError`. That is a `ValueError`, not a `JSONDecodeError`.
    Catching only the two named types would have left the third escaping, and
    the module docstring still false.

    The cause is chained rather than discarded. Which file failed, and what
    was wrong with it, is the whole diagnostic content, and a corrupted
    install is exactly the case in which a reader needs it.

    Args:
        package: The data package to read from.
        filename: The file to read within it.

    Returns:
        The decoded JSON payload, unvalidated.

    Raises:
        SimulationConfigurationError: The resource could not be read, or did
            not decode as UTF-8 JSON.
    """

    resource = files(package).joinpath(filename)

    try:
        with resource.open("r", encoding="utf-8") as stream:
            payload: object = json.load(stream)
    except OSError as error:
        raise SimulationConfigurationError(
            f"could not read packaged data file {package}/{filename}: {error}"
        ) from error
    except UnicodeDecodeError as error:
        raise SimulationConfigurationError(
            f"packaged data file {package}/{filename} is not valid UTF-8: {error}"
        ) from error
    except json.JSONDecodeError as error:
        raise SimulationConfigurationError(
            f"packaged data file {package}/{filename} is not valid JSON: {error}"
        ) from error

    return payload


AGENT_DATA_FILENAMES: dict[str, str] = {
    "sevoflurane": "sevoflurane.json",
    "isoflurane": "isoflurane.json",
    "desflurane": "desflurane.json",
}


def load_agent_parameters(agent_id: str) -> AgentParameters:
    """Load and validate one built-in agent definition by id.

    Args:
        agent_id: The agent's id, a key of `AGENT_DATA_FILENAMES`.

    Returns:
        The agent's parameters, parsed by `parse_agent_parameters`.

    Raises:
        SimulationConfigurationError: If `agent_id` names no built-in agent.
            It is also raised if the packaged file is missing, unreadable or
            not valid JSON, if the file fails `parse_agent_parameters`, or if
            the file declares an id other than `agent_id`.
    """

    filename = AGENT_DATA_FILENAMES.get(agent_id)

    if filename is None:
        raise SimulationConfigurationError(
            f"unknown agent_id: {agent_id!r}; expected one of {sorted(AGENT_DATA_FILENAMES)}"
        )

    payload = _load_packaged_json("anesthesia_sim.data.agents", filename)
    parameters = parse_agent_parameters(payload)

    if parameters.id != agent_id:
        raise SimulationConfigurationError(
            f"{filename} declares id {parameters.id!r}, expected {agent_id!r}"
        )

    return parameters


def load_sevoflurane_parameters() -> AgentParameters:
    """Load and validate the built-in sevoflurane definition."""

    return load_agent_parameters("sevoflurane")


def load_reference_adult_parameters() -> ReferenceAdultParameters:
    """Load and validate the built-in v0.1.0 reference adult."""

    payload = _load_packaged_json("anesthesia_sim.data.patients", "reference_adult.json")
    return parse_reference_adult_parameters(payload)


MACHINE_DATA_FILENAMES: dict[str, str] = {"reference_circle_system": "reference_circle_system.json"}


def load_machine_parameters(machine_id: str) -> BreathingCircuitParameters:
    """Load and validate one built-in machine profile by id.

    This is the breathing-system part of what `AgentUptakeSystem.from_parameters()`
    builds, alongside the agent and the reference adult. A profile's file must
    declare the id it is listed under. Otherwise a run asked for one machine
    could be built from another machine's volume and flow under the name it
    asked for (`PL-2FZ9`).

    Args:
        machine_id: The machine's id, a key of `MACHINE_DATA_FILENAMES`.

    Returns:
        The machine's parameters, parsed by `parse_breathing_circuit_parameters`.

    Raises:
        SimulationConfigurationError: If `machine_id` names no built-in
            machine. It is also raised if the packaged file is missing,
            unreadable or not valid JSON, if the file fails
            `parse_breathing_circuit_parameters`, or if the file declares an
            id other than `machine_id`.
    """

    filename = MACHINE_DATA_FILENAMES.get(machine_id)

    if filename is None:
        raise SimulationConfigurationError(
            f"unknown machine_id: {machine_id!r}; expected one of {sorted(MACHINE_DATA_FILENAMES)}"
        )

    payload = _load_packaged_json("anesthesia_sim.data.machines", filename)
    parameters = parse_breathing_circuit_parameters(payload)

    if parameters.id != machine_id:
        raise SimulationConfigurationError(
            f"{filename} declares id {parameters.id!r}, expected {machine_id!r}"
        )

    return parameters


def load_reference_circle_system_parameters() -> BreathingCircuitParameters:
    """Load and validate the built-in reference circle breathing system.

    Its two values were `BreathingCircuit` field defaults until `PL-4YY1`.
    Until then a run took them from `core/`, and no provenance row could name
    them.
    """

    return load_machine_parameters("reference_circle_system")
