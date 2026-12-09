"""Convert an amount of agent vapor into the volume of liquid agent it came from.

The model represents every amount of agent as a volume of pure agent vapor at
one reference condition: dry gas at 20 °C and one standard atmosphere
(`docs/MODEL.md` § "Agent amount"). A vaporizer is filled with liquid, and an
agent is bought by the bottle of liquid. So a figure that a user acts on,
such as what the delivered agent cost, needs the vapor converted into
liquid.

One milliliter of liquid agent weighs rho grams, where rho is the liquid's
density in g/mL. Dividing by the molar mass M, in g/mol, gives the moles in
that milliliter. Each mole of vapor, treated as an ideal gas, fills the molar
volume V_m = R T / p at the reference condition. So one milliliter of liquid
gives

    vapor per liquid = (rho / M) x V_m

milliliters of vapor, with V_m in milliliters per mole. For sevoflurane that
is about 183 mL of vapor from each milliliter of liquid.

Each agent's data file stores rho and M with their sources, and stores rho
with the temperature at which it was measured (`PL-KZ99`). The literature
also publishes the ratio itself, one number per agent. The model does not
store those published ratios. A published ratio has a known temperature only
when its source states one, and Biro 2014's abstract states none. Instead,
`tests/reference/test_published_vapour_to_liquid.py` compares the derived
ratios with the published ones.

Treating the vapor as an ideal gas is part of how the model defines its unit
of amount. It is not a claim about real vapor. The unit is the volume that
the agent would fill as an ideal gas at the reference condition, as
`docs/MODEL.md` § "Agent amount" defines it.

**The conversion is exact for fresh gas and too high for agent in the
body.** The delivered and exhausted agent and the circuit's amount are gas at
room temperature. So they really are at the 20 °C condition, and this
conversion is exact for them. The alveolar, venous and tissue stores are at
body temperature. They carry the 20 °C condition only as a label, and they hold
fewer moles than the label implies, by the ratio of the two temperatures in
kelvin. So the liquid volume converted from a store is too high by that ratio.
`docs/MODEL.md` § "Units and symbols" gives the figure, computed from
`REFERENCE_TEMPERATURE_CELSIUS`, so this docstring does not repeat it. A cost
is a delivered amount, so it is exact. A readout that converts a store must say
so (`PL-B396`).
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Final

from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.checked_number import (
    CheckedQuantity,
    negative_zero_as_zero,
    require_a_number,
    require_not_another_quantity,
    shown,
)
from anesthesia_sim.core.checked_record import restored_through_checks
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.units import LITRES_PER_CUBIC_METRE, MILLILITRES_PER_LITRE
from anesthesia_sim.core.validation import require_nonnegative_finite, require_positive_finite

# The SI defines the Boltzmann and Avogadro constants as exact, so the molar gas
# constant R, their product, is exact too. The standard atmosphere is defined as
# exactly 101 325 Pa, which is 760 mmHg. Mohr PJ, Newell DB, Taylor BN, Tiesinga
# E. CODATA recommended values of the fundamental physical constants: 2022. Rev
# Mod Phys. 2025;97(2):025002. doi:10.1103/RevModPhys.97.025002. Table XXXII
# gives k, N_A and R, and Table XXXIII gives the standard atmosphere. Read in
# full from arXiv:2409.03787v1 on 2026-10-26.

BOLTZMANN_CONSTANT_J_K: Final = 1.380_649e-23
"""k, in joules per kelvin. Exact by the definition of the SI."""

AVOGADRO_CONSTANT_PER_MOL: Final = 6.022_140_76e23
"""N_A, in entities per mole. Exact by the definition of the SI."""

MOLAR_GAS_CONSTANT_J_MOL_K: Final = AVOGADRO_CONSTANT_PER_MOL * BOLTZMANN_CONSTANT_J_K
"""R = N_A k, in joules per mole per kelvin: 8.314 462 618... and exact."""

STANDARD_ATMOSPHERE_PA: Final = 101_325.0
"""One standard atmosphere in pascals. Exact by definition."""

CELSIUS_ZERO_K: Final = 273.15
"""0 °C in kelvin. The SI defines a Celsius temperature as the kelvin temperature minus this."""

REFERENCE_TEMPERATURE_CELSIUS: Final = 20.0
"""The temperature at which every amount of agent is stated (`docs/MODEL.md` § "Agent amount")."""

REFERENCE_PRESSURE_PA: Final = STANDARD_ATMOSPHERE_PA
"""The pressure at which every amount of agent is stated, which is one standard atmosphere.

