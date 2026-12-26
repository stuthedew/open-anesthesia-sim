import importlib.resources
import json
import math
import re
import sys
from collections.abc import Callable
from copy import deepcopy
from dataclasses import fields, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import doc_check
import pytest
from pydantic import BaseModel, model_validator
from pydantic import ValidationError as PydanticValidationError

from anesthesia_sim.core import parameters as parameters_module
from anesthesia_sim.core import patient as patient_module
from anesthesia_sim.core.circuit import DeliverableFreshGasFlowRange
from anesthesia_sim.core.concentration import Fraction, MacMultiple, MacPercent, Percent
from anesthesia_sim.core.exceptions import SimulationConfigurationError
from anesthesia_sim.core.parameters import (
    AGENT_DATA_FILENAMES,
    MAC_STORED_AT_AGE_YEARS,
    MACHINE_DATA_FILENAMES,
    MACHINE_SCHEMA_VERSIONS,
    READ_DEPTHS,
    SOURCE_TIERS,
    AgentParameters,
    MacAwakeReference,
    SupportedSchemaVersions,
    load_agent_parameters,
    load_machine_parameters,
    load_reference_adult_parameters,
    load_reference_circle_system_parameters,
    load_sevoflurane_parameters,
    parse_agent_parameters,
    parse_breathing_circuit_parameters,
    parse_reference_adult_parameters,
)
from anesthesia_sim.core.supported_ranges import AlveolarVentilation, CardiacOutput, FreshGasFlow
from anesthesia_sim.core.uptake_system import AgentUptakeSystem

# The end of a shared guard's error message, which names the rejected value and
# the reason (`PL-T137`). The guard's own tests pin each reason. These tests pin
# the field.
REFUSAL_REASON = r", and [^ ]+ is (?:not finite|not greater than zero|negative)$"


def _valid_agent_payload() -> dict[str, object]:
    return {
        "schema_version": 6,
        "id": "test-agent",
        "display_name": "Test Agent",
        "blood_gas_partition_coefficient": 0.5,
        "tissue_gas_partition_coefficients": {"vessel_rich": 1.0, "muscle": 2.0, "fat": 10.0},
        "max_delivered_concentration_percent": 8.0,
        "mac_at_age_40_percent": 2.0,
        "mac_awake": {
            "fraction_of_mac": 0.34,
            "standard_deviation_fraction_of_mac": 0.05,
            "mac_reference_basis": "test basis only",
        },
        "molar_mass_g_mol": 200.0,
        "liquid_density": {
            "g_ml": 1.5,
            "standard_deviation_g_ml": 0.001,
            "measured_at_celsius": 20.0,
        },
        "sources": [
            {
                "citation": "Test citation",
                "url": "https://example.com/source",
                "tier": "primary",
                "adopted": True,
                "authority_for": ["blood_gas_partition_coefficient"],
                "read_depth": "full-text",
                "note": "Test source only",
            }
        ],
    }


def _valid_patient_payload() -> dict[str, object]:
    return {
        "schema_version": 4,
        "id": "test-patient",
        "display_name": "Test Patient",
        "weight_kg": 70.0,
        "alveolar_gas_volume_l": 2.5,
        "venous_pool_volume_l": 1.222,
        "default_alveolar_ventilation_l_min": 4.0,
        "default_cardiac_output_l_min": 5.0,
        "tissue_groups": {
            "vessel_rich": {"volume_l": 6.0, "perfusion_fraction": 0.76},
            "muscle": {"volume_l": 33.0, "perfusion_fraction": 0.18},
            "fat": {"volume_l": 14.5, "perfusion_fraction": 0.06},
        },
        "sources": [
            {
                "citation": "Test citation",
                "url": "https://example.com/source",
                "tier": "primary",
                "adopted": True,
                "authority_for": ["weight_kg"],
                "read_depth": "full-text",
                "note": "Test source only",
            }
        ],
    }


def _valid_breathing_circuit_payload() -> dict[str, object]:
    return {
        "schema_version": 4,
        "id": "test-circle-system",
        "display_name": "Test circle system",
        "circuit_volume_l": 7.0,
        "default_fresh_gas_flow_l_min": 2.0,
        "sources": [
            {
                "citation": "Test source.",
                "url": "https://example.invalid/",
                "tier": "reference-implementation",
                "adopted": False,
                "authority_for": [],
                "read_depth": "full-text",
                "note": "test only",
            }
        ],
        "provenance_gap": "test only",
    }


def _source_entries(payload: dict[str, object]) -> list[dict[str, object]]:
    """A fixture payload's `sources` entries, for a test to edit in place."""

    sources = payload["sources"]

    assert isinstance(sources, list)
    assert all(isinstance(source, dict) for source in sources)

    return sources


def test_payload_model_rejects_empty_string() -> None:
    payload = _valid_agent_payload()
    payload["id"] = " "

    with pytest.raises(PydanticValidationError, match="must be a nonempty string"):
        parameters_module._AgentPayload.model_validate(payload)


def test_payload_model_rejects_noninteger_schema_version() -> None:
    payload = _valid_agent_payload()
    payload["schema_version"] = 1.0

    with pytest.raises(PydanticValidationError, match="schema_version must be an integer"):
        parameters_module._AgentPayload.model_validate(payload)


def test_payload_model_rejects_nonnumeric_positive_finite_value() -> None:
    payload = _valid_agent_payload()
    payload["blood_gas_partition_coefficient"] = "not a number"

    with pytest.raises(PydanticValidationError, match="must be a number"):
        parameters_module._AgentPayload.model_validate(payload)


def test_payload_model_rejects_positive_fraction_above_one() -> None:
    payload = _valid_patient_payload()
    tissue_groups = payload["tissue_groups"]

    assert isinstance(tissue_groups, dict)
    vessel_rich = tissue_groups["vessel_rich"]

    assert isinstance(vessel_rich, dict)
    vessel_rich["perfusion_fraction"] = 1.1

    with pytest.raises(PydanticValidationError, match="must not exceed 1"):
        parameters_module._ReferenceAdultPayload.model_validate(payload)


@pytest.mark.parametrize(
    "field",
    ["vessel_rich_perfusion_fraction", "muscle_perfusion_fraction", "fat_perfusion_fraction"],
)
def test_the_reference_adult_refuses_a_perfusion_fraction_given_as_a_bare_number(
    field: str,
) -> None:
    """Each of the record's three perfusion fractions must be built as a `PerfusionFraction`.

    The loader builds each fraction as its type. A record built or replaced
    by hand could hold a bare number, which nothing has checked against the
    range. The record refuses it by field name. The value here, 0.06, is the
    reference adult's own fat fraction, so only its type is wrong.
    """

    with pytest.raises(
        TypeError, match=f"^{field} of 0.06 was not built as PerfusionFraction, it is float"
    ):
        replace(load_reference_adult_parameters(), **{field: 0.06})


def test_loads_built_in_sevoflurane_parameters() -> None:
    agent = load_sevoflurane_parameters()

    assert agent.id == "sevoflurane"
    assert agent.display_name == "Sevoflurane"
    assert agent.blood_gas_partition_coefficient == 0.65
    assert agent.vessel_rich_tissue_gas_partition_coefficient == 1.1
    assert agent.muscle_tissue_gas_partition_coefficient == 2.4
    assert agent.fat_tissue_gas_partition_coefficient == 34.0
    assert agent.max_delivered_concentration_percent == 8.0
    assert agent.mac_at_age_40_percent == 1.8
    assert len(agent.sources) >= 1


def test_derives_tissue_blood_coefficients() -> None:
    agent = load_sevoflurane_parameters()

    assert agent.vessel_rich_tissue_blood_partition_coefficient == pytest.approx(1.1 / 0.65)
    assert agent.muscle_tissue_blood_partition_coefficient == pytest.approx(2.4 / 0.65)
    assert agent.fat_tissue_blood_partition_coefficient == pytest.approx(34.0 / 0.65)


def test_loads_built_in_isoflurane_parameters() -> None:
    agent = load_agent_parameters("isoflurane")

    assert agent.id == "isoflurane"
    assert agent.display_name == "Isoflurane"
    assert agent.blood_gas_partition_coefficient == 1.3
    assert agent.vessel_rich_tissue_gas_partition_coefficient == 2.1
    assert agent.muscle_tissue_gas_partition_coefficient == 4.5
    assert agent.fat_tissue_gas_partition_coefficient == 70.0
    assert agent.max_delivered_concentration_percent == 5.0
    assert agent.mac_at_age_40_percent == 1.17
    assert len(agent.sources) >= 1


def test_loads_built_in_desflurane_parameters() -> None:
    agent = load_agent_parameters("desflurane")

    assert agent.id == "desflurane"
    assert agent.display_name == "Desflurane"
    assert agent.blood_gas_partition_coefficient == 0.42
    assert agent.vessel_rich_tissue_gas_partition_coefficient == 0.54
    assert agent.muscle_tissue_gas_partition_coefficient == 0.97
    assert agent.fat_tissue_gas_partition_coefficient == 13.0
    assert agent.max_delivered_concentration_percent == 18.0
    assert agent.mac_at_age_40_percent == 6.6
    assert len(agent.sources) >= 1


def test_desflurane_is_less_soluble_than_sevoflurane_which_is_less_soluble_than_isoflurane() -> (
    None
):
    """Check the solubility order against the shared Gas Man source table (De Wolf et al. 2012)."""

    desflurane = load_agent_parameters("desflurane")
    sevoflurane = load_agent_parameters("sevoflurane")
    isoflurane = load_agent_parameters("isoflurane")

    assert (
        desflurane.blood_gas_partition_coefficient
        < sevoflurane.blood_gas_partition_coefficient
        < isoflurane.blood_gas_partition_coefficient
    )
    assert (
        desflurane.fat_tissue_gas_partition_coefficient
        < sevoflurane.fat_tissue_gas_partition_coefficient
        < isoflurane.fat_tissue_gas_partition_coefficient
    )


@pytest.mark.parametrize(
    ("agent_id", "mapleson_age_40_mac_percent"),
    [("sevoflurane", 1.80), ("isoflurane", 1.17), ("desflurane", 6.6)],
)
def test_the_stored_mac_is_mapleson_1996_s_mac_at_age_40(
    agent_id: str, mapleson_age_40_mac_percent: float
) -> None:
    """Each stored MAC equals the MAC at age 40 that its adopted source reports.

    The literals are Mapleson 1996 (Br J Anaesth 1996;76:179-185, PMID
    8777094), Abstract, read through PubMed on 2026-11-22: "a = MAC at age
    40 yr, which ... is given by: ... isoflurane, 1.17%; ... sevoflurane,
    1.80%; desflurane 6.6%". Nickalls and Mapleson 2003, Table 1, prints the
    same three values. The project owner adopted these on 2026-11-14
    (`PL-LBVN`), over De Wolf et al. 2012's 2.0%, 1.2% and 6.0%. The test
    also checks that the Mapleson entry is the one adopted for the value, so
    that the figure and the record of where it came from cannot part.
    """

    agent = load_agent_parameters(agent_id)
    (mapleson,) = (
        source for source in agent.sources if source.citation.startswith("Mapleson WW. Effect")
    )

    assert agent.mac_at_age_40_percent == mapleson_age_40_mac_percent
    assert mapleson.adopted
    assert mapleson.authority_for == ("mac_at_age_40_percent",)


def test_the_stored_mac_key_names_the_age_it_holds() -> None:
    """The data key and `MAC_STORED_AT_AGE_YEARS` state one age.

    The key names the age so that a reader of a data file sees it, and the
    constant carries it to the `1 MAC (age 40)` line on screen. Changing one
    without the other would label a MAC with an age it is not for.
    """

    assert MAC_STORED_AT_AGE_YEARS == 40
    assert (
        f"mac_at_age_{MAC_STORED_AT_AGE_YEARS}_percent"
        in parameters_module._AgentPayload.model_fields
    )
    assert f"mac_at_age_{MAC_STORED_AT_AGE_YEARS}_percent" in {
        field.name for field in fields(AgentParameters)
    }


