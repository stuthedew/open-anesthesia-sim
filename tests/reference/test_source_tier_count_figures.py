"""The source-tier counts that two documents state, against the data files.

`docs/MODEL.md` and `docs/PARAMETERS.md` each state in prose how many stored
values rest on a source of each tier, and each then splits those counts by the
file the values are in. `tools/source_tier_counts.py` works the same counts out
from the parameter files themselves. This module compares the two, so that a
count a document states cannot drift from the files it describes, and a value
added to a file or moved to another tier fails here until both sentences are
brought up to date (`PL-WLBJ`).

The tiers themselves are defined in `docs/MODEL.md` § "How sources are ranked":
tier 1 is a primary measurement, tier 2 a secondary synthesis, and tier 3
another simulator's parameter set.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import Any

import doc_check
import pytest
import source_tier_counts
from test_supported_input_range_figures import DOCS, _one, _section

from anesthesia_sim.core.parameters import (
    AGENT_DATA_FILENAMES,
    MACHINE_DATA_FILENAMES,
    load_agent_parameters,
    load_machine_parameters,
    load_reference_adult_parameters,
)

ROOT = DOCS.parent
MODEL_PATH = DOCS / "MODEL.md"
PARAMETERS_PATH = DOCS / "PARAMETERS.md"
MODEL_SECTION = "### How sources are ranked"
PARAMETERS_SECTION = "#### Where this project stands"

#: The stored value that both documents count as the blood:gas coefficient.
BLOOD_GAS_KEY = "blood_gas_partition_coefficient"

#: Where each kind of parameter file sits, as `parameter_documents` names it.
AGENT_DIRECTORY = "data/agents/"
MACHINE_DIRECTORY = "data/machines/"
PATIENT_DIRECTORY = "data/patients/"

# regex: one count, printed either as digits or as the word for it, such as 13
# or "seven". The hyphen admits a compound word such as "thirty-four".
COUNT = r"([\w-]+)"

#: How a count above twelve is spelled where a sentence cannot open with digits,
#: such as "thirty-four". `doc_check.NUMBER_WORDS` stops at twelve, because the
#: counts it reads are printed as digits from 13 up, and widening that map would
#: change which counts the documentation check accepts.
TENS_WORDS = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}

MODEL_COUNTS = (
    rf"\*\*Of the {COUNT} stored values, {COUNT} are tier 1, {COUNT} are tier 2, "
    rf"{COUNT} are tier 3, and {COUNT} adopt no source\.\*\*"
)
PARAMETERS_COUNTS = (
    rf"Of the {COUNT} rows in the table of stored values below, {COUNT} are tier 1, "
    rf"{COUNT} are tier 2, {COUNT} are tier 3, and {COUNT} adopt no source of any tier\."
)

MODEL_TIER_3_SPLIT = (
    rf"The {COUNT} tier-3 values all come from Gas Man: the {COUNT} blood:gas "
    rf"coefficients and {COUNT} of the {COUNT} patient parameters\."
)
PARAMETERS_TIER_3_SPLIT = (
    rf"The {COUNT} tier-3 rows all come from Gas Man: the {COUNT} blood:gas partition "
    rf"coefficients and {COUNT} of the {COUNT} parameters of the reference adult patient\."
)

#: The two places that count the rows adopting a source other than Gas Man: the
#: sentence that heads the list of them, and the note to developers below it.
OTHER_SOURCE_SENTENCES = (
    rf"\*\*The {COUNT} rows that adopt a source other than Gas Man are of seven kinds\.\*\*",
    rf"at its head and in the list of the {COUNT} rows that adopt a source other than Gas Man\.",
)

UNSOURCED_SENTENCES = (
    (
        MODEL_PATH,
        MODEL_SECTION,
        rf"The {COUNT} unsourced values are the circuit volume and the default fresh gas flow\.",
    ),
    (
        PARAMETERS_PATH,
        PARAMETERS_SECTION,
        rf"The {COUNT} rows that adopt no source are the anesthesia machine values:",
    ),
)


@cache
def _documents() -> dict[str, Any]:
    """Every parameter file the counts are taken from, read as JSON."""

    return source_tier_counts.parameter_documents(ROOT)


def _under(directory: str) -> dict[str, Any]:
    """The parameter files in one directory, such as the three agents."""

    found = {
        name: document for name, document in _documents().items() if name.startswith(directory)
    }
    assert found, f"no parameter file under {directory}, so there is nothing to count"

    return found


def _tiers() -> tuple[str, ...]:
    """The tier names, tier 1 first, as both documents print them."""

    tiers = tuple(doc_check.SOURCE_TIERS)
    assert len(tiers) == 3, (
        f"the hierarchy now ranks sources into {len(tiers)} tiers, {tiers}, but both sentences "
        "name three. Reword them and this test together."
    )

    return tiers


def _count(printed: str) -> int:
    """The number a document prints, written either as digits or as a word."""

    if printed.isdigit():
        return int(printed)

    tens, _, units = printed.casefold().partition("-")
    if tens in TENS_WORDS:
        return TENS_WORDS[tens] + (doc_check.NUMBER_WORDS[units] if units else 0)

    number = doc_check.NUMBER_WORDS.get(printed.casefold())
    assert number is not None, (
        f"{printed!r} is where a count should be, and this test cannot read it as a number. "
        "Print the count as digits, or as one of the words doc_check.NUMBER_WORDS lists."
    )

    return number


def _stated_counts(path: Path, section: str, pattern: str) -> tuple[int, int, int, int, int]:
    """The five counts one document's sentence states: all five, then by tier."""

    stored, tier_1, tier_2, tier_3, unsourced = (
        _count(printed) for printed in _one(pattern, _section(path, section))
    )

    return stored, tier_1, tier_2, tier_3, unsourced