The interface names this pressure beside every agent amount it shows, and reads
it from here, so that the label and the conversion state one condition (`PL-HQPF`).
"""

REFERENCE_MOLAR_VOLUME_L_MOL: Final = (
    MOLAR_GAS_CONSTANT_J_MOL_K
    * (REFERENCE_TEMPERATURE_CELSIUS + CELSIUS_ZERO_K)
    / REFERENCE_PRESSURE_PA
    * LITRES_PER_CUBIC_METRE
)
"""V_m = R T / p at 20 °C and one standard atmosphere, in liters per mole: about 24.055."""


@restored_through_checks
@dataclass(frozen=True, slots=True)
class LiquidDensity:
    """One liquid agent's density, its spread, and the temperature at which it was measured.

    A liquid's density falls as it warms, so a density means nothing without
    its temperature, and this record stores the temperature with it. The
    temperature must be the model's reference temperature, 20 °C. The density
    is converted into a volume of vapor at that temperature, so the density
    must be for liquid at that temperature too. A density measured at another
    temperature is refused rather than corrected, because no correction for
    temperature is stored.

    `standard_deviation_g_ml` is the spread that the measurement reports. No
    calculation uses it. It is kept so that a reader of the data file sees the
    uncertainty that the source itself reports.

    Raises:
        TypeError: `measured_at_celsius` is not an `int` or a `float`, or is a
            `bool`. `require_a_number` makes this check. The checks on `g_ml`
            and `standard_deviation_g_ml` raise the same `TypeError`.
        SimulationConfigurationError: `g_ml` is not positive and finite,
            `standard_deviation_g_ml` is negative or not finite, or
            `measured_at_celsius` is not the reference temperature.
    """

    g_ml: float
    standard_deviation_g_ml: float
    measured_at_celsius: float

    def __post_init__(self) -> None:
        require_positive_finite("liquid density g_ml", self.g_ml)
        require_nonnegative_finite(
            "liquid density standard_deviation_g_ml", self.standard_deviation_g_ml
        )

        require_a_number("liquid density measured_at_celsius", self.measured_at_celsius)

        if self.measured_at_celsius != REFERENCE_TEMPERATURE_CELSIUS:
            raise SimulationConfigurationError(
                f"a liquid density measured at {shown(self.measured_at_celsius)} degrees C "
                "cannot be used: the model states every amount of agent at "
                f"{REFERENCE_TEMPERATURE_CELSIUS:g} degrees C, and no correction for "
                'temperature is stored (docs/PARAMETERS.md, "Agent amount")'
            )


class VapourPerLiquid(float, CheckedQuantity):
    """The milliliters of vapor that one milliliter of liquid agent gives, checked to be positive.

    `vapour_volume_per_liquid_volume` builds it from the liquid's density and
    its molar mass, and the module docstring gives the equation. The check
    refuses a ratio that is zero, negative or not finite. It compares and
    computes as the `float` it was built from, and `name` is what an error
    message calls the value, as it is for `AgentAmount`.

    Raises:
        TypeError: the ratio was built as another checked quantity, which is a
            swapped argument. Also raised when it is not an `int` or a
            `float`, or is a `bool` (`core/checked_number.py`).
        SimulationConfigurationError: the ratio is zero, negative or not
            finite.
    """

    __slots__ = ()

    def __new__(
        cls, vapour_per_liquid: float, *, name: str = "vapour_per_liquid"
    ) -> VapourPerLiquid:
        require_not_another_quantity(name, vapour_per_liquid, cls)
        require_positive_finite(name, vapour_per_liquid)

        return super().__new__(cls, vapour_per_liquid)


class LiquidVolume(float, CheckedQuantity):
    """A volume of liquid agent, in milliliters, checked to be nonnegative and finite when built.

    `liquid_volume_ml` builds it from an amount of vapor. It compares and
    computes as the `float` it was built from, and `name` works as it does for
    `VapourPerLiquid`.

    Raises:
        TypeError: the volume was built as another checked quantity, or is not
            an `int` or a `float`, or is a `bool` (`core/checked_number.py`).
        SimulationConfigurationError: the volume is negative or not finite.
    """

    __slots__ = ()

    def __new__(cls, liquid_ml: float, *, name: str = "liquid_ml") -> LiquidVolume:
        require_not_another_quantity(name, liquid_ml, cls)
        require_nonnegative_finite(name, liquid_ml)

        return super().__new__(cls, negative_zero_as_zero(liquid_ml))


def require_liquid_volume(name: str, liquid_ml: object) -> None:
    """Require a volume that was built as a `LiquidVolume`, and so checked.

    It runs where the interface stores the delivered agent as liquid, in
    `DeliveredShown` (`app/agent_cost.py`), which the cost is computed from.

    Raises:
        TypeError: `liquid_ml` is not a `LiquidVolume`. A bare `float` is
            refused too, whatever its value.
    """

    if isinstance(liquid_ml, LiquidVolume):
        return

    require_not_another_quantity(name, liquid_ml, LiquidVolume)

    raise TypeError(
        f"{name} of {shown(liquid_ml)} was not built as LiquidVolume, it is "
        f"{type(liquid_ml).__name__}: convert the vapor with liquid_volume_ml(...), which "
        "checks the result once (core/liquid_agent.py)"
    )


def require_vapour_per_liquid(name: str, vapour_per_liquid: object) -> None:
    """Require a ratio that was built as a `VapourPerLiquid`, and so checked.

    It is the run-time check of the type, for the callers that `mypy` does not
    check, as `require_agent_amount` is for an amount. It runs in
    `liquid_volume_ml`.

    Raises:
        TypeError: `vapour_per_liquid` is not a `VapourPerLiquid`. A bare
            `float` is refused too, whatever its value.
    """

    if isinstance(vapour_per_liquid, VapourPerLiquid):
        return

    require_not_another_quantity(name, vapour_per_liquid, VapourPerLiquid)

    raise TypeError(
        f"{name} of {shown(vapour_per_liquid)} was not built as VapourPerLiquid, it is "
        f"{type(vapour_per_liquid).__name__}: take it from the agent's "
        "vapour_volume_per_liquid_volume, which derives it from the stored density and "
        "molar mass (core/liquid_agent.py)"
    )


def vapour_volume_per_liquid_volume(
    liquid_density: LiquidDensity, molar_mass_g_mol: float
) -> VapourPerLiquid:
    """Return the milliliters of vapor that one milliliter of liquid agent gives.

    The result is the vapor's volume at the model's reference condition, which is
    20 °C and one standard atmosphere. The module docstring gives the equation.

    Raises:
        TypeError: `molar_mass_g_mol` is not an `int` or a `float`, or is a
            `bool`. `require_positive_finite` raises it.
        SimulationConfigurationError: `molar_mass_g_mol` is not positive and
            finite. Also raised when the liquid density and the molar mass are
            both positive and finite, but the vapor-to-liquid ratio they give
            overflows to infinity or underflows to zero. The message names
            both inputs.
    """

    require_positive_finite("molar_mass_g_mol", molar_mass_g_mol)

    moles_per_ml_of_liquid = liquid_density.g_ml / molar_mass_g_mol
    vapour_per_liquid = (
        moles_per_ml_of_liquid * REFERENCE_MOLAR_VOLUME_L_MOL * MILLILITRES_PER_LITRE
    )

    if not isfinite(vapour_per_liquid) or vapour_per_liquid <= 0.0:
        raise SimulationConfigurationError(
            f"a liquid density of {shown(liquid_density.g_ml)} g/mL and a molar mass of "
            f"{shown(molar_mass_g_mol)} g/mol give a vapor-to-liquid ratio of "
            f"{shown(vapour_per_liquid)}, which is not a positive finite number"
        )

    return VapourPerLiquid(vapour_per_liquid)


def liquid_volume_ml(vapour_volume_l: float, vapour_per_liquid: VapourPerLiquid) -> LiquidVolume:
    """Return the milliliters of liquid agent that gave `vapour_volume_l` liters of vapor.

    `vapour_per_liquid` is the agent's `vapour_volume_per_liquid_volume`, in
    milliliters of vapor per milliliter of liquid. `vapour_volume_l` is an
    amount of agent, which the model expresses as a volume of vapor at 20 °C
    and one standard atmosphere. It may be a plain number, because a
    published-data test passes one, and it is built as an `AgentAmount` here.
    The result is exact for an amount delivered, an amount exhausted or an
    amount in the circuit. It is too high for an amount in the alveoli, in
    venous blood or in a tissue, by the factor
    `docs/MODEL.md` § "Units and symbols" gives. The module docstring describes
    both cases.

    Raises:
        TypeError: `vapour_volume_l` is not an `int` or a `float`, is a
            `bool`, or was built as a checked quantity other than an
            `AgentAmount`. Also raised when
            `vapour_per_liquid` was not built as a `VapourPerLiquid`.
        SimulationConfigurationError: `vapour_volume_l` is negative or not
            finite. Also raised when both inputs pass their checks but the
            liquid volume overflows to infinity. The message names both
            inputs.
    """

    vapour_l = AgentAmount(vapour_volume_l, name="vapour_volume_l")
    require_vapour_per_liquid("vapour_per_liquid", vapour_per_liquid)

    # Dividing by the ratio first keeps the intermediate value below the
    # result, so the conversion overflows only where the liquid volume itself
    # does. Multiplying first overflowed from about 1.8e305 L of vapor, a
    # thousandth of the largest float, where the liquid volume is still finite
    # (found at review).
    liquid_ml = vapour_l / vapour_per_liquid * MILLILITRES_PER_LITRE

    if not isfinite(liquid_ml):
        raise SimulationConfigurationError(
            f"{shown(vapour_volume_l)} L of vapor at {shown(vapour_per_liquid)} mL of vapor "
            "per mL of liquid gives a liquid volume that is not finite"
        )

    return LiquidVolume(liquid_ml)