@pytest.mark.parametrize(
    ("agent_id", "specified_maximum_percent"),
    [
        # Dräger's product information for the Vapor 2000 and D-Vapor (order
        # number 90 66 655, 15.07-6, 2015), page 6, Technical Data: dosage range
        # "0.2 to 8 vol% (Sevoflurane)". Read at full text on 2026-11-28.
        ("sevoflurane", 8.0),
        # The Datex-Ohmeda Tec 5 Continuous Flow Vaporizer Operation and
        # Maintenance Manual (part number 1105-0100-000, August 1999), section
        # 7.1.1 on page 21: the model is headed "Isotec 5%", and its dial
        # settings run from 0.2 to 5. Read at full text on 2026-11-28. A Dräger
        # Vapor 2000 for isoflurane reaches 6%, so this maximum belongs to the
        # Isotec 5 and not to every isoflurane vaporizer.
        ("isoflurane", 5.0),
        # Johnston et al. 1994 (PMID 8067562), Abstract, read through PubMed on
        # 2026-10-17: Tec 6 output "was analyzed at all integer dial settings
        # from 1% to 18%".
        ("desflurane", 18.0),
    ],
)
def test_vaporizer_maximum_matches_its_cited_specification(
    agent_id: str, specified_maximum_percent: float
) -> None:
    """Each agent's dial maximum equals the vaporizer its source describes.

    The maximum is a device limit rather than a model parameter. It still
    bounds the delivered-concentration control a user turns. Each comment
    above names the adopted source, the page that states the value and when
    it was read (`PL-L46W`).
    """

    agent = load_agent_parameters(agent_id)

    assert agent.max_delivered_concentration_percent == specified_maximum_percent


def test_rejects_unknown_agent_id() -> None:
    with pytest.raises(SimulationConfigurationError, match="unknown agent_id"):
        load_agent_parameters("halothane")


def test_rejects_agent_file_with_mismatched_id(monkeypatch: Any) -> None:
    monkeypatch.setitem(parameters_module.AGENT_DATA_FILENAMES, "sevoflurane", "isoflurane.json")

    with pytest.raises(SimulationConfigurationError, match="expected 'sevoflurane'"):
        load_agent_parameters("sevoflurane")


def test_rejects_unknown_machine_id() -> None:
    """A machine id that is not listed is refused, and the refusal lists the ids that are."""

    refusal = "unknown machine_id: 'reference_circle'; expected one of ['reference_circle_system']"

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(refusal)}$"):
        load_machine_parameters("reference_circle")


def test_rejects_machine_file_with_mismatched_id(monkeypatch: Any) -> None:
    """A file that declares another machine's id is refused, not run under the id asked for.

    Only one profile ships, so the test lists the shipped file under a second
    id. The loader then reads a file that names a different machine from the
    one it was asked for (`PL-2FZ9`).
    """

    monkeypatch.setitem(
        parameters_module.MACHINE_DATA_FILENAMES,
        "second_circle_system",
        "reference_circle_system.json",
    )
    refusal = (
        "reference_circle_system.json declares id 'reference_circle_system', "
        "expected 'second_circle_system'"
    )

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(refusal)}$"):
        load_machine_parameters("second_circle_system")


def test_loads_reference_adult_parameters() -> None:
    patient = load_reference_adult_parameters()

    assert patient.id == "reference_adult_70kg"
    assert patient.weight_kg == 70.0
    assert patient.alveolar_gas_volume_l == 2.5
    assert patient.venous_pool_volume_l == 1.222
    assert patient.default_alveolar_ventilation_l_min == 4.0
    assert patient.default_cardiac_output_l_min == 5.0
    assert patient.vessel_rich_volume_l == 6.0
    assert patient.muscle_volume_l == 33.0
    assert patient.fat_volume_l == 14.5
    assert patient.total_perfusion_fraction == pytest.approx(1.0)
    assert len(patient.sources) >= 1


def test_rejects_unknown_schema_version() -> None:
    payload = _valid_agent_payload()
    payload["schema_version"] = 7

    with pytest.raises(SimulationConfigurationError, match="unsupported schema_version"):
        parse_agent_parameters(payload)


def test_rejects_nonfinite_partition_coefficient() -> None:
    payload = _valid_agent_payload()
    payload["blood_gas_partition_coefficient"] = float("nan")

    with pytest.raises(SimulationConfigurationError, match="blood_gas_partition_coefficient"):
        parse_agent_parameters(payload)


def test_rejects_max_delivered_concentration_percent_over_100() -> None:
    payload = _valid_agent_payload()
    payload["max_delivered_concentration_percent"] = 150.0

    with pytest.raises(SimulationConfigurationError, match="max_delivered_concentration_percent"):
        parse_agent_parameters(payload)


def test_rejects_nonpositive_max_delivered_concentration_percent() -> None:
    payload = _valid_agent_payload()
    payload["max_delivered_concentration_percent"] = 0.0

    with pytest.raises(SimulationConfigurationError, match="max_delivered_concentration_percent"):
        parse_agent_parameters(payload)


def test_rejects_mac_percent_over_100() -> None:
    payload = _valid_agent_payload()
    payload["mac_at_age_40_percent"] = 150.0

    with pytest.raises(SimulationConfigurationError, match="mac_at_age_40_percent"):
        parse_agent_parameters(payload)


def test_rejects_nonpositive_mac_percent() -> None:
    payload = _valid_agent_payload()
    payload["mac_at_age_40_percent"] = 0.0

    with pytest.raises(SimulationConfigurationError, match="mac_at_age_40_percent"):
        parse_agent_parameters(payload)


def test_an_agent_file_with_a_mac_too_small_to_divide_by_is_refused_by_its_payload() -> None:
    """The file meets the same floor as `MacPercent`, and the payload's error names the field.

    Before `PL-LHCL`'s review, the payload accepted any MAC above 0%, and a
    MAC of 1e-310% was refused only later, by `MacPercent`, outside the errors
    that the payload collects for the file.
    """

    payload = _valid_agent_payload()
    payload["mac_at_age_40_percent"] = 1e-310

    with pytest.raises(SimulationConfigurationError) as refused:
        parse_agent_parameters(payload)

    assert "1 validation error for _AgentPayload\nmac_at_age_40_percent\n" in str(refused.value)
    assert (
        "must be at least 5.6e-307, because 100 divided by a smaller MAC is larger than any "
        "number the simulator holds"
    ) in str(refused.value)

    payload["mac_at_age_40_percent"] = 100.0 / sys.float_info.max

    assert parse_agent_parameters(payload).mac_at_age_40_percent == 100.0 / sys.float_info.max


def test_an_agent_with_a_non_positive_mac_is_refused() -> None:
    """The record, and not only the loader, refuses a zero MAC divisor (`PL-0FJ8`).

    `Percent` admits zero, because a dial can read zero. So the payload's
    `PositivePercent` above was the only thing that kept a zero MAC out of an
    `AgentParameters`. A record built any other way, such as by
    `dataclasses.replace` in a test or a notebook, carried the zero to
    `format_mac_reference`, which printed `1 MAC sevoflurane = 0.0%`. Since
    `PL-F9TC`, the record stores its MAC as a `MacPercent`, which refuses zero
    when it is built. The record also refuses a MAC that was not built as
    one, a `Percent` included. A negative MAC never gets this far: `Percent`
    refuses it when built, and stores minus zero as zero.
    """

    sevoflurane = load_sevoflurane_parameters()

    for given in (0.0, -0.0):
        with pytest.raises(
            SimulationConfigurationError, match=r"^mac_percent of 0\.0 is not a MAC: "
        ):
            MacPercent(given)

    for unchecked in (Percent(0.0), Percent(2.0), 2.0):
        with pytest.raises(
            TypeError, match="^mac_at_age_40_percent of .* was not built as MacPercent"
        ):
            replace(sevoflurane, mac_at_age_40_percent=unchecked)

    with pytest.raises(
        SimulationConfigurationError, match="^mac_percent of -2.0 is outside 0 to 100"
    ):
        MacPercent(-2.0)

    assert replace(sevoflurane, mac_at_age_40_percent=MacPercent(2.0)).mac_at_age_40_percent == 2.0


def test_an_agent_record_is_held_to_its_vaporizer_maximum_however_it_is_built() -> None:
    """The record, and not only the loader, refuses a zero maximum and a MAC above it (`PL-HPKK`).

    The loader's `PositivePercent` and `_mac_at_age_40_must_not_exceed_vaporizer_max`
    refuse both for a file. Until `PL-HPKK`, a record built by `dataclasses.replace`
    was checked by neither. A run opens at 1 MAC, so a MAC above the agent's own
    vaporizer maximum would open the run at a dial setting the vaporizer cannot
    deliver. Each record below sets both values itself, so the expected refusal does
    not depend on the shipped file. A MAC equal to the maximum is accepted, as the
    loader accepts it.
    """

    sevoflurane = load_sevoflurane_parameters()

    with pytest.raises(
        SimulationConfigurationError,
        match="^max_delivered_concentration_percent must be positive and finite" + REFUSAL_REASON,
    ):
        replace(sevoflurane, max_delivered_concentration_percent=Percent(0.0))

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            r"^mac_at_age_40_percent of 9% is above the vaporizer maximum of 8%: the agent's own "
            r"vaporizer could not deliver 1 MAC, which is where a run opens$"
        ),
    ):
        replace(
            sevoflurane,
            max_delivered_concentration_percent=Percent(8.0),
            mac_at_age_40_percent=MacPercent(9.0),
        )

    at_the_maximum = replace(
        sevoflurane,
        max_delivered_concentration_percent=Percent(2.5),
        mac_at_age_40_percent=MacPercent(2.5),
    )

    assert (
        at_the_maximum.mac_at_age_40_percent
        == at_the_maximum.max_delivered_concentration_percent
        == 2.5
    )


def test_rejects_mac_percent_exceeding_max_delivered_concentration_percent() -> None:
    payload = _valid_agent_payload()
    payload["max_delivered_concentration_percent"] = 8.0
    payload["mac_at_age_40_percent"] = 9.0

    with pytest.raises(
        SimulationConfigurationError,
        match=(
            r"mac_at_age_40_percent of 9% is above the vaporizer maximum of 8%: the agent's own "
            r"vaporizer could not deliver 1 MAC, which is where a run opens"
        ),
    ):
        parse_agent_parameters(payload)


def test_an_agent_file_with_its_mac_at_the_vaporizer_maximum_loads() -> None:
    """The loader applies the record's rule to a file, so a MAC equal to the maximum is accepted."""

    payload = _valid_agent_payload()
    payload["max_delivered_concentration_percent"] = 8.0
    payload["mac_at_age_40_percent"] = 8.0

    assert parse_agent_parameters(payload).mac_at_age_40_percent == 8.0


def test_mac_cross_check_is_a_model_validator_not_a_field_validator() -> None:
    """The only cross-field agent check must fail closed (regression test for PL-016).

    When the guard was a `field_validator` reading `info.data`, it saw
    `max_delivered_concentration_percent` only because that field happened
    to be declared first. Reordering the two fields turned the guard into a
    silent no-op. A file declaring 40% MAC on a 5% vaporizer would then load
    cleanly, and `AgentUptakeSystem.for_agent()` starts every run at 1 MAC.
    A model validator runs after every field is populated, so declaration
    order cannot affect it.
    """

    decorators = parameters_module._AgentPayload.__pydantic_decorators__

    assert "_mac_at_age_40_must_not_exceed_vaporizer_max" in decorators.model_validators
    assert "_mac_at_age_40_must_not_exceed_vaporizer_max" not in decorators.field_validators


def test_mac_cross_check_fires_with_the_fields_declared_in_either_order() -> None:
    """Run the shipped guard on a model that declares the two fields in either order.

    One of the two orders is the one that previously defeated the guard.
    """

    guard = parameters_module._AgentPayload.__dict__["_mac_at_age_40_must_not_exceed_vaporizer_max"]
    payload = {"mac_at_age_40_percent": 40.0, "max_delivered_concentration_percent": 5.0}

    for first, second in (
        ("mac_at_age_40_percent", "max_delivered_concentration_percent"),
        ("max_delivered_concentration_percent", "mac_at_age_40_percent"),
    ):
        probe = type(
            "AgentPayloadFieldOrderProbe",
            (BaseModel,),
            {
                "__annotations__": {first: float, second: float},
                "guard": model_validator(mode="after")(guard),
            },
        )

        assert list(probe.model_fields) == [first, second]

        with pytest.raises(PydanticValidationError, match="mac_at_age_40_percent"):
            probe.model_validate(payload)


def test_every_shipped_agent_can_deliver_its_own_one_mac() -> None:
    """No shipped agent file may declare a MAC that its own vaporizer cannot reach.

    `for_agent()` starts every run at 1 MAC, so the vaporizer must be able to
    deliver it.
    """

    for agent_id in ("sevoflurane", "isoflurane", "desflurane"):
        agent = load_agent_parameters(agent_id)

        assert agent.mac_at_age_40_percent <= agent.max_delivered_concentration_percent


def test_rejects_perfusion_fractions_that_do_not_sum_to_one() -> None:
    payload = _valid_patient_payload()
    tissue_groups = deepcopy(payload["tissue_groups"])

    assert isinstance(tissue_groups, dict)
    fat = tissue_groups["fat"]

    assert isinstance(fat, dict)
    fat["perfusion_fraction"] = 0.05
    payload["tissue_groups"] = tissue_groups

    with pytest.raises(SimulationConfigurationError, match="perfusion fractions must sum to 1"):
        parse_reference_adult_parameters(payload)