def _expected_counts() -> tuple[int, int, int, int, int]:
    """The same five counts, worked out from the parameter files."""

    totals = source_tier_counts.totals(_documents())
    tier_1, tier_2, tier_3 = (totals.by_tier[tier] for tier in _tiers())

    return totals.stored, tier_1, tier_2, tier_3, totals.with_no_adopted_source


def test_the_links_from_stored_values_to_sources_are_sound() -> None:
    """Each stored value rests on one adopted source entry, or on none.

    A misspelt path in an entry's `authority_for`, or a value claimed by two
    entries, moves that value to another tier or to no tier at all. Every count
    below would then be compared against a wrong number, and would fail saying
    that the documents need rewording when the fault is in a data file.
    """

    report = doc_check.Report()
    doc_check.check_source_tiers(ROOT, report)

    assert report.errors == []


def test_every_adopted_tier_3_source_is_the_gas_man_set() -> None:
    """Both documents say that the tier-3 values all come from Gas Man.

    `docs/MODEL.md` § "How sources are ranked" defines tier 3 as another
    simulator's parameter set, and names Gas Man as this project's. The counts
    of Gas Man rows in both documents are worked out here from the tier, so
    adopting a second simulator's set has to fail rather than pass quietly.
    """

    tier_3 = _tiers()[2]
    for relative, document in _documents().items():
        for entry in document["sources"]:
            if not (entry["adopted"] and entry["tier"] == tier_3):
                continue
            assert "Gas Man" in entry["citation"], (
                f"{relative} adopts a tier-3 source that does not name Gas Man: "
                f"{entry['citation'][:80]}. Both documents say the tier-3 values all come from "
                "Gas Man, so they need rewording and so do the counts worked out from the tier."
            )


def test_the_counted_files_are_the_data_files_the_simulator_loads() -> None:
    """Every file behind the counts is one the simulator reads, and it loads."""

    patient_files = set(_under(PATIENT_DIRECTORY))
    assert set(_documents()) == (
        {f"{AGENT_DIRECTORY}{filename}" for filename in AGENT_DATA_FILENAMES.values()}
        | {f"{MACHINE_DIRECTORY}{filename}" for filename in MACHINE_DATA_FILENAMES.values()}
        | patient_files
    ), "the counts cover a file the simulator never loads, or miss one that it does"
    assert len(patient_files) == 1, (
        f"{len(patient_files)} patient files are counted, {sorted(patient_files)}, but the "
        "simulator loads one reference adult"
    )

    for agent_id in AGENT_DATA_FILENAMES:
        load_agent_parameters(agent_id)

    for machine_id in MACHINE_DATA_FILENAMES:
        load_machine_parameters(machine_id)

    load_reference_adult_parameters()


def test_the_model_document_states_the_counts_of_the_data_files() -> None:
    """`docs/MODEL.md` § "How sources are ranked" counts what the files hold."""

    assert _stated_counts(MODEL_PATH, MODEL_SECTION, MODEL_COUNTS) == _expected_counts()


def test_the_parameters_document_states_the_counts_of_the_data_files() -> None:
    """`docs/PARAMETERS.md` § "Where this project stands" counts the same values."""

    assert (
        _stated_counts(PARAMETERS_PATH, PARAMETERS_SECTION, PARAMETERS_COUNTS) == _expected_counts()
    )


def _tier_3_split() -> tuple[int, int, int, int]:
    """The four counts both documents state about the tier-3 values: all of them,
    the blood:gas coefficients among them, those in the patient file, and every
    stored value in that file."""

    tier_3 = _tiers()[2]
    blood_gas = sum(
        1
        for file_tiers in source_tier_counts.stored_value_tiers(_documents()).values()
        for leaf, tier in file_tiers.items()
        if leaf == BLOOD_GAS_KEY and tier == tier_3
    )
    patient = source_tier_counts.totals(_under(PATIENT_DIRECTORY))

    return (
        source_tier_counts.totals(_documents()).by_tier[tier_3],
        blood_gas,
        patient.by_tier[tier_3],
        patient.stored,
    )


def test_the_model_document_splits_the_tier_3_values_as_the_files_do() -> None:
    """`docs/MODEL.md` says how the tier-3 values fall between the files."""

    stated = _one(MODEL_TIER_3_SPLIT, _section(MODEL_PATH, MODEL_SECTION))

    assert tuple(_count(printed) for printed in stated) == _tier_3_split(), (
        "the sentence counts the tier-3 values, the blood:gas coefficients among them, and how "
        "many of the patient parameters are tier 3"
    )


def test_the_parameters_document_splits_the_tier_3_rows_as_the_files_do() -> None:
    """`docs/PARAMETERS.md` splits the same values the same way."""

    stated = _one(PARAMETERS_TIER_3_SPLIT, _section(PARAMETERS_PATH, PARAMETERS_SECTION))

    assert tuple(_count(printed) for printed in stated) == _tier_3_split(), (
        "the sentence counts the tier-3 rows, the blood:gas coefficients among them, and how "
        "many of the reference adult's parameters are tier 3"
    )


@pytest.mark.parametrize("pattern", OTHER_SOURCE_SENTENCES, ids=("list", "developer-note"))
def test_the_parameters_document_counts_the_rows_that_adopt_another_source(pattern: str) -> None:
    """Both places that count the rows resting on a source other than Gas Man.

    Every tier-3 row is Gas Man's, which
    `test_every_adopted_tier_3_source_is_the_gas_man_set` checks, and two rows
    adopt no source at all, so the rest adopt another source.
    """

    totals = source_tier_counts.totals(_documents())
    gas_man = totals.by_tier[_tiers()[2]]
    section = _section(PARAMETERS_PATH, "### Where each stored value comes from")

    (stated,) = _one(pattern, section)

    assert _count(stated) == totals.stored - gas_man - totals.with_no_adopted_source


@pytest.mark.parametrize(
    ("path", "section", "pattern"), UNSOURCED_SENTENCES, ids=("model", "parameters")
)
def test_each_document_puts_every_value_with_no_adopted_source_in_the_machine_file(
    path: Path, section: str, pattern: str
) -> None:
    """Both documents say the machine's values are the ones no source covers."""

    machine = source_tier_counts.totals(_under(MACHINE_DIRECTORY))
    every_file = source_tier_counts.totals(_documents())
    assert machine.with_no_adopted_source == every_file.with_no_adopted_source, (
        f"{every_file.with_no_adopted_source} stored values adopt no source and "
        f"{machine.with_no_adopted_source} of them are the machine's, so both documents need "
        "rewording rather than a new count"
    )

    (stated,) = _one(pattern, _section(path, section))

    assert _count(stated) == machine.with_no_adopted_source