def test_rejects_missing_provenance() -> None:
    payload = _valid_agent_payload()
    payload["sources"] = []

    with pytest.raises(
        SimulationConfigurationError, match="sources must contain at least one reference"
    ):
        parse_agent_parameters(payload)


def test_rejects_unknown_top_level_agent_key() -> None:
    """A typo'd duplicate of a real key must fail, not be silently dropped.

    The review harness reproduced exactly this case as P1-4. The correctly
    spelled key is still present, so nothing is *missing*. Without this check
    the load would succeed, and the misspelled edit would have no effect.
    """

    payload = _valid_agent_payload()
    payload["blood_gas_partitition_coefficient"] = 9.9

    with pytest.raises(SimulationConfigurationError, match="blood_gas_partitition_coefficient"):
        parse_agent_parameters(payload)


def test_rejects_unknown_nested_agent_key() -> None:
    payload = _valid_agent_payload()
    coefficients = deepcopy(payload["tissue_gas_partition_coefficients"])

    assert isinstance(coefficients, dict)
    coefficients["muscel"] = 2.4
    payload["tissue_gas_partition_coefficients"] = coefficients

    with pytest.raises(SimulationConfigurationError, match="muscel"):
        parse_agent_parameters(payload)


def test_rejects_unknown_key_in_a_source_entry() -> None:
    payload = _valid_agent_payload()
    sources = deepcopy(payload["sources"])

    assert isinstance(sources, list)
    first = sources[0]

    assert isinstance(first, dict)
    first["doi"] = "10.1000/example"
    payload["sources"] = sources

    with pytest.raises(SimulationConfigurationError, match="doi"):
        parse_agent_parameters(payload)


def test_rejects_unknown_top_level_patient_key() -> None:
    payload = _valid_patient_payload()
    payload["height_cm"] = 175.0

    with pytest.raises(SimulationConfigurationError, match="height_cm"):
        parse_reference_adult_parameters(payload)


def test_rejects_unknown_tissue_group_name() -> None:
    """An unmodeled compartment must fail rather than be quietly ignored.

    A file naming a `brain` group documents a four-compartment model while
    the app runs three. The perfusion-fraction sum check would not catch
    this, because the three modeled fractions still total 1.
    """

    payload = _valid_patient_payload()
    tissue_groups = deepcopy(payload["tissue_groups"])

    assert isinstance(tissue_groups, dict)
    tissue_groups["brain"] = {"volume_l": 1.4, "perfusion_fraction": 0.0}
    payload["tissue_groups"] = tissue_groups

    with pytest.raises(SimulationConfigurationError, match="brain"):
        parse_reference_adult_parameters(payload)


def test_rejects_unknown_key_inside_a_tissue_group() -> None:
    payload = _valid_patient_payload()
    tissue_groups = deepcopy(payload["tissue_groups"])

    assert isinstance(tissue_groups, dict)
    fat = tissue_groups["fat"]

    assert isinstance(fat, dict)
    fat["volume_ml"] = 14500.0
    payload["tissue_groups"] = tissue_groups

    with pytest.raises(SimulationConfigurationError, match="volume_ml"):
        parse_reference_adult_parameters(payload)


def test_every_payload_model_documents_why_it_exists() -> None:
    """Every payload model must say why it exists, or its pair looks like duplication (PL-007).

    Each `_...Payload` is paired with a public dataclass that does not depend
    on Pydantic. This design is correct. The pairing keeps the validation
    library out of the rest of `core/`. The two shapes also differ: the
    payload mirrors the file's nesting, and the public type is flat. A reader
    who does not find that written down is liable to "simplify" the pair
    away. That would couple the compartments to Pydantic and let the JSON
    layout dictate the type that the simulation reads.

    The test walks the subclasses of `_StrictPayload` rather than listing
    them, as the strictness test that follows does. A payload model added
    later is then checked automatically, so its docstring does not depend on
    someone remembering to add the model to a list. This test does not check
    what the docstring *says*, because that cannot be checked. It checks only
    that the docstring exists.
    """

    strict_base = parameters_module._StrictPayload

    assert strict_base.__doc__, "the base carries the rationale the subclasses point at"

    for model in strict_base.__subclasses__():
        assert model.__doc__, (
            f"{model.__name__} has no docstring: a reader landing on it cannot tell "
            "why it exists beside its public dataclass"
        )


def test_every_payload_model_forbids_unknown_keys() -> None:
    """Every payload model must reject unknown keys, including models added later.

    Inheriting `_StrictPayload` is what makes a new payload model strict by
    default. This test walks the subclass tree, so it catches a model that
    opts back out, or one declared against `BaseModel` directly. The test
    catches such a model here, before a data file loads wrongly in real use.
    """

    # Reaching for the private base is the point: it is the guard under test.
    strict_base = parameters_module._StrictPayload
    subclasses = strict_base.__subclasses__()

    assert len(subclasses) == 10, "a payload model was added or removed; update this count"

    for model in subclasses:
        assert model.model_config.get("extra") == "forbid", model.__name__

    declared_payload_models = {
        name
        for name, value in vars(parameters_module).items()
        if name.endswith("Payload")
        and isinstance(value, type)
        and issubclass(value, BaseModel)
        and value is not strict_base
    }

    assert declared_payload_models == {model.__name__ for model in subclasses}, (
        "a payload model does not inherit _StrictPayload"
    )


def test_every_agent_carries_a_mac_awake_fraction_below_its_mac() -> None:
    """MAC-awake is a lower endpoint than MAC, for every shipped agent.

    Awakening happens at a lower concentration than immobility to incision,
    so a stored band reaching 1 MAC is a data error rather than an unusual
    agent. The test reads the shipped files, not a synthetic payload,
    because the shipped files are what the chart actually draws.
    """

    for agent_id in AGENT_DATA_FILENAMES:
        agent = load_agent_parameters(agent_id)
        mac_awake = agent.mac_awake

        assert 0.0 < mac_awake.fraction_of_mac < 1.0
        assert 0.0 < mac_awake.standard_deviation_fraction_of_mac
        assert 0.0 < mac_awake.fraction_of_mac - mac_awake.standard_deviation_fraction_of_mac
        assert mac_awake.fraction_of_mac + mac_awake.standard_deviation_fraction_of_mac < 1.0
        assert mac_awake.mac_reference_basis.strip()


@pytest.mark.parametrize(
    ("agent_id", "fraction_of_mac", "standard_deviation_fraction_of_mac"),
    [
        # Katoh et al. 1993, Abstract: "MAC-Awake values for sevoflurane and
        # isoflurane obtained by slow washout were 0.34 +/- 0.05 and 0.31 +/-
        # 0.05 (mean +/- SD), respectively, when MAC-Awake was expressed as a
        # ratio to age-adjusted MAC."
        ("sevoflurane", 0.34, 0.05),
        ("isoflurane", 0.31, 0.05),
        # Chortkoff et al. 1995, Abstract: desflurane's MAC-awake is "2.60% +/-
        # 0.46%", which is "36% of MAC". The paper gives the spread only in
        # percent, so the file stores it as a fraction of the MAC that the 36%
        # is taken against, rounded to three decimals. That MAC is Rampil et
        # al. 1991, Abstract: "7.25 +/- 0.0 (mean +/- SD) in the 18-30-yr age
        # group".
        ("desflurane", 0.36, round(0.46 / 7.25, 3)),
    ],
)
def test_mac_awake_matches_its_adopted_primary_source(
    agent_id: str, fraction_of_mac: float, standard_deviation_fraction_of_mac: float
) -> None:
    """Each stored MAC-awake fraction and spread equals its published value.

    The expected values are typed from the adopted papers, not read from the
    data files. A pin copied from a file catches a later edit but not a value
    that was wrong when it was entered. Before this test, a 10% error in
    sevoflurane's fraction passed all 1,654 data-dependent unit and
    integration tests except `doc_check`'s comparison of the `docs/MODEL.md`
    provenance table with the file, and that table was written from the
    stored value. Only desflurane's fraction had a published check, and it
    passed by float rounding (`PL-H1JH`).

    Each paper was read as its PubMed abstract on 2026-10-17: Katoh et al.
    (PMID 8214700), Chortkoff et al. (PMID 7574003) and Rampil et al. (PMID
    2001020). None of the three is in PubMed Central or the references
    corpus, so the abstract is the locator.
    """

    mac_awake = load_agent_parameters(agent_id).mac_awake

    assert mac_awake.fraction_of_mac == fraction_of_mac
    assert mac_awake.standard_deviation_fraction_of_mac == standard_deviation_fraction_of_mac


@pytest.mark.parametrize(
    ("agent_id", "g_ml", "standard_deviation_g_ml"),
    [
        # Laster, Fang and Eger 1994, Abstract: "we obtained the following
        # values at 20 degrees C: desflurane 1.4651 +/- 0.0004 g/mL (mean +/-
        # SD); ... isoflurane 1.5019 +/- 0.0006 g/mL; and sevoflurane 1.5203
        # +/- 0.0008 g/mL."
        ("sevoflurane", 1.5203, 0.0008),
        ("isoflurane", 1.5019, 0.0006),
        ("desflurane", 1.4651, 0.0004),
    ],
)
def test_liquid_density_matches_its_adopted_primary_source(
    agent_id: str, g_ml: float, standard_deviation_g_ml: float
) -> None:
    """Each stored density, its spread and its temperature equal the published ones.

    The expected values are typed from the abstract of Laster, Fang and Eger
    (PMID 8198275), read on 2026-10-26, not from the data files. The paper is
    in neither PubMed Central nor the references corpus (`PL-KZ99`).
    """

    density = load_agent_parameters(agent_id).liquid_density

    assert density.g_ml == g_ml
    assert density.standard_deviation_g_ml == standard_deviation_g_ml
    assert density.measured_at_celsius == 20.0


@pytest.mark.parametrize(
    ("agent_id", "molar_mass_g_mol"),
    [
        # ChEMBL release 34, read through the ChEMBL MCP server on 2026-10-26:
        # CHEMBL1200694, C4H3F7O, full_mwt 200.05; CHEMBL1256, C3H2ClF5O,
        # full_mwt 184.49; CHEMBL1200733, C3H2F6O, full_mwt 168.04.
        ("sevoflurane", 200.05),
        ("isoflurane", 184.49),
        ("desflurane", 168.04),
    ],
)
def test_molar_mass_matches_its_adopted_source(agent_id: str, molar_mass_g_mol: float) -> None:
    assert load_agent_parameters(agent_id).molar_mass_g_mol == molar_mass_g_mol


def test_an_agent_derives_its_vapour_per_liquid_ratio_from_its_density_and_molar_mass() -> None:
    """At 1.5 g/mL and 200 g/mol, 1 mL of liquid is 0.0075 mol, which fills 0.0075 x 24 055 mL."""

    agent = parse_agent_parameters(_valid_agent_payload())

    assert agent.vapour_volume_per_liquid_volume == pytest.approx(0.0075 * 24_055.1, rel=1e-5)


@pytest.mark.parametrize("molar_mass_g_mol", [0.0, -200.0])
def test_rejects_a_molar_mass_that_is_not_positive(molar_mass_g_mol: float) -> None:
    payload = _valid_agent_payload()
    payload["molar_mass_g_mol"] = molar_mass_g_mol

    with pytest.raises(SimulationConfigurationError, match=r"molar_mass_g_mol\n"):
        parse_agent_parameters(payload)


def test_an_agent_record_refuses_a_molar_mass_that_is_not_positive() -> None:
    agent = load_agent_parameters("sevoflurane")

    with pytest.raises(SimulationConfigurationError, match="^molar_mass_g_mol must be"):
        replace(agent, molar_mass_g_mol=0.0)


@pytest.mark.parametrize(
    ("liquid_density", "shown_and_type"),
    [(None, "None has type NoneType"), (1.5203, "1.5203 has type float")],
)
def test_an_agent_record_refuses_a_liquid_density_that_is_not_a_liquid_density(
    liquid_density: object, shown_and_type: str
) -> None:
    """A record whose `liquid_density` is not a `LiquidDensity` is refused when built.

    Before this test, `replace(agent, liquid_density=None)` built a record without an error.
    The record failed only later, at the first conversion that used the density.
    The first blind review pass on `PL-KZ99` found the problem. One case passes a bare
    density instead of a `LiquidDensity`. It checks that the error message names the given
    value and its type.
    """

    agent = load_agent_parameters("sevoflurane")

    with pytest.raises(
        TypeError,
        match=re.escape(
            f"liquid_density must be a LiquidDensity, which checks its own fields, and "
            f"{shown_and_type}"
        ),
    ):
        replace(agent, liquid_density=liquid_density)


def test_an_agent_record_refuses_a_molar_mass_whose_ratio_overflows() -> None:
    """The vapor-to-liquid ratio is formed when the record is built.

    The tissue:blood quotients are formed at the same point. A molar mass of
    1e-306 g/mol is positive and finite, but the ratio it makes is not. Before
    this test, the record was built without error, and the overflow appeared
    only at a conversion (`PL-KZ99`'s first blind review pass).
    """

    agent = load_agent_parameters("sevoflurane")

    with pytest.raises(SimulationConfigurationError, match="give a vapor-to-liquid ratio"):
        replace(agent, molar_mass_g_mol=1e-306)


def test_rejects_a_liquid_density_measured_at_another_temperature_under_its_file_key() -> None:
    payload = _valid_agent_payload()
    payload["liquid_density"] = {
        "g_ml": 1.5,
        "standard_deviation_g_ml": 0.001,
        "measured_at_celsius": 25.0,
    }

    with pytest.raises(
        SimulationConfigurationError,
        match=r"(?s)liquid_density\n.*a liquid density measured at 25\.0 degrees C cannot be used",
    ):
        parse_agent_parameters(payload)


@pytest.mark.parametrize(
    ("measured_at_celsius", "reason"),
    [("20", "must be a number"), (True, "must be a number"), (math.nan, "must be finite")],
)
def test_rejects_a_measurement_temperature_that_is_not_a_finite_number_under_its_file_key(
    measured_at_celsius: object, reason: str
) -> None:
    """The file's temperature is checked to be a number before it is compared with 20 °C.

    It is the temperature at which the liquid density was measured. A string "20" or `true`
    in the file makes the file malformed. Neither value is a measurement at 20 °C.
    """

    payload = _valid_agent_payload()
    payload["liquid_density"] = {
        "g_ml": 1.5,
        "standard_deviation_g_ml": 0.001,
        "measured_at_celsius": measured_at_celsius,
    }

    with pytest.raises(
        SimulationConfigurationError,
        match=rf"liquid_density\.measured_at_celsius\n +Value error, {reason} \[",
    ):
        parse_agent_parameters(payload)


@pytest.mark.parametrize("key", ["molar_mass_g_mol", "liquid_density"])
def test_rejects_an_agent_file_missing_a_liquid_property(key: str) -> None:
    payload = _valid_agent_payload()
    del payload[key]

    with pytest.raises(SimulationConfigurationError, match=rf"{key}\n +Field required"):
        parse_agent_parameters(payload)


def test_rejects_a_mac_awake_band_reaching_zero() -> None:
    """A lower edge at or below zero is not a concentration."""

    payload = _valid_agent_payload()
    payload["mac_awake"] = {
        "fraction_of_mac": 0.05,
        "standard_deviation_fraction_of_mac": 0.05,
        "mac_reference_basis": "test basis only",
    }

    with pytest.raises(SimulationConfigurationError, match="lower edge must be strictly positive"):
        parse_agent_parameters(payload)


def test_rejects_a_mac_awake_band_whose_edges_coincide() -> None:
    """`PL-WRVX`: a spread too small to separate the edges is refused when the file is read.

    A standard deviation of 1e-17 is positive, so `PositiveFraction` accepts
    it. But 0.34 minus it and 0.34 plus it are the same double, so there is no
    band to draw. The chart's `mac_awake_band_percent` refuses that band. The
    loader applies the same rule, so a file it accepts cannot halt every run
    when the chart is drawn.
    """

    payload = _valid_agent_payload()
    payload["mac_awake"] = {
        "fraction_of_mac": 0.34,
        "standard_deviation_fraction_of_mac": 1e-17,
        "mac_reference_basis": "test basis only",
    }

    with pytest.raises(SimulationConfigurationError, match="upper edge must lie above"):
        parse_agent_parameters(payload)


def test_rejects_a_mac_awake_band_reaching_one_mac() -> None:
    """An upper edge at 1 MAC would erase the decrement the chart exists to show.

    The band and the 1 MAC line are drawn so that the gap between them shows
    the decrement required for arousal. A band touching the anesthetizing
    reference is not a rendering nuisance. It contradicts what MAC-awake is.
    """

    payload = _valid_agent_payload()
    payload["mac_awake"] = {
        "fraction_of_mac": 0.96,
        "standard_deviation_fraction_of_mac": 0.05,
        "mac_reference_basis": "test basis only",
    }

    with pytest.raises(SimulationConfigurationError, match="below 1 MAC"):
        parse_agent_parameters(payload)


def test_rejects_a_mac_awake_fraction_above_one() -> None:
    """The stored value is a fraction of MAC, so it cannot exceed one."""

    payload = _valid_agent_payload()
    payload["mac_awake"] = {
        "fraction_of_mac": 2.6,
        "standard_deviation_fraction_of_mac": 0.05,
        "mac_reference_basis": "test basis only",
    }

    with pytest.raises(SimulationConfigurationError, match="mac_awake"):
        parse_agent_parameters(payload)


def test_rejects_a_mac_awake_block_missing_its_reference_basis() -> None:
    """A fraction with no stated denominator invites a reading in the wrong context.

    `_StrictPayload` also forbids an *extra* key here. So a file that records
    the denominator under a name the loader does not know fails to load,
    rather than the loader silently dropping the key.
    """

    payload = _valid_agent_payload()
    payload["mac_awake"] = {"fraction_of_mac": 0.34, "standard_deviation_fraction_of_mac": 0.05}

    with pytest.raises(SimulationConfigurationError, match="mac_reference_basis"):
        parse_agent_parameters(payload)

    payload["mac_awake"] = {
        "fraction_of_mac": 0.34,
        "standard_deviation_fraction_of_mac": 0.05,
        "mac_reference_basis": "test basis only",
        "mac_awake_percent": 0.68,
    }

    with pytest.raises(SimulationConfigurationError, match="mac_awake_percent"):
        parse_agent_parameters(payload)


@pytest.mark.parametrize(
    ("fraction_of_mac", "standard_deviation_fraction_of_mac", "message"),
    [
        (
            math.nan,
            0.05,
            "MAC-awake fraction_of_mac must be positive and finite, and nan is not finite",
        ),
        (
            0.0,
            0.05,
            "MAC-awake fraction_of_mac must be positive and finite, and 0.0 is not greater "
            "than zero",
        ),
        (
            0.34,
            math.inf,
            "MAC-awake standard_deviation_fraction_of_mac must be nonnegative and finite, and "
            "inf is not finite",
        ),
        (
            0.34,
            -0.05,
            "MAC-awake standard_deviation_fraction_of_mac must be nonnegative and finite, and "
            "-0.05 is negative",
        ),
    ],
)
def test_a_mac_awake_record_refuses_a_fraction_or_spread_that_is_not_a_measurement(
    fraction_of_mac: float, standard_deviation_fraction_of_mac: float, message: str
) -> None:
    """`PL-LHCL`: the record checks each of its two numbers when it is built, not only the loader.

    Before this test, a `MacAwakeReference` built directly or by `replace`
    held a NaN fraction or a negative spread without an error. Each case
    states the whole message, so a changed condition, field or value fails
    the test.
    """

    with pytest.raises(SimulationConfigurationError) as refused:
        MacAwakeReference(
            fraction_of_mac=MacMultiple(fraction_of_mac),
            standard_deviation_fraction_of_mac=MacMultiple(standard_deviation_fraction_of_mac),
            mac_reference_basis="test basis only",
        )

    assert str(refused.value) == message


@pytest.mark.parametrize(
    ("fraction_of_mac", "standard_deviation_fraction_of_mac", "message"),
    [
        (0.05, 0.05, "the MAC-awake band's lower edge must be strictly positive, got 0.05 - 0.05"),
        (
            0.34,
            0.0,
            "the MAC-awake band's upper edge must lie above its lower edge, got 0.34 ± 0.0",
        ),
        (
            0.98,
            0.05,
            "the MAC-awake band's upper edge must lie below 1 MAC, got 0.98 + 0.05, "
            "which is 1.03 MAC",
        ),
    ],
)
def test_a_mac_awake_record_refuses_a_band_that_cannot_be_drawn(
    fraction_of_mac: float, standard_deviation_fraction_of_mac: float, message: str
) -> None:
    """`PL-LHCL`: the record refuses a band that the chart could not draw, when it is built.

    Before this test, a band reaching 1 MAC was refused only when the chart
    drew it. The message is the one that `mac_awake_band_fractions` gives,
    and its `ValueError` is kept as the cause.
    """

    with pytest.raises(SimulationConfigurationError) as refused:
        MacAwakeReference(
            fraction_of_mac=MacMultiple(fraction_of_mac),
            standard_deviation_fraction_of_mac=MacMultiple(standard_deviation_fraction_of_mac),
            mac_reference_basis="test basis only",
        )

    assert str(refused.value) == message
    assert isinstance(refused.value.__cause__, ValueError)


@pytest.mark.parametrize(
    ("fraction_of_mac", "standard_deviation_fraction_of_mac", "refused_field"),
    [
        (Fraction(0.0061), 0.0009, "fraction_of_mac of 0.0061"),
        (0.61, Fraction(0.0009), "standard_deviation_fraction_of_mac of 0.0009"),
    ],
    ids=["fraction", "spread"],
)
def test_a_mac_awake_record_refuses_a_value_built_as_another_quantity(
    fraction_of_mac: float, standard_deviation_fraction_of_mac: float, refused_field: str
) -> None:
    """A share of one atmosphere is not a fraction of MAC (`PL-BQ46`).

    `MacMultiple` checks nothing, so `MacMultiple(Fraction(0.0061))` is the
    `Fraction` itself. Sevoflurane's MAC-awake given as a share of one
    atmosphere would put the band at 0.011% instead of 0.61%. The spread is
    refused the same way, and the message names the field that was refused.
    """

    with pytest.raises(TypeError) as refused:
        MacAwakeReference(
            fraction_of_mac=MacMultiple(fraction_of_mac),
            standard_deviation_fraction_of_mac=MacMultiple(standard_deviation_fraction_of_mac),
            mac_reference_basis="test basis only",
        )

    assert str(refused.value) == (
        f"MAC-awake {refused_field} was built as Fraction, and a MAC-awake value is a "
        "multiple of MAC: give the fraction of MAC itself, not a value checked as another "
        "quantity (core/concentration.py, MacMultiple)"
    )


def test_a_mac_awake_record_refuses_an_integer_too_large_for_a_float_by_name() -> None:
    """Before this test, `10**400` escaped as Python's `OverflowError` from the band check."""

    agent = load_agent_parameters("sevoflurane")

    with pytest.raises(SimulationConfigurationError) as refused:
        replace(agent.mac_awake, fraction_of_mac=10**400)

    assert str(refused.value) == (
        f"MAC-awake fraction_of_mac of {10**400} is outside the range a float holds, "
        f"{-sys.float_info.max!r} to {sys.float_info.max!r}"
    )


@pytest.mark.parametrize(
    ("mac_awake", "shown_and_type"),
    [
        (
            SimpleNamespace(fraction_of_mac=math.nan),
            "namespace(fraction_of_mac=nan) has type SimpleNamespace",
        ),
        ({"fraction_of_mac": 0.34}, "{'fraction_of_mac': 0.34} has type dict"),
    ],
)
def test_an_agent_record_refuses_a_mac_awake_that_is_not_a_mac_awake_reference(
    mac_awake: object, shown_and_type: str
) -> None:
    """`PL-LHCL`: the band's own check would never run for a stand-in object."""

    agent = load_agent_parameters("sevoflurane")

    with pytest.raises(TypeError) as refused:
        replace(agent, mac_awake=mac_awake)

    assert str(refused.value) == (
        f"mac_awake must be a MacAwakeReference, which checks its own band, and {shown_and_type}"
    )


@pytest.mark.parametrize(("basis", "shown_basis"), [("", "''"), ("   ", "'   '"), (None, "None")])
def test_a_mac_awake_record_refuses_a_reference_basis_that_is_not_text(
    basis: object, shown_basis: str
) -> None:
    """`PL-LHCL`: a MAC-awake fraction must say which MAC it is a fraction of.

    The loader refused an empty basis in a file. Before this test, a record
    built directly or by `replace` held one without an error, and its
    fraction then had no stated denominator.
    """

    agent = load_agent_parameters("sevoflurane")

    with pytest.raises(SimulationConfigurationError) as refused:
        replace(agent.mac_awake, mac_reference_basis=basis)

    assert str(refused.value) == (
        f"MAC-awake mac_reference_basis must be a nonempty string, and {shown_basis} is not one: "
        'say which MAC the fraction is a fraction of (docs/PARAMETERS.md, "The MAC-awake '
        'fractions")'
    )
    assert isinstance(refused.value.__cause__, ValueError)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        (
            "fraction_of_mac",
            "0.34",
            "MAC-awake fraction_of_mac of '0.34' has type str, not int or float: build it from "
            "an int or a float, which is then checked against its range (core/checked_number.py)",
        ),
        (
            "standard_deviation_fraction_of_mac",
            True,
            "MAC-awake standard_deviation_fraction_of_mac of True has type bool, not int or "
            "float: build it from an int or a float, which is then checked against its range "
            "(core/checked_number.py)",
        ),
    ],
)
def test_a_mac_awake_record_refuses_a_band_value_that_is_not_a_number(
    field: str, value: object, message: str
) -> None:
    """The record names the field and the value's type before any comparison reads it."""

    agent = load_agent_parameters("sevoflurane")

    with pytest.raises(TypeError) as refused:
        replace(agent.mac_awake, **{field: value})

    assert str(refused.value) == message


@pytest.mark.parametrize(
    ("weight_kg", "message"),
    [
        (math.nan, "weight_kg must be positive and finite, and nan is not finite"),
        (math.inf, "weight_kg must be positive and finite, and inf is not finite"),
        (0.0, "weight_kg must be positive and finite, and 0.0 is not greater than zero"),
        (-70.0, "weight_kg must be positive and finite, and -70.0 is not greater than zero"),
    ],
)
def test_a_patient_record_refuses_a_weight_that_is_not_positive_and_finite(
    weight_kg: float, message: str
) -> None:
    """`PL-LHCL`: the loader refused such a weight in a file, and now the record does too.

    Before this test, `replace(patient, weight_kg=nan)` built a record
    without an error.
    """

    with pytest.raises(SimulationConfigurationError) as refused:
        replace(load_reference_adult_parameters(), weight_kg=weight_kg)

    assert str(refused.value) == message


@pytest.mark.parametrize(
    ("weight_kg", "shown_and_type"), [("70", "'70' has type str"), (True, "True has type bool")]
)
def test_a_patient_record_refuses_a_weight_that_is_not_a_number(
    weight_kg: object, shown_and_type: str
) -> None:
    """The weight is refused as the wrong type before any comparison reads it."""

    with pytest.raises(TypeError) as refused:
        replace(load_reference_adult_parameters(), weight_kg=weight_kg)

    assert str(refused.value) == (
        f"weight_kg of {shown_and_type}, not int or float: build it from an int or a float, "
        "which is then checked against its range (core/checked_number.py)"
    )


@pytest.mark.parametrize(
    ("field", "message"),
    [
        (
            "default_alveolar_ventilation_l_min",
            "alveolar_ventilation_l_min of 5.0 was not built as AlveolarVentilation, it is "
            "float: build it as AlveolarVentilation(...) where it is set, which checks it "
            'against the supported range once (docs/INTERFACE.md, "Supported input ranges")',
        ),
        (
            "default_cardiac_output_l_min",
            "cardiac_output_l_min of 5.0 was not built as CardiacOutput, it is float: build it "
            "as CardiacOutput(...) where it is set, which checks it against the supported range "
            'once (docs/INTERFACE.md, "Supported input ranges")',
        ),
    ],
)
def test_a_patient_record_refuses_a_default_flow_not_built_as_its_checked_type(
    field: str, message: str
) -> None:
    """`PL-LHCL`: a patient's default flows are checked types from the file onward.

    The loader builds each one, so a flow outside its supported range is
    refused when the file is read rather than when a run opens. A record
    given a bare `float` refuses it whatever its value.
    """

    with pytest.raises(TypeError) as refused:
        replace(load_reference_adult_parameters(), **{field: 5.0})

    assert str(refused.value) == message


@pytest.mark.parametrize(
    ("field", "zero_flow"),
    [
        ("default_alveolar_ventilation_l_min", AlveolarVentilation(0.0)),
        ("default_cardiac_output_l_min", CardiacOutput(0.0)),
    ],
)
def test_a_patient_record_refuses_a_default_flow_of_zero(field: str, zero_flow: float) -> None:
    """`PL-LHCL`: a default flow of zero is a supported setting but not a patient's default.

    Both supported ranges start at zero, so the checked types accept zero.
    The loader refused a zero default in a file. Before this test, a record
    built by `replace` held one without an error.
    """

    with pytest.raises(SimulationConfigurationError) as refused:
        replace(load_reference_adult_parameters(), **{field: zero_flow})

    assert str(refused.value) == (
        f"{field} must be positive and finite, and 0.0 is not greater than zero"
    )


def test_a_patient_file_with_an_alveolar_ventilation_above_the_supported_range_is_refused() -> None:
    """The file's alveolar ventilation becomes an `AlveolarVentilation` when the file is read.

    12 L/min is the supported maximum (`MAXIMUM_ALVEOLAR_VENTILATION_L_MIN`),
    so 12.5 L/min is refused there, before any run is built from the file.
    """

    payload = _valid_patient_payload()
    payload["default_alveolar_ventilation_l_min"] = 12.5

    with pytest.raises(SimulationConfigurationError) as refused:
        parse_reference_adult_parameters(payload)

    assert str(refused.value) == (
        "alveolar_ventilation_l_min of 12.5 is outside the supported input range of 0.0 to "
        "12.0 L/min, which is the domain this compartment model is claimed to represent a "
        'patient over (docs/INTERFACE.md, "Supported input ranges")'
    )


def test_a_machine_record_refuses_a_deliverable_range_that_is_not_one() -> None:
    """`PL-LHCL`: a pair of numbers is not a range whose own bounds were checked.

    Before this test, the record held `(5.0, 1.0)`, a minimum above its
    maximum, and only `BreathingCircuit` refused it when a run was built. The
    record now calls the circuit's own guard, so the message is the one a run
    gives.
    """

    machine = load_reference_circle_system_parameters()

    with pytest.raises(TypeError) as refused:
        replace(machine, deliverable_fresh_gas_flow_range=(5.0, 1.0))

    assert str(refused.value) == (
        "deliverable_fresh_gas_flow_range of (5.0, 1.0) has type tuple, not "
        "DeliverableFreshGasFlowRange or None: build it from the machine profile's two flows, "
        "which its constructor checks (core/circuit.py)"
    )


def test_a_machine_record_refuses_a_default_fresh_gas_flow_not_built_as_one() -> None:
    """`PL-LHCL`: a machine's stated default flow is a `FreshGasFlow` from the file onward.

    `None` still means that the profile states no default. A bare zero is
    refused as well, because the record tests the flow against `None` and not
    for a false value.
    """

    machine = load_reference_circle_system_parameters()

    assert isinstance(machine.default_fresh_gas_flow_l_min, FreshGasFlow)
    assert replace(machine, default_fresh_gas_flow_l_min=None).default_fresh_gas_flow_l_min is None

    for bare_flow in (6.0, 0.0):
        with pytest.raises(TypeError) as refused:
            replace(machine, default_fresh_gas_flow_l_min=bare_flow)

        assert str(refused.value) == (
            f"fresh_gas_flow_l_min of {bare_flow} was not built as FreshGasFlow, it is float: "
            "build it as FreshGasFlow(...) where it is set, which checks it against the "
            'supported range once (docs/INTERFACE.md, "Supported input ranges")'
        )


def test_a_machine_record_refuses_a_stated_default_fresh_gas_flow_of_zero() -> None:
    """`PL-LHCL`: zero is a supported flow, but a profile's stated default must be above it.

    The loader refused a zero default in a file. Before this test, a record
    built by `replace` held `FreshGasFlow(0.0)` without an error.
    """

    machine = load_reference_circle_system_parameters()

    with pytest.raises(SimulationConfigurationError) as refused:
        replace(machine, default_fresh_gas_flow_l_min=FreshGasFlow(0.0))

    assert str(refused.value) == (
        "default_fresh_gas_flow_l_min must be positive and finite, and 0.0 is not greater than zero"
    )


def test_a_machine_file_with_a_default_fresh_gas_flow_above_the_supported_range_is_refused() -> (
    None
):
    """A stated flow above 10 L/min (`MAXIMUM_FRESH_GAS_FLOW_L_MIN`) is refused when read.

    Before `PL-LHCL` it was refused only when a run opened at it.
    """

    payload = _valid_breathing_circuit_payload()
    payload["default_fresh_gas_flow_l_min"] = 10.5

    with pytest.raises(SimulationConfigurationError) as refused:
        parse_breathing_circuit_parameters(payload)

    assert str(refused.value) == (
        "fresh_gas_flow_l_min of 10.5 is outside the supported input range of 0.0 to "
        "10.0 L/min, which is the domain this compartment model is claimed to represent a "
        'patient over (docs/INTERFACE.md, "Supported input ranges")'
    )


def test_no_agent_file_stores_mac_awake_as_a_percent() -> None:
    """The stored form is the fraction, and only the fraction.

    A shipped file that also carried an absolute percent would give a later
    reader two values to choose between, one of which is anchored to a MAC
    this project does not use. `_StrictPayload` already refuses the key. This
    test states the intent, so a schema change has to argue with it.
    """

    for agent_id, filename in AGENT_DATA_FILENAMES.items():
        document = json.loads(
            (importlib.resources.files("anesthesia_sim.data.agents").joinpath(filename)).read_text(
                encoding="utf-8"
            )
        )

        assert set(document["mac_awake"]) == {
            "fraction_of_mac",
            "standard_deviation_fraction_of_mac",
            "mac_reference_basis",
        }, agent_id


def test_rejects_a_source_tier_outside_the_vocabulary() -> None:
    payload = _valid_agent_payload()
    sources = deepcopy(payload["sources"])

    assert isinstance(sources, list)
    first = sources[0]
    assert isinstance(first, dict)
    first["tier"] = "tier 1"
    payload["sources"] = sources

    with pytest.raises(SimulationConfigurationError, match="tier must be one of"):
        parse_agent_parameters(payload)


def test_rejects_a_source_entry_that_declares_no_tier() -> None:
    payload = _valid_agent_payload()
    sources = deepcopy(payload["sources"])

    assert isinstance(sources, list)
    first = sources[0]
    assert isinstance(first, dict)
    del first["tier"]
    payload["sources"] = sources

    with pytest.raises(SimulationConfigurationError, match="tier"):
        parse_agent_parameters(payload)


@pytest.mark.parametrize("adopted", ["true", "false", 1, 0, None])
def test_rejects_a_nonboolean_adopted_flag(adopted: object) -> None:
    """`"adopted": "false"` is truthy, so a coercing loader would invert it.

    The field is a provenance claim about a safety-critical value, and the
    two wrong readings are not equally harmful. Treating an unadopted primary
    source as adopted is the failure that `docs/PARAMETERS.md` § "Source hierarchy"
    exists to prevent. It is also the failure that a loose truthiness test
    produces.
    """

    payload = _valid_agent_payload()
    sources = deepcopy(payload["sources"])

    assert isinstance(sources, list)
    first = sources[0]
    assert isinstance(first, dict)
    first["adopted"] = adopted
    payload["sources"] = sources

    with pytest.raises(SimulationConfigurationError, match="must be true or false"):
        parse_agent_parameters(payload)


def test_rejects_a_source_entry_that_declares_no_authority_for() -> None:
    """`authority_for` is required like `tier` and `adopted`, for the reason in `_SourcePayload`."""

    payload = _valid_agent_payload()
    del _source_entries(payload)[0]["authority_for"]

    with pytest.raises(
        SimulationConfigurationError, match=r"sources\.0\.authority_for\n\s+Field required"
    ):
        parse_agent_parameters(payload)


def test_rejects_an_adopted_source_that_names_no_stored_value() -> None:
    payload = _valid_agent_payload()
    _source_entries(payload)[0]["authority_for"] = []

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape(
            "sources entry 'Test citation' is adopted but its authority_for names no stored value"
        ),
    ):
        parse_agent_parameters(payload)


def test_rejects_a_source_that_names_stored_values_while_not_adopted() -> None:
    """The two fields must not disagree, or a check of each would give a different result.

    A check reading `adopted` would report this source as cited only, and one
    reading `authority_for` would report it as the provenance of a stored
    number.
    """

    payload = _valid_agent_payload()
    _source_entries(payload)[0]["adopted"] = False

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape(
            "sources entry 'Test citation' is not adopted but its authority_for names "
            "['blood_gas_partition_coefficient']"
        ),
    ):
        parse_agent_parameters(payload)


@pytest.mark.parametrize(
    ("parse", "valid_payload", "path"),
    (
        (
            parse_agent_parameters,
            _valid_agent_payload,
            "vessel_rich_tissue_gas_partition_coefficient",
        ),
        (parse_agent_parameters, _valid_agent_payload, "tissue_gas_partition_coefficients.brain"),
        (parse_reference_adult_parameters, _valid_patient_payload, "vessel_rich_volume_l"),
        (
            parse_breathing_circuit_parameters,
            _valid_breathing_circuit_payload,
            "fresh_gas_flow_l_min",
        ),
    ),
)
def test_rejects_an_authority_for_path_that_names_nothing_the_file_stores(
    parse: Callable[[object], object], valid_payload: Callable[[], dict[str, object]], path: str
) -> None:
    """A path is spelled as the file spells the value, not as the public type does.

    `AgentParameters` and `ReferenceAdultParameters` carry nested values under
    flat names, so a path copied from one of them is the likeliest mistake. All
    three families are exercised because each payload applies the rule itself.
    """

    payload = valid_payload()
    source = _source_entries(payload)[0]
    source["adopted"] = True
    source["authority_for"] = [path]

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape(
            f"names {path!r} in authority_for, which is not a numeric parameter value this file "
            "stores; expected one of ["
        ),
    ):
        parse(payload)


@pytest.mark.parametrize(
    ("parse", "valid_payload", "path"),
    (
        (parse_agent_parameters, _valid_agent_payload, "mac_awake"),
        (parse_agent_parameters, _valid_agent_payload, "tissue_gas_partition_coefficients"),
        (parse_reference_adult_parameters, _valid_patient_payload, "tissue_groups.fat"),
    ),
)
def test_rejects_an_authority_for_path_that_names_a_group_rather_than_a_value(
    parse: Callable[[object], object], valid_payload: Callable[[], dict[str, object]], path: str
) -> None:
    """The values in a group can each have a different authority.

    Naming `tissue_groups.fat` would assign both its volume and its perfusion
    fraction to one source, without naming either value.
    """

    payload = valid_payload()
    _source_entries(payload)[0]["authority_for"] = [path]

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape(f"names {path!r} in authority_for, which is not a numeric parameter"),
    ):
        parse(payload)


@pytest.mark.parametrize("path", ("schema_version", "id", "mac_awake.mac_reference_basis"))
def test_rejects_an_authority_for_path_that_names_no_numeric_parameter(path: str) -> None:
    """`schema_version` is a number in the file and still not a stored parameter.

    The other two are strings that the file stores. `authority_for` names
    numeric values, which are the rows of the provenance table.
    """

    payload = _valid_agent_payload()
    _source_entries(payload)[0]["authority_for"] = [path]

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape(f"names {path!r} in authority_for, which is not a numeric parameter"),
    ):
        parse_agent_parameters(payload)


def test_an_optional_value_the_file_leaves_out_has_no_authority_to_name() -> None:
    """A machine profile that omits its startup flow stores none, so no source can back one.

    The same path loads when the flow is stated. That case also checks that
    the machine family carries `authority_for` through to the public type.
    """

    stated = _valid_breathing_circuit_payload()
    source = _source_entries(stated)[0]
    source["adopted"] = True
    source["authority_for"] = ["default_fresh_gas_flow_l_min"]

    machine = parse_breathing_circuit_parameters(stated)

    assert machine.sources[0].authority_for == ("default_fresh_gas_flow_l_min",)

    silent = deepcopy(stated)
    del silent["default_fresh_gas_flow_l_min"]

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape("names 'default_fresh_gas_flow_l_min' in authority_for"),
    ):
        parse_breathing_circuit_parameters(silent)


def test_rejects_a_stored_value_named_by_two_sources() -> None:
    """A stored number was taken from one place, so it has one authority."""

    payload = _valid_agent_payload()
    _source_entries(payload).append(
        {
            "citation": "Second test citation",
            "url": "https://example.com/second-source",
            "tier": "reference-implementation",
            "adopted": True,
            "authority_for": ["mac_at_age_40_percent", "blood_gas_partition_coefficient"],
            "note": "Test source only",
        }
    )

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape(
            "'test-agent' in agent files (data/agents/): 'blood_gas_partition_coefficient' is "
            "named in authority_for by both sources[0] ('Test citation') and "
            "sources[1] ('Second test citation')"
        ),
    ):
        parse_agent_parameters(payload)


def test_a_patient_file_refusal_names_the_patient_family_and_the_entry() -> None:
    """The error names the family of file and the entry, so it traces to one line.

    Each family runs the same shared check. So the family in the message is
    the only thing that tells a patient file's error from an agent file's.
    """

    payload = _valid_patient_payload()
    _source_entries(payload)[0]["authority_for"] = ["tissue_groups.fat"]

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape("'test-patient' in patient files (data/patients/): sources[0] ("),
    ):
        parse_reference_adult_parameters(payload)


def test_rejects_a_path_one_source_names_twice() -> None:
    payload = _valid_agent_payload()
    _source_entries(payload)[0]["authority_for"] = [
        "blood_gas_partition_coefficient",
        "blood_gas_partition_coefficient",
    ]

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape(
            "sources entry 'Test citation' names ['blood_gas_partition_coefficient'] more than "
            "once in authority_for"
        ),
    ):
        parse_agent_parameters(payload)


def test_a_version_2_file_is_refused_by_its_version() -> None:
    """Version 2 predates `authority_for`, and no family's version window extends back to it.

    A version 2 entry has no `authority_for`, so the file cannot be read as a
    version 3 one. The error names the version, so its reader learns that the
    file is older than the loader, not only that a field is missing.
    """

    payload = _valid_agent_payload()
    payload["schema_version"] = 2
    for source in _source_entries(payload):
        del source["authority_for"]

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape(
            "unsupported schema_version: 2; this build reads agent files (data/agents/) at "
            "schema_version 5"
        ),
    ):
        parse_agent_parameters(payload)


def test_the_shipped_files_load_and_carry_authority_for_to_the_public_type() -> None:
    """Pin one example of the loaded link. The mapping itself lives in the data.

    De Wolf et al. 2012 is the example because its note once called it the
    authority for blood_gas_partition_coefficient alone, while the same file
    took its MAC from it too (`PL-9LXK`). Since 2026-11-14 the MAC is
    Mapleson 1996's at age 40, so De Wolf is the authority for the
    blood:gas coefficient alone (`PL-LBVN`).
    """

    for agent_id in AGENT_DATA_FILENAMES:
        load_agent_parameters(agent_id)
    load_reference_adult_parameters()
    load_reference_circle_system_parameters()

    (de_wolf,) = (
        source
        for source in load_sevoflurane_parameters().sources
        if source.citation.startswith("De Wolf AM")
    )

    assert de_wolf.authority_for == ("blood_gas_partition_coefficient",)


def test_provenance_gap_is_absent_by_default() -> None:
    assert parse_agent_parameters(_valid_agent_payload()).provenance_gap is None
    assert parse_reference_adult_parameters(_valid_patient_payload()).provenance_gap is None


def test_an_explicit_null_provenance_gap_reads_the_same_as_an_absent_one() -> None:
    """A data file may write the key out as `null`, which is not an empty gap.

    An omitted key never reaches the validator at all, because Pydantic
    applies the default instead. So the two spellings take different paths to
    the same result, and only this one exercises the validator's `None`
    branch.
    """

    payload = _valid_patient_payload()
    payload["provenance_gap"] = None

    assert parse_reference_adult_parameters(payload).provenance_gap is None


def test_carries_a_recorded_provenance_gap_through_to_the_public_type() -> None:
    payload = _valid_patient_payload()
    payload["provenance_gap"] = "No primary source has been adopted for any of these."

    parsed = parse_reference_adult_parameters(payload)

    assert parsed.provenance_gap == "No primary source has been adopted for any of these."


@pytest.mark.parametrize("gap", ["", "   "])
def test_rejects_an_empty_provenance_gap(gap: str) -> None:
    """An empty string is a gap recorded in form and not in substance."""

    payload = _valid_patient_payload()
    payload["provenance_gap"] = gap

    with pytest.raises(SimulationConfigurationError, match="must be a nonempty string"):
        parse_reference_adult_parameters(payload)


def test_doc_check_holds_the_same_source_tier_vocabulary() -> None:
    """The two copies exist because `doc_check.py` runs without the virtualenv.

    It cannot import this package, so the vocabulary is written twice on
    purpose. This test stops the two copies from drifting apart silently.
    Drift would let a tier that the loader rejects pass `make check`, or the
    reverse.
    """

    assert tuple(doc_check.SOURCE_TIERS) == tuple(SOURCE_TIERS)


def test_every_shipped_source_declares_a_tier_and_an_adoption() -> None:
    loaded = [load_agent_parameters(agent_id) for agent_id in AGENT_DATA_FILENAMES]
    parameter_sets: list[Any] = [
        *loaded,
        load_reference_adult_parameters(),
        load_reference_circle_system_parameters(),
    ]

    for parameters in parameter_sets:
        assert parameters.sources
        for source in parameters.sources:
            assert source.tier in SOURCE_TIERS, (parameters.id, source.citation)
            assert isinstance(source.adopted, bool), (parameters.id, source.citation)


def test_every_shipped_source_says_how_much_of_it_was_read() -> None:
    """Every `sources` entry has a `read_depth`, and one document has the same one in every file.

    Five notes gave no reading depth until 2026-12-26, so a reader could not
    tell whether their figures came from a paper or from its abstract
    (`PL-Q4B2`). The same paper is cited in several files, so two depths for one URL mean
    that one of the entries is out of date.
    """

    parameter_sets: list[Any] = [
        *(load_agent_parameters(agent_id) for agent_id in AGENT_DATA_FILENAMES),
        load_reference_adult_parameters(),
        *(load_machine_parameters(machine_id) for machine_id in MACHINE_DATA_FILENAMES),
    ]
    depths: dict[str, set[str | None]] = {}

    for parameters in parameter_sets:
        for source in parameters.sources:
            assert source.read_depth in READ_DEPTHS, (parameters.id, source.citation)
            depths.setdefault(source.url, set()).add(source.read_depth)

    assert {url: found for url, found in depths.items() if len(found) > 1} == {}


@pytest.mark.parametrize(
    ("parse", "valid_payload"),
    (
        (parse_agent_parameters, _valid_agent_payload),
        (parse_reference_adult_parameters, _valid_patient_payload),
        (parse_breathing_circuit_parameters, _valid_breathing_circuit_payload),
    ),
)
def test_a_file_at_its_current_version_must_say_how_much_of_each_source_was_read(
    parse: Callable[[object], Any], valid_payload: Callable[[], dict[str, Any]]
) -> None:
    """The version before the current one has no such field, and its entries load as None.

    None says that the file does not say. A reader never sees a depth that
    nobody recorded (`PL-Q4B2`).
    """

    payload = valid_payload()
    assert parse(payload).sources[0].read_depth == "full-text"

    del _source_entries(payload)[0]["read_depth"]
    with pytest.raises(
        SimulationConfigurationError,
        match=rf"sources\[0\] .* has no read_depth, which schema_version "
        rf"{payload['schema_version']} and later require",
    ):
        parse(payload)

    payload["schema_version"] -= 1
    assert parse(payload).sources[0].read_depth is None


@pytest.mark.parametrize("read_depth", ["skimmed", "", None, True])
def test_rejects_a_read_depth_outside_the_vocabulary(read_depth: object) -> None:
    payload = _valid_agent_payload()
    _source_entries(payload)[0]["read_depth"] = read_depth

    with pytest.raises(
        SimulationConfigurationError,
        match=r"(?s)sources\.0\.read_depth.*must be one of \['full-text', 'part', 'abstract'",
    ):
        parse_agent_parameters(payload)


def test_the_reference_patient_records_its_provenance_gap() -> None:
    """The reference patient adopts no primary measurement for any of its eleven parameters.

    `PL-6Q8N` established that. This gap is why the tier alone cannot express
    the rule. The file cites five primary measurements, and every one of them
    is explicitly not adopted. So a check that reads only tiers would report
    the file as primary-sourced.
    """

    patient = load_reference_adult_parameters()

    assert not any(source.tier == "primary" and source.adopted for source in patient.sources)
    assert patient.provenance_gap is not None
    assert patient.provenance_gap.strip()


REPO_ROOT = Path(__file__).resolve().parents[2]


def _loader_pointed_at(monkeypatch: Any, directory: Path) -> None:
    """Point `_load_packaged_json` at a directory instead of the package."""

    monkeypatch.setattr(parameters_module, "files", lambda package: directory)


def test_a_missing_data_file_raises_the_boundary_type_this_module_promises(
    monkeypatch: Any, tmp_path: Path
) -> None:
    """The module's stated error boundary was false for a missing file (`PL-B32L`).

    The module docstring promises that every exception it raises to a caller
    is a `SimulationConfigurationError`, and callers rely on that promise.
    For example, `app/simulation_view.py` catches the project's exception
    hierarchy. Before the fix, `resource.open()` raised a bare
    `FileNotFoundError`, which is not an `AnesthesiaSimulationError`. So a
    corrupted install escaped the one boundary that the core claims to
    present.
    """

    _loader_pointed_at(monkeypatch, tmp_path)

    with pytest.raises(SimulationConfigurationError) as raised:
        load_agent_parameters("sevoflurane")

    assert "sevoflurane.json" in str(raised.value)
    assert isinstance(raised.value.__cause__, OSError)


def test_a_malformed_data_file_raises_the_boundary_type_this_module_promises(
    monkeypatch: Any, tmp_path: Path
) -> None:
    """The second of the two routes that the `PL-B32L` audit named."""

    (tmp_path / "sevoflurane.json").write_text("{ not json", encoding="utf-8")
    _loader_pointed_at(monkeypatch, tmp_path)

    with pytest.raises(SimulationConfigurationError) as raised:
        load_agent_parameters("sevoflurane")

    assert "sevoflurane.json" in str(raised.value)
    assert isinstance(raised.value.__cause__, json.JSONDecodeError)


def test_a_data_file_that_is_not_utf8_raises_the_boundary_type_too(
    monkeypatch: Any, tmp_path: Path
) -> None:
    """The third route, which `PL-B32L`'s own brief did not name.

    The file is opened as text, so bytes that are not UTF-8 fail during the
    read inside `json.load()`. They raise a `UnicodeDecodeError`, which is a
    `ValueError` but not a `JSONDecodeError`. Catching only the two types that
    the audit listed would have let this error escape, and left the module
    docstring still false. That is why the fix names three types, and why
    this test exists separately.
    """

    (tmp_path / "sevoflurane.json").write_bytes(b'{"id": "\xff\xfe"}')
    _loader_pointed_at(monkeypatch, tmp_path)

    with pytest.raises(SimulationConfigurationError) as raised:
        load_agent_parameters("sevoflurane")

    assert "sevoflurane.json" in str(raised.value)
    assert isinstance(raised.value.__cause__, UnicodeDecodeError)


def test_the_reference_patient_loader_shares_that_boundary(
    monkeypatch: Any, tmp_path: Path
) -> None:
    """The other caller of `_load_packaged_json`, which the fix also covers."""

    _loader_pointed_at(monkeypatch, tmp_path)

    with pytest.raises(SimulationConfigurationError) as raised:
        load_reference_adult_parameters()

    assert "reference_adult.json" in str(raised.value)
    assert isinstance(raised.value.__cause__, OSError)


def test_the_perfusion_rule_is_defined_once_for_both_guards() -> None:
    """Two guards check the perfusion rule from one definition (`PL-TCW5`, `PL-YHWH`).

    Two places enforce "tissue perfusion fractions sum to 1".
    `core/parameters.py` checks the data file, and `PatientCompartments`
    checks direct construction. Both checks should stay. What must not be
    duplicated is the rule or its tolerance, which is a policy value that could
    reasonably be retuned. Two copies would let the two checks disagree about
    what the rule means, and nothing would report it. This test asserts that
    the rule is defined once, not what the tolerance is, so retuning the
    tolerance stays a one-line change.
    """

    assert (
        patient_module.require_perfusion_fractions_sum_to_one
        is parameters_module.require_perfusion_fractions_sum_to_one
    )

    definitions = sorted(
        str(path.relative_to(REPO_ROOT))
        for path in (REPO_ROOT / "src").rglob("*.py")
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.startswith("FLOW_FRACTION_TOLERANCE")
    )

    assert definitions == ["src/anesthesia_sim/core/rounding.py"]


def test_a_perfusion_sum_exactly_at_the_tolerance_is_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The tolerance is the largest difference from 1 that is still accepted.

    No float sum near 1 lands exactly 1e-12 from it, so the tolerance is
    widened to 0.25 here, where 1.25 and 0.75 are exact. The patched module
    attribute is the one the rule reads when it is called.
    """

    monkeypatch.setattr(parameters_module, "FLOW_FRACTION_TOLERANCE", 0.25)

    parameters_module.require_perfusion_fractions_sum_to_one(1.25)
    parameters_module.require_perfusion_fractions_sum_to_one(0.75)

    for outside in (math.nextafter(1.25, 2.0), math.nextafter(0.75, 0.0)):
        with pytest.raises(SimulationConfigurationError, match="must sum to 1"):
            parameters_module.require_perfusion_fractions_sum_to_one(outside)


@pytest.mark.parametrize(
    ("total", "stated"),
    [
        (0.75, "0.75"),
        (1.25, "1.25"),
        # Only just outside the tolerance, where a rounded sum would read as 1.
        (1.000000000002, "1.000000000002"),
        # The old comparison with the tolerance let NaN through.
        (math.nan, "nan"),
    ],
)
def test_a_refused_perfusion_sum_is_stated_in_the_message(total: float, stated: str) -> None:
    """The message gives the sum that was refused, so the wrong input can be found (`PL-MGNK`)."""

    with pytest.raises(SimulationConfigurationError) as refused:
        parameters_module.require_perfusion_fractions_sum_to_one(total)

    assert str(refused.value) == (
        f"tissue perfusion fractions must sum to 1, and these sum to {stated}"
    )


def test_the_shipped_run_takes_its_circuit_volume_and_flow_from_the_data_file() -> None:
    """The shipped run takes its circuit volume and flow from the data file (`PL-4YY1`).

    Both values were `BreathingCircuit` field defaults, which no data file
    could cite. `tools/doc_check.py`'s `check_provenance` checks the provenance
    table against the data files in both directions. So it cannot see a
    scientific constant that never entered a data file, although it is the only
    tool built to catch a missing citation. This test checks the loading side
    of moving the two values into a data file. Since `PL-M85T`,
    `core/circuit.py` has no volume default of its own.
    `test_the_flow_default_matches_the_shipped_machine_file` in
    `tests/unit/test_circuit.py` keeps its flow default equal to the value this
    test loads.

    The test asserts the values, not only their provenance. `PL-4YY1` was
    required not to change any modeled number, and 6.0 L with 4.0 L/min is
    what the model ran on before the file existed.
    """

    machine = load_reference_circle_system_parameters()

    assert machine.id == "reference_circle_system"
    assert machine.circuit_volume_l == 6.0
    assert machine.default_fresh_gas_flow_l_min == 4.0


def test_the_reference_circle_system_records_its_provenance_gap() -> None:
    """The reference circle system adopts no source, which is stronger than adopting no primary.

    Its circuit volume departs deliberately from the Workbook's published
    8.0 L. Its fresh gas flow has no published counterpart in any source this
    project has reached. So both `sources` entries are cited and not adopted.
    `check_source_tiers` requires the gap for the weaker case. This test
    asserts the stronger case that the file actually states.
    """

    machine = load_reference_circle_system_parameters()

    assert machine.sources
    assert not any(source.adopted for source in machine.sources)
    assert machine.provenance_gap is not None
    assert machine.provenance_gap.strip()


def test_the_shipped_machine_declares_no_deliverable_flow_range_and_says_why() -> None:
    """The null value is the record, and the provenance gap is what makes it one (`PL-8PS6`).

    `docs/machine-survey.md` § "(b8) Flow bounds, minimum oxygen flow, and the
    hypoxic guard" found no minimum oxygen flow, minimum total flow or
    deliverable range for any of the eight machines it surveyed. So this
    profile states the absence rather than inventing a plausible range. With
    no range declared, the model's envelope in `core/supported_ranges.py` is
    the only bound on the flow. That is the behavior that shipped before the
    field existed.
    """

    machine = load_reference_circle_system_parameters()

    assert machine.deliverable_fresh_gas_flow_range is None
    assert machine.provenance_gap is not None
    assert "deliverable_fresh_gas_flow_range" in machine.provenance_gap
    assert "machine-survey.md" in machine.provenance_gap


def test_a_machine_payload_may_declare_a_deliverable_flow_range() -> None:
    """Load a declared range, the route by which a real machine's flowmeter limits will arrive."""

    payload = _valid_breathing_circuit_payload()
    payload["deliverable_fresh_gas_flow_range"] = {"minimum_l_min": 0.2, "maximum_l_min": 15.0}

    machine = parse_breathing_circuit_parameters(payload)

    assert machine.deliverable_fresh_gas_flow_range == DeliverableFreshGasFlowRange(
        minimum_l_min=0.2, maximum_l_min=15.0
    )


def test_a_machine_payload_omitting_the_range_declares_none_rather_than_unlimited() -> None:
    """A profile written before the field existed declared no range.

    Treating silence as "no claim" is what makes the default safe. The
    model's envelope still applies, and nothing infers a machine capable of
    any flow.
    """

    machine = parse_breathing_circuit_parameters(_valid_breathing_circuit_payload())

    assert machine.deliverable_fresh_gas_flow_range is None


@pytest.mark.parametrize("silence", ("omitted", "null"))
def test_a_machine_payload_may_state_no_default_fresh_gas_flow(silence: str) -> None:
    """No surveyed machine publishes a startup fresh gas flow (`PL-QW19`).

    So the key is optional, and leaving it out or writing `null` are both
    treated as *this profile states none*. The flow a run opens at instead is
    supplied by `for_agent()`, and `tests/unit/test_circuit.py` asserts it.
    """

    payload = _valid_breathing_circuit_payload()
    if silence == "omitted":
        del payload["default_fresh_gas_flow_l_min"]
    else:
        payload["default_fresh_gas_flow_l_min"] = None

    machine = parse_breathing_circuit_parameters(payload)

    assert machine.default_fresh_gas_flow_l_min is None


def test_a_misspelled_fresh_gas_flow_key_is_refused_rather_than_read_as_silence() -> None:
    """Making the key optional must not turn a typo into a silent fallback.

    While the key was required, writing `fresh_gas_flow_l_min` in its place
    failed for two reasons. Now only `extra="forbid"` stops that typo from
    opening a run at the teaching default, from a file that appears to set
    2.0 L/min. So the test asserts the refusal by its reason.
    """

    payload = _valid_breathing_circuit_payload()
    del payload["default_fresh_gas_flow_l_min"]
    payload["fresh_gas_flow_l_min"] = 2.0

    with pytest.raises(SimulationConfigurationError, match="extra_forbidden"):
        parse_breathing_circuit_parameters(payload)


@pytest.mark.parametrize("flow", ("4.0", True, 0.0, -1.0, float("inf")))
def test_rejects_a_machine_payload_whose_stated_flow_is_not_a_positive_number(flow: object) -> None:
    """Being optional lets the flow be left out, but does not relax what a stated flow may be."""

    payload = _valid_breathing_circuit_payload()
    payload["default_fresh_gas_flow_l_min"] = flow

    with pytest.raises(SimulationConfigurationError):
        parse_breathing_circuit_parameters(payload)


def test_rejects_a_machine_payload_whose_declared_range_is_inverted() -> None:
    """The ordering rule is stated once, in the type that owns the invariant.

    `DeliverableFreshGasFlowRange.__post_init__` raises the error, and the
    loader passes it on unwrapped. So a data file and a direct construction
    are refused with the same message.
    """

    payload = _valid_breathing_circuit_payload()
    payload["deliverable_fresh_gas_flow_range"] = {"minimum_l_min": 8.0, "maximum_l_min": 0.5}

    with pytest.raises(SimulationConfigurationError, match="minimum above its maximum"):
        parse_breathing_circuit_parameters(payload)


@pytest.mark.parametrize("end", ("0.2", True, None, -1.0))
def test_rejects_a_machine_payload_whose_range_end_is_not_a_nonnegative_number(end: object) -> None:
    """Coercion is the failure this payload layer exists to stop.

    `"0.2"` and `True` both load as numbers under Pydantic's defaults. A
    machine range that silently became 1.0 L/min would refuse settings that a
    reader of the file expects to work.
    """

    payload = _valid_breathing_circuit_payload()
    payload["deliverable_fresh_gas_flow_range"] = {"minimum_l_min": end, "maximum_l_min": 15.0}

    with pytest.raises(SimulationConfigurationError):
        parse_breathing_circuit_parameters(payload)


def test_rejects_a_machine_payload_whose_volume_is_not_positive() -> None:
    payload = _valid_breathing_circuit_payload()
    payload["circuit_volume_l"] = 0.0

    with pytest.raises(SimulationConfigurationError):
        parse_breathing_circuit_parameters(payload)


def test_rejects_a_machine_payload_carrying_a_key_the_schema_does_not_declare() -> None:
    """The strictness walk covers the model, and this test covers the file's own shape.

    A units-suffixed variant of a real key is the failure that `_StrictPayload`
    exists to catch. `fresh_gas_flow_l_min`, without the `default_` prefix, is
    the variant that a reader of `BreathingCircuit` would reach for first.
    """

    payload = _valid_breathing_circuit_payload()
    payload["fresh_gas_flow_l_min"] = 4.0

    with pytest.raises(SimulationConfigurationError):
        parse_breathing_circuit_parameters(payload)


def test_the_breathing_circuit_loader_shares_the_boundary_type_too(
    monkeypatch: Any, tmp_path: Path
) -> None:
    """The third caller of `_load_packaged_json`, added with the machine file."""

    _loader_pointed_at(monkeypatch, tmp_path)

    with pytest.raises(SimulationConfigurationError) as raised:
        load_reference_circle_system_parameters()

    assert "reference_circle_system.json" in str(raised.value)
    assert isinstance(raised.value.__cause__, OSError)


def test_every_packaged_machine_file_is_listed() -> None:
    """A machine file that the list does not name is read by nothing, so the two must agree.

    Before `PL-2FZ9`, a second file in `data/machines/` was ignored, and only
    the provenance check noticed it. Now a profile reaches a run only through
    `MACHINE_DATA_FILENAMES`. This test fails when a file is added without its
    entry, or when an entry names a file that is not packaged.
    """

    packaged = {
        resource.name
        for resource in importlib.resources.files("anesthesia_sim.data.machines").iterdir()
        if resource.name.endswith(".json")
    }

    assert packaged == set(MACHINE_DATA_FILENAMES.values())


@pytest.mark.parametrize("machine_id", sorted(MACHINE_DATA_FILENAMES))
@pytest.mark.parametrize("agent_id", sorted(AGENT_DATA_FILENAMES))
def test_a_run_can_be_built_for_every_agent_on_every_listed_machine(
    agent_id: str, machine_id: str
) -> None:
    """Each listed profile loads under its id, and a run for each agent can open on it.

    A listed profile is otherwise first loaded when a run names it. Such a
    profile could declare the wrong id, or state no opening flow while its
    deliverable range leaves out the fallback flow. Every run built on it
    would then be refused, and `make check` would still pass, because no
    caller in `src/` names a machine yet.
    """

    machine = load_machine_parameters(machine_id)
    circuit = AgentUptakeSystem.for_agent(agent_id, machine_id).circuit

    assert machine.id == machine_id
    assert circuit.circuit_volume_l == machine.circuit_volume_l


def test_every_reader_of_the_machine_files_goes_through_the_list_of_machines(
    monkeypatch: Any,
) -> None:
    """One code path reads `data/machines/`, so the list of machines governs every reader.

    With the reference circle system taken off the list, the reference loader
    and a run that names no machine are both refused. A reader that opened
    the file by its own name would still load it (`PL-2FZ9`).
    """

    monkeypatch.delitem(parameters_module.MACHINE_DATA_FILENAMES, "reference_circle_system")
    refusal = "unknown machine_id: 'reference_circle_system'; expected one of []"

    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(refusal)}$"):
        load_reference_circle_system_parameters()
    with pytest.raises(SimulationConfigurationError, match=f"^{re.escape(refusal)}$"):
        AgentUptakeSystem.for_agent("sevoflurane")


def test_a_second_machine_profile_loads_by_its_id_and_a_run_built_for_it_uses_it(
    monkeypatch: Any, tmp_path: Path
) -> None:
    """A second listed profile is loaded, and a run that names it is built from its values.

    Before `PL-2FZ9`, nothing read a second file in `data/machines/`, and every
    run used the shipped 6.0 L at 4.0 L/min. The test copies the packaged data
    files into a scratch directory, writes a second profile beside them and
    points the loader there. The second profile is the shipped file with its
    id, volume and flow changed. Its circuit time constant, volume over fresh
    gas flow, is 2.1 L / 1.0 L/min = 2.1 min, or 126 s. A run that names no
    machine is still built from the shipped profile, at 6.0 L / 4.0 L/min =
    90 s.
    """

    for package in (
        "anesthesia_sim.data.agents",
        "anesthesia_sim.data.patients",
        "anesthesia_sim.data.machines",
    ):
        for resource in importlib.resources.files(package).iterdir():
            if resource.name.endswith(".json"):
                (tmp_path / resource.name).write_text(
                    resource.read_text(encoding="utf-8"), encoding="utf-8"
                )
    second = json.loads((tmp_path / "reference_circle_system.json").read_text(encoding="utf-8"))
    second["id"] = "second_circle_system"
    second["circuit_volume_l"] = 2.1
    second["default_fresh_gas_flow_l_min"] = 1.0
    (tmp_path / "second_circle_system.json").write_text(json.dumps(second), encoding="utf-8")
    monkeypatch.setitem(
        parameters_module.MACHINE_DATA_FILENAMES,
        "second_circle_system",
        "second_circle_system.json",
    )
    _loader_pointed_at(monkeypatch, tmp_path)

    machine = load_machine_parameters("second_circle_system")
    second_circuit = AgentUptakeSystem.for_agent("sevoflurane", "second_circle_system").circuit
    shipped_circuit = AgentUptakeSystem.for_agent("sevoflurane").circuit

    assert machine.id == "second_circle_system"
    assert second_circuit.circuit_volume_l == 2.1
    assert second_circuit.fresh_gas_flow_l_min == 1.0
    assert second_circuit.time_constant_s == pytest.approx(126.0)
    assert shipped_circuit.circuit_volume_l == 6.0
    assert shipped_circuit.fresh_gas_flow_l_min == 4.0
    assert shipped_circuit.time_constant_s == pytest.approx(90.0)


def _machine_window_widened_to_5(monkeypatch: Any) -> None:
    """Widen the machine family's window to versions 3 to 5, as the next real widening might."""

    monkeypatch.setattr(
        parameters_module,
        "MACHINE_SCHEMA_VERSIONS",
        SupportedSchemaVersions(
            data_files=MACHINE_SCHEMA_VERSIONS.data_files,
            minimum=3,
            current=5,
            widened_because="test only: a version 5 in which every earlier key keeps its meaning",
        ),
    )


def test_a_machine_only_schema_bump_leaves_the_agent_files_loading(monkeypatch: Any) -> None:
    """Widening one family's schema-version window leaves the other two unchanged (`PL-HNWX`).

    The data files form three families: agents, patients and machines. One
    schema-version integer, checked by exact equality, used to serve all three.
    Raising it for a change to the machine files made the three agent files and
    the patient file fail to load. Each then had to be edited for a change that
    had nothing to do with it. The last assertion checks that the families
    really are independent. The machine family accepting version 3 must not
    make the agent family accept it too, now that agent files start at version 5
    (`PL-KZ99`, `PL-LBVN`).
    """

    _machine_window_widened_to_5(monkeypatch)

    newer_machine = _valid_breathing_circuit_payload()
    newer_machine["schema_version"] = 5

    assert parse_breathing_circuit_parameters(newer_machine).schema_version == 5
    assert load_reference_circle_system_parameters().id == "reference_circle_system"

    for agent_id in AGENT_DATA_FILENAMES:
        assert load_agent_parameters(agent_id).id == agent_id
    assert load_reference_adult_parameters().id == "reference_adult_70kg"

    older_agent = _valid_agent_payload()
    older_agent["schema_version"] = 3

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape("agent files (data/agents/) at schema_version 5 to 6 (see"),
    ):
        parse_agent_parameters(older_agent)


@pytest.mark.parametrize("newer", (False, True), ids=("too old", "too new"))
@pytest.mark.parametrize(
    ("parse", "valid_payload", "data_files", "oldest"),
    (
        # Agent files moved to version 4 when they gained the liquid's density
        # and molar mass (`PL-KZ99`), and to version 5 when the MAC key was
        # renamed for the age it holds (`PL-LBVN`). Each family's next version
        # added a source's reading depth and still accepts the one before
        # (`PL-Q4B2`).
        (parse_agent_parameters, _valid_agent_payload, "agent files (data/agents/)", 5),
        (
            parse_reference_adult_parameters,
            _valid_patient_payload,
            "patient files (data/patients/)",
            3,
        ),
        (
            parse_breathing_circuit_parameters,
            _valid_breathing_circuit_payload,
            "machine profiles (data/machines/)",
            3,
        ),
    ),
)
def test_each_family_refuses_a_version_outside_its_window_and_names_itself(
    parse: Callable[[object], object],
    valid_payload: Callable[[], dict[str, object]],
    data_files: str,
    oldest: int,
    newer: bool,
) -> None:
    """A reader of the error can tell a machine-schema problem from an agent one.

    The test covers the version just below each window and the one just above.
    Both versions inside the window load.
    """

    version = oldest + 2 if newer else oldest - 1
    payload = valid_payload()
    for accepted in (oldest, oldest + 1):
        payload["schema_version"] = accepted
        parse(payload)
    payload["schema_version"] = version

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape(
            f"unsupported schema_version: {version}; this build reads {data_files} "
            f"at schema_version {oldest} to {oldest + 1} "
            "(see SupportedSchemaVersions in core/parameters.py)"
        ),
    ):
        parse(payload)


def test_a_widened_window_names_both_of_its_ends_when_it_refuses(monkeypatch: Any) -> None:
    _machine_window_widened_to_5(monkeypatch)

    payload = _valid_breathing_circuit_payload()
    payload["schema_version"] = 6

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape("machine profiles (data/machines/) at schema_version 3 to 5 (see"),
    ):
        parse_breathing_circuit_parameters(payload)


def test_a_schema_version_window_refuses_a_minimum_above_its_current() -> None:
    """An inverted window accepts no file, and each rejection would look like a broken file."""

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape("test files: schema_version minimum 3 is above current 2"),
    ):
        SupportedSchemaVersions(data_files="test files", minimum=3, current=2)


@pytest.mark.parametrize("reason", (None, "", "   "))
def test_a_window_reading_older_versions_must_say_why_they_still_read(reason: str | None) -> None:
    """Raising `current` alone must not widen the window by default.

    An older file is validated against today's payload model, not translated
    into it. So a key whose meaning changed between versions would load
    cleanly and be misread. The stated reason is where the author says that
    no key's meaning has changed.
    """

    with pytest.raises(
        SimulationConfigurationError,
        match=re.escape("test files: the window admits schema_version 2 to 3 without widened_"),
    ):
        SupportedSchemaVersions(
            data_files="test files", minimum=2, current=3, widened_because=reason
        )


def test_a_boolean_schema_version_is_refused_even_where_a_window_reads_one(
    monkeypatch: Any,
) -> None:
    """JSON `true` is Python's `1`, so a window extending down to 1 must not accept it.

    Exact equality with 2 refused it by accident. Once a window can widen, the
    integer check is the only thing that stops a boolean being read as version 1.
    """

    monkeypatch.setattr(
        parameters_module,
        "AGENT_SCHEMA_VERSIONS",
        SupportedSchemaVersions(
            data_files="agent files (data/agents/)",
            minimum=1,
            current=3,
            widened_because="test only: a version 1 that reads correctly under 3",
        ),
    )
    payload = _valid_agent_payload()
    payload["schema_version"] = True

    with pytest.raises(SimulationConfigurationError, match="schema_version must be an integer"):
        parse_agent_parameters(payload)


def _with_value(payload: dict[str, object], path: tuple[str, ...], value: float) -> None:
    """Write `value` at the nested key `path` of a payload."""

    holder: Any = payload

    for key in path[:-1]:
        holder = holder[key]

    holder[path[-1]] = value


@pytest.mark.parametrize(
    ("parse", "payload", "path"),
    [
        (parse_agent_parameters, _valid_agent_payload, ("blood_gas_partition_coefficient",)),
        *(
            (parse_agent_parameters, _valid_agent_payload, ("tissue_gas_partition_coefficients", g))
            for g in ("vessel_rich", "muscle", "fat")
        ),
        (parse_reference_adult_parameters, _valid_patient_payload, ("alveolar_gas_volume_l",)),
        (parse_reference_adult_parameters, _valid_patient_payload, ("venous_pool_volume_l",)),
        *(
            (
                parse_reference_adult_parameters,
                _valid_patient_payload,
                ("tissue_groups", g, "volume_l"),
            )
            for g in ("vessel_rich", "muscle", "fat")
        ),
        (
            parse_breathing_circuit_parameters,
            _valid_breathing_circuit_payload,
            ("circuit_volume_l",),
        ),
    ],
    ids=lambda value: ".".join(value) if isinstance(value, tuple) else "",
)
def test_a_value_outside_the_numerical_envelope_is_refused_under_its_file_key(
    parse: Any, payload: Any, path: tuple[str, ...]
) -> None:
    """`PL-QX2G`: a loader builds each volume and coefficient as its type, named by its key path."""

    document = payload()
    _with_value(document, path, 1e-5)

    with pytest.raises(
        SimulationConfigurationError,
        match=rf"^{re.escape('.'.join(path))} of 1e-05 is outside the numerical envelope of ",
    ):
        parse(document)
