"""Tests for `tools/doc_check.py`, the documentation checker.

The tool exists to catch drift nobody remembered to look for, so its value is
entirely in the failures it detects. Every check therefore has a test that
builds the broken documentation and asserts the tool notices, and a matching
test that asserts the correct form stays quiet — a checker that fires on
correct writing gets disabled, which is the same as not having it.

Fixtures are built by `_repo()` as a miniature repository with one module and
one data file, so a test names only the thing it breaks.
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
import sys
import textwrap
import tomllib
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any

import core_vocabulary_check
import dead_ends
import doc_check
import fixture_id_check
import possessive_section_check
import pr_body_check
import pytest
import required_checks_check as rcc
import rules_paths_check
import shell_split
from docket import checks as docket_checks
from docket import markdown as docket_markdown
from docket import picks as docket_picks
from docket import vcs as docket_vcs
from docket import verify as docket_verify
from docket.fences import blocks as fence_blocks
from docket.frontmatter import Unread as UnreadFrontMatter
from docket.frontmatter import keys as front_matter_keys
from docket.instructions import parse as dated_assertions
from docket.model import parse_item, with_front_matter_field
from docket.notes import read as read_threads
from docket.python import read_logical_lines
from docket.release import (
    SPAN_HEADING,
    notes_by_version,
    notes_claims,
    prepare_bump,
    unreferenced,
    version_in,
)
from docket.roadmap import (
    LAZY_ENTRY,
    baseline_heading,
    document_entry_lines,
    parse_milestones,
    table_rows,
)
from docket.shell import script_lines
from docket.verify import (
    added_suppressions,
    is_suppression_statement,
    sanctioned_queue_edit,
    suppression_check,
)

ARCHITECTURE = """# Architecture overview

The map lists each module under `src/anesthesia_sim/`.

## Package map

```text
src/anesthesia_sim/
├── core/
│   └── thing.py
└── data/
    └── agents/demo.json
```
"""

#: The interface study's last chapter, which is a bound family since `PL-BLN0`.
#: Absent, the family is declined, and a clean fixture must report nothing.
INTERFACE_PROVENANCE = """# Interface provenance

## What this project adopts, diverges from, and refuses

Each Area holds one View, built by `core/thing.py`.
"""

#: The apparatus's map, a document of its own since `PL-KRGY`.
APPARATUS = """# Apparatus map

## Developer tooling

```text
tools/
└── harness/
```
"""

#: The test the default `MODEL` fixture's bound family names. `_repo` defines
#: it in a suite of its own, so a fixture repository resolves its own citation
#: and `check_named_tests` has nothing to decline.
FAMILY_TEST = "test_the_demo_says_it_is_a_demo"
#: The list-shaped family's test, deliberately a second name: `_family_model`
#: rewrites every occurrence of `FAMILY_TEST`, so a fixture sharing one name
#: between the two families would rewrite both and make each hazard-table
#: test assert about a second error it never meant to raise.
LIST_FAMILY_TEST = "test_the_demo_shows_the_time_it_is_at"
#: The subsection-shaped family's test, a third name for the same reason.
SUBSECTION_FAMILY_TEST = "test_the_demo_store_stays_empty"

FAT_KEY = "tissue_gas_partition_coefficients.fat"
ROW = "| {} | {} | dimensionless | `data/agents/demo.json` · `{}` |"
MARKER = "<!-- provenance: data/agents/demo.json blood_gas_partition_coefficient = {} -->"

MODEL = "\n".join(
    [
        "# Model",
        "",
        "## Parameter provenance",
        "",
        "| Parameter | Selected value | Unit | Source (data file · key path) |",
        "| --- | ---: | --- | --- |",
        ROW.format("Demo blood:gas coefficient", "0.5", "blood_gas_partition_coefficient"),
        ROW.format("Demo tissue:blood coefficient", "4.0 (= 2.0 / 0.5)", FAT_KEY),
        "",
        "## Known limitations",
        "",
        "Nothing yet.",
        "",
        # A numeric paragraph that names its test, because "Known limitations"
        # is a bound family held by its numeric paragraphs, and the family
        # errors on a section with no members.
        f"The demo store holds at most 0.1 L, as `{FAMILY_TEST}` computes.",
        "",
        # A marked prose value, so the clean fixture is clean by the prose
        # check too - and so that every test overriding `model=` starts from
        # documentation that satisfies it.
        "The demo agent's blood:gas coefficient is 0.5.",
        MARKER.format("0.5"),
        "",
        # A conforming bound family, for the same reason as the marker above:
        # `check_bound_families` errors on a family whose heading it cannot
        # find, so a fixture without one would fail every test that asserts a
        # clean repository stays clean. Last, so that the provenance table
        # stays the one thing "## Known limitations" follows.
        "## Reasonably foreseeable misuse, and the hazards the presentation carries",
        "",
        "| A reader could be misled into | What stops it | Held by |",
        "| --- | --- | --- |",
        f"| reading a demo value as a real one | it says so | `{FAMILY_TEST}` |",
        "",
        # The second shape, for the same reason: `BOUND_FAMILIES` holds a
        # list-shaped family too, and it errors on a heading it cannot find,
        # so a fixture without one would fail every test asserting that a
        # clean repository stays clean. The second entry wraps, because that
        # is the shape `_list_members` has to fold and the real section is
        # full of it.
        "## Minimum displayed outputs",
        "",
        "The interface must show:",
        "",
        f"- the demo value (`{LIST_FAMILY_TEST}`);",
        "- the time the demo value was read at",
        f"  (`{LIST_FAMILY_TEST}`).",
        "",
        # The fourth shape, for the same reason: a section held by its numeric
        # paragraphs errors on a heading it cannot find. It sits under the list
        # rather than under "## Required tests", where it would be read as one
        # of that family's subsections.
        "### Displayed precision",
        "",
        f"The demo value is shown to 0.1 L, as `{FAMILY_TEST}` computes.",
        "",
        # The list shape again, for the required invariants, which a family
        # also reads entry by entry and errors on when it cannot find them.
        "## Required invariants",
        "",
        "The model must keep:",
        "",
        f"- the demo store at or above zero (`{LIST_FAMILY_TEST}`).",
        "",
        # The third shape, for the same reason again: each requirement under
        # "## Required tests" is a subsection, and the family errors on a
        # heading it cannot find.
        "## Required tests",
        "",
        "### Empty-store test",
        "",
        f"The demo store must stay empty. Held by `{SUBSECTION_FAMILY_TEST}`.",
        "",
    ]
)

ROADMAP = """# Roadmap

## The plan

### The timeline

| # | Step | What it is | Size |
| --- | --- | --- | --- |
| 1 | **v0.3.0 \u2014 the foundation** | Gate 0. | 2 M |
| \u2014 | **v0.3.x \u2014 a readability pass** | A patch, not a milestone. | \u2014 |
| 2 | **v0.4.0 \u2014 the teachable case** | Scoped below. | 5 M |
| 3 | **Gate 1** | Frozen when v0.5.0 is scoped. | \u2014 |
| 4 | **v0.5.0 \u2014 the case you can branch** | The intended order. | \u2014 |
| \u2014 | **MVP complete** | Run, branch, compare. | \u2014 |

## Planned milestones

Nothing yet.
"""

VERSION_SECTION = """## Versioning decision

| Version | Status | Milestone |
| --- | --- | --- |
| v0.2.4 | Completed | The one before. |
| v0.2.5 | Completed / current baseline | The current one. |
| v0.3.0 | Planned / scoped | Not out yet. |

**Tags.** Every version the table above marks Completed carries an annotated
tag.

## Current baseline: v0.2.5

What it is.

"""

VERSIONED_ROADMAP = ROADMAP.replace(
    "## Planned milestones", VERSION_SECTION + "## Planned milestones"
)

README = """# Demo

The simulation lives in `core/thing.py` and its parameters in
`data/agents/demo.json`. See § "Known limitations" for what it omits.
"""

SOURCE = {
    "citation": "Nobody. A paper.",
    "url": "https://example.invalid/",
    "tier": "primary",
    "adopted": True,
    "authority_for": ["blood_gas_partition_coefficient", FAT_KEY],
    "note": "n",
}

DATA = {
    "schema_version": 2,
    "id": "demo",
    "display_name": "Demo",
    "blood_gas_partition_coefficient": 0.5,
    "tissue_gas_partition_coefficients": {"fat": 2.0},
    "sources": [SOURCE],
}


#: The bound families as `tools/doc_check.py` defines them, for the test that
#: reads this repository's own documents.
REPOSITORY_BOUND_FAMILIES = doc_check.BOUND_FAMILIES
#: The document that holds the provenance table, for the same test.
REPOSITORY_PARAMETERS = doc_check.PARAMETERS


@pytest.fixture(autouse=True)
def _bound_families_in_one_fixture_document(monkeypatch: pytest.MonkeyPatch) -> None:
    """Point every family of the interface and verification documents at the fixture's MODEL.md.

    `_repo` writes a single `docs/MODEL.md` that holds every bound section, as
    the real document did until `PL-CTXZ` moved the interface sections to
    `docs/INTERFACE.md` and `PL-6PPZ` moved the verification sections to
    `docs/VERIFICATION.md`. The tests here are about how a family is read, not
    about which document holds it, so they keep that one fixture document.
    """
    mapped = (
        # Every section held by its numeric paragraphs in those two documents
        # is read the same way, so the fixture holds one, "Displayed precision".
        dataclasses.replace(
            family, document=doc_check.MODEL, heading="Displayed precision", level=3
        )
        if family.document in (doc_check.INTERFACE, doc_check.VERIFICATION)
        and family.members.__name__ == "_numeric_paragraph_members"
        else dataclasses.replace(family, document=doc_check.MODEL)
        if family.document in (doc_check.INTERFACE, doc_check.VERIFICATION)
        # `PL-48MX` moved the numeric paragraphs that the family reads from
        # `docs/MODEL.md` § "Known limitations" to a section of
        # `docs/PARAMETERS.md`. The fixture keeps them under the old heading,
        # at its own depth, whatever the depth of the section in that document.
        else dataclasses.replace(
            family, document=doc_check.MODEL, heading="Known limitations", level=2
        )
        if family.document == doc_check.PARAMETERS
        else family
        for family in doc_check.BOUND_FAMILIES
    )
    # Two families mapped onto one section would report each finding twice.
    families = tuple({(family.document, family.heading): family for family in mapped}.values())
    monkeypatch.setattr(doc_check, "BOUND_FAMILIES", families)
    # The provenance table moved to `docs/PARAMETERS.md` with `PL-FWR6`, and
    # the fixture's one document holds it too.
    monkeypatch.setattr(doc_check, "PARAMETERS", doc_check.MODEL)


def _repo(
    tmp_path: Path,
    *,
    architecture: str = ARCHITECTURE,
    apparatus: str = APPARATUS,
    model: str = MODEL,
    readme: str = README,
    roadmap: str = ROADMAP,
    data: dict[str, object] | None = None,
    modules: tuple[str, ...] = ("core/thing.py",),
    tests: bool = True,
) -> Path:
    """Build a miniature repository with the structure the checker reads.

    `tests=False` builds one with no suite at all, which is the shape a bare or
    truncated checkout has and the only thing `check_named_tests` declines on.
    """
    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "tools" / "harness").mkdir(parents=True, exist_ok=True)
    (root / "tools" / "harness" / "run.py").write_text("", encoding="utf-8")

    for relative in modules:
        module = root / "src" / "anesthesia_sim" / relative
        module.parent.mkdir(parents=True, exist_ok=True)
        module.write_text("", encoding="utf-8")
    for package in (root / "src" / "anesthesia_sim").rglob("*"):
        if package.is_dir():
            (package / "__init__.py").write_text("", encoding="utf-8")

    agents = root / "src" / "anesthesia_sim" / "data" / "agents"
    agents.mkdir(parents=True, exist_ok=True)
    payload = DATA if data is None else data
    (agents / "demo.json").write_text(json.dumps(payload, indent=4), encoding="utf-8")

    (root / "docs" / "ARCHITECTURE.md").write_text(architecture, encoding="utf-8")
    (root / "docs" / "apparatus.md").write_text(apparatus, encoding="utf-8")
    (root / "docs" / "interface-provenance.md").write_text(INTERFACE_PROVENANCE, encoding="utf-8")
    (root / "docs" / "MODEL.md").write_text(model, encoding="utf-8")
    (root / "README.md").write_text(readme, encoding="utf-8")
    (root / "ROADMAP.md").write_text(roadmap, encoding="utf-8")
    if tests:
        suite = root / "tests" / "unit"
        suite.mkdir(parents=True, exist_ok=True)
        (suite / "test_family.py").write_text(
            f"def {FAMILY_TEST}() -> None:\n    pass\n\n\n"
            f"def {LIST_FAMILY_TEST}() -> None:\n    pass\n\n\n"
            f"def {SUBSECTION_FAMILY_TEST}() -> None:\n    pass\n",
            encoding="utf-8",
        )
    return root


def _errors(root: Path) -> list[str]:
    return doc_check.analyze(root).errors


def _versioned(tmp_path: Path, roadmap: str = VERSIONED_ROADMAP, version: str = "0.2.5") -> Path:
    """A repository that states its version in all three places the check reads."""
    root = _repo(tmp_path, roadmap=roadmap)
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "demo"\nversion = "{version}"\n', encoding="utf-8"
    )
    return root


def test_the_digest_is_measured_without_the_calling_virtualenv(tmp_path: Path) -> None:
    """Under `uv run`, the hook's bare `python3` was the virtualenv's (`PL-HDMP`)."""
    venv = tmp_path / ".venv"
    environ = {
        "VIRTUAL_ENV": str(venv),
        "PATH": f"{venv / 'bin'}:/usr/local/bin:{tmp_path / '.venvish'}:/usr/bin",
        "HOME": "/root",
    }

    assert doc_check.session_environment(environ) == {
        "PATH": f"/usr/local/bin:{tmp_path / '.venvish'}:/usr/bin",
        "HOME": "/root",
    }
    assert doc_check.session_environment({"PATH": "/usr/bin"}) == {"PATH": "/usr/bin"}


def test_clean_repository_reports_nothing(tmp_path: Path) -> None:
    assert _errors(_repo(tmp_path)) == []


@pytest.fixture(scope="session")
def this_repository(
    computed_once: Callable[[str, Callable[[], object]], object],
) -> doc_check.Report:
    """The real tree's report, analyzed once in a test run.

    One analysis took 46 to 51 s in an eight-worker run on four cores
    (`PL-H9KW`), and about 150 s in a project container. Kept for one process
    alone, it was made twice, because the tests that read it ran in different
    workers (`PL-52VK`). Each reads the report and none changes it.
    """
    report = computed_once("doc_check-this-repository", _analyze_this_repository)
    assert isinstance(report, doc_check.Report)
    return report


def _analyze_this_repository() -> doc_check.Report:
    """The real tree's report, without the size of the session-start digest.

    No test here reads that size, and running the digest took 30 s in a
    project container. It reads the families and the provenance table's
    document as `tools/doc_check.py` defines them, not as
    `_bound_families_in_one_fixture_document` re-points them.
    """

    fixture_families = doc_check.BOUND_FAMILIES
    fixture_parameters = doc_check.PARAMETERS
    doc_check.BOUND_FAMILIES = REPOSITORY_BOUND_FAMILIES
    doc_check.PARAMETERS = REPOSITORY_PARAMETERS
    try:
        root = Path(doc_check.__file__).resolve().parent.parent
        return doc_check.analyze(root, digest=False)
    finally:
        doc_check.BOUND_FAMILIES = fixture_families
        doc_check.PARAMETERS = fixture_parameters


def test_the_interface_document_is_one_numeric_family_from_its_first_heading() -> None:
    """Every section of `docs/INTERFACE.md` is read for unheld figures, not two of them.

    Before `PL-JP7P` the numeric families covered "Displayed precision" and
    "Supported input ranges" only, so a figure added to any other section went
    unchecked. One family on the document's level-1 heading reads them all.
    """

    numeric = [
        (family.heading, family.level)
        for family in REPOSITORY_BOUND_FAMILIES
        if family.document == doc_check.INTERFACE
        and family.members.__name__ == "_numeric_paragraph_members"
    ]
    text = (Path(__file__).resolve().parents[2] / doc_check.INTERFACE).read_text(encoding="utf-8")
    first = doc_check.read_headings(doc_check.split_lines(text))[0]

    assert numeric == [("Interface requirements", 1)]
    assert (first.title, first.level) == numeric[0]


@pytest.mark.reads_item_store
def test_this_repository_is_clean(this_repository: doc_check.Report) -> None:
    """The real tree must satisfy its own checker, not only a fixture."""
    assert this_repository.errors == []


# --- package map ------------------------------------------------------------


def test_module_missing_from_package_map_is_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, modules=("core/thing.py", "core/undocumented.py"))
    assert any("does not list src/anesthesia_sim/core/undocumented.py" in e for e in _errors(root))


def test_package_map_entry_that_no_longer_exists_is_an_error(tmp_path: Path) -> None:
    architecture = ARCHITECTURE.replace("│   └── thing.py", "│   ├── thing.py\n│   └── deleted.py")
    root = _repo(tmp_path, architecture=architecture)
    assert any("lists src/anesthesia_sim/core/deleted.py" in e for e in _errors(root))


def test_childless_directory_covers_its_whole_subtree(tmp_path: Path) -> None:
    """`tools/harness/` is drawn without children, so `run.py` needs no line."""
    assert not any("harness/run.py" in e for e in _errors(_repo(tmp_path)))


def test_a_childless_directory_covers_nothing_outside_its_own_subtree(tmp_path: Path) -> None:
    """`covered_dirs` holds `tools/harness`, and a sibling named like it is not under it.

    The positive half is the test above. Without this one, a covered-directory
    match by string prefix rather than by path parent would pass every test
    while letting `tools/harness_old/` go unmapped (`PL-S5YM`).
    """
    root = _repo(tmp_path)
    (root / "tools" / "harness_old").mkdir()
    (root / "tools" / "harness_old" / "run.py").write_text("", encoding="utf-8")
    block = APPARATUS.split("```text\n", 1)[1].split("```", 1)[0].splitlines()
    tree = doc_check.parse_tree(root, 1, block)

    assert tree is not None
    assert tree.covered_dirs == frozenset({PurePosixPath("tools/harness")})
    assert any(e.endswith("does not list tools/harness_old/run.py") for e in _errors(root))
    assert not any("harness/run.py" in e for e in _errors(root))


def test_init_files_are_not_required_in_the_map(tmp_path: Path) -> None:
    assert not any("__init__.py" in e for e in _errors(_repo(tmp_path)))


def test_a_file_with_no_tree_at_all_fails_rather_than_passing_silently(tmp_path: Path) -> None:
    root = _repo(tmp_path, architecture="# Architecture overview\n\nNo trees here.\n")
    assert any("no package-map tree found" in e for e in _errors(root))


def test_the_apparatus_map_is_held_to_the_tree_too(tmp_path: Path) -> None:
    """`tools/` is mapped in `docs/apparatus.md`, which is read beside `docs/ARCHITECTURE.md`.

    Read from the simulator's map alone, as the check was until `PL-KRGY` moved
    the apparatus's out of it, a tool added without a line would pass.
    """
    root = _repo(tmp_path)
    (root / "tools" / "undocumented.py").write_text("", encoding="utf-8")
    assert any(
        error.startswith("docs/apparatus.md (package map at line ")
        and error.endswith("does not list tools/undocumented.py")
        for error in _errors(root)
    )


@pytest.mark.parametrize(
    ("apparatus", "expected"),
    [
        (None, "docs/apparatus.md: missing; the package map cannot be checked"),
        ("# Apparatus map\n\nNo trees here.\n", "docs/apparatus.md: no package-map tree found"),
    ],
    ids=["missing", "treeless"],
)
def test_each_map_document_answers_for_its_own_tree(
    tmp_path: Path, apparatus: str | None, expected: str
) -> None:
    """The simulator's map drawing its tree does not excuse the apparatus's losing one."""
    root = _repo(tmp_path, apparatus=apparatus or "")
    if apparatus is None:
        (root / "docs" / "apparatus.md").unlink()
    assert any(error.startswith(expected) for error in _errors(root))


# --- provenance table -------------------------------------------------------


def test_constant_with_no_provenance_row_is_an_error(tmp_path: Path) -> None:
    data = dict(DATA) | {"mac_percent": 3.0}
    root = _repo(tmp_path, data=data)
    assert any(
        "no provenance row for data/agents/demo.json mac_percent" in e for e in _errors(root)
    )


def test_row_disagreeing_with_the_data_file_is_an_error(tmp_path: Path) -> None:
    data = dict(DATA) | {"blood_gas_partition_coefficient": 0.7}
    root = _repo(tmp_path, data=data)
    assert any("holds blood_gas_partition_coefficient = 0.7" in e for e in _errors(root))


def test_row_naming_a_key_the_file_does_not_hold_is_an_error(tmp_path: Path) -> None:
    model = MODEL.replace("`blood_gas_partition_coefficient`", "`blood_gas_coefficient`")
    root = _repo(tmp_path, model=model)
    assert any("names key 'blood_gas_coefficient'" in e for e in _errors(root))


def test_derived_row_passes_on_the_stored_value_not_the_derived_one(tmp_path: Path) -> None:
    """`4.0 (= 2.0 / 0.5)` documents a stored 2.0; the derived 4.0 is not in the file."""
    assert not any("tissue_gas_partition_coefficients.fat" in e for e in _errors(_repo(tmp_path)))


def test_derived_row_that_lost_its_stored_value_is_an_error(tmp_path: Path) -> None:
    model = MODEL.replace("4.0 (= 2.0 / 0.5)", "4.0")
    root = _repo(tmp_path, model=model)
    assert any("holds tissue_gas_partition_coefficients.fat = 2" in e for e in _errors(root))


def test_a_constant_documented_twice_is_an_error(tmp_path: Path) -> None:
    duplicate = ROW.format("Demo blood:gas again", "0.5", "blood_gas_partition_coefficient")
    model = MODEL.replace("\n## Known limitations", duplicate + "\n\n## Known limitations")
    root = _repo(tmp_path, model=model)
    assert any("already has a row at line" in e for e in _errors(root))


def test_row_without_a_key_path_is_an_error(tmp_path: Path) -> None:
    model = MODEL.replace(" · `blood_gas_partition_coefficient`", "")
    root = _repo(tmp_path, model=model)
    assert any("names 1 code spans in its source cell" in e for e in _errors(root))


def test_a_shipped_workspace_file_is_not_held_to_the_parameter_checks(tmp_path: Path) -> None:
    """`data/workspaces/` holds layout: fractions and ids, with no `sources` and no table row."""
    root = _repo(tmp_path)
    workspaces = root / "src" / "anesthesia_sim" / "data" / "workspaces"
    workspaces.mkdir()
    (workspaces / "default.json").write_text(
        json.dumps({"schema_version": 1, "active": 0, "sizes": [0.75, 0.25]}), encoding="utf-8"
    )
    assert not any("workspaces" in e for e in _errors(root))


def test_schema_version_is_not_treated_as_a_parameter(tmp_path: Path) -> None:
    assert not any("schema_version" in e for e in _errors(_repo(tmp_path)))


def test_a_model_with_no_table_at_all_fails_rather_than_passing_silently(tmp_path: Path) -> None:
    root = _repo(tmp_path, model="# Model\n\n## Parameter provenance\n\nNone yet.\n")
    assert any("no provenance table found" in e for e in _errors(root))


# --- source tiers -----------------------------------------------------------


def _sourced(*entries: dict[str, object]) -> dict[str, object]:
    """The clean data file with its `sources` array replaced."""
    return dict(DATA) | {"sources": list(entries)}


def test_clean_data_file_declares_its_tiers_quietly(tmp_path: Path) -> None:
    assert not any("tier" in e for e in _errors(_repo(tmp_path)))


def test_source_with_no_tier_is_an_error(tmp_path: Path) -> None:
    entry = {key: value for key, value in SOURCE.items() if key != "tier"}
    root = _repo(tmp_path, data=_sourced(entry))
    assert any("declares tier None" in e for e in _errors(root))


def test_source_tier_outside_the_vocabulary_is_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, data=_sourced(dict(SOURCE) | {"tier": "tier 1"}))
    errors = _errors(root)
    assert any("declares tier 'tier 1'" in e for e in errors)
    assert any("Source hierarchy" in e for e in errors)


def test_the_error_names_the_entry_by_its_citation(tmp_path: Path) -> None:
    """An index alone does not find the entry in a file of eleven citations."""
    root = _repo(tmp_path, data=_sourced(dict(SOURCE) | {"tier": "made up"}))
    assert any("sources[0] (Nobody. A paper.)" in e for e in _errors(root))


def test_source_with_no_adopted_flag_is_an_error(tmp_path: Path) -> None:
    entry = {key: value for key, value in SOURCE.items() if key != "adopted"}
    root = _repo(tmp_path, data=_sourced(entry))
    assert any("declares adopted None" in e for e in _errors(root))


def test_a_string_adopted_flag_is_an_error(tmp_path: Path) -> None:
    """`"adopted": "false"` is truthy, so reading it loosely inverts the claim."""
    root = _repo(tmp_path, data=_sourced(dict(SOURCE) | {"adopted": "false"}))
    assert any("declares adopted 'false'" in e for e in _errors(root))


def test_an_unadopted_primary_does_not_source_the_file(tmp_path: Path) -> None:
    """The whole reason the tier is not enough on its own.

    Every agent file in this repository cites primary measurements it has
    explicitly not adopted. A rule reading the tier alone would call all four
    data files primary-sourced while every stored coefficient in them came
    from Gas Man - `docs/PARAMETERS.md` § "Source hierarchy", second rule.
    """
    root = _repo(tmp_path, data=_sourced(dict(SOURCE) | {"adopted": False, "authority_for": []}))
    assert any("no `sources` entry is both tier 'primary' and adopted" in e for e in _errors(root))


def test_a_tier_three_only_file_with_no_gap_is_an_error(tmp_path: Path) -> None:
    entry = dict(SOURCE) | {"tier": "reference-implementation", "adopted": True}
    root = _repo(tmp_path, data=_sourced(entry))
    assert any("records no `provenance_gap`" in e for e in _errors(root))


def _noted(note: str) -> dict[str, object]:
    """The clean data file with its one source's note replaced."""
    return _sourced(dict(SOURCE) | {"note": note})


def _note_findings(root: Path) -> doc_check.Report:
    report = doc_check.Report()
    doc_check.check_data_note_citations(root, report)
    return report


def test_a_note_naming_a_missing_test_file_is_an_error(tmp_path: Path) -> None:
    """The miss `desflurane.json` carried for three weeks (`PL-DBGT`, `PL-LNFG`)."""
    note = "A test, in tests/unit/test_published_wash_in.py, holds the curve."
    errors = _note_findings(_repo(tmp_path, data=_noted(note))).errors
    assert errors == [
        "src/anesthesia_sim/data/agents/demo.json sources[0].note: cites "
        "tests/unit/test_published_wash_in.py, which the repository does not hold; a "
        "provenance note must name only files the repository holds"
    ]


def test_a_note_naming_a_missing_section_is_an_error(tmp_path: Path) -> None:
    note = "See docs/MODEL.md, 'Parameter provenance', and docs/MODEL.md's 'Known gaps'."
    errors = _note_findings(_repo(tmp_path, data=_noted(note))).errors
    assert errors == [
        "src/anesthesia_sim/data/agents/demo.json sources[0].note: cites docs/MODEL.md, "
        "'Known gaps', which names no section of docs/MODEL.md; point the note at the "
        "section's current title"
    ]


def test_a_note_citing_files_and_sections_that_exist_passes(tmp_path: Path) -> None:
    """Every form the shipped notes use, each naming something that is there.

    A trailing period, comma or possessive is not part of the path, a title may
    hold an apostrophe, a shortened heading still resolves, and a directory may
    end in its slash.
    """
    note = (
        "tests/unit/test_family.py, and the suite in tests/unit/, hold it; "
        "docs/MODEL.md's 'Known limitations' says why. See docs/MODEL.md, section "
        "'Parameter provenance', and docs/MODEL.md 'Known'. Read docs/MODEL.md."
    )
    report = _note_findings(_repo(tmp_path, data=_noted(note)))
    assert (report.errors, report.declined) == ([], [])


def test_a_note_title_holding_an_apostrophe_is_read_whole(tmp_path: Path) -> None:
    """`'Desflurane's residual, and why ...'` ends at its last quotation mark."""
    note = "See docs/MODEL.md, 'Demo's limits, and why', for the reason."
    errors = _note_findings(_repo(tmp_path, data=_noted(note))).errors
    assert len(errors) == 1
    assert "'Demo's limits, and why', which names no section" in errors[0]


def test_a_note_url_or_unit_is_not_read_as_a_path(tmp_path: Path) -> None:
    """A path inside a URL leaves the repository, and `L/min` names no tracked directory."""
    note = "Retrieved from https://example.invalid/docs/missing.md at 5 L/min (docs/nothing/)."
    data = _noted("n") | {"provenance_gap": note}
    errors = _note_findings(_repo(tmp_path, data=data)).errors
    assert errors == [
        "src/anesthesia_sim/data/agents/demo.json provenance_gap: cites docs/nothing, which "
        "the repository does not hold; a provenance note must name only files the "
        "repository holds"
    ]


def test_a_note_path_under_a_dot_directory_or_the_package_is_read(tmp_path: Path) -> None:
    """`.claude/rules/...` and `core/parameters.py` are cited today, so both are held."""
    note = "See .claude/rules/gone.md, core/thing.py, core/gone.py and data/agents/demo.json."
    root = _repo(tmp_path, data=_noted(note))
    (root / ".claude" / "rules").mkdir(parents=True)
    (root / ".claude" / "rules" / "kept.md").write_text("", encoding="utf-8")
    errors = _note_findings(root).errors
    assert [error.split(": cites ")[1].split(",")[0] for error in errors] == [
        ".claude/rules/gone.md",
        "core/gone.py",
    ]


def test_a_note_naming_a_test_no_cited_file_defines_is_an_error(tmp_path: Path) -> None:
    """A test renamed under a note that names it by function, as `desflurane.json` does."""
    note = (
        f"tests/unit/test_family.py holds {FAMILY_TEST} and test_renamed_away, "
        "which test_family.py runs."
    )
    errors = _note_findings(_repo(tmp_path, data=_noted(note))).errors
    assert errors == [
        "src/anesthesia_sim/data/agents/demo.json sources[0].note: names the test "
        "test_renamed_away, which no file it cites defines; point the note at the test's "
        "current name"
    ]


def test_a_note_naming_a_test_with_no_file_is_held_to_the_whole_suite(tmp_path: Path) -> None:
    note = f"{FAMILY_TEST} holds it, and test_nowhere does not."
    errors = _note_findings(_repo(tmp_path, data=_noted(note))).errors
    assert [error.split("names the test ")[1].split(",")[0] for error in errors] == ["test_nowhere"]


def test_a_labelled_section_names_its_labelled_heading(tmp_path: Path) -> None:
    """`docs/machine-survey.md section (b8), 'Flow bounds'` names `### (b8) Flow bounds`."""
    note = "See docs/MODEL.md section (b8), 'Flow bounds', for the limits."
    root = _repo(tmp_path, data=_noted(note), model=MODEL + "\n### (b8) Flow bounds\n")
    note_two = "See docs/MODEL.md section (b9), 'Gone'."
    assert _note_findings(root).errors == []
    root_two = _repo(tmp_path / "two", data=_noted(note_two))
    errors = _note_findings(root_two).errors
    assert len(errors) == 1
    assert "'(b9) Gone', which names no section" in errors[0]


def test_a_note_citing_a_file_git_does_not_track_is_an_error(tmp_path: Path) -> None:
    """A test written in the working copy and never committed passes no machine's check."""
    root = _repo(tmp_path, data=_noted("tests/unit/test_family.py and tests/unit/test_new.py"))
    (root / "tests" / "unit" / "test_new.py").write_text("", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(
        ["git", "-C", str(root), "rm", "-q", "--cached", "tests/unit/test_new.py"], check=True
    )
    errors = _note_findings(root).errors
    assert [error.split(": cites ")[1].split(",")[0] for error in errors] == [
        "tests/unit/test_new.py"
    ]


def test_a_data_file_that_is_not_json_is_declined_by_name(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "src" / "anesthesia_sim" / "data" / "agents" / "demo.json").write_text(
        "{ not json", encoding="utf-8"
    )
    report = _note_findings(root)
    assert report.errors == []
    assert len(report.declined) == 1
    assert report.declined[0].startswith("src/anesthesia_sim/data/agents/demo.json: cannot be read")
    assert report.declined[0].endswith("so no citation in it was checked")


def test_this_repository_resolves_every_data_note_citation() -> None:
    report = _note_findings(Path(__file__).resolve().parents[2])
    assert (report.errors, report.declined) == ([], [])


def test_a_recorded_gap_satisfies_the_rule(tmp_path: Path) -> None:
    entry = dict(SOURCE) | {"tier": "reference-implementation", "adopted": True}
    data = _sourced(entry) | {"provenance_gap": "No primary source has been adopted."}
    assert not any("provenance_gap" in e for e in _errors(_repo(tmp_path, data=data)))


def test_an_empty_gap_is_an_error(tmp_path: Path) -> None:
    entry = dict(SOURCE) | {"tier": "reference-implementation", "adopted": True}
    data = _sourced(entry) | {"provenance_gap": "   "}
    assert any("is not a nonempty string" in e for e in _errors(_repo(tmp_path, data=data)))


def test_a_file_with_no_sources_at_all_is_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, data=dict(DATA) | {"sources": []})
    assert any("declares no `sources` array" in e for e in _errors(root))


def test_provenance_gap_is_not_treated_as_a_parameter(tmp_path: Path) -> None:
    """It is prose beside the citations, so the provenance table owes it no row."""
    data = dict(DATA) | {"provenance_gap": "Recorded here, documented nowhere else."}
    assert not any("no provenance row" in e for e in _errors(_repo(tmp_path, data=data)))


def test_source_with_no_authority_for_is_an_error(tmp_path: Path) -> None:
    entry = {key: value for key, value in SOURCE.items() if key != "authority_for"}
    root = _repo(tmp_path, data=_sourced(entry))
    assert any("declares authority_for None" in e for e in _errors(root))


def test_a_bare_string_authority_for_is_an_error(tmp_path: Path) -> None:
    """A string is iterable, so reading it loosely would name one value per character."""
    entry = dict(SOURCE) | {"authority_for": "blood_gas_partition_coefficient"}
    root = _repo(tmp_path, data=_sourced(entry))
    assert any(
        "declares authority_for 'blood_gas_partition_coefficient'" in e for e in _errors(root)
    )


@pytest.mark.parametrize("path", ["", None])
def test_an_authority_for_path_that_is_not_a_nonempty_string_is_an_error(
    tmp_path: Path, path: object
) -> None:
    entry = dict(SOURCE) | {"authority_for": ["blood_gas_partition_coefficient", path]}
    root = _repo(tmp_path, data=_sourced(entry))
    assert any(f"authority_for holds {path!r}" in e for e in _errors(root))


def test_a_path_named_twice_by_one_entry_is_an_error(tmp_path: Path) -> None:
    entry = dict(SOURCE) | {"authority_for": ["blood_gas_partition_coefficient"] * 2}
    root = _repo(tmp_path, data=_sourced(entry))
    assert any("names 'blood_gas_partition_coefficient' twice" in e for e in _errors(root))


def test_an_adopted_source_naming_no_value_is_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, data=_sourced(dict(SOURCE) | {"authority_for": []}))
    assert any("is adopted but its authority_for is empty" in e for e in _errors(root))


def test_an_unadopted_source_naming_a_value_is_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, data=_sourced(dict(SOURCE) | {"adopted": False}))
    assert any("is not adopted but its authority_for is not empty" in e for e in _errors(root))


@pytest.mark.parametrize(
    "path",
    [
        "mac_percent",  # a key the file does not hold
        "display_name",  # held, but not a number
        "tissue_gas_partition_coefficients",  # held, but not a leaf
        "schema_version",  # a number, but the file format's rather than a stored value
    ],
)
def test_a_path_that_is_not_a_stored_value_is_an_error(tmp_path: Path, path: str) -> None:
    entry = dict(SOURCE) | {"authority_for": ["blood_gas_partition_coefficient", path]}
    root = _repo(tmp_path, data=_sourced(entry))
    assert any(f"authority_for names {path!r}, which is not one of" in e for e in _errors(root))


def test_a_value_named_by_two_entries_is_an_error(tmp_path: Path) -> None:
    """It would be counted under both entries' tiers, which is the wrong number."""
    second = dict(SOURCE) | {"tier": "reference-implementation", "citation": "Somebody. A table."}
    root = _repo(tmp_path, data=_sourced(dict(SOURCE), second))
    assert any(
        "sources[1] (Somebody. A table.): authority_for names 'blood_gas_partition_coefficient', "
        "which sources[0] (Nobody. A paper.) already names" in e
        for e in _errors(root)
    )


def test_adopted_sources_may_split_a_files_values(tmp_path: Path) -> None:
    primary = dict(SOURCE) | {"authority_for": ["blood_gas_partition_coefficient"]}
    table = dict(SOURCE) | {"tier": "reference-implementation", "authority_for": [FAT_KEY]}
    assert _errors(_repo(tmp_path, data=_sourced(primary, table))) == []


def test_a_value_no_entry_names_is_not_an_error(tmp_path: Path) -> None:
    """It adopts no source, as both of the reference circle system's values do."""
    primary = dict(SOURCE) | {"authority_for": ["blood_gas_partition_coefficient"]}
    cited = dict(SOURCE) | {"tier": "secondary", "adopted": False, "authority_for": []}
    assert _errors(_repo(tmp_path, data=_sourced(primary, cited))) == []


# --- prose provenance -------------------------------------------------------

DERIVED = "<!-- derived: {} from data/agents/demo.json blood_gas_partition_coefficient = {} -->"


def _model_with(*prose: str) -> str:
    """`MODEL`, with one more marked paragraph under "Known limitations"."""
    return MODEL + "\n" + "\n".join(prose) + "\n"


def test_a_prose_value_that_disagrees_with_its_data_file_is_an_error(tmp_path: Path) -> None:
    """The failure the check exists for: the table was updated and prose was not."""
    root = _repo(tmp_path, model=_model_with("The coefficient is 0.9.", MARKER.format("0.9")))

    assert any(
        "states blood_gas_partition_coefficient = 0.9" in error and "holds 0.5" in error
        for error in _errors(root)
    )


def test_prose_reworded_without_its_marker_is_an_error(tmp_path: Path) -> None:
    """The other direction: the data file is fine and the sentence moved away.

    Without this the marker degrades into a comment nobody has to keep true,
    and the check would go on passing while pointing at a paragraph that no
    longer restates anything.
    """
    root = _repo(tmp_path, model=_model_with("The coefficient is 0.9.", MARKER.format("0.5")))

    assert any("is not in it" in error for error in _errors(root))


def test_a_derived_figure_says_to_recompute_when_an_input_moves(tmp_path: Path) -> None:
    """The half no single-key search would surface, and the reason for two kinds.

    Nothing holds the derived figure, so the check reports that what it was
    computed from has moved and stops there. Recomputing it is judgment about
    units and rounding, and a tool guessing at that would be confidently wrong
    in a document a clinician reads.
    """
    root = _repo(
        tmp_path,
        model=_model_with("Equilibration takes 4.0 units.", DERIVED.format("4.0 units", "0.9")),
    )

    assert any(
        "4.0 units was computed from" in error and "recompute" in error for error in _errors(root)
    )


def _run_length_errors(tmp_path: Path, constant: str, *prose: str) -> list[str]:
    """The `docs/MODEL.md` errors of a repository whose run length is `constant`.

    The miniature package map does not list `core/supported_ranges.py`, so
    only the specification's own errors are returned.
    """
    root = _repo(
        tmp_path, model=_model_with(*prose), modules=("core/thing.py", "core/supported_ranges.py")
    )
    (root / "src" / "anesthesia_sim" / "core" / "supported_ranges.py").write_text(
        f"from typing import Final\n\nMAXIMUM_ELAPSED_SIMULATION_TIME_S: Final = {constant}\n"
        "DERIVED_ELSEWHERE = MAXIMUM_ELAPSED_SIMULATION_TIME_S / 2\n",
        encoding="utf-8",
    )
    return [error for error in _errors(root) if error.startswith("docs/MODEL.md")]


RUN_LENGTH = "core/supported_ranges.py MAXIMUM_ELAPSED_SIMULATION_TIME_S = 86400"


def test_a_prose_figure_is_held_to_the_constant_its_marker_names(tmp_path: Path) -> None:
    """A figure the code states, not a data file, is held to its constant (`PL-NH53`).

    `docs/MODEL.md` states the supported run length in prose, and moving
    `MAXIMUM_ELAPSED_SIMULATION_TIME_S` used to leave those sentences wrong
    with the check still passing. A number grouped with spaces, as this
    project writes "86 400 s", is read as the one number it is.
    """
    prose = (
        "A run is supported for 86 400 s, which is 24 hours.",
        f"<!-- provenance: {RUN_LENGTH} -->",
        f"<!-- derived: 24 hours from {RUN_LENGTH} -->",
    )

    assert _run_length_errors(tmp_path / "held", "86_400.0", *prose) == []

    moved = _run_length_errors(tmp_path / "moved", "172_800.0", *prose)
    assert any(
        "states MAXIMUM_ELAPSED_SIMULATION_TIME_S = 86400" in error and "holds 172800" in error
        for error in moved
    ), moved
    assert any("24 hours was computed from" in error for error in moved), moved

    reworded = _run_length_errors(
        tmp_path / "reworded", "86_400.0", "A run is supported for a day.", prose[1]
    )
    assert any("is not in it" in error for error in reworded), reworded

    unread = _run_length_errors(
        tmp_path / "unread",
        "86_400.0",
        "Half is 43 200 s.",
        "<!-- provenance: core/supported_ranges.py DERIVED_ELSEWHERE = 43200 -->",
    )
    assert any("does not hold as a number" in error for error in unread), unread


def test_a_grouped_derived_figure_is_found_whole(tmp_path: Path) -> None:
    """A derived figure grouped with spaces is looked for as the whole number.

    Read in pieces, "86 400 000 steps" was looked for as 86, which any
    paragraph stating "86 400 s" contains, so a misplaced marker passed.
    """
    marker = f"<!-- derived: 86 400 000 steps from {RUN_LENGTH} -->"

    placed = _run_length_errors(
        tmp_path / "placed", "86_400.0", "A run at 1 ms takes 86 400 000 steps.", marker
    )
    assert placed == []

    misplaced = _run_length_errors(
        tmp_path / "misplaced", "86_400.0", "A run is supported for 86 400 s.", marker
    )
    assert any("which is not in the prose" in error for error in misplaced), misplaced


def test_a_correct_derived_figure_is_left_alone(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        model=_model_with("Equilibration takes 12.5 units.", DERIVED.format("12.5 units", "0.5")),
    )

    assert _errors(root) == []


@pytest.mark.parametrize(
    "prose",
    [
        ("The coefficient is 0.9. " + MARKER.format("0.9"),),
        ("> The coefficient is 0.9.", "> " + MARKER.format("0.9")),
    ],
    ids=["sentence-end", "block-quote"],
)
def test_a_marker_at_a_sentence_end_or_in_a_block_quote_is_read_or_refused(
    tmp_path: Path, prose: tuple[str, ...]
) -> None:
    """CommonMark reads both comments, so neither may be read as nothing (`PL-Y6LP`).

    Beside the fixture's well-formed marker, a marker in either place was
    read as no marker at all, so prose stating 0.9 where the file holds 0.5
    passed the provenance check.
    """
    root = _repo(tmp_path, model=_model_with(*prose))

    assert any("does not stand on a line of its own" in error for error in _errors(root))


def test_an_absent_marker_ending_a_sentence_is_refused(tmp_path: Path) -> None:
    """An `absent:` marker is held to the same rule (`PL-Y6LP`)."""
    readme = f"{README}\nThis project has no `setup.py`. <!-- absent: setup.py -->\n"

    errors = _errors(_repo(tmp_path, readme=readme))

    assert any("`absent:` marker does not stand on a line of its own" in e for e in errors)


def test_a_marker_quoted_in_a_code_span_is_no_marker(tmp_path: Path) -> None:
    """A sentence explaining the convention quotes a marker; that is no claim (`PL-Y6LP`)."""
    root = _repo(tmp_path, model=_model_with("Write `" + MARKER.format("0.9") + "` under it."))

    assert _errors(root) == []


def test_a_marker_shown_inside_a_code_fence_is_not_read_as_a_claim(tmp_path: Path) -> None:
    """The document explains the convention by printing one; that is not a claim.

    Reading an example as a claim would force every marker in the prose that
    documents the format to be coincidentally true of the shipped data.
    """
    root = _repo(
        tmp_path,
        model=_model_with("A marker looks like this:", "", "```text", MARKER.format("0.9"), "```"),
    )

    assert _errors(root) == []


def test_a_marker_naming_a_key_the_file_does_not_hold_is_an_error(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        model=_model_with(
            "The coefficient is 0.5.",
            "<!-- provenance: data/agents/demo.json no_such_key = 0.5 -->",
        ),
    )

    assert any("does not hold as a number" in error for error in _errors(root))


def test_a_model_with_no_markers_at_all_is_an_error(tmp_path: Path) -> None:
    """Silence from a check with nothing to check reads exactly like a pass."""
    root = _repo(tmp_path, model=MODEL.replace(MARKER.format("0.5"), ""))

    assert any("this check has gone blind" in error for error in _errors(root))


def test_each_of_several_markers_on_one_paragraph_reads_that_paragraph(tmp_path: Path) -> None:
    """One sentence often restates values from several files, so markers stack.

    Walking back only to the nearest one handed every marker above it an empty
    paragraph, which contains no numbers and so reported the prose as missing
    the value - or, had the comparison been the other way, passed silently.
    """
    root = _repo(
        tmp_path,
        model=_model_with(
            "The coefficient is 0.5 and the fat coefficient is 2.0.",
            MARKER.format("0.5"),
            "<!-- provenance: data/agents/demo.json "
            "tissue_gas_partition_coefficients.fat = 2.0 -->",
        ),
    )

    assert _errors(root) == []


# --- untied restatements -----------------------------------------------------

STEP_MODULE = "from typing import Final\n\nSTEP_S: Final = Step(0.1)\n_PRIVATE_S = 0.1\nCOUNT = 3\n"


def _with_step(root: Path) -> Path:
    """Give the fixture's module a unit-named constant, as `SIMULATION_STEP_S` is."""
    (root / "src" / "anesthesia_sim" / "core" / "thing.py").write_text(
        STEP_MODULE, encoding="utf-8"
    )
    return root


def _untied(root: Path) -> list[str]:
    return [error for error in _errors(root) if "no marker under its paragraph" in error]


def test_a_figure_equal_to_a_stored_value_with_no_marker_is_refused(tmp_path: Path) -> None:
    """The case the check exists for: a restatement nobody tied to its home (`PL-JS6P`)."""
    root = _repo(tmp_path, model=_model_with("Blood takes up the demo agent at 0.5."))

    assert _untied(root) == [
        f"docs/MODEL.md:{MODEL.count(chr(10)) + 2}: 0.5 equals data/agents/demo.json "
        "blood_gas_partition_coefficient = 0.5, and no marker under its paragraph says what it "
        "is. If it restates that value, add `<!-- provenance: data/agents/demo.json "
        "blood_gas_partition_coefficient = 0.5 -->` on a line of its own under the paragraph. "
        "If it only coincides, add `<!-- not-restated: 0.5 -->`"
    ]


def test_a_restated_number_that_disagrees_with_its_home_fails(tmp_path: Path) -> None:
    """A figure tied to a constant in code is held to that constant's value.

    The step is restated as 0.2 s while the module holds 0.1 s, which is the
    drift a marker naming a code home exists to catch.
    """
    root = _with_step(
        _repo(
            tmp_path,
            model=_model_with(
                "The run advances one step every 0.2 s.",
                "<!-- provenance: core/thing.py STEP_S = 0.2 -->",
            ),
        )
    )

    assert any(
        "states STEP_S = 0.2 but core/thing.py holds 0.1" in error for error in _errors(root)
    )


def test_a_figure_tied_to_a_constant_in_code_passes(tmp_path: Path) -> None:
    root = _with_step(
        _repo(
            tmp_path,
            model=_model_with(
                "The run advances one step every 0.1 s.",
                "<!-- provenance: core/thing.py STEP_S = 0.1 -->",
            ),
        )
    )

    assert _errors(root) == []


def test_a_figure_equal_to_a_unit_named_constant_with_no_marker_is_refused(tmp_path: Path) -> None:
    """A public constant whose name ends in a unit is a home, as a data key is."""
    root = _with_step(_repo(tmp_path, model=_model_with("The run advances every 0.1 s.")))

    assert len(_untied(root)) == 1
    assert "0.1 s equals core/thing.py STEP_S = 0.1" in _untied(root)[0]


@pytest.mark.parametrize(
    "prose",
    [
        "The model has 3 compartments.",  # a constant with no unit in its name
        "The demo agent dissolves at 0.5 L.",  # the coefficient has no unit
        "Two tissues share 2 parts.",  # a whole number is never a coefficient
        "The step is 0.1 L.",  # the step is in seconds
        "Version 0.5.1 shipped.",  # part of a version
    ],
    ids=["unitless-constant", "other-unit", "whole-number", "wrong-unit", "version"],
)
def test_a_figure_that_cannot_restate_a_stored_value_is_not_asked_about(
    tmp_path: Path, prose: str
) -> None:
    """A figure is asked about only when its value and its unit both match a home."""
    root = _with_step(_repo(tmp_path, model=_model_with(prose)))

    assert _untied(root) == []


def test_a_figure_whose_unit_opens_the_next_line_is_asked_about(tmp_path: Path) -> None:
    """A number at a line's end and its unit at the next line's start are one figure (`PL-LPV0`)."""
    root = _with_step(
        _repo(tmp_path, model=_model_with("The run advances one step every 0.1\ns, as stored."))
    )

    (untied,) = _untied(root)
    assert "0.1 s equals core/thing.py STEP_S = 0.1" in untied


def test_a_number_ending_a_paragraph_joins_no_unit_from_the_next(tmp_path: Path) -> None:
    """A blank line ends the paragraph, so a unit after it belongs to nothing above."""
    root = _with_step(
        _repo(tmp_path, model=_model_with("The ratio was 0.1\n\ns are counted below."))
    )

    assert _untied(root) == []


@pytest.mark.parametrize(
    ("line", "following", "expected"),
    [
        ("lasts 86 400", "s in all", [("86400", "s")]),
        ("a limit of 9.6e-12", "s", []),
        ("version v2", "L", []),
        ("listed 1,5", "L", []),
    ],
)
def test_a_figure_split_across_lines_is_read_as_one_line_reads_it(
    line: str, following: str, expected: list[tuple[str, str]]
) -> None:
    """Grouped thousands join. E-notation, or a number after a letter or comma, is no figure."""
    assert doc_check._wrapped_figure([line, following], 0, set()) == expected


def test_a_not_restated_marker_clears_a_figure_that_only_coincides(tmp_path: Path) -> None:
    root = _with_step(
        _repo(
            tmp_path,
            model=_model_with(
                "A step of 0.1 s was tried in 2020, and a ratio of 0.5 was measured.",
                "<!-- not-restated: 0.1 s, 0.5 -->",
            ),
        )
    )

    assert _errors(root) == []


def test_a_not_restated_marker_listing_a_figure_its_paragraph_lacks_is_refused(
    tmp_path: Path,
) -> None:
    """A declaration cannot outlive the sentence it was about."""
    root = _repo(
        tmp_path,
        model=_model_with("Nothing here equals a stored value.", "<!-- not-restated: 0.5 -->"),
    )

    assert any(
        "the `not-restated:` marker lists 0.5, which is not a figure in the paragraph above"
        in error
        for error in _errors(root)
    )


def _model_listing(*lines: str) -> str:
    """`MODEL` with `lines` in place of "Known limitations"' one sentence.

    A list appended at the end would join the fixture's last section, whose
    list is a bound family, so the list is written where a paragraph stood.
    """
    return MODEL.replace("Nothing yet.", "\n".join(lines), 1)


def test_a_marker_under_a_list_ties_a_figure_in_an_earlier_item(tmp_path: Path) -> None:
    """A marker cannot stand inside a list item, so one under the list covers all of it."""
    model = _model_listing(
        "- The coefficient is 0.5.",
        "- The fat coefficient is quoted elsewhere.",
        "",
        MARKER.format("0.5"),
    )

    assert _errors(_repo(tmp_path, model=model)) == []


def test_a_marker_under_a_paragraph_does_not_tie_the_list_above_it(tmp_path: Path) -> None:
    """A paragraph after a list is its own scope, as `PL-JZNV` requires."""
    model = _model_listing(
        "- The coefficient is 0.5.", "", "It dissolves at 0.5.", MARKER.format("0.5")
    )

    assert len(_untied(_repo(tmp_path, model=model))) == 1


def test_readme_figures_are_held_to_their_homes_too(tmp_path: Path) -> None:
    """`README.md` is the first page a reader trusts, so it is read as the model is."""
    untied = _repo(tmp_path / "untied", readme=README + "\nThe coefficient is 0.5.\n")
    stale = _repo(
        tmp_path / "stale",
        readme=README + "\nThe coefficient is 0.9.\n\n" + MARKER.format("0.9") + "\n",
    )

    assert [error.split(":")[0] for error in _untied(untied)] == ["README.md"]
    assert any(
        error.startswith("README.md (line") and "holds 0.5" in error for error in _errors(stale)
    )


def _with_constants(root: Path, extra: str) -> Path:
    """Give the fixture's module the step constant and the lines in `extra`."""
    (root / "src" / "anesthesia_sim" / "core" / "thing.py").write_text(
        STEP_MODULE + extra, encoding="utf-8"
    )
    return root


def test_a_marker_ties_a_figure_only_to_the_value_it_names(tmp_path: Path) -> None:
    """A marker for the coefficient does not clear a volume that shares its number.

    Before this, a marker tied every figure in its paragraph whose number it
    named, whatever the unit or the home. So a sentence restating a second
    value of the same number went stale silently.
    """
    root = _with_constants(
        _repo(
            tmp_path,
            model=_model_with(
                "The pool holds 0.5 L, and blood takes up the demo agent at 0.5.",
                MARKER.format("0.5"),
            ),
        ),
        "POOL_L = 0.5\n",
    )

    untied = _untied(root)
    assert len(untied) == 1
    assert "0.5 L equals core/thing.py POOL_L = 0.5" in untied[0]


def test_a_derived_marker_ties_its_figure_as_written_and_its_inputs(tmp_path: Path) -> None:
    """A computed figure is tied as the marker writes it, and a figure equal to an input is too."""
    model = _model_with(
        "The step of 0.1 s gives 10.0 steps a second, and 10 s is something else.",
        "<!-- derived: 10.0 from core/thing.py STEP_S = 0.1 -->",
    )
    root = _with_constants(_repo(tmp_path, model=model), "WAIT_S = 10\n")

    untied = _untied(root)
    assert len(untied) == 1
    assert "10 s equals core/thing.py WAIT_S = 10" in untied[0]


@pytest.mark.parametrize(
    "prose",
    ["The run advances every 100 ms.", "The run advances every 0.1 seconds."],
    ids=["milliseconds", "word"],
)
def test_a_figure_in_another_spelling_of_its_unit_is_asked_about(
    tmp_path: Path, prose: str
) -> None:
    """A step written in milliseconds, or with its unit as a word, is still the step."""
    root = _with_step(_repo(tmp_path, model=_model_with(prose)))

    assert len(_untied(root)) == 1
    assert "equals core/thing.py STEP_S = 0.1" in _untied(root)[0]


@pytest.mark.parametrize(
    ("prose", "shown"),
    [
        ("The pools hold 0.3/0.5/0.7 L.", "0.5 L"),
        ("The ratios are 0.4/0.5.", "0.5"),
        ("The pool holds 0.5 l.", "0.5 l"),
        ("The pool is $`V_P = 0.5`$ L.", "0.5 L"),
        ("The pool is $`V_P = 0.5\\ \\mathrm{L}`$.", "0.5 L"),
        ("The pools hold 0.3 / 0.5 / 0.7 L.", "0.5 L"),
        ("The pool is $`V_P \\approx 0.5`$ L.", "0.5 L"),
        ("The pool is $`V_P = 0.5\\,\\text{L}`$.", "0.5 L"),
        ("The pool is $`V_P = 0.5~\\mathrm{L}`$.", "0.5 L"),
        ("The pool is $`V_P = 0.5\\%`$.", "0.5 %"),
        ("The pool is $`V_P = 0.5\\ \\mathrm{L\\,min^{-1}}`$.", "0.5 L/min"),
        ("The pools are $`V_P = 0.5\\ \\mathrm{L},\\ V_Q = 9`$.", "0.5 L"),
        ("The rate is 0.5/min.", "0.5"),
    ],
    ids=[
        "slash-list-with-unit",
        "slash-list-bare",
        "lower-case-unit",
        "math-then-unit",
        "math-unit",
        "slash-list-spaced",
        "math-approx",
        "math-text-unit",
        "math-tilde",
        "math-percent",
        "math-compound-unit",
        "math-first-of-two",
        "per-word",
    ],
)
def test_a_figure_in_a_list_a_lower_case_unit_or_a_math_span_is_asked_about(
    tmp_path: Path, prose: str, shown: str
) -> None:
    """`PL-JS6P`'s second blind review found restatements in three forms the
    check did not read (`PL-2T6S`)."""
    constants = "POOL_L = 0.5\nPOOL_PERCENT = 0.5\nPOOL_L_MIN = 0.5\nPOOL_RATIO = 0.5\n"
    root = _with_constants(_repo(tmp_path, model=_model_with(prose)), constants)

    untied = _untied(root)
    assert len(untied) == 1
    assert f"{shown} equals " in untied[0]


def test_python_source_is_named_by_docket_s_suffixes() -> None:
    """`PL-H716`: the removed-definition reader spelled `(".py", ".pyi")` beside
    `docket.verify`'s copy, so it reads `docket.python.SOURCE_SUFFIXES` now."""
    from docket.python import SOURCE_SUFFIXES

    assert doc_check.SOURCE_SUFFIXES is SOURCE_SUFFIXES
    assert not hasattr(doc_check, "PYTHON_SUFFIXES")


def test_a_math_span_split_across_two_lines_is_refused_before_its_figure_is_read(
    tmp_path: Path,
) -> None:
    """`PL-P0RG`: the untied-restatement check reads a line at a time, so a span
    wrapped onto a second line gives it no figure. The span renders as literal
    text, and `check_math_delimiters` refuses both halves, so the document fails
    until the span is joined onto one line, where its figure is read."""
    model = _model_with("The pool is $`V_P =\n0.5`$ L in the adult.")
    root = _with_constants(_repo(tmp_path, model=model), "POOL_L = 0.5\n")
    split = MODEL.count(chr(10)) + 2

    errors = _errors(root)

    assert _untied(root) == []
    assert any(error.startswith(f"docs/MODEL.md:{split} leaves `$`` unpaired") for error in errors)
    assert any(
        error.startswith(f"docs/MODEL.md:{split + 1} leaves ``$` unpaired") for error in errors
    )

    joined = _with_constants(
        _repo(tmp_path / "joined", model=_model_with("The pool is $`V_P = 0.5`$ L in the adult.")),
        "POOL_L = 0.5\n",
    )
    assert len(_untied(joined)) == 1


@pytest.mark.parametrize(
    "prose",
    [
        "The error is $`0.5\\times10^{-12}`$ L at worst.",  # a coefficient, not given to a symbol
        "It scales as $`M^{0.5}`$ L.",  # an exponent
        "The DOI is 10.1016/0.5x.",  # part of an identifier
        "It is $`y = 0.5 \\cdot x`$ L.",  # a coefficient after the equals sign
    ],
    ids=["coefficient", "exponent", "identifier", "coefficient-after-equals"],
)
def test_a_number_inside_an_equation_is_not_asked_about(tmp_path: Path, prose: str) -> None:
    """Most numbers in a math span are exponents and coefficients, and reading
    them would ask about every one that coincides with a stored value (`PL-2T6S`)."""
    root = _with_constants(_repo(tmp_path, model=_model_with(prose)), "POOL_L = 0.5\n")

    assert _untied(root) == []


def test_a_not_restated_marker_reads_the_spelling_its_paragraph_uses(tmp_path: Path) -> None:
    root = _with_step(
        _repo(
            tmp_path,
            model=_model_with("A 100 ms timer was tried once.", "<!-- not-restated: 100 ms -->"),
        )
    )

    assert _errors(root) == []


def test_a_constant_used_as_an_index_is_not_a_stored_value(tmp_path: Path) -> None:
    """`DELIVERED_AGENT_L = 6` names a place in the state vector, not 6 L."""
    root = _with_constants(
        _repo(tmp_path, model=_model_with("The circuit holds 6 L.")),
        "POSITION_L = 6\n\n\ndef read(state):\n    return state[POSITION_L]\n",
    )

    assert _untied(root) == []


@pytest.mark.parametrize(
    ("name", "unit"),
    [
        ("mac_awake.fraction_of_mac", None),
        ("CARDIAC_OUTPUT_TOLERANCE_L_S", "L/s"),
        ("SIMULATION_STEP_S", "s"),
        ("CHART_AXIS_TOP_MAC", "MAC"),
    ],
)
def test_a_names_ending_declares_its_unit(name: str, unit: str | None) -> None:
    """A fraction of MAC has no unit, and a flow in L/s is not a time."""
    assert doc_check._unit_of(name) == unit


def test_a_figure_equal_to_several_values_names_them_all_and_suggests_none(tmp_path: Path) -> None:
    """A ready-made marker for the first match could tie the figure to a value it does not mean."""
    root = _with_constants(
        _repo(tmp_path, model=_model_with("The run advances every 0.1 s.")),
        "LONGEST_STEP_S = 0.1\n",
    )

    (untied,) = _untied(root)
    assert "each of core/thing.py STEP_S = 0.1; core/thing.py LONGEST_STEP_S = 0.1" in untied
    assert "<!-- provenance: <home> <key> = <value> -->" in untied


def test_a_marker_under_a_list_does_not_tie_a_block_quote_before_it(tmp_path: Path) -> None:
    """A list's scope reaches back over the list and stops at the quote above it."""
    model = _model_listing(
        "> Blood takes up the demo agent at 0.5.",
        "",
        "- The coefficient is 0.5.",
        "",
        MARKER.format("0.5"),
    )

    assert len(_untied(_repo(tmp_path, model=model))) == 1


# --- citations --------------------------------------------------------------


def test_path_citation_that_does_not_exist_is_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, readme=README.replace("`core/thing.py`", "`core/moved.py`"))
    assert any("cites `core/moved.py`" in e for e in _errors(root))


def test_package_relative_and_bare_citations_both_resolve(tmp_path: Path) -> None:
    readme = "# Demo\n\nSee `core/thing.py`, `thing.py`, and `docs/MODEL.md`.\n"
    assert not any("cites `" in e for e in _errors(_repo(tmp_path, readme=readme)))


def test_glob_citation_resolves_and_a_dangling_one_does_not(tmp_path: Path) -> None:
    readme = "# Demo\n\nParameters live in `data/agents/*.json`.\n"
    assert not any("cites `" in e for e in _errors(_repo(tmp_path, readme=readme)))
    readme = "# Demo\n\nParameters live in `data/patients/*.json`.\n"
    assert any("cites `data/patients/*.json`" in e for e in _errors(_repo(tmp_path, readme=readme)))


def test_a_citation_the_process_cannot_stat_is_reported_not_raised(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One unstattable token must not take every other citation with it.

    Found 2026-09-19 and live again on 2026-09-21: a documentation line cited
    the container's agent-proxy README by absolute path, under a directory
    mode 700 for the unprivileged user CI runs as. `_resolves` raised
    `PermissionError` out of `Path.exists` and `doc_check` reported nothing at
    all about any of the ~1,279 citations around it, while `make check` stayed
    green in the session that wrote the line (`PL-D1NT`; `PL-0M7L` is the same
    failure in the `glob` branch above, guarded since).

    The raise is driven rather than staged, because this suite's interpreter
    can no longer produce one. Through 3.13 `Path.exists` re-raises any
    `OSError` outside ENOENT, ENOTDIR, EBADF and ELOOP; 3.14 rewrote it to
    `return os.path.exists(self)`, which swallows all of them - so the defect
    is live under the `python3 tools/doc_check.py check` that CI and a bare
    checkout run, and invisible under the pinned 3.14 that runs these tests.
    Patching the method this resolver must not use is what pins the fix on the
    interpreters where it matters: restore `Path.exists` here and this fails,
    on any version.
    """
    token = "refused/only-here.md"
    unpatched = Path.exists

    def refusing_exists(self: Path, *, follow_symlinks: bool = True) -> bool:
        if str(self).endswith(token):
            raise PermissionError(13, "Permission denied")
        return unpatched(self, follow_symlinks=follow_symlinks)

    monkeypatch.setattr(Path, "exists", refusing_exists)

    readme = f"# Demo\n\nSee `{token}` and `core/moved.py`.\n"

    errors = _errors(_repo(tmp_path, readme=readme))

    assert any(f"cites `{token}`" in e for e in errors)
    # The regression is the second line, not the first: an unguarded stat
    # aborted `analyze` before any later citation was judged at all.
    assert any("cites `core/moved.py`" in e for e in errors)


@pytest.mark.parametrize("token", ["/docs/MODEL.md", "/docs/*.md", "/core/thing.py"])
def test_an_absolute_citation_is_repository_anchored(tmp_path: Path, token: str) -> None:
    """`PL-H0CF`: the spelling `.claude/rules/` frontmatter uses is a repository path.

    Read from the filesystem's root instead, a file that is there was reported
    dangling, and an absolute pattern went to `glob`, which refuses one.
    """
    readme = f"{README}\nSee `{token}`.\n"

    assert not any("cites `" in e for e in _errors(_repo(tmp_path, readme=readme)))


def test_a_path_outside_the_repository_is_reported_wherever_the_check_runs(tmp_path: Path) -> None:
    """`PL-H0CF`: one commit gave root and CI's unprivileged runner two verdicts.

    Both tokens name a file that exists on this machine, outside the checkout,
    and both resolved: the check was asking the machine rather than the tree.
    The container's agent-proxy README resolved for a session's root and not
    for the CI user, and `#880` failed in CI after passing where it was written.
    """
    outside = tmp_path / "outside.md"
    outside.write_text("", encoding="utf-8")
    readme = f"{README}\nSee `{outside}` and `../outside.md`.\n"

    errors = _errors(_repo(tmp_path, readme=readme))

    assert any(f"cites `{outside}`, which is not in this repository" in e for e in errors)
    # Read under the package root this is `src/outside.md`, which is not there
    # either; what matters is that no reading of it leaves the checkout.
    assert any("cites `../outside.md`" in e for e in errors)


def test_slashes_and_dots_alone_are_not_citations(tmp_path: Path) -> None:
    """Read from the repository root, `../` would climb out of it and be reported."""
    readme = f"{README}\nA `/` separates names; `./` is here and `../` is one up.\n"

    assert not any("cites `" in e for e in _errors(_repo(tmp_path, readme=readme)))


def test_identifiers_are_not_mistaken_for_paths(tmp_path: Path) -> None:
    readme = "# Demo\n\nSee `Entry.model_guidance`, `flet_charts.*`, `v0.2.0`, `--cov`.\n"
    assert not any("cites `" in e for e in _errors(_repo(tmp_path, readme=readme)))


@pytest.mark.parametrize(
    ("sentence", "token"),
    [
        ("This project has no `setup.py`; its build is declared elsewhere.", "setup.py"),
        (
            "A future `tools/unit_suffix_check.py` would hold every float name to a\n"
            "suffix; not built, and `PL-JW9J` carries why.",
            "tools/unit_suffix_check.py",
        ),
        (
            "The Flet chart module, `src/anesthesia_sim/app/chart_series.py`, was\n"
            "deleted by the Qt port.",
            "src/anesthesia_sim/app/chart_series.py",
        ),
        ("A Node project would put this in `package.json`; this one does not.", "package.json"),
    ],
    ids=["negated", "planned", "deleted", "another ecosystem's"],
)
def test_a_file_named_as_absent_is_not_a_missing_citation(
    tmp_path: Path, sentence: str, token: str
) -> None:
    """A sentence naming a file that is not there on purpose fails nothing.

    Each of these failed as citing a path that does not exist, while saying
    exactly that (`PL-HJ8G`). The sentence's words cannot tell the gate so -
    reading "no" or "a future" is the wording recognition `PL-GPJ7` retires -
    so a marker under the paragraph does, and is held to being true.
    """
    readme = f"{README}\n{sentence}\n<!-- absent: {token} -->\n"

    assert _errors(_repo(tmp_path, readme=readme)) == []


def test_an_undeclared_absent_path_is_told_how_to_declare_it(tmp_path: Path) -> None:
    readme = f"{README}\nThis project has no `setup.py`.\n"

    assert any(
        "cites `setup.py`" in e and "<!-- absent: setup.py -->" in e
        for e in _errors(_repo(tmp_path, readme=readme))
    )


def test_a_path_marked_absent_that_exists_is_an_error(tmp_path: Path) -> None:
    """The marker is a claim too: a planned file that gets built fails until updated."""
    readme = f"{README}\nA future `core/thing.py` is planned.\n<!-- absent: core/thing.py -->\n"

    errors = _errors(_repo(tmp_path, readme=readme))

    assert any("marks `core/thing.py` absent, but it is in the tree" in e for e in errors)


def test_an_absent_marker_covers_only_the_paragraph_it_sits_under(tmp_path: Path) -> None:
    """A marker under the wrong paragraph declares nothing, and says so."""
    readme = (
        f"{README}\nThis project has no `setup.py`.\n\nAnother paragraph.\n"
        "<!-- absent: setup.py -->\n"
    )

    errors = _errors(_repo(tmp_path, readme=readme))

    assert any(
        "marks `setup.py` absent, but the paragraph above does not cite it" in e for e in errors
    )
    assert any("cites `setup.py`, which does not exist" in e for e in errors)


def test_a_path_cited_after_a_wrapped_span_on_its_line_is_checked(tmp_path: Path) -> None:
    """`PL-9L39`: a span wrapped across a line break is one span, as docket reads one.

    Read a line at a time, the wrapped span's closing run opened a span that the
    next citation's opening run closed, so the citation read as prose and went
    unchecked; `subprojects/docket/README.md` held one that way.
    """
    readme = f"{README}\nRun `bin/docket\nwave`, then read `docs/missing.md` for it.\n"

    errors = _errors(_repo(tmp_path, readme=readme))

    assert any("cites `docs/missing.md`, which does not exist" in e for e in errors)


def test_a_path_cited_as_a_span_in_a_fenced_block_is_checked(tmp_path: Path) -> None:
    """A fence holds no code span in CommonMark, but a package map's comments
    cite paths as spans, and those are held to the tree as well (`PL-9L39`)."""
    readme = f"{README}\n```text\nrun.py  # reads `docs/missing.md`\n```\n"

    errors = _errors(_repo(tmp_path, readme=readme))

    assert any("cites `docs/missing.md`, which does not exist" in e for e in errors)


def test_an_absent_marker_beside_a_provenance_marker_leaves_both_readable(tmp_path: Path) -> None:
    """Sibling markers are skipped when either finds its paragraph."""
    model = MODEL.replace(
        "The demo agent's blood:gas coefficient is 0.5.\n" + MARKER.format("0.5"),
        "The demo agent's blood:gas coefficient is 0.5, and it ships no `setup.py`.\n"
        "<!-- absent: setup.py -->\n" + MARKER.format("0.5"),
    )
    assert model != MODEL

    assert _errors(_repo(tmp_path, model=model)) == []


def test_dangling_section_citation_is_an_error(tmp_path: Path) -> None:
    readme = README.replace('"Known limitations"', '"Renamed limitations"')
    root = _repo(tmp_path, readme=readme)
    assert any('cites section "Renamed limitations"' in e for e in _errors(root))


def test_directional_citation_must_resolve_in_the_citing_file(tmp_path: Path) -> None:
    """`see § "X" below` points at this file, so a heading elsewhere is not enough."""
    readme = README.replace(
        'See § "Known limitations" for what it omits.',
        'See § "Known limitations" below for what it omits.',
    )
    root = _repo(tmp_path, readme=readme)
    assert any('cites section "Known limitations" in this file' in e for e in _errors(root))


def test_citation_matching_the_start_of_a_longer_heading_resolves(tmp_path: Path) -> None:
    """Prose shortens a long heading; requiring the full text would fail on it."""
    model = MODEL.replace("## Known limitations", "## Known limitations - and open questions")
    assert not any("cites section" in e for e in _errors(_repo(tmp_path, model=model)))


def test_sentence_punctuation_inside_the_quotes_still_resolves(tmp_path: Path) -> None:
    """`See § "Known limitations."` is US quoting, not a heading ending in a period."""
    readme = '# Demo\n\nSee § "Known limitations."\n'
    assert not any("cites section" in e for e in _errors(_repo(tmp_path, readme=readme)))


def test_a_capitalised_citation_is_checked_too(tmp_path: Path) -> None:
    readme = '# Demo\n\nSee § "Renamed limitations" for what it omits.\n'
    assert any(
        'cites section "Renamed limitations"' in e for e in _errors(_repo(tmp_path, readme=readme))
    )


def test_a_quoted_measurement_before_above_is_not_a_citation(tmp_path: Path) -> None:
    """Prose contrasting a figure with the one it replaced is not a citation.

    Observed 2026-09-05 writing a measurement into `docs/WORKING_NOTES.md`:
    the sentence quoted the old figure as it appeared in the note, and the run
    hard-failed with `cites section "~88-256 B each" in this file`. The only
    repair available was to reword prose that was not wrong, which teaches a
    session to avoid quotation marks in documentation (`PL-KJ63`).
    """
    readme = '# Demo\n\nEach entry now costs 12 B, against "~88-256 B each" above.\n'

    assert not any("cites section" in e for e in _errors(_repo(tmp_path, readme=readme)))


def test_a_directed_citation_opening_on_a_letter_still_resolves(tmp_path: Path) -> None:
    """The narrowing must not swallow the form it exists to check."""
    readme = '# Demo\n\nSee § "Renamed limitations" above for what it omits.\n'

    assert any(
        'cites section "Renamed limitations"' in e for e in _errors(_repo(tmp_path, readme=readme))
    )


def test_ordinary_quoted_prose_is_not_read_as_a_citation(tmp_path: Path) -> None:
    readme = '# Demo\n\nRecord it in "the same change" as the code.\n'
    assert not any("cites section" in e for e in _errors(_repo(tmp_path, readme=readme)))


def test_a_quoted_command_output_is_not_a_section_citation(tmp_path: Path) -> None:
    """Prose quoting what a tool printed passes, and is not told to change.

    Both sentences are `PL-YSMV`'s reproductions. While `see` and `above` were
    the recognition, each was a section no document has, and the only repair on
    offer was to reword a sentence that was right. The section mark is the
    recognition now, and a quotation naming no heading is not advised on either.
    """
    readme = (
        "# Demo\n\n"
        'The run printed "documentation: 0 errors, 0 advisories" above the summary.\n'
        'See "docket check: 0 errors" for what a clean run prints.\n'
    )
    report = doc_check.analyze(_repo(tmp_path, readme=readme))

    assert report.errors == []
    assert report.advisories == []


def test_an_unmarked_citation_of_a_heading_is_told_to_take_the_mark(tmp_path: Path) -> None:
    """A quotation naming a heading is a section citation, which is a fact; the mark is missing."""
    readme = '# Demo\n\nSee "Known limitations" for what it omits.\n'
    report = doc_check.analyze(_repo(tmp_path, readme=readme))

    assert report.errors == []
    assert any('write § "Known limitations"' in a for a in report.advisories)


def test_a_quotation_after_its_source_document_is_not_told_to_take_the_mark(tmp_path: Path) -> None:
    """`` `doc.md` under "X" `` is held by containment, and a `§` there breaks that match."""
    readme = '# Demo\n\nThe rest is in `docs/MODEL.md` under "Known limitations".\n'
    report = doc_check.analyze(_repo(tmp_path, readme=readme))

    assert report.errors == []
    assert not any("without the mark" in a for a in report.advisories)


def test_a_marked_citation_opening_on_a_digit_is_checked(tmp_path: Path) -> None:
    """The mark says a citation is being made, so no opening letter is required of it."""
    readme = '# Demo\n\nAs § "2 compartments" above says.\n'

    assert any(
        'cites section "2 compartments" in this file' in e
        for e in _errors(_repo(tmp_path, readme=readme))
    )


def test_a_bare_section_mark_citation_is_checked(tmp_path: Path) -> None:
    """The mark is the recognition wherever it stands, not only beside see, under, above or below.

    Two citations stayed stale for a fortnight because each stood in a
    position the check did not read - one after `in`, one wrapped across a
    line - while 308 of the documents' 471 marks stood outside the four read
    positions (`PL-QQCD`, `PL-GPJ7`).
    """
    readme = '# Demo\n\nThe rest is per § "Renamed limitations", as the model says.\n'

    assert any(
        'cites section "Renamed limitations", which no documentation file has' in e
        for e in _errors(_repo(tmp_path, readme=readme))
    )


def test_a_bare_section_mark_citation_that_resolves_is_quiet(tmp_path: Path) -> None:
    readme = '# Demo\n\nThe rest is per § "Known limitations", as the model says.\n'

    assert not any("cites section" in e for e in _errors(_repo(tmp_path, readme=readme)))


@pytest.mark.parametrize(
    ("opening", "closing"),
    [("    ", ""), ("<!-- ", " -->"), ("```text\n", "\n```")],
    ids=["indented code block", "HTML comment", "fence"],
)
def test_a_section_cited_in_an_indented_code_block_or_a_comment_is_not_held(
    tmp_path: Path, opening: str, closing: str
) -> None:
    """A literal or a comment is no claim about the tree, as a fence's is none (`PL-KR6M`).

    The two section readers left out fences alone, so a worked example indented
    four spaces, or a comment, quoting a section title failed `make check` for
    citing a section no documentation file has, and one naming a heading
    without the mark was told to take it. They read the blocks
    `markdown.PROSE` names now.
    """
    readme = (
        f'# Demo\n\n{opening}The rest is per § "Renamed limitations", as the model says.{closing}'
        f'\n\n{opening}See "Known limitations" for what it omits.{closing}\n'
    )
    report = doc_check.analyze(_repo(tmp_path, readme=readme))

    assert not any("cites section" in e for e in report.errors)
    assert not any('write § "Known limitations"' in a for a in report.advisories)


def test_a_marked_citation_after_its_source_document_is_held_to_its_headings(
    tmp_path: Path,
) -> None:
    """`` `doc.md` § "X" `` names its document; `check_quoted_sources` holds it to its headings."""
    readme = '# Demo\n\nThe rest is in `docs/MODEL.md` § "Renamed limitations".\n'
    errors = _errors(_repo(tmp_path, readme=readme))

    assert not any("cites section" in e for e in errors)
    assert any('quotes docs/MODEL.md § "Renamed limitations", which is no' in e for e in errors)


def test_an_outside_source_section_is_written_without_the_mark(tmp_path: Path) -> None:
    """A section of a paper is no heading here, so the mark is reserved for these documents."""
    marked = (
        "# Demo\n\n"
        'Yasuda 1991 *Anesthesiology* § "Materials and Methods" sites the port at the tube.\n'
    )
    unmarked = (
        "# Demo\n\n"
        'Yasuda 1991 *Anesthesiology*, in its "Materials and Methods", sites the port at '
        "the tube.\n"
    )

    assert any(
        "write an outside source's section without the mark" in e
        for e in _errors(_repo(tmp_path, readme=marked))
    )
    report = doc_check.analyze(_repo(tmp_path, readme=unmarked))
    assert report.errors == []
    assert report.advisories == []


def test_a_citation_shown_in_a_fence_or_a_code_span_is_a_literal(tmp_path: Path) -> None:
    """An example of the form, or the form being described, is not a claim about the tree."""
    readme = (
        "# Demo\n\n"
        'Write `see § "A heading nobody has"` to cite one.\n\n'
        "```text\n"
        'See § "Another heading nobody has" for the rest.\n'
        "```\n"
    )

    assert not any("cites section" in e for e in _errors(_repo(tmp_path, readme=readme)))


def test_a_title_copied_with_another_dash_still_resolves(tmp_path: Path) -> None:
    """This project writes `-` and `—` for one dash; the heading is there either way."""
    model = MODEL.replace("## Known limitations", "## Known limitations - and open questions")
    readme = '# Demo\n\nSee § "Known limitations — and open questions" for the rest.\n'

    assert not any(
        "cites section" in e for e in _errors(_repo(tmp_path, model=model, readme=readme))
    )


# --- wrapped citations and bold markers -------------------------------------


def _wrapped(readme_line: str) -> str:
    return "# Demo\n\n" + readme_line + "\n"


def test_a_cited_section_title_that_wraps_across_lines_is_checked(tmp_path: Path) -> None:
    """Prose hard-wraps, so a long title breaks across a source line.

    While the pattern quoted as `[^"\n]+` such a citation matched nothing and
    was silently unexamined - the check reported success over text it had not
    read, which is worse than reporting a gap.
    """
    model = MODEL.replace("## Known limitations", "## Known limitations of the coupled model")
    readme = _wrapped('See § "Renamed limitations of the coupled\nmodel" for what it omits.')
    root = _repo(tmp_path, model=model, readme=readme)
    assert any(
        'cites section "Renamed limitations of the coupled model"' in e for e in _errors(root)
    )


def test_a_wrapped_citation_that_resolves_is_not_an_error(tmp_path: Path) -> None:
    model = MODEL.replace("## Known limitations", "## Known limitations of the coupled model")
    readme = _wrapped('See § "Known limitations of the coupled\nmodel" for what it omits.')
    assert not any(
        "cites section" in e for e in _errors(_repo(tmp_path, model=model, readme=readme))
    )


def test_a_bold_marker_is_a_citable_section_title(tmp_path: Path) -> None:
    """This project subdivides documents with `**Bold.**`, and cites them by name."""
    model = MODEL + "\n**What the model omits.** Everything else.\n"
    readme = _wrapped('See § "What the model omits" for what it leaves out.')
    assert not any(
        "cites section" in e for e in _errors(_repo(tmp_path, model=model, readme=readme))
    )


def test_a_bullet_led_bold_marker_is_a_citable_section_title(tmp_path: Path) -> None:
    model = MODEL + "\n- **What the model omits.** Everything else.\n"
    readme = _wrapped('See § "What the model omits" for what it leaves out.')
    assert not any(
        "cites section" in e for e in _errors(_repo(tmp_path, model=model, readme=readme))
    )


def test_a_hash_line_inside_a_fence_is_not_a_citable_heading(tmp_path: Path) -> None:
    """A shell comment in a fenced sample is code, not a section (`PL-T1X0`).

    Read a line at a time, the fence's comment answered a `§` citation of it,
    so a citation whose section was gone passed on a line of code.
    """
    model = MODEL + "\n```bash\n# make sure the venv exists\nuv sync\n```\n"
    readme = _wrapped('See § "make sure the venv exists" for the setup.')
    assert (
        'README.md:3: cites section "make sure the venv exists", which no documentation file '
        "has (§ names a section of these documents; write an outside source's section without "
        "the mark)"
    ) in _errors(_repo(tmp_path, model=model, readme=readme))


# --- quoted sources: item briefs and docstrings ------------------------------


def _item(root: Path, name: str, body: str) -> None:
    items = root / "docs" / "items"
    items.mkdir(parents=True, exist_ok=True)
    (items / f"{name}.md").write_text(body, encoding="utf-8")


def _docstringed(root: Path, body: str) -> None:
    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text(f'''"""{body}"""\n''', encoding="utf-8")


def test_citation_in_an_item_brief_is_held_to_the_document_it_names(tmp_path: Path) -> None:
    """The queue is where most of this project's prose is, and it was unread."""
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '**Context.** `docs/MODEL.md`\'s "A thread that was deleted".\n')
    assert any(
        'PL-0000-demo.md:1: quotes docs/MODEL.md as "A thread that was deleted"' in e
        for e in _errors(root)
    )


def test_citation_in_an_item_brief_that_resolves_is_not_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '**Context.** `docs/MODEL.md`, "Known limitations".\n')
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))
    assert not any("quotes docs/MODEL.md" in a for a in _advisories(root))


def test_a_section_mark_citation_is_checked_like_a_comma_one(tmp_path: Path) -> None:
    """The form this project actually writes, and the one it went unchecked in.

    `QUOTED_SOURCE_RE` allowed only `,` or `:` between the document and the
    quotation, so every `§` citation matched nothing — and matching nothing is
    silent. Measured 2026-09-13: 285 of the tree's 324 document-section
    citations were in the `§` form, against 39 in the comma form, while the run
    reported that the citations in the documentation, the queue and the source
    docstrings all resolved (`PL-V13T`).
    """
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '**Context.** `docs/MODEL.md` § "A thread that was deleted".\n')
    assert any(
        'PL-0000-demo.md:1: quotes docs/MODEL.md § "A thread that was deleted", which is no '
        "heading of docs/MODEL.md" in e
        for e in _errors(root)
    )


def test_a_four_column_quote_marker_is_paragraph_text(tmp_path: Path) -> None:
    """A `>` four columns into a paragraph's next line is its text, and a quotation keeps it.

    CommonMark 0.31.2 reads `    > b` after `a` as the paragraph going on
    (§ 4.8), since a block quote's marker opens no more than three columns in.
    `doc_check` dropped the `>` from every wrapped line, so a quotation of a
    heading that holds one compared as words the file does not hold. The
    marks are now `docket.markdown`'s to blank, which blanks only a block
    quote's (`PL-NNVJ`).
    """
    assert doc_check._comparable_statements("a\n    > b\n") == "a > b"
    assert doc_check._comparable_statements("> a\n> b\n") == "a b"
    root = _repo(tmp_path, model=MODEL + "\n## Gas a > b\n\nText.\n")
    _item(root, "PL-0000-demo", '**Context.** `docs/MODEL.md` § "Gas a\n    > b".\n')
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))


def test_a_section_mark_citation_that_resolves_is_not_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '**Context.** `docs/MODEL.md` § "Known limitations".\n')
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))


def test_an_under_citation_after_the_document_is_checked(tmp_path: Path) -> None:
    """`` `doc.md` under "X" `` is read, and a miss is an advisory rather than an error.

    `under` claims less than it looks: the section mark is how a citation says
    it names the document's own words, so under `PL-GPJ7`'s rule this is read
    for drift and printed, not refused (`PL-HVST`).
    """
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '**Context.** `docs/MODEL.md` under "A deleted thread".\n')
    assert any("quotes docs/MODEL.md" in a for a in _advisories(root))


def test_a_parenthesised_citation_is_checked(tmp_path: Path) -> None:
    """Read for drift and printed as an advisory, like every non-claiming connective."""
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '**Context.** `docs/MODEL.md` ("A deleted thread").\n')
    assert any("quotes docs/MODEL.md" in a for a in _advisories(root))


def test_a_possessive_quotation_of_absent_text_is_reported(tmp_path: Path) -> None:
    """The possessive is read like every other connective, and for one reason.

    `` `CLAUDE.md`'s "..." `` quotes a *sentence* as often as it cites a
    section, and `PL-V13T` excluded it because nothing distinguishes the two
    without reading the meaning. The distinction was never needed: this check
    tests containment, so it asks one question of both uses - whether the
    cited file holds the words - and a quotation that has drifted is as stale
    as a title that has. Re-measured 2026-09-21, a majority of what the
    exclusion suppressed was real drift (`PL-316G`).
    """
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '**Context.** `docs/MODEL.md`\'s "a sentence not in it".\n')
    assert any("quotes docs/MODEL.md" in e for e in _errors(root))


def test_a_possessive_quotation_of_text_that_is_there_passes(tmp_path: Path) -> None:
    """Admitting the form is not the same as failing every use of it.

    The constraint the widening adds is that a quotation in quotation marks
    has to be quotable; prose quoted faithfully is still correct prose, and
    holding that here is what keeps the check from reading as a ban on the
    possessive (`PL-316G`).
    """
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '**Context.** `docs/MODEL.md`\'s "Known limitations".\n')
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))


def test_a_quotation_source_is_found_in_the_tree_alone(tmp_path: Path) -> None:
    """A leading `/` names the repository's root, never the machine's.

    The quoted file used to be found by joining its name to the root, so an
    absolute name asked the machine running the check. A quotation from
    `/root/.ccr/README.md` passed in a session, where that file exists, and
    failed on CI's runner, where it does not (`PL-2D1S`). The outside file here
    holds the quoted words, so the old reading passed it.
    """
    outside = tmp_path / "outside" / "GUIDE.md"
    outside.parent.mkdir()
    outside.write_text("# Agent proxy\n", encoding="utf-8")
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", f'**Context.** `{outside.as_posix()}` § "Agent proxy".\n')
    assert any(
        f"quotes {outside.as_posix()}, which is not in this repository" in e for e in _errors(root)
    )

    _item(root, "PL-0000-demo", '**Context.** `/docs/MODEL.md` § "Known limitations".\n')
    assert not any("quotes /docs/MODEL.md" in e for e in _errors(root))


def test_a_marked_citation_of_an_item_is_held_to_its_brief(tmp_path: Path) -> None:
    """`` `PL-MB2W` § "X" `` cites that item's brief, and the brief is what holds the words.

    `check_citations` leaves a mark after a code-spanned source to containment,
    since no documentation heading answers an item, and `QUOTED_SOURCE_RE`
    names only a `.md` document, so seven such citations were read by nothing
    and a drifted one passed (`PL-QYN4`). The brief is read closed as well as
    open: a closed one is a record, and a citation of it still claims the
    words are there.
    """
    readme = '# Demo\n\nWho holds an item is `PL-T3ST` § "Design round".\n'
    root = _repo(tmp_path, readme=readme)
    _item(root, "PL-T3ST-demo", _brief("done", "**Design round.** The recorded claim decides."))
    assert not any("quotes PL-T3ST" in e for e in _errors(root))

    _item(root, "PL-T3ST-demo", _brief("done", "**Other holds.** The recorded claim decides."))
    assert any(
        'quotes PL-T3ST as "Design round", which is not in docs/items/PL-T3ST-demo.md' in e
        for e in _errors(root)
    )


def test_a_possessive_quotation_of_an_item_brief_is_held_to_it(tmp_path: Path) -> None:
    """`` `PL-CNJ1`'s "writes nothing" `` claims the brief holds the words, as after a document.

    Before `PL-RX0W`, only the section mark after an id was read, so a
    misquoted brief passed. Emphasis is folded, so a faithful quotation of
    `writes **nothing**` passes. A quotation of words the brief lacks fails.
    """
    readme = '# Demo\n\nThe spike is `PL-T3ST`\'s "writes nothing" case.\n'
    root = _repo(tmp_path, readme=readme)
    _item(root, "PL-T3ST-demo", _brief("done", "**Design.** The spike writes **nothing** there."))
    assert not any("quotes PL-T3ST" in e for e in _errors(root))

    _item(root, "PL-T3ST-demo", _brief("done", "**Design.** The spike writes everything."))
    assert any(
        'quotes PL-T3ST as "writes nothing", which is not in docs/items/PL-T3ST-demo.md' in e
        for e in _errors(root)
    )


def test_a_quotation_keeps_a_star_that_pairs_with_nothing(tmp_path: Path) -> None:
    """Only the delimiters CommonMark pairs are folded, so `2 * 3` is still quoted as written."""
    readme = '# Demo\n\nThe rule is `PL-T3ST` § "2 * 3 = 6".\n'
    root = _repo(tmp_path, readme=readme)
    _item(root, "PL-T3ST-demo", _brief("done", "**Rule.** We know 2 * 3 = 6 here."))
    assert not any("quotes PL-T3ST" in e for e in _errors(root))

    _item(root, "PL-T3ST-demo", _brief("done", "**Rule.** We know 23 = 6 here."))
    assert any('quotes PL-T3ST as "2 * 3 = 6"' in e for e in _errors(root))


def test_a_marked_citation_of_an_item_no_file_holds_is_an_error(tmp_path: Path) -> None:
    """An id no brief carries resolves against nothing, which is the finding itself."""
    readme = '# Demo\n\nWho holds an item is `PL-T3ST` § "Design round".\n'

    assert any(
        "quotes PL-T3ST, which no file under docs/items/ holds" in e
        for e in _errors(_repo(tmp_path, readme=readme))
    )


def test_a_marked_citation_resolves_to_a_brief_only_by_docket_s_name_grammar(
    tmp_path: Path,
) -> None:
    """Which file holds an id's brief is `vcs.ITEM_FILE_RE`'s reading of its name (`PL-5QG4`).

    A glob of this tool's own took a slug-less `PL-T3ST.md` for the brief and
    passed the citation against it, where every `docket` reader of the store's
    history reads that name as no item's.
    """
    readme = '# Demo\n\nWho holds an item is `PL-T3ST` § "Design round".\n'
    root = _repo(tmp_path, readme=readme)
    _item(root, "PL-T3ST", _brief("done", "**Design round.** The recorded claim decides."))

    assert any("quotes PL-T3ST, which no file under docs/items/ holds" in e for e in _errors(root))


def test_an_item_listed_under_a_heading_is_not_held_to_its_brief(tmp_path: Path) -> None:
    """After an id only the mark claims the brief holds the words.

    `under "X"` there names the heading the item is listed under elsewhere, as
    both such sites did on 2026-09-26 - `` `PL-Z7LY` under "Explicitly out of
    scope for v0.4.0" `` among them - so reading it as a quotation of the brief
    would refuse prose that is right.
    """
    readme = '# Demo\n\n`PL-T3ST` under "Known limitations" is out of scope.\n'
    root = _repo(tmp_path, readme=readme)
    _item(root, "PL-T3ST-demo", _brief("ready", "Something else entirely."))
    report = doc_check.analyze(root)

    assert not any("quotes PL-T3ST" in finding for finding in report.errors + report.advisories)


def test_a_citation_wrapping_inside_a_blockquote_is_not_reported_stale(tmp_path: Path) -> None:
    """A `>` opening the continued line belongs to the blockquote, not the quote.

    Eleven citations of one heading that is present were reported stale this
    way, all of them the Qt-port deferral note the project owner added to six
    item files (`PL-V13T`).
    """
    root = _repo(tmp_path)
    _item(
        root, "PL-0000-demo", '> **Deferred.** `docs/MODEL.md` § "Known\n> limitations" names it.\n'
    )
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))


def test_citation_in_a_source_docstring_is_held_to_the_document_it_names(tmp_path: Path) -> None:
    """A contributor reading the class is sent somewhere; it has to still answer."""
    root = _repo(tmp_path)
    _docstringed(root, 'See `docs/MODEL.md` § "A thread that was deleted".')
    assert any("thing.py:1: quotes docs/MODEL.md" in e for e in _errors(root))


@pytest.mark.parametrize(
    ("source", "declined"),
    [
        (b'"""See `docs/MODEL.md`, "A thread that was deleted"."""\n\ndef f(:\n', ":3: Python "),
        (b'"""See `docs/MODEL.md`, "A deleted caf\xe9"."""\n', ":1: Python "),
    ],
    ids=["unparseable", "undecodable"],
)
def test_a_source_file_the_running_interpreter_cannot_parse_is_reported_not_skipped(
    tmp_path: Path, source: bytes, declined: str
) -> None:
    """A source file this run cannot read is named as unread, never passed over.

    The source is written for 3.14, and CI's floor section also runs this
    under 3.11, whose parser stops at a PEP 695 generic. Such a file was
    skipped with nothing said, and `make check`, then bare too, printed "all
    resolve" over docstrings it had never read (`PL-MB3F`). Both sources here
    fail to parse under every interpreter, so the test holds wherever it runs.
    """
    root = _repo(tmp_path)
    (root / "src" / "anesthesia_sim" / "core" / "thing.py").write_bytes(source)
    report = doc_check.analyze(root)
    # Each check that reads docstrings declines the file in its own line, so
    # that the line says what that check left unchecked. This one is the
    # citation check's.
    about = [line for line in report.declined if "thing.py" in line and "citation" in line]
    assert len(about) == 1 and f"core/thing.py{declined}" in about[0], report.declined
    failures = [line for line in report.declined if "thing.py" in line and "of a failure" in line]
    assert len(failures) == 1 and f"core/thing.py{declined}" in failures[0], report.declined
    assert not any("thing.py" in error for error in report.errors)
    assert "all resolve" not in doc_check.format_check(report)


def test_a_source_file_with_a_byte_order_mark_is_read_not_declined(tmp_path: Path) -> None:
    """Python reads source as bytes and honors the mark, so this has to as well.

    Decoding the text first leaves U+FEFF in front of the module, which the
    parser rejects, and the file would be declined with advice to run a newer
    interpreter that would not help.
    """
    root = _repo(tmp_path)
    (root / "src" / "anesthesia_sim" / "core" / "thing.py").write_bytes(
        '\ufeff"""See `docs/MODEL.md` § "A thread that was deleted"."""\n'.encode()
    )
    report = doc_check.analyze(root)
    assert not any("thing.py" in line for line in report.declined), report.declined
    assert any("thing.py:1: quotes docs/MODEL.md" in error for error in report.errors)


def test_a_docstring_citation_is_reported_on_its_own_line(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text(
        '''X = 1\n\n\ndef f() -> None:\n    """See `docs/MODEL.md` § "A deleted thread"."""\n''',
        encoding="utf-8",
    )
    assert any("thing.py:5: quotes docs/MODEL.md" in e for e in _errors(root))


def test_a_quotation_spliced_across_a_heading_and_its_paragraph_is_not_in_the_file(
    tmp_path: Path,
) -> None:
    """A quotation is held to one statement of its source, a soft break still crossed (`PL-Q8LJ`).

    A heading and the paragraph under it are two blocks (CommonMark 0.31.2
    § 4.2, § 4.8), so no reader of the file meets their words together; the
    containment test ran over the whole file collapsed into one string, and the
    splice passed as words the file holds. A quotation wrapped across a
    paragraph's soft break still passes, and so does one of a fence's lines.
    """
    root = _repo(
        tmp_path,
        readme=(
            "# Demo\n\n"
            '`docs/SRC.md`\'s "Known limitations The model ignores shunt" is the source.\n\n'
            '`docs/SRC.md`\'s "ignores shunt and dead space" is the source.\n\n'
            '`docs/SRC.md`\'s "make check" is the source.\n'
        ),
    )
    (root / "docs" / "SRC.md").write_text(
        "## Known limitations\n\nThe model ignores shunt\nand dead space.\n\n"
        "```sh\nmake check\n```\n",
        encoding="utf-8",
    )

    assert _quotation_findings(root) == [
        'README.md:3: quotes docs/SRC.md as "Known limitations The model ignores shunt", '
        "which is not in that file"
    ]


def test_a_quoted_source_inside_a_fence_is_not_a_citation(tmp_path: Path) -> None:
    """An item showing a broken citation must not be an error for showing it."""
    root = _repo(tmp_path)
    _item(
        root,
        "PL-0000-demo",
        'It ended with\n\n```text\n`docs/MODEL.md`, "A thread that was deleted"\n```\n',
    )
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))
    assert not any("quotes docs/MODEL.md" in a for a in _advisories(root))


def test_a_closed_brief_quoting_a_deleted_heading_is_not_an_error(tmp_path: Path) -> None:
    """A closed brief says what was true when the work was done, not what is.

    `check_line_citations` has always drawn this line and `check_quoted_sources`
    did not, so the two checks disagreed about the same file. The disagreement
    was not academic: `ROADMAP.md`'s `## Current baseline` section is replaced
    wholesale at every release, so a closed brief quoting one of its headings
    went red at the next cut, and the only ways out were repairing a historical
    record or editing the roadmap to suit a check (`PL-ZM8P`).
    """
    root = _repo(tmp_path)
    _item(root, "PL-0000-done", _brief("done", '`docs/MODEL.md` § "A thread that was deleted".'))

    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))


def test_an_open_brief_quoting_a_deleted_heading_is_still_an_error(tmp_path: Path) -> None:
    """The live half is untouched, which is what makes the exemption narrow.

    Without this, skipping closed briefs would be indistinguishable from
    switching the check off.
    """
    root = _repo(tmp_path)
    _item(root, "PL-0000-open", _brief("ready", '`docs/MODEL.md` § "A thread that was deleted".'))

    assert any("quotes docs/MODEL.md" in e for e in _errors(root))


def test_an_indented_fence_hides_a_quoted_source_too(tmp_path: Path) -> None:
    """A fence under a list item is indented to sit inside it."""
    root = _repo(tmp_path)
    _item(
        root,
        "PL-0000-demo",
        '- It ended with\n\n  ```text\n  `docs/MODEL.md`, "A thread that was deleted"\n  ```\n',
    )
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))
    assert not any("quotes docs/MODEL.md" in a for a in _advisories(root))


def test_an_elided_quotation_is_not_checked(tmp_path: Path) -> None:
    """`"a ... b"` cannot be found verbatim; declining beats a false error."""
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '`docs/MODEL.md`, "Known ... limitations".\n')
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))
    assert not any("quotes docs/MODEL.md" in a for a in _advisories(root))


def test_a_quotation_differing_only_in_dash_style_resolves(tmp_path: Path) -> None:
    """This project writes both `-` and an em dash for the same dash."""
    model = MODEL + "\nThe step is fixed - and stated once.\n"
    root = _repo(tmp_path, model=model)
    _item(root, "PL-0000-demo", '`docs/MODEL.md`, "The step is fixed \u2014 and stated once".\n')
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))
    assert not any("quotes docs/MODEL.md" in a for a in _advisories(root))


def test_a_quotation_recapitalised_to_open_a_sentence_resolves(tmp_path: Path) -> None:
    model = MODEL + "\nthe step is fixed and stated once.\n"
    root = _repo(tmp_path, model=model)
    _item(root, "PL-0000-demo", '`docs/MODEL.md`, "The step is fixed and stated once".\n')
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))
    assert not any("quotes docs/MODEL.md" in a for a in _advisories(root))


def test_a_quoted_sentence_that_is_not_a_heading_still_resolves(tmp_path: Path) -> None:
    """Whether the quotation is a title is a question this check does not ask."""
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '`docs/MODEL.md`, "blood:gas coefficient is 0.5".\n')
    assert not any("quotes docs/MODEL.md" in e for e in _errors(root))
    assert not any("quotes docs/MODEL.md" in a for a in _advisories(root))


def test_a_citation_naming_a_document_that_does_not_exist_is_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", '`docs/GONE.md` § "Anything at all".\n')
    assert any("quotes docs/GONE.md, which does not exist" in e for e in _errors(root))


PROPOSAL = "Hand off at 120,000 tokens of spend."


@pytest.mark.parametrize(
    "quotation",
    [
        f'`docs/MODEL.md`: "{PROPOSAL}"',
        f'`docs/MODEL.md`, "{PROPOSAL}"',
        f'`docs/MODEL.md` ("{PROPOSAL}")',
        f'`docs/MODEL.md` under "{PROPOSAL}"',
        f'`docs/MODEL.md` "{PROPOSAL}"',
    ],
    ids=["colon", "comma", "parenthesis", "under", "bare"],
)
def test_a_proposal_quoted_beside_a_document_is_not_an_error(
    tmp_path: Path, quotation: str
) -> None:
    """Wording proposed for a document, which it rightly lacks, fails nothing.

    A brief proposing a sentence for `CLAUDE.md` after a colon, and one quoting
    since-replaced wording after a comma, both failed `make check` as
    misquotations, and the only repair was to reword a correct brief
    (`PL-HVST`). Only `§` and the possessive claim the file holds the words.
    After any other connective the miss is still printed, as an advisory,
    because it may equally be drift.
    """
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", f"**Proposed wording.** {quotation}\n")

    assert _errors(root) == []
    assert any(f'quotes docs/MODEL.md as "{PROPOSAL}"' in a for a in _advisories(root))


def test_a_proposal_for_a_document_not_yet_written_is_an_advisory(tmp_path: Path) -> None:
    """A missing file takes the connective's severity too, as a missing passage does."""
    root = _repo(tmp_path)
    _item(root, "PL-0000-demo", f'**Proposed.** `docs/NEW.md`: "{PROPOSAL}"\n')

    assert not any("docs/NEW.md" in e for e in _errors(root))
    assert any("quotes docs/NEW.md, which does not exist" in a for a in _advisories(root))


def test_broken_relative_link_is_an_error(tmp_path: Path) -> None:
    readme = "# Demo\n\nSee [the model](docs/GONE.md).\n"
    root = _repo(tmp_path, readme=readme)
    assert any("links to docs/GONE.md" in e for e in _errors(root))


def test_working_link_and_external_url_are_left_alone(tmp_path: Path) -> None:
    readme = "# Demo\n\nSee [the model](docs/MODEL.md) and [uv](https://example.invalid/).\n"
    assert not any("links to" in e for e in _errors(_repo(tmp_path, readme=readme)))


def test_link_anchor_must_name_a_heading(tmp_path: Path) -> None:
    readme = (
        "# Demo\n\nSee [limits](docs/MODEL.md#known-limitations) and [x](docs/MODEL.md#gone).\n"
    )
    errors = _errors(_repo(tmp_path, readme=readme))
    assert any("#gone" in e for e in errors)
    assert not any("#known-limitations" in e for e in errors)


def test_a_link_anchor_naming_a_bold_marker_is_an_error(tmp_path: Path) -> None:
    """GitHub anchors a heading and nothing else (`PL-T1X0`).

    A `**Bold.**` marker answers a `§` citation, which
    `test_a_bold_marker_is_a_citable_section_title` holds, but a link naming
    one opens the page at its top, so its anchor is reported.
    """
    model = MODEL + "\n**What the model omits.** Everything else.\n"
    readme = "# Demo\n\nSee [what it omits](docs/MODEL.md#what-the-model-omits).\n"
    assert _link_errors(tmp_path, readme, model) == [
        "README.md:3: links to docs/MODEL.md#what-the-model-omits, but docs/MODEL.md has no "
        "such heading"
    ]


def test_a_link_anchor_is_read_as_github_slugs_its_heading(tmp_path: Path) -> None:
    """Each anchor is the one github-slugger gives the heading's rendered text (`PL-9XP0`).

    The check slugged the raw Markdown and kept only `[a-z0-9-]`, so it
    refused `#make_targets` and `#notes-1`, which GitHub opens, and passed
    `#maketargets`, which GitHub gives no heading.
    """
    model = MODEL + (
        "\n## make_targets\n\n## Notes\n\n## Notes\n\n## `make check`\n\n"
        "## [Linked](https://example.invalid/) *em*\n\n> ## Quoted\n\n## Café\n"
    )
    good = ["make_targets", "notes-1", "make-check", "linked-em", "quoted", "café", "caf%C3%A9"]
    links = " ".join(f"[{at}](docs/MODEL.md#{at})" for at in [*good, "maketargets", "notes-2"])

    assert _link_errors(tmp_path, f"# Demo\n\nSee {links}.\n", model) == [
        f"README.md:3: links to docs/MODEL.md#{at}, but docs/MODEL.md has no such heading"
        for at in ("maketargets", "notes-2")
    ]
    assert doc_check._github_slugs(["a", "a", "a-1", "a"]) == ["a", "a-1", "a-1-1", "a-2"]


# --- citations of a path .gitignore covers ----------------------------------


def _ignoring(root: Path, rules: str) -> Path:
    """`root` as a real checkout whose `.gitignore` holds `rules`.

    Real git run from `PATH`, like `_git_init` below and for the same reason:
    what is under test is how the checker reads git's answer, so a stub would
    test the stub. No commit is made - `git check-ignore --no-index` reads the
    rules alone, which is also what makes the exemption answerable in a bare
    checkout.
    """
    (root / ".gitignore").write_text(rules, encoding="utf-8")
    subprocess.run(("git", "init", "-q"), cwd=root, check=True, capture_output=True)
    return root


def test_a_cited_path_gitignore_covers_is_not_required_to_exist(tmp_path: Path) -> None:
    """`docs/worker.md` names `out/` precisely because nothing tracks it.

    The repository has a category the checker could not express before
    `PL-MXSL`: a path that is *meant* to be absent, named in documentation on
    purpose. Writing it without its trailing slash was the only way to comply,
    which is a rule no reader of either file could discover.
    """
    readme = "# Demo\n\nGenerated files go in `out/`.\n"
    root = _ignoring(_repo(tmp_path, readme=readme), "/out/\n")

    assert not any("cites `out/`" in e for e in _errors(root))


def test_the_verdict_is_the_same_whether_the_ignored_directory_is_there_or_not(
    tmp_path: Path,
) -> None:
    """The defect was a verdict that depended on the working tree.

    `make check` passed wherever a session had just rendered a screenshot into
    `out/` and CI failed on identical content - one tree giving two answers,
    rather than a missing feature. A path git will never carry is one the
    working tree can only answer wrongly about in one of the two places.
    """
    readme = "# Demo\n\nGenerated files go in `out/`.\n"
    root = _ignoring(_repo(tmp_path, readme=readme), "/out/\n")

    absent = _errors(root)
    (root / "out").mkdir()
    (root / "out" / "dashboard.png").write_text("", encoding="utf-8")

    assert _errors(root) == absent


def test_a_path_that_is_neither_ignored_nor_present_still_errors(tmp_path: Path) -> None:
    """The exemption is the whole of the hole it opens, and no wider."""
    readme = "# Demo\n\nGenerated files go in `nosuch/`.\n"
    root = _ignoring(_repo(tmp_path, readme=readme), "/out/\n")

    assert any("cites `nosuch/`" in e for e in _errors(root))


def test_a_file_an_ignore_rule_re_admits_is_not_exempt(tmp_path: Path) -> None:
    """Why git answers this question and a reader of `.gitignore` does not.

    `.vscode/*` excludes the directory's contents and `!.vscode/settings.json`
    re-admits the tracked project settings, so that file is *not* covered and a
    citation of it must still resolve. Parsing the anchored directory rules
    alone - the narrower form the item weighed - would call it exempt and stop
    checking a tracked file.
    """
    readme = "# Demo\n\nEditor settings live in `.vscode/settings.json`.\n"
    root = _ignoring(_repo(tmp_path, readme=readme), ".vscode/*\n!.vscode/settings.json\n")

    assert any("cites `.vscode/settings.json`" in e for e in _errors(root))


def test_a_braced_citation_is_exempt_only_when_every_expansion_is_covered(tmp_path: Path) -> None:
    """Half an exemption is none: `_resolves` takes any expansion, this takes all."""
    readme = "# Demo\n\nOutput goes to `{out,build}/report.txt` and `{out,dist}/log.txt`.\n"
    root = _ignoring(_repo(tmp_path, readme=readme), "/out/\n/dist/\n")

    errors = _errors(root)

    assert any("cites `{out,build}/report.txt`" in e for e in errors)
    assert not any("cites `{out,dist}/log.txt`" in e for e in errors)


def test_a_token_outside_the_repository_is_reported_rather_than_exempted(tmp_path: Path) -> None:
    """Fails closed - and this is the token shape that rules out the batch form.

    `git check-ignore` exits 128 on a path outside the repository, and
    `--stdin` aborts the whole run on the first one: measured over this store's
    own citations it died on `fatal: //: '//' is outside repository` after 49
    answers of 1,549. Per token it costs one citation's exemption and nothing
    else.
    """
    readme = "# Demo\n\nSee `../elsewhere/`.\n"
    root = _ignoring(_repo(tmp_path, readme=readme), "/out/\n")

    assert any("cites `../elsewhere/`" in e for e in _errors(root))


def test_no_git_on_path_reports_the_citation_rather_than_exempting_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every way git can decline is read as *not* covered.

    The exemption is granted only on a positive answer, so a checkout that
    cannot run git is held to exactly the rule it was held to before.
    """
    readme = "# Demo\n\nGenerated files go in `out/`.\n"
    root = _ignoring(_repo(tmp_path, readme=readme), "/out/\n")
    assert not any("cites `out/`" in e for e in _errors(root))

    monkeypatch.setenv("PATH", "")

    assert any("cites `out/`" in e for e in _errors(root))


# --- modes ------------------------------------------------------------------


def _git_init(root: Path) -> None:
    for command in (
        ("init", "-q"),
        ("config", "user.email", "test@example.invalid"),
        ("config", "user.name", "Test"),
        ("add", "-A"),
        ("commit", "-qm", "initial"),
    ):
        # A real git checkout, built by running real git from `PATH`: what is
        # under test is how doc_check reads one, so a stub would test the stub.
        subprocess.run(("git", *command), cwd=root, check=True, capture_output=True)


def test_check_mode_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _repo(tmp_path)
    assert doc_check.main(["check", "--root", str(root)]) == 0
    assert "all resolve" in capsys.readouterr().out

    broken = _repo(tmp_path / "broken", readme=README.replace("`core/thing.py`", "`core/x.py`"))
    assert doc_check.main(["check", "--root", str(broken)]) == 1
    assert "cites `core/x.py`" in capsys.readouterr().out


def test_candidates_mode_names_the_docs_that_mention_a_change(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _git_init(root)

    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text("def advance_thing() -> None:\n    return None\n", encoding="utf-8")

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    output = capsys.readouterr().out
    assert "core/thing.py" in output
    assert "README.md:3" in output


def test_candidates_mode_reports_a_removed_heading_not_a_filename(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A changed doc breaks cross-references to headings it dropped."""
    root = _repo(tmp_path)
    _git_init(root)

    model = root / "docs" / "MODEL.md"
    model.write_text(
        model.read_text(encoding="utf-8").replace("## Known limitations", "## Caveats"),
        encoding="utf-8",
    )

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    output = capsys.readouterr().out
    assert "Known limitations" in output
    assert "README.md:4" in output
    # The document that changed is not searched for its own name; every other
    # file linking to `docs/MODEL.md` is not evidence of drift.
    assert "MODEL.md  (MODEL.md)" not in output


def test_candidates_find_a_title_cited_across_a_line_wrap(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A removed heading cited across a soft break is still a candidate (`PL-R417`).

    The sweep matched a term against one physical line at a time, so a title
    the prose wrapped lay on no line: 448 of the 2,180 `§ "..."` citations in
    the tracked Markdown were wrapped on 2026-10-04, and the sweep left them
    out or printed that nothing mentioned the term.
    """
    readme = README.replace('See § "Known limitations"', 'See § "Known\nlimitations"')
    root = _repo(tmp_path, readme=readme)
    _git_init(root)

    model = root / "docs" / "MODEL.md"
    model.write_text(
        model.read_text(encoding="utf-8").replace("## Known limitations", "## Caveats"),
        encoding="utf-8",
    )

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    output = capsys.readouterr().out
    assert "README.md:4  (Known limitations)" in output
    assert "Nothing in the documentation mentions" not in output


def test_candidate_line_is_labelled_with_the_most_specific_term(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A line kept once has to be labeled by one of the terms that found it.

    Keeping whichever arrived first labeled it by the sort order: a changed
    `thing.py` contributes both `thing` and `thing.py`, `thing` sorts first,
    and a line plainly about the module printed as `(thing)` (`PL-Z0G0`).
    """
    readme = README + "\nThe `thing.py` module is where that lives.\n"
    root = _repo(tmp_path, readme=readme)
    _git_init(root)

    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text("def advance_thing() -> None:\n    return None\n", encoding="utf-8")

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    labelled = [
        line for line in capsys.readouterr().out.splitlines() if "README.md" in line and "(" in line
    ]

    assert labelled, "the line naming `thing.py` should be a candidate"
    assert any("(thing.py)" in line for line in labelled)
    assert not any(line.endswith("(thing)") for line in labelled)


def test_candidates_mode_is_quiet_when_nothing_changed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _git_init(root)
    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    assert "nothing to sweep" in capsys.readouterr().out


def test_candidates_mode_says_it_could_not_read_the_diff(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A diff git would not produce is not an empty one (`PL-9RFP`).

    `_git` answered a failure with an empty list, and every caller reads that
    as nothing changed. A base that did not resolve, or a checkout that is not
    a repository at all, printed "nothing to sweep", and the close-out sweep
    was skipped over a diff nobody had read. The test above this one pinned
    that answer for a checkout with no repository in it, until it was given
    one.
    """
    root = _repo(tmp_path)
    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 1
    outside = capsys.readouterr().out
    assert "Cannot sweep" in outside
    assert "nothing to sweep" not in outside

    _git_init(root)
    assert doc_check.main(["candidates", "--root", str(root), "--base", "no-such-base-ref"]) == 1
    unresolved = capsys.readouterr().out
    assert "no-such-base-ref" in unresolved
    assert "nothing to sweep" not in unresolved


def test_candidates_ignores_what_the_base_gained_after_the_fork(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A base that moved on after the fork adds nothing to the list (`PL-X229`).

    The sweep diffed the base's own tree against the working tree. So a run
    with `--base origin/main` after `main` had gained two merges listed their
    files as this branch's: 11 files and 184 lines, where the branch had
    changed one file, named on 13 lines. Here the base gains a data-file change
    and a function in the module this branch also edits. The second pins the
    per-file patch, which read the base's function as one this branch removed.
    """
    readme = README + "\nThe `gained_on_base` helper came later.\n"
    root = _repo(tmp_path, readme=readme)
    _git_init(root)
    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    data = root / "src" / "anesthesia_sim" / "data" / "agents" / "demo.json"

    def git(*args: str) -> None:
        subprocess.run(("git", *args), cwd=root, check=True, capture_output=True)

    git("checkout", "-qb", "base")
    module.write_text("def gained_on_base() -> None:\n    return None\n", encoding="utf-8")
    data.write_text(json.dumps({**DATA, "display_name": "Revised"}, indent=4), encoding="utf-8")
    git("commit", "-qam", "the base moves on after the fork")
    git("checkout", "-q", "-")
    module.write_text("def advance_thing() -> None:\n    return None\n", encoding="utf-8")
    git("commit", "-qam", "this branch's own change")

    assert doc_check.main(["candidates", "--root", str(root), "--base", "base"]) == 0
    output = capsys.readouterr().out
    assert "README.md:3  (thing.py)" in output
    assert "gained_on_base" not in output
    assert "demo.json" not in output

    # The default base is HEAD, whose merge base with HEAD is itself, so only
    # what is not yet committed is read, as before.
    assert doc_check.main(["candidates", "--root", str(root)]) == 0
    assert "No changes against HEAD; nothing to sweep." in capsys.readouterr().out


def test_candidates_says_when_the_base_shares_no_history_with_head(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """With no merge base, the diff is from the base's own tree, and the output says so."""
    root = _repo(tmp_path)
    _git_init(root)
    branch = subprocess.run(
        ("git", "symbolic-ref", "--short", "HEAD"),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    for command in (
        ("checkout", "-q", "--orphan", "unrelated"),
        ("commit", "-qm", "a root commit of its own"),
        ("checkout", "-q", branch),
    ):
        subprocess.run(("git", *command), cwd=root, check=True, capture_output=True)
    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text("def advance_thing() -> None:\n    return None\n", encoding="utf-8")

    assert doc_check.main(["candidates", "--root", str(root), "--base", "unrelated"]) == 0
    output = capsys.readouterr().out
    assert "against unrelated's own tree, since it shares no history with HEAD:" in output
    assert "README.md:3  (thing.py)" in output


# --- which terms enter the candidate search, and how they are matched -------
#
# `candidates` is judged by the ratio, not by recall alone: a list that is
# mostly prose trains a session to skim it, and the genuine lines get skimmed
# with them. So each rule below has a test that the noise is gone and a test
# that the signal survived it.

# Line 6 uses two identifier names in their English sense; line 7 names one of
# them as code. Only line 7 is a candidate.
PROSE_README = README + (
    "\nThe run does not settle until the compartments determine equilibrium.\n"
    "The `settle` helper is what decides that.\n"
)


def test_candidates_does_not_report_an_identifier_used_as_ordinary_prose(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One function named `settle` returned 30 lines of unrelated prose."""
    root = _repo(tmp_path, readme=PROSE_README)
    _git_init(root)

    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text(
        "def settle() -> None:\n    return None\n\n\ndef mine() -> None:\n    return None\n",
        encoding="utf-8",
    )

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    output = capsys.readouterr().out
    # The sentence using "settle" as a verb, and "determine" as a word that
    # merely contains `mine`, are both left out.
    assert "README.md:6" not in output
    # ...and the tool says which terms it narrowed, so a reader who suspects a
    # miss knows the word to grep for rather than distrusting the whole list.
    assert "searched only where a line marks it as code" in output
    assert "mine" in output


def test_candidates_reports_a_common_word_identifier_where_a_line_marks_it_as_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The half that must survive the fix: a renamed symbol named in prose."""
    root = _repo(tmp_path, readme=PROSE_README)
    _git_init(root)

    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text("def settle() -> None:\n    return None\n", encoding="utf-8")

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    assert "README.md:7" in capsys.readouterr().out


def test_candidates_reports_a_distinctive_identifier_without_backticks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`snake_case` cannot be written by accident, so it needs no marking."""
    readme = README + "\nThe settle_run helper decides when a run has finished.\n"
    root = _repo(tmp_path, readme=readme)
    _git_init(root)

    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text("def settle_run() -> None:\n    return None\n", encoding="utf-8")

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    output = capsys.readouterr().out
    assert "README.md:6  (settle_run)" in output
    # `thing`, the changed file's stem, is the only term narrowed to code
    # context; the snake_case name was matched as a bare word.
    assert "as code: thing." in output


def test_a_term_is_code_only_inside_a_span_docket_reads() -> None:
    """`PL-9L39`: a count of backticks read a double-backtick span inside out."""
    assert doc_check.mentions("token", "``a token``")
    assert not doc_check.mentions("token", "``a`b`` token")


def test_candidates_does_not_read_a_prose_line_beginning_class_as_a_definition(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A wrapped sentence is not a declaration, however it happens to start."""
    root = _repo(tmp_path, readme=README + "\nWhat the table describes is the stored value.\n")
    note = root / "docs" / "items" / "PL-0001-a-note.md"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("A note.\n", encoding="utf-8")
    _git_init(root)

    note.write_text(
        "The item's safety\nclass describes the deliverable, not the subject.\n", encoding="utf-8"
    )

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    # `describes` never became a term, so it is neither a hit nor a narrowing.
    assert "describes" not in capsys.readouterr().out


def test_candidates_takes_a_json_key_only_from_a_json_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A `"key":` line in a changed markdown file is somebody's example."""
    root = _repo(tmp_path)
    note = root / "docs" / "items" / "PL-0002-a-note.md"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("A note.\n", encoding="utf-8")
    _git_init(root)

    note.write_text(
        '```json\n{\n    "tissue_gas_partition_coefficients": {"fat": 3.0}\n}\n```\n',
        encoding="utf-8",
    )
    data = root / "src" / "anesthesia_sim" / "data" / "agents" / "demo.json"
    data.write_text(
        json.dumps({**DATA, "blood_gas_partition_coefficient": 0.6}, indent=4), encoding="utf-8"
    )

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    output = capsys.readouterr().out
    # The key the data file declares is a term; the same shape quoted in the
    # note is not, so only the data file draws the provenance row.
    assert "(blood_gas_partition_coefficient)" in output
    assert "tissue_gas_partition_coefficients" not in output


def test_candidates_summarizes_a_term_too_common_to_be_a_shortlist(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Eighty lines of `docket check` for one settings key is not a shortlist."""
    roadmap = ROADMAP + "".join(f"- `check` again, line {n}.\n" for n in range(12))
    root = _repo(tmp_path, roadmap=roadmap)
    _git_init(root)

    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text("def check() -> None:\n    return None\n", encoding="utf-8")

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    output = capsys.readouterr().out
    assert "(check) matches 12 lines marked as code" in output
    assert "ROADMAP.md:" not in output


# --- release train ----------------------------------------------------------


def test_timeline_parses_every_row_of_the_fixture(tmp_path: Path) -> None:
    steps, problems = doc_check.parse_timeline(ROADMAP)
    assert problems == []
    assert [step.kind for step in steps] == [
        "milestone",
        "patch-track",
        "milestone",
        "gate",
        "milestone",
        "marker",
    ]
    assert [step.version for step in steps if step.kind == "milestone"] == [
        (0, 3, 0),
        (0, 4, 0),
        (0, 5, 0),
    ]


def test_a_gate_row_carries_no_version(tmp_path: Path) -> None:
    """Gates deliberately have no version; reading one as a milestone would
    invent a release that never ships."""
    steps, _ = doc_check.parse_timeline(ROADMAP)
    gate = next(step for step in steps if step.kind == "gate")
    assert gate.version is None
    assert gate.name == "1"


def test_a_patch_track_row_is_not_read_as_a_milestone(tmp_path: Path) -> None:
    """`v0.3.x` is a placeholder for patches, not a release to plan against."""
    steps, _ = doc_check.parse_timeline(ROADMAP)
    track = next(step for step in steps if step.kind == "patch-track")
    assert track.version == (0, 3, -1)
    assert track.ordinal is None


def test_a_step_that_is_not_bold_is_an_error(tmp_path: Path) -> None:
    roadmap = ROADMAP.replace("**Gate 1**", "Gate 1")
    assert any("is not bold" in e for e in _errors(_repo(tmp_path, roadmap=roadmap)))


def test_a_hyphen_typed_for_the_em_dash_is_an_error(tmp_path: Path) -> None:
    """The separator is spelled out so this fails rather than passing as a
    marker whose name happens to start with a version."""
    roadmap = ROADMAP.replace("v0.4.0 \u2014 the teachable", "v0.4.0 - the teachable")
    assert any("opens like a version" in e for e in _errors(_repo(tmp_path, roadmap=roadmap)))


def test_a_truncated_version_is_an_error(tmp_path: Path) -> None:
    roadmap = ROADMAP.replace("v0.4.0 \u2014", "v0.4 \u2014")
    assert any("opens like a version" in e for e in _errors(_repo(tmp_path, roadmap=roadmap)))


def test_milestones_out_of_order_are_an_error(tmp_path: Path) -> None:
    roadmap = ROADMAP.replace("v0.5.0 \u2014 the case", "v0.2.0 \u2014 the case")
    errors = _errors(_repo(tmp_path, roadmap=roadmap))
    assert any("is not later than the milestone above it" in e for e in errors)


def test_a_patch_track_under_the_wrong_milestone_is_an_error(tmp_path: Path) -> None:
    roadmap = ROADMAP.replace("v0.3.x \u2014", "v0.9.x \u2014")
    errors = _errors(_repo(tmp_path, roadmap=roadmap))
    assert any("does not belong to v0.3" in e for e in errors)


def test_step_numbers_out_of_order_are_an_error(tmp_path: Path) -> None:
    roadmap = ROADMAP.replace("| 4 | **v0.5.0", "| 2 | **v0.5.0")
    assert any("does not follow" in e for e in _errors(_repo(tmp_path, roadmap=roadmap)))


def test_gates_out_of_order_are_an_error(tmp_path: Path) -> None:
    roadmap = ROADMAP.replace("**Gate 1**", "**Gate 3**").replace(
        "| \u2014 | **MVP complete** | Run, branch, compare. | \u2014 |",
        "| 5 | **Gate 2** | Frozen later. | \u2014 |",
    )
    errors = _errors(_repo(tmp_path, roadmap=roadmap))
    assert any("Gate 2 does not follow Gate 3" in e for e in errors)


def test_an_unnumbered_marker_is_accepted(tmp_path: Path) -> None:
    """ "MVP complete" is a boundary on the timeline, not a step, and must not
    have to invent a version or a number to sit there."""
    assert not any("MVP complete" in e for e in _errors(_repo(tmp_path)))


def _line_holding(text: str, fragment: str) -> int:
    """The 1-based number of the first line of `text` that holds `fragment`."""
    return next(n for n, line in enumerate(text.splitlines(), 1) if fragment in line)


def test_a_timeline_row_that_says_not_yet_is_an_error(tmp_path: Path) -> None:
    """`PL-0B22`: a row said "Not yet scoped or sized." five days after its
    inventory had sized it, because the inventory's brief never named the row."""
    roadmap = ROADMAP.replace("The intended order.", "Not yet scoped or sized.")
    errors = _errors(_repo(tmp_path, roadmap=roadmap))
    line = _line_holding(roadmap, "Not yet scoped or sized.")
    assert any(e.startswith(f'ROADMAP.md:{line}: "Not yet" under') for e in errors)


def test_a_not_yet_wrapped_across_lines_under_the_timeline_is_an_error(tmp_path: Path) -> None:
    """Prose wraps between any two words, so a line-by-line search would miss
    the paragraphs under the table that say which rows are scoped."""
    paragraph = "Row 4 is the intended order and is not\nyet scoped.\n\n"
    roadmap = ROADMAP.replace("## Planned milestones", paragraph + "## Planned milestones")
    errors = _errors(_repo(tmp_path, roadmap=roadmap))
    line = _line_holding(roadmap, "Row 4 is the intended order")
    assert any(e.startswith(f'ROADMAP.md:{line}: "not yet" under') for e in errors)


def test_a_not_yet_outside_the_timeline_is_not_read(tmp_path: Path) -> None:
    """The rolling-wave section defines what a row not yet scoped carries, and
    that definition stays true however the rows move."""
    roadmap = ROADMAP.replace("Nothing yet.", "A row not yet scoped carries no size.")
    errors = _errors(_repo(tmp_path, roadmap=roadmap))
    assert not any('under § "The timeline"' in e for e in errors)


def test_a_timeline_that_has_vanished_is_an_error(tmp_path: Path) -> None:
    """A renamed or reformatted heading would otherwise disable the check
    silently, which is the drift this tool exists to catch."""
    roadmap = ROADMAP.replace("### The timeline", "### The schedule")
    errors = _errors(_repo(tmp_path, roadmap=roadmap))
    assert any("no timeline table found" in e for e in errors)


def test_a_timeline_of_gates_alone_is_an_error(tmp_path: Path) -> None:
    """A plan of gates with nothing to gate is not a plan, and would leave
    `docket wave` with no version to report the project's position against."""
    roadmap = """# Roadmap

## The plan

### The timeline

| # | Step | What it is | Size |
| --- | --- | --- | --- |
| 1 | **Gate 1** | Frozen at some point. | \u2014 |
| 2 | **Gate 2** | Frozen later. | \u2014 |
"""
    assert any("names no milestone version" in e for e in _errors(_repo(tmp_path, roadmap=roadmap)))


def test_a_table_further_down_the_file_is_not_mistaken_for_the_timeline(tmp_path: Path) -> None:
    """The search stops at the next heading, so an unrelated table below it
    cannot smuggle rows into the plan."""
    roadmap = (
        ROADMAP
        + """
## Some other section

| # | Step |
| --- | --- |
| 1 | not a step at all |
"""
    )
    steps, problems = doc_check.parse_timeline(roadmap)
    assert problems == []
    assert len(steps) == 6


def test_a_roadmap_agreeing_with_the_version_file_is_quiet(tmp_path: Path) -> None:
    assert _errors(_versioned(tmp_path)) == []


def test_a_release_that_bumped_only_the_version_file_is_an_error(tmp_path: Path) -> None:
    """The drift itself: v0.2.6 shipped and the roadmap still names v0.2.5 current."""
    errors = _errors(_versioned(tmp_path, version="0.2.6"))

    assert any("pyproject.toml holds 0.2.6" in message for message in errors)


def test_a_second_row_for_the_same_version_is_an_error(tmp_path: Path) -> None:
    """The table reached two v0.2.3 rows once; nothing noticed."""
    roadmap = VERSIONED_ROADMAP.replace(
        "| v0.3.0 | Planned / scoped | Not out yet. |",
        "| v0.2.4 | Completed | The one before, again. |",
    )
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any("already has a row" in message for message in errors)


def test_two_rows_marked_current_baseline_is_an_error(tmp_path: Path) -> None:
    roadmap = VERSIONED_ROADMAP.replace(
        "| v0.2.4 | Completed | The one before. |",
        "| v0.2.4 | Completed / current baseline | The one before. |",
    )
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any("marked" in message and "current" in message for message in errors)


def test_no_row_marked_current_baseline_is_an_error(tmp_path: Path) -> None:
    roadmap = VERSIONED_ROADMAP.replace(" / current baseline", "")
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any("0 rows are marked" in message for message in errors)


def test_a_baseline_heading_naming_another_version_is_an_error(tmp_path: Path) -> None:
    """A heading and a table row disagreeing is how the file read for two releases."""
    roadmap = VERSIONED_ROADMAP.replace(
        "## Current baseline: v0.2.5", "## Current baseline: v0.2.4"
    )
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any("baseline heading names v0.2.4" in message for message in errors)


def test_a_missing_baseline_heading_is_an_error(tmp_path: Path) -> None:
    roadmap = VERSIONED_ROADMAP.replace("## Current baseline: v0.2.5", "## Where we are")
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any("Current baseline" in message and "heading" in message for message in errors)


def test_a_pyproject_that_is_not_toml_is_reported_not_raised(tmp_path: Path) -> None:
    """Each check reading the version says it could not, and the run goes on (`PL-5M36`).

    `version_in` raises `TOMLDecodeError` for a file that is not TOML, and
    raised out of the baseline and tag checks it ended the whole run.
    """
    root = _tagged(tmp_path, "v0.2.4", "v0.2.5")
    (root / "pyproject.toml").write_text("not = = toml\n", encoding="utf-8")

    report = doc_check.analyze(root)

    assert not any("pyproject.toml holds" in message for message in report.errors)
    unread = [message for message in report.declined if message.startswith("pyproject.toml:")]
    assert len(unread) == 2
    assert all("cannot be read as TOML" in message for message in unread)
    assert any("the current baseline row was not held" in message for message in unread)
    assert any("no release tag was held" in message for message in unread)


def test_a_version_table_that_has_vanished_is_an_error(tmp_path: Path) -> None:
    roadmap = VERSIONED_ROADMAP.replace("## Versioning decision", "## How we number things")
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any("no version table found" in message for message in errors)


def test_a_repository_with_no_version_file_is_left_alone(tmp_path: Path) -> None:
    """The checker runs in projects that do not version; it is not their business."""
    assert _errors(_repo(tmp_path, roadmap=VERSIONED_ROADMAP)) == []


# --- make targets -----------------------------------------------------------

MAKEFILE = """.PHONY: check docket

check:
\tpytest

docket:
\tbin/docket check
"""


def _with_make(tmp_path: Path, *, makefile: str = MAKEFILE, mentions: str = "") -> Path:
    """A repository whose README names make commands the Makefile must honor."""
    root = _repo(tmp_path, readme=README + mentions)
    (root / "Makefile").write_text(makefile, encoding="utf-8")
    return root


def test_a_documented_target_that_runs_is_quiet(tmp_path: Path) -> None:
    assert _errors(_with_make(tmp_path, mentions="\nRun `make docket` before committing.\n")) == []


def test_a_documented_target_with_no_recipe_is_an_error(tmp_path: Path) -> None:
    """The PL-ZRFC failure: declared `.PHONY`, never given a recipe, exits 0."""
    makefile = MAKEFILE.replace(
        "docket:\n\tbin/docket check\n", "punch-list:\n\tbin/docket check\n"
    )
    errors = _errors(_with_make(tmp_path, makefile=makefile, mentions="\n`make docket` first.\n"))

    assert any("make docket" in message and "no recipe" in message for message in errors)


def test_a_documented_target_the_makefile_never_names_is_an_error(tmp_path: Path) -> None:
    errors = _errors(_with_make(tmp_path, mentions="\nRun `make lint` first.\n"))

    assert any("make lint" in message and "does not define" in message for message in errors)


def test_a_target_named_in_a_fenced_block_is_read(tmp_path: Path) -> None:
    errors = _errors(_with_make(tmp_path, mentions="\n```bash\nmake lint\n```\n"))

    assert any("make lint" in message for message in errors)


def test_a_target_named_in_a_span_wrapped_across_a_line_is_read(tmp_path: Path) -> None:
    """`PL-9L39`: the span is docket's reading of one, which a line break does not end."""
    errors = _errors(_with_make(tmp_path, mentions="\nRun `make\nlint` first.\n"))

    assert any("make lint" in message for message in errors)


def test_a_fenced_shell_comment_saying_make_sure_names_no_target(tmp_path: Path) -> None:
    """A fenced line names a target only where `make` is its first word.

    Read anywhere on the line, `make sure` in a shell comment failed as a
    target the Makefile lacks, and the only repair was to reword a correct
    sample (`PL-L8VP`). A line opening on `make` is still read, which
    `test_a_target_named_in_a_fenced_block_is_read` holds.
    """
    block = "```\n# make sure the virtualenv exists first\nuv sync --locked --dev\n```"

    assert _errors(_with_make(tmp_path, mentions=f"\n{block}\n")) == []


def test_make_error_output_in_a_fence_names_no_target(tmp_path: Path) -> None:
    """Pasted output is not a command: `No rule to make target` names no target `target`."""
    block = "```\n$ make chek\nmake: *** No rule to make target 'chek'.  Stop.\n```"

    assert _errors(_with_make(tmp_path, mentions=f"\n{block}\n")) == []


def test_prose_that_says_make_sure_names_no_target(tmp_path: Path) -> None:
    """Only code is read: English uses the word for something else entirely."""
    assert _errors(_with_make(tmp_path, mentions="\nPlease make sure the tests pass.\n")) == []


def test_a_repository_with_no_makefile_is_left_alone(tmp_path: Path) -> None:
    assert _errors(_repo(tmp_path, readme=README + "\nRun `make lint`.\n")) == []


# A rule line read as `eval` in GNU make 4.3's `src/read.c` reads one, through
# `_make_rule` (`PL-HR4V`). Each Makefile here was run through make 4.3 on
# 2026-10-06, which read the targets, prerequisites and recipes asserted.


def test_a_rule_line_comment_declares_no_target_or_prerequisite() -> None:
    """A `#` on a rule line opens a comment, whose words are neither names nor prerequisites."""
    declared, _ = doc_check.make_targets(".PHONY: check # the gate\ncheck:\n\ttrue\n")
    _, prerequisites = doc_check._target_recipes("check: lint # and test\n\ttrue\nlint:\n\ttrue\n")

    assert declared == {"check"}
    assert prerequisites["check"] == ["lint"]


def test_a_target_specific_variable_declares_no_target(tmp_path: Path) -> None:
    """`a: X = 1` sets a variable for `a` and gives it no rule: `make a` answers "No rule"."""
    root = _with_make(tmp_path, makefile="a: X = 1\n", mentions="\nRun `make a`.\n")

    assert doc_check.make_targets("a: X = 1\n") == (frozenset(), frozenset())
    assert doc_check._target_recipes("a: X = 1\n") == ({}, {})
    assert _errors(root) == ["README.md:6 names `make a`, which the Makefile does not define"]


def test_a_double_colon_assignment_declares_no_target() -> None:
    """`a ::= 1` is the POSIX spelling of `:=`, an assignment, though a second colon follows `a`."""
    assert doc_check.make_targets("a ::= 1\n") == (frozenset(), frozenset())
    assert doc_check._target_recipes("a ::= 1\n") == ({}, {})


@pytest.mark.parametrize("targets", ["fix lint:", "fix lint &:"])
def test_every_target_a_rule_names_carries_its_recipe(targets: str, tmp_path: Path) -> None:
    """Each name before a rule's colon is a target, grouped by `&:` or not (`PL-HD96`).

    Make ran `make fix` and `make lint` alike, where a pattern wanting the colon
    straight after one name read the rule as naming no target, so a documented
    `make fix` was undefined and gate parity never saw the recipe.
    """
    makefile = f"{targets} sync\n\t@echo ran-$@\nsync:\n\t@echo sync\n"
    root = _with_make(tmp_path, makefile=makefile, mentions="\nRun `make fix`.\n")

    assert doc_check.make_targets(makefile) == ({"fix", "lint", "sync"},) * 2
    assert doc_check._target_recipes(makefile) == (
        {"fix": ["echo ran-$@"], "lint": ["echo ran-$@"], "sync": ["echo sync"]},
        {"fix": ["sync"], "lint": ["sync"], "sync": []},
    )
    assert _errors(root) == []


@pytest.mark.parametrize(
    ("makefile", "expected"),
    [
        ("all: x | y\n\t@echo all\n", ["x", "y"]),
        ("all: x|y\n\t@echo all\n", ["x", "y"]),
        ("all:: x\n\t@echo all\n", ["x"]),
        ("all: x\nall: y\n\t@echo all\n", ["x", "y"]),
        ("all p: %: %.c\n\t@echo $@\n", ["%.c"]),
    ],
)
def test_a_rule_lines_prerequisites_are_read_as_make_reads_them(
    makefile: str, expected: list[str]
) -> None:
    """Order-only prerequisites after a `|`, a double-colon rule's, every rule line's, and a
    static pattern rule's after its target pattern: make runs each ahead of the recipe.

    Which order make runs them in is not read: across two rule lines, make 4.3
    ran the recipe-carrying rule's `y` ahead of `x`.
    """
    _, prerequisites = doc_check._target_recipes(makefile)

    assert sorted(prerequisites["all"]) == expected


@pytest.mark.parametrize(
    "line", ["cd sub && make nosuch", "true; make nosuch", "set -o pipefail; make nosuch | tail"]
)
def test_a_make_command_chained_after_another_in_a_fence_is_read(line: str, tmp_path: Path) -> None:
    """`make` heading any simple command on a fenced line names its target (`PL-GZXY`).

    Read from the line's first clause alone, a target named after another
    command - the `set -o pipefail;` form `docs/worker.md` teaches for the gate -
    was never held to the Makefile.
    """
    errors = _errors(_with_make(tmp_path, mentions=f"\n```bash\n{line}\n```\n"))

    assert errors == ["README.md:7 names `make nosuch`, which the Makefile does not define"]


def test_a_rule_with_an_inline_recipe_carries_a_recipe(tmp_path: Path) -> None:
    """A recipe after the rule line's `;` is its first recipe line (`PL-GZXY`).

    Make ran `@echo RECIPE-RAN` for `make inline`, where every reader took the
    target for one carrying no recipe and `_target_recipes` read `;`, `@echo`
    and `RECIPE-RAN` as prerequisites. `inline: ;`, the manual's spelling of a
    recipe that runs nothing, still carries none.
    """
    makefile = "inline: lint ; @echo RECIPE-RAN # kept\nlint:\n\t@echo lint\nempty: ;\n"
    root = _with_make(tmp_path, makefile=makefile, mentions="\nRun `make inline`.\n")

    assert doc_check.make_targets(makefile) == ({"inline", "lint", "empty"}, {"inline", "lint"})
    assert doc_check._target_recipes(makefile) == (
        {"inline": ["echo RECIPE-RAN # kept"], "lint": ["echo lint"], "empty": []},
        {"inline": ["lint"], "lint": [], "empty": []},
    )
    assert list(doc_check._recipe_commands(makefile)) == [
        ("echo RECIPE-RAN # kept", 1),
        ("echo lint", 3),
    ]
    assert _errors(root) == []


def test_an_inline_recipe_a_backslash_continues_is_spelled_as_make_hands_it_over() -> None:
    """The backslash and newline stay and the continuation's tab goes, as on a recipe line."""
    makefile = "all: x \\\n  y ; echo a \\\n\techo b\n"

    assert list(doc_check._recipe_commands(makefile)) == [("echo a \\\necho b", 1)]
    assert doc_check._target_recipes(makefile)[1] == {"all": ["x", "y"]}


@pytest.mark.parametrize("line", ["\t", "\t  ", "\t@", "\t@-+ "])
def test_a_tab_only_line_under_a_rule_is_no_recipe(line: str, tmp_path: Path) -> None:
    """A recipe line holding nothing past its tab, blanks and prefixes runs nothing (`PL-5M36`).

    GNU make 4.3 answered "Nothing to be done for 'check'" and exited 0 for
    each on 2026-10-12, where `make_targets` read the target as carrying a
    recipe and `_target_recipes` as carrying none, so a documented `make
    check` passed as one that runs.
    """
    makefile = f".PHONY: check\ncheck:\n{line}\n"
    root = _with_make(tmp_path, makefile=makefile, mentions="\nRun `make check`.\n")

    assert doc_check.make_targets(makefile) == (frozenset({"check"}), frozenset())
    assert doc_check._target_recipes(makefile)[0] == {".PHONY": [], "check": []}
    assert _errors(root) == [
        "README.md:6 names `make check`, which is declared but carries no recipe, so it "
        "exits 0 without running"
    ]


@pytest.mark.parametrize(
    "rule", ["a\\:b:", "a\\ b c:", "x: a\\#b", "x: a\\|b", "x: a\\;b ; @echo inline"]
)
def test_a_rule_line_escaping_what_a_name_ends_at_is_declined(rule: str, tmp_path: Path) -> None:
    """A backslash before a blank, `:`, `;`, `#` or `|` is make's to unquote (`PL-5M36`).

    GNU make 4.3 named `a:b`, `a b` and `c`, `a#b`, `a|b` and `a;b` for these on
    2026-10-12, where every reader here took the names as written, the
    backslash kept and `a\\ b` split in two. Each Makefile check says what it
    did not read instead.
    """
    makefile = f"{rule}\n\t@echo ran\n"
    root = _with_make(tmp_path, makefile=makefile, mentions="\nRun `make b`.\n")

    with pytest.raises(doc_check.UnreadStatement, match="make 4.3 unquotes in a name"):
        doc_check.make_targets(makefile)
    report = doc_check.analyze(root)
    assert report.errors == []
    assert any(
        message.startswith("Makefile:1: a backslash on this rule line")
        and "no documented `make` command was checked" in message
        for message in report.declined
    ), report.declined


def test_a_backslash_before_anything_else_in_a_name_is_kept_as_make_keeps_it() -> None:
    """`a\\x` names `a\\x` to make 4.3, and a target-specific variable names nothing.

    `x: a\\=b` is one to make and to `_make_rule` alike, and the backslash in
    `x: FLAGS = -I a\\ b` stays in the value make hands the recipe, so neither
    is declined.
    """
    assert doc_check.make_targets("a\\x:\n\t@echo ran\n") == (frozenset({"a\\x"}),) * 2
    assert doc_check.make_targets("x: a\\=b\n") == (frozenset(), frozenset())
    assert doc_check.make_targets("x: FLAGS = -I a\\ b\n") == (frozenset(), frozenset())


# --- release tags -----------------------------------------------------------

UNTAGGED_CLAIM = "\n\n**One version is untagged**: v0.2.4.\n"


def _commit_version_file(root: Path, text: str, subject: str) -> None:
    """Commit `pyproject.toml` holding `text`, even where that changes nothing."""
    (root / "pyproject.toml").write_text(text, encoding="utf-8")
    for command in (("add", "-A"), ("commit", "-qm", subject, "--allow-empty")):
        subprocess.run(("git", *command), cwd=root, check=True, capture_output=True)


def _tagged(
    tmp_path: Path,
    *names: str,
    roadmap: str = VERSIONED_ROADMAP,
    declaring: Mapping[str, str] | None = None,
) -> Path:
    """A versioned repository that is a git checkout holding the tags given.

    Each tag goes on a commit of its own whose `pyproject.toml` declares that
    tag's version, as a release cut leaves it, and the tree then returns to the
    version the roadmap names current. Stacking every tag on one commit was
    enough until a tag's own tree was read, and is now the finding itself
    (`PL-YKSD`). `declaring` gives a tag's commit another version instead.
    """
    root = _versioned(tmp_path, roadmap=roadmap)
    current = (root / "pyproject.toml").read_text(encoding="utf-8")
    _git_init(root)
    for name in names:
        version = (declaring or {}).get(name, name.removeprefix("v"))
        _commit_version_file(
            root, f'[project]\nname = "demo"\nversion = "{version}"\n', f"cut {name}"
        )
        # Real tags, made with real git - see `_git_init` above.
        subprocess.run(("git", "tag", name), cwd=root, check=True, capture_output=True)
    _commit_version_file(root, current, "the current baseline")
    return root


def _advisories(root: Path) -> list[str]:
    return doc_check.analyze(root).advisories


def _tag_names(root: Path) -> set[str]:
    listed = subprocess.run(
        ("git", "tag", "--list"), cwd=root, check=True, capture_output=True, text=True
    )
    return {name.strip() for name in listed.stdout.splitlines() if name.strip()}


def test_a_roadmap_whose_tags_match_the_repository_is_quiet(tmp_path: Path) -> None:
    root = _tagged(tmp_path, "v0.2.4", "v0.2.5")

    assert _errors(root) == []
    assert _advisories(root) == []


def test_a_completed_release_with_no_tag_is_an_error(tmp_path: Path) -> None:
    """PL-J3ZK's failure: a release whose span nothing can map back to a version.

    This is also what makes the baseline's silence below safe rather than a
    hole: the newest release is skipped, not forgiven. Once a newer one lands
    it becomes an ordinary completed row with no tag and is reported here -
    which is the moment the gap starts to matter, since `git describe
    --contains` only fails after history has moved past it.
    """
    errors = _errors(_tagged(tmp_path, "v0.2.5"))

    assert any("v0.2.4 is marked completed but git holds no tag" in message for message in errors)


def test_the_release_being_cut_is_silent(tmp_path: Path) -> None:
    """Not an error, and no longer an advisory either.

    Not an error because the tag lands on the merge commit, so the newest
    version has none yet, and failing it would turn `make check` red on every
    release branch - the failure PL-8HJ2 removed.

    Not an advisory because it could not tell a release that was never tagged
    from one tagged since this checkout last fetched, and it fired on a
    correctly tagged repository (PL-R7C0). A checkout holding tags for the
    older releases but not the newest is neither an empty tag set nor a
    shallow clone, so neither existing silence covered it.
    """
    root = _tagged(tmp_path, "v0.2.4")

    assert _errors(root) == []
    assert _advisories(root) == []


def test_a_tag_the_version_table_does_not_name_is_an_error(tmp_path: Path) -> None:
    """A release that shipped and never reached the table is invisible to the plan."""
    errors = _errors(_tagged(tmp_path, "v0.2.4", "v0.2.5", "v0.2.9"))

    assert any("git holds v0.2.9, but no row of the version table" in message for message in errors)


def test_a_stale_local_tag_names_its_own_remedy(tmp_path: Path) -> None:
    """PL-LT77: a tag withdrawn on origin, which every clone that fetched it keeps.

    `git fetch --tags` brings tags in and never takes one out, so the clone goes
    on holding a tag the repository no longer has, and this is the error such a
    tag reaches. It read as a fault in the repository until it named the other
    reading. Both halves of what it names are taken - the command that tells the
    two apart, then the repair - to show they are the whole of it.
    """
    origin = _tagged(tmp_path / "origin", "v0.2.4", "v0.2.5", "v0.2.9")
    subprocess.run(("git", "branch", "-M", "main"), cwd=origin, check=True, capture_output=True)
    clone = tmp_path / "clone"
    subprocess.run(
        ("git", "clone", "--quiet", origin.as_uri(), str(clone)), check=True, capture_output=True
    )
    subprocess.run(("git", "tag", "-d", "v0.2.9"), cwd=origin, check=True, capture_output=True)

    assert _errors(clone) == [
        "ROADMAP.md: git holds v0.2.9, but no row of the version table marks v0.2.9 completed; "
        "a release that shipped is one this table has to name - unless `git ls-remote --tags "
        "origin` no longer lists v0.2.9, when this clone is keeping a tag deleted on the remote "
        "and `git tag -d v0.2.9` is the repair"
    ]

    listed = subprocess.run(
        ("git", "ls-remote", "--tags", "origin"),
        cwd=clone,
        check=True,
        capture_output=True,
        text=True,
    )
    assert "refs/tags/v0.2.4" in listed.stdout, "the remote must still answer for its other tags"
    assert "refs/tags/v0.2.9" not in listed.stdout
    subprocess.run(("git", "tag", "-d", "v0.2.9"), cwd=clone, check=True, capture_output=True)

    assert _errors(clone) == []


# PL-HVLJ: a tag and the working tree move independently, so a checkout that
# fetched after a release merged holds its tag before it holds its row.

RELEASED_ROADMAP = VERSIONED_ROADMAP.replace(
    "| v0.2.5 | Completed / current baseline | The current one. |",
    "| v0.2.5 | Completed | The current one. |\n"
    "| v0.2.9 | Completed / current baseline | The newest. |",
).replace("## Current baseline: v0.2.5", "## Current baseline: v0.2.9")


def _clone_behind_a_release(
    tmp_path: Path, *, depth: int | None = None, merged: bool = True
) -> Path:
    """A clone that fetched v0.2.9's tag and never pulled the commit adding its row.

    The tag goes on the commit that adds the row, as a cut leaves it, so this is
    exactly the state `git fetch --tags` leaves on its own. `merged=False` cuts
    the same release on a branch `main` never takes, which no pull brings in.
    """
    origin = _tagged(tmp_path / "origin", "v0.2.4", "v0.2.5")
    subprocess.run(("git", "branch", "-M", "main"), cwd=origin, check=True, capture_output=True)
    clone = tmp_path / "clone"
    shallow = ("--depth", str(depth)) if depth else ()
    subprocess.run(
        ("git", "clone", "--quiet", *shallow, origin.as_uri(), str(clone)),
        check=True,
        capture_output=True,
    )
    if not merged:
        subprocess.run(
            ("git", "checkout", "-q", "-b", "unmerged"), cwd=origin, check=True, capture_output=True
        )
    (origin / "ROADMAP.md").write_text(RELEASED_ROADMAP, encoding="utf-8")
    _commit_version_file(origin, '[project]\nname = "demo"\nversion = "0.2.9"\n', "cut v0.2.9")
    for directory, command in (
        (origin, ("tag", "-a", "v0.2.9", "-m", "v0.2.9")),
        (clone, ("fetch", "--quiet", "--tags", "origin")),
    ):
        subprocess.run(("git", *command), cwd=directory, check=True, capture_output=True)
    return clone


def test_a_tag_ahead_of_the_working_tree_names_its_own_remedy(tmp_path: Path) -> None:
    """v0.4.35's instance: its tag and its row are one commit, fetched and not pulled.

    The table is right and the checkout is behind, so what it is told is the
    pull rather than an edit - and the pull is taken, to show it is the whole
    repair.
    """
    clone = _clone_behind_a_release(tmp_path)

    report = doc_check.analyze(clone)

    assert report.errors == []
    assert [line for line in report.declined if "v0.2.9" in line] == [
        "release tags: git holds v0.2.9, which origin/main has and this checkout's HEAD does "
        "not, so the working tree predates that release rather than leaving it out of "
        "ROADMAP.md; `git pull` brings it in on main, and `bin/docket branch` says how on any "
        "other branch"
    ]

    subprocess.run(
        ("git", "pull", "--quiet", "--ff-only"), cwd=clone, check=True, capture_output=True
    )
    pulled = doc_check.analyze(clone)

    assert pulled.errors == []
    assert pulled.declined == []


def test_a_tag_the_default_branch_does_not_hold_either_is_still_an_error(tmp_path: Path) -> None:
    """Behind means behind the default branch, so that branch has to hold the tag.

    A release tagged on a branch `main` never took is one no pull brings in, and
    the decline must not become an amnesty for it.
    """
    report = doc_check.analyze(_clone_behind_a_release(tmp_path, merged=False))

    assert any("git holds v0.2.9, but no row" in message for message in report.errors)
    assert not any("v0.2.9" in line for line in report.declined), report.declined


def test_a_shallow_clone_behind_a_release_says_its_history_may_stop_short(tmp_path: Path) -> None:
    """In a truncated clone a merge base not found proves nothing, and the line says so."""
    clone = _clone_behind_a_release(tmp_path, depth=1)
    assert doc_check.is_shallow(clone), "the fixture must actually truncate the clone"

    report = doc_check.analyze(clone)

    assert not any("v0.2.9" in message for message in report.errors), report.errors
    assert any(
        "predates that release" in line and "`git fetch --unshallow`" in line
        for line in report.declined
    ), report.declined


def test_a_tag_of_another_shape_is_not_read_as_a_release(tmp_path: Path) -> None:
    """`v0.2.6-rc1` names something the version table has no business holding."""
    assert _errors(_tagged(tmp_path, "v0.2.4", "v0.2.5", "v0.2.6-rc1")) == []


def test_a_version_named_untagged_that_is_in_fact_tagged_is_an_error(tmp_path: Path) -> None:
    """The two sentences agreeing with the repository is not enough on its own."""
    roadmap = VERSIONED_ROADMAP.replace("tag.\n", "tag." + UNTAGGED_CLAIM, 1)
    errors = _errors(_tagged(tmp_path, "v0.2.4", "v0.2.5", roadmap=roadmap))

    assert any("v0.2.4 is named as untagged, but git holds a tag" in message for message in errors)


def test_a_version_named_untagged_is_not_also_required_to_have_one(tmp_path: Path) -> None:
    """The exception is the whole point of writing it: it stops being an error."""
    roadmap = VERSIONED_ROADMAP.replace("tag.\n", "tag." + UNTAGGED_CLAIM, 1)

    assert _errors(_tagged(tmp_path, "v0.2.5", roadmap=roadmap)) == []


def test_a_count_that_disagrees_with_the_names_is_an_error(tmp_path: Path) -> None:
    """Neither half can be caught by comparing it with git; only by each other."""
    claim = UNTAGGED_CLAIM.replace("One version is", "Two versions are")
    roadmap = VERSIONED_ROADMAP.replace("tag.\n", "tag." + claim, 1)
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any("says Two untagged, but names 1" in message for message in errors)


def test_a_count_written_as_a_numeral_is_read_too(tmp_path: Path) -> None:
    claim = UNTAGGED_CLAIM.replace("One version is", "1 version is")
    roadmap = VERSIONED_ROADMAP.replace("tag.\n", "tag." + claim, 1)

    assert _errors(_versioned(tmp_path, roadmap=roadmap)) == []


def test_a_count_the_checker_cannot_read_is_reported_rather_than_guessed(tmp_path: Path) -> None:
    """Silently passing an unreadable count is a check nobody is running."""
    claim = UNTAGGED_CLAIM.replace("One version is", "Several versions are")
    roadmap = VERSIONED_ROADMAP.replace("tag.\n", "tag." + claim, 1)
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any('cannot read "Several" as a count' in message for message in errors)


def test_a_version_named_untagged_that_never_shipped_is_an_error(tmp_path: Path) -> None:
    claim = UNTAGGED_CLAIM.replace("v0.2.4", "v0.9.9")
    roadmap = VERSIONED_ROADMAP.replace("tag.\n", "tag." + claim, 1)
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any("v0.9.9 is named as untagged, but no row" in message for message in errors)


def test_a_missing_tags_statement_is_an_error(tmp_path: Path) -> None:
    """Deleting the claim removes it; it does not make it true."""
    roadmap = VERSIONED_ROADMAP.replace(
        "**Tags.** Every version the table above marks Completed carries an annotated\ntag.\n", ""
    )
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any('no "**Tags.**" statement' in message for message in errors)


def test_a_tags_claim_inside_a_container_is_read() -> None:
    """`PL-8NPN`: a claim led by `TAGS_MARK` was read at its line's first column alone.

    In a block quote or a nested list item CommonMark renders the same bold
    lead, and the claim was reported missing; an indented code block's is a
    literal and stays unread.
    """
    assert doc_check._tags_region("> **Tags.** Each is tagged.\n\n## Next\n") == (
        1,
        "> **Tags.** Each is tagged.\n",
    )
    assert doc_check._tags_region("- top\n  - **Tags.** Each is tagged.\n\n## Next\n") == (
        2,
        "  - **Tags.** Each is tagged.\n",
    )
    assert doc_check._tags_region("Prose.\n\n    **Tags.** Each is tagged.\n") is None


def test_a_checkout_git_cannot_answer_for_is_told_nothing(tmp_path: Path) -> None:
    """A tag-less clone is a normal checkout, and PL-J3ZK's own trap.

    No repository, no git and no tags fetched all collapse to the same empty
    set, so a repository holding no tags exercises the silence
    deterministically, where a directory that merely is not a checkout would
    depend on what sits above `tmp_path`.

    A shallow clone was listed here too and does *not* belong: it returns a
    partial set rather than an empty one, which is why it went unguarded until
    `PL-J295`. The test below covers it.
    """
    root = _tagged(tmp_path)

    assert _errors(root) == []
    assert _advisories(root) == []


def test_a_truncated_clone_declines_instead_of_calling_older_releases_untagged(
    tmp_path: Path,
) -> None:
    """PL-J295: a shallow clone holds some tags, so absence proves nothing.

    Built as a real `--depth=1` clone rather than a stub, because the whole
    defect was a wrong belief about what git returns in this state: the tag on
    the older commit is unreachable and simply does not appear, while the tag
    on the tip does. A fake tag reader would encode the belief instead of
    testing it.
    """
    origin = tmp_path / "origin"
    origin.mkdir()
    root = _tagged(origin, "v0.2.4")
    (root / "second.txt").write_text("a later commit\n", encoding="utf-8")
    for command in (("add", "-A"), ("commit", "-qm", "second"), ("tag", "v0.2.5")):
        subprocess.run(("git", *command), cwd=root, check=True, capture_output=True)

    clone = tmp_path / "clone"
    subprocess.run(
        ("git", "clone", "--depth=1", "--quiet", root.as_uri(), str(clone)),
        check=True,
        capture_output=True,
    )
    assert _tag_names(clone) == {"v0.2.5"}, "the fixture must actually truncate the tag set"

    report = doc_check.analyze(clone)

    assert report.errors == []
    assert any("shallow clone" in message for message in report.declined)


def test_a_complete_clone_still_reports_a_release_with_no_tag(tmp_path: Path) -> None:
    """The decline must not become a blanket amnesty for the check it guards."""
    root = _tagged(tmp_path, "v0.2.5")

    assert any("v0.2.4 is marked completed but git holds no tag" in e for e in _errors(root))
    assert doc_check.analyze(root).declined == []


def test_a_roadmap_with_no_completed_release_is_left_alone(tmp_path: Path) -> None:
    roadmap = VERSIONED_ROADMAP.replace("Completed", "Planned")

    assert _errors(_tagged(tmp_path, "v0.2.4", roadmap=roadmap)) == []


# PL-YKSD: a tag's name says which release it is for, and only its own tree says
# whether it sits on that release's commit.

STALE_CLAIM = "\n\n**One version shipped with a stale version file**: v0.2.4.\n"


def _short(root: Path, revision: str) -> str:
    shown = subprocess.run(
        ("git", "rev-parse", "--short", revision),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return shown.stdout.strip()


def test_a_tag_whose_pyproject_version_disagrees_is_refused(tmp_path: Path) -> None:
    """v0.5.3's instance: pushed before its release merged, onto the commit before it.

    Every check read that tag as right because every check read only its name.
    Annotated, as this project's tags are, so the commit the message has to name
    is the one the tag peels to rather than the tag object's own hash.
    """
    root = _tagged(tmp_path, "v0.2.4")
    subprocess.run(
        ("git", "tag", "-a", "v0.2.5", "-m", "v0.2.5", "v0.2.4^{commit}"),
        cwd=root,
        check=True,
        capture_output=True,
    )
    commit = _short(root, "v0.2.5^{commit}")
    assert commit != _short(root, "v0.2.5"), "the fixture must be an annotated tag"

    errors = _errors(root)

    # The same reading is what a clone still holding a tag the remote deleted
    # sees, where moving the tag is the wrong repair (`PL-LT77`).
    assert any(
        f"v0.2.5 points at {commit}" in message
        and "declares 0.2.4" in message
        and "git tag -d v0.2.5" in message
        for message in errors
    ), errors


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(("git", *args), cwd=root, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _cut(root: Path, name: str) -> str:
    """Cut `name` as a release does, its notes and its version in one commit; its short hash."""
    notes = root / "docs" / "releases" / f"{name}.md"
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_text(f"## {name}\n", encoding="utf-8")
    version = name.removeprefix("v")
    _commit_version_file(root, f'[project]\nname = "demo"\nversion = "{version}"\n', f"cut {name}")
    return _short(root, "HEAD")


def test_a_tag_ahead_of_its_own_cut_is_named(tmp_path: Path) -> None:
    """`PL-KFWL`: one merge past its cut, a tag still declares its version, so only the cut sees it.

    That is the tag `origin/main` put on the next merge when it was tagged late
    (`PL-VYK1`). The message names both commits, and the version check says
    nothing more about a tag already reported.
    """
    root = _tagged(tmp_path, "v0.2.4")
    cut = _cut(root, "v0.2.5")
    _commit_version_file(root, (root / "pyproject.toml").read_text(), "the next merge")
    _git(root, "tag", "-a", "v0.2.5", "-m", "v0.2.5")
    late = _short(root, "v0.2.5^{commit}")

    errors = _errors(root)

    assert any(
        f"v0.2.5 points at `{late} the next merge`, which did not add docs/releases/v0.2.5.md"
        in message
        and f"Its own history says that is `{cut} cut v0.2.5`, so move it there" in message
        and "git tag -d v0.2.5" in message
        for message in errors
    ), errors
    assert not any("declares" in message for message in errors), errors


def test_a_tag_behind_its_own_cut_is_named(tmp_path: Path) -> None:
    """Tagged before its release merged, and on a commit already declaring its version."""
    root = _tagged(tmp_path, "v0.2.4")
    before = _short(root, "HEAD")
    _cut(root, "v0.2.5")
    _git(root, "tag", "-a", "v0.2.5", "-m", "v0.2.5", "HEAD^")

    errors = _errors(root)

    assert any(
        f"v0.2.5 points at `{before} the current baseline`" in message
        and "None in its own history did, so it sits before its release was cut" in message
        for message in errors
    ), errors


def test_a_tag_on_its_cut_is_quiet_on_a_branch_that_merged_it_in(tmp_path: Path) -> None:
    """Read from `HEAD`, this branch's own merge would be taken for the cut (`PL-QHCW`)."""
    root = _tagged(tmp_path, "v0.2.4")
    trunk = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    _git(root, "checkout", "-qb", "feature")
    (root / "work.txt").write_text("work\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "feature work")
    _git(root, "checkout", "-q", trunk)
    _cut(root, "v0.2.5")
    _git(root, "tag", "-a", "v0.2.5", "-m", "v0.2.5")
    _git(root, "checkout", "-q", "feature")
    _git(root, "merge", "-q", "--no-edit", trunk)

    assert _errors(root) == []


def test_a_version_named_as_shipping_with_a_stale_version_file_is_excused(tmp_path: Path) -> None:
    """v0.2.0's case: the tag is on the commit that shipped, which never bumped.

    Moving that tag onto the later bump would claim the bump shipped in the
    release it corrected, so the exception is written down instead - and it
    excuses only the version the sentence names.
    """
    roadmap = VERSIONED_ROADMAP.replace("tag.\n", "tag." + STALE_CLAIM, 1)
    root = _tagged(tmp_path, "v0.2.4", "v0.2.5", roadmap=roadmap, declaring={"v0.2.4": "0.2.3"})

    assert _errors(root) == []


def test_a_stale_version_file_claim_the_tag_contradicts_is_an_error(tmp_path: Path) -> None:
    """An exception left standing after its tag is repaired excuses the next mistake."""
    roadmap = VERSIONED_ROADMAP.replace("tag.\n", "tag." + STALE_CLAIM, 1)
    errors = _errors(_tagged(tmp_path, "v0.2.4", "v0.2.5", roadmap=roadmap))

    assert any(
        "v0.2.4 is named as shipping with a stale version file, but" in message
        for message in errors
    ), errors


def test_a_stale_version_file_count_is_held_to_its_names(tmp_path: Path) -> None:
    claim = STALE_CLAIM.replace("One version", "Two versions")
    roadmap = VERSIONED_ROADMAP.replace("tag.\n", "tag." + claim, 1)
    errors = _errors(_versioned(tmp_path, roadmap=roadmap))

    assert any(
        "says Two shipped with a stale version file, but names 1" in message for message in errors
    ), errors


def test_a_tag_whose_tree_yields_no_version_is_declined_rather_than_refused(tmp_path: Path) -> None:
    """A tree with no version to read is a question unanswered, not a wrong answer.

    An empty read cannot say whether the file is absent at that commit or
    merely absent from this clone, so it is reported as not checked rather
    than as a tag on the wrong commit.
    """
    root = _tagged(tmp_path, "v0.2.5")
    current = (root / "pyproject.toml").read_text(encoding="utf-8")
    for command in (
        ("rm", "-q", "pyproject.toml"),
        ("commit", "-qm", "no version file"),
        ("tag", "v0.2.4"),
    ):
        subprocess.run(("git", *command), cwd=root, check=True, capture_output=True)
    _commit_version_file(root, current, "the current baseline")

    report = doc_check.analyze(root)

    assert report.errors == []
    assert any("v0.2.4" in message for message in report.declined), report.declined


# PL-W5LG: a workflow step names repository scripts by path exactly as the
# documentation does, and nothing held it to them until this check. The
# scripts live under `tools/harness/`, which the fixture's apparatus map draws
# as a covered directory, so adding one does not trip the map check as well.

WORKFLOW = """\
name: quality

on: [push, pull_request]

jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7.0.1
      - run: uv run python tools/harness/thing.py check
      - run: bin/runner check
"""


def _with_workflow(root: Path, body: str = WORKFLOW) -> Path:
    """Give a repository a CI workflow, and the scripts its steps name."""
    workflows = root / ".github" / "workflows"
    workflows.mkdir(parents=True, exist_ok=True)
    (workflows / "quality.yml").write_text(body, encoding="utf-8")
    (root / "tools" / "harness").mkdir(parents=True, exist_ok=True)
    (root / "tools" / "harness" / "thing.py").write_text("", encoding="utf-8")
    (root / "bin").mkdir(exist_ok=True)
    (root / "bin" / "runner").write_text("", encoding="utf-8")
    return root


FLOOR_WORKFLOW = """name: quality
on: push
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/setup-python@v7.0.0
      - run: python3 tools/harness/thing.py check
      - run: bin/runner --fast
      - uses: astral-sh/setup-uv@v9.0.0
      - run: uv run pytest
"""


def _floor_list_errors(tmp_path: Path, listed: str | None) -> list[str]:
    """Run `check_floor_list` over a floor section of two commands and a list in prose."""
    root = _with_workflow(_repo(tmp_path), body=FLOOR_WORKFLOW)
    if listed is not None:
        (root / "docs" / "apparatus.md").write_text(
            f"The floor runs <!-- floor-commands --> {listed} <!-- /floor-commands -->.\n",
            encoding="utf-8",
        )
    report = doc_check.Report()
    doc_check.check_floor_list(root, report)
    return report.errors


def test_a_marked_enumeration_missing_a_run_step_fails(tmp_path: Path) -> None:
    """The list in `docs/apparatus.md` drifted five times with nothing to say so (`PL-5N7T`)."""
    errors = _floor_list_errors(tmp_path, "`python3 tools/harness/thing.py check`")

    assert errors == [
        "docs/apparatus.md:1: the floor list leaves out `bin/runner`, which "
        ".github/workflows/quality.yml:9 runs in the floor section"
    ]


def test_a_marked_enumeration_naming_a_command_the_floor_does_not_run_fails(tmp_path: Path) -> None:
    """A removal is the worse drift: the prose then names a command as run that is not."""
    listed = "`python3 tools/harness/thing.py check`, `bin/runner` and `python3 tools/gone.py`"

    assert _floor_list_errors(tmp_path, listed) == [
        "docs/apparatus.md:1: the floor list names `python3 tools/gone.py`, which the "
        "floor section of .github/workflows/quality.yml does not run"
    ]


def test_a_floor_section_with_no_marked_list_fails(tmp_path: Path) -> None:
    root_errors = _floor_list_errors(tmp_path, None)

    assert len(root_errors) == 1
    assert "no list of the floor section's commands" in root_errors[0]


def test_a_workflow_whose_paths_resolve_is_quiet(tmp_path: Path) -> None:
    assert _errors(_with_workflow(_repo(tmp_path))) == []


def test_a_deleted_script_a_ci_step_runs_is_an_error(tmp_path: Path) -> None:
    """PL-W5LG's failure: `tools/punch_list.py` went, and only CI still named it."""
    root = _with_workflow(_repo(tmp_path))
    (root / "tools" / "harness" / "thing.py").unlink()

    errors = _errors(root)

    assert any(
        "runs `tools/harness/thing.py`, which does not exist" in message for message in errors
    )


def test_a_suffixless_script_is_held_to_the_same_standard(tmp_path: Path) -> None:
    """`bin/docket` is the reference that motivated the check, and has no suffix.

    The citation checker keys on a file's extension, which cannot see this one
    at all, so the workflow check keys on the first path segment instead.
    """
    root = _with_workflow(_repo(tmp_path))
    (root / "bin" / "runner").unlink()

    errors = _errors(root)

    assert any("runs `bin/runner`, which does not exist" in message for message in errors)


def test_an_action_reference_is_not_read_as_a_repository_path(tmp_path: Path) -> None:
    """`actions/checkout@v7.0.1` has a path's shape and names nothing in the tree."""
    root = _with_workflow(_repo(tmp_path))

    assert not any("actions/checkout" in message for message in _errors(root))


def test_a_block_scalar_step_is_read_line_by_line(tmp_path: Path) -> None:
    body = WORKFLOW.replace(
        "      - run: uv run python tools/harness/thing.py check\n",
        "      - run: |\n"
        "          uv sync --locked\n"
        "          uv run python tools/harness/gone.py check\n",
    )
    root = _with_workflow(_repo(tmp_path), body=body)

    errors = _errors(root)

    assert any(
        "runs `tools/harness/gone.py`, which does not exist" in message for message in errors
    )


def test_a_block_scalar_ends_at_the_next_step(tmp_path: Path) -> None:
    """A step after a block scalar is a step, not more of the block's body."""
    body = WORKFLOW.replace(
        "      - run: bin/runner check\n",
        "      - run: |\n          bin/runner check\n      - run: tools/harness/thing.py\n",
    )

    assert _errors(_with_workflow(_repo(tmp_path), body=body)) == []


def test_an_expansion_is_skipped_rather_than_guessed_at(tmp_path: Path) -> None:
    """A path built at run time cannot be resolved by reading the tree."""
    body = WORKFLOW.replace(
        "      - run: bin/runner check\n", "      - run: ${{ github.workspace }}/bin/runner check\n"
    )

    assert _errors(_with_workflow(_repo(tmp_path), body=body)) == []


# PL-CWBJ: a step's line was split by a pattern of this tool's own, which cut at
# whitespace and shell operators inside quotes too, so a quoted path holding a
# space read as two words. The line is read by docket's `shell.shell_words`
# now, the one reading of how a shell command splits (`PL-PVW2`).


def test_workflow_paths_reads_a_quoted_path_as_one_word(tmp_path: Path) -> None:
    body = WORKFLOW.replace(
        "      - run: bin/runner check\n", '      - run: python3 "tools/harness/my file.py" check\n'
    )
    root = _with_workflow(_repo(tmp_path), body=body)
    script = root / "tools" / "harness" / "my file.py"
    script.write_text("", encoding="utf-8")

    assert _errors(root) == []

    script.unlink()

    assert any(
        "runs `tools/harness/my file.py`, which does not exist" in message
        for message in _errors(root)
    )


# PL-Q9LK: a step's script was read one line at a time, so a here-document's
# body was read as commands and a command continued past its line was declined.
# It is cut where bash ends a line now, by docket's `shell.script_lines`.


def test_workflow_commands_reads_a_script_as_bash_does() -> None:
    """The brief's reproduction: read a line at a time, this was five commands where bash runs two.

    The body and delimiter are the input of `python3 -`, and the backslash
    carries the second command onto the line after it.
    """
    text = (
        "      - run: |\n"
        "          python3 - <<'PY'\n"
        "          print('tools/harness/gone.py')\n"
        "          PY\n"
        "          python3 tools/doc_check.py \\\n"
        "            check\n"
    )

    assert _step_commands(text) == [
        ("python3 - <<'PY'", 2),
        ("python3 tools/doc_check.py \\\n  check", 5),
    ]


def test_a_heredoc_body_naming_a_path_runs_nothing(tmp_path: Path) -> None:
    """The body is input, and the line after its delimiter is read again."""
    body = WORKFLOW.replace(
        "      - run: bin/runner check\n",
        "      - run: |\n"
        "          python3 - <<'PY'\n"
        "          bin/gone --flag\n"
        "          PY\n"
        "          tools/harness/gone.py\n",
    )

    errors = _errors(_with_workflow(_repo(tmp_path), body=body))

    assert not any("bin/gone" in message for message in errors), errors
    assert any(
        "runs `tools/harness/gone.py`, which does not exist" in message for message in errors
    )


def test_a_substitution_in_an_unquoted_body_is_a_command_bash_runs(tmp_path: Path) -> None:
    """Bash expands the body of a delimiter with no quoted part, so a `$( )` there runs.

    It was in no line `workflow_commands` handed on, so the path it runs went
    unchecked (`PL-55R2`); it is a line of its own now, at the line it opens
    on, and a quoted delimiter's body stays input.
    """
    step = (
        "      - run: |\n"
        "          python3 - <<PY\n"
        "          print('$(bin/gone --flag)')\n"
        "          PY\n"
        "          python3 - <<'PY'\n"
        "          print('$(bin/quoted-gone)')\n"
        "          PY\n"
    )
    body = WORKFLOW.replace("      - run: bin/runner check\n", step)

    errors = _errors(_with_workflow(_repo(tmp_path), body=body))

    assert _step_commands(step) == [
        ("python3 - <<PY", 2),
        ("$(bin/gone --flag)", 3),
        ("python3 - <<'PY'", 5),
    ]
    assert any("runs `bin/gone`, which does not exist" in message for message in errors), errors
    assert not any("bin/quoted-gone" in message for message in errors), errors
    assert list(doc_check._make_mentions("```bash\ncat <<EOF\n$(make check)\nEOF\n```\n")) == [
        ("check", 3)
    ]


def test_a_fenced_make_run_is_found_past_an_assignment() -> None:
    """A fenced `make` is found where docket's shell reading finds the program (`PL-7DXZ`).

    `_make_mentions` took the first word for the program, so `FOO=1 make
    check` named no target, and the descriptor in `{fd}>log` was kept as an
    argument where docket's lexer reads one. `exec` is a wrapper that runs the
    command after it, so `exec make lint` runs `make lint`, as the guard hooks
    read it (`PL-RHPK`), where `echo` hands `make` and `lint` to `echo`.
    """
    fence = "```bash\nFOO=1 make check\necho {fd}>log make lint\nmake A=1\n```\n"

    assert list(doc_check._make_mentions(fence)) == [("check", 2)]
    assert list(doc_check._make_mentions("```bash\nexec {fd}>log make lint\n```\n")) == [
        ("lint", 2)
    ]
    assert doc_check._simple_commands(
        doc_check.shell_words("exec {fd}>log 2>&1 x"), "exec {fd}>log 2>&1 x"
    ) == (("exec", "x"),)


def test_a_command_continued_past_its_line_is_read_whole(tmp_path: Path) -> None:
    """Its path is checked where it was declined, at the line it starts on.

    YAML hands bash the block less its own indentation, so the `check` below
    stands two spaces past `bin/runner\\`, and bash reads two words where
    joining stripped lines would run `bin/runnercheck`.
    """
    body = WORKFLOW.replace(
        "      - run: bin/runner check\n",
        "      - run: |\n"
        "          bin/runner\\\n"
        "            check\n"
        "          python3 tools/harness/gone.py \\\n"
        "            --flag\n",
    )
    report = doc_check.Report()

    doc_check.check_workflow_paths(_with_workflow(_repo(tmp_path), body=body), report)

    assert report.declined == []
    assert report.errors == [
        ".github/workflows/quality.yml:14: runs `tools/harness/gone.py`, which does not exist"
    ]


def test_a_quote_carried_across_lines_is_read_as_one_command(tmp_path: Path) -> None:
    """Read a line at a time, both ends of the quote were declined and the path after it unread."""
    body = WORKFLOW.replace(
        "      - run: bin/runner check\n",
        '      - run: |\n          python3 -c "\n          import sys\n'
        '          " tools/harness/gone.py\n',
    )
    report = doc_check.Report()

    doc_check.check_workflow_paths(_with_workflow(_repo(tmp_path), body=body), report)

    assert report.declined == []
    assert any("runs `tools/harness/gone.py`" in message for message in report.errors)


def test_a_quote_that_never_closes_is_declined_rather_than_read(tmp_path: Path) -> None:
    """Left open, the quote runs to the end of the step, so no word after it is a fact.

    Read as it stands the line would be a guess at the command, so the check
    says it did not read it rather than reporting it resolved.
    """
    body = WORKFLOW.replace(
        "      - run: bin/runner check\n",
        '      - run: |\n          bin/runner "check\n          tools/harness/gone.py\n',
    )
    report = doc_check.Report()

    doc_check.check_workflow_paths(_with_workflow(_repo(tmp_path), body=body), report)

    assert report.errors == []
    assert any(
        '`bin/runner "check` and the 1 line(s) after it' in message
        and "were not resolved" in message
        for message in report.declined
    ), report.declined


# PL-6P6H: a folded `run: >` block was read as a literal one, so a command YAML
# folds onto one line was read as several. Declined by name now (`PL-R417`).


def test_workflow_commands_returns_its_declines() -> None:
    """`PL-GC59`: each workflow reader returns the steps it declined beside what it read.

    They used to write each decline to a list that the caller passed in. A
    caller that passed `[]` then dropped the declines without a word, which is
    how `tools/dead_ends.py` once dropped the walker's (`PL-DQ9C`). No reader
    takes a list now, so a caller holds the declines by unpacking the result.
    """
    text = STEP_JOB + "      - run: >\n          bin/folded\n      - run: bin/read\n"
    folded = STEP_JOB.count("\n") + 1

    commands, unread = doc_check.workflow_commands(text)
    runs, run_steps = doc_check.workflow_runs(text)
    pull_request, pull_request_steps = doc_check.pull_request_runs(text)
    scripts, script_steps = doc_check._step_scripts(text)

    assert commands == [("bin/read", folded + 2)]
    assert runs == [("bin/read",)]
    assert pull_request == [(("bin/read",), None)]
    assert [body for body, _ in scripts] == ["bin/read\n"]
    for declined in (unread, run_steps, pull_request_steps, script_steps):
        assert [step.line for step in declined] == [folded]
        assert "a folded block (`>`)" in declined[0].why


def test_the_workflow_readers_return_their_declines_in_line_order() -> None:
    """`PL-GC59`'s review: a script's decline and a step's decline come back in step order.

    The step declines were gathered first and the script declines after, so a
    script declined above a step declined came back second.
    """
    text = STEP_JOB + '      - run: |\n          echo "open\n      - run: "quoted"\n'

    _, run_steps = doc_check.workflow_runs(text)
    _, pull_request_steps = doc_check.pull_request_runs(text)

    below = STEP_JOB.count("\n")
    assert [step.line - below for step in run_steps] == [2, 3]
    assert [step.line - below for step in pull_request_steps] == [2, 3]


def test_workflow_commands_reads_a_folded_block_as_a_step_it_declines(tmp_path: Path) -> None:
    """The brief's reproduction: YAML hands bash `python3 tools/harness/gone.py --flag`.

    Read a line at a time it was two commands, the flag one of its own, and
    nothing said the block was misread. The step is declined by name, and the
    step after it is still read.
    """
    body = WORKFLOW.replace(
        "      - run: bin/runner check\n",
        "      - run: >\n"
        "          python3 tools/harness/gone.py\n"
        "          --flag\n"
        "      - run: tools/harness/gone.py\n",
    )
    report = doc_check.Report()

    doc_check.check_workflow_paths(_with_workflow(_repo(tmp_path), body=body), report)

    assert report.declined == [
        ".github/workflows/quality.yml:11: this `run:` step is a folded block (`>`), whose "
        "lines YAML joins into one before bash reads them, and this reader does not; write "
        "it as a literal block (`|`), so the paths it runs were not resolved"
    ]
    assert report.errors == [
        ".github/workflows/quality.yml:14: runs `tools/harness/gone.py`, which does not exist"
    ]


def test_a_comment_after_a_plain_step_carries_nothing_on() -> None:
    """A comment line is no continuation (YAML 1.2.2 § 6.6), so the step is read, not declined."""
    unread: list[doc_check.UnreadStatement] = []

    commands = _step_commands("      - run: bin/x\n          # why\n", unread)

    assert (commands, unread) == ([("bin/x", 1)], [])


# PL-S3XS: a `run:` key was read wherever a line opened with one, so a line of
# another key's block scalar was a step, and a `defaults:` block's `run:` a step
# declined. Steps are read where a workflow's structure puts them now, through
# `required_checks_check.steps`.


def test_a_defaults_run_block_is_no_step() -> None:
    """`defaults:` sets the shell a job's steps run in, and runs nothing.

    Read a line at a time, each `run:` here was a step whose value opened on
    the line after its key, declined, which left the coverage gate and gate
    parity comparing nothing.
    """
    text = (
        "defaults:\n  run:\n    shell: bash\n"
        "jobs:\n  checks:\n    defaults:\n      run:\n        shell: bash\n"
        "    steps:\n      - run: bin/runner check\n"
    )
    commands, unread = doc_check.workflow_commands(text)

    assert (commands, unread) == ([("bin/runner check", 10)], [])


def test_steps_are_read_where_each_job_lists_them() -> None:
    """A list at its key's own indentation, a step opening below its `-`, and no input as a step.

    YAML lets a list sit at its key's indentation and a list entry's mapping
    open on the line below the `-` (YAML 1.2.2 § 8.2.1), and a job set its own
    indentation; an action's `with:` input named `run` is no step of its own.
    """
    text = (
        "jobs:\n"
        "  lint:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "    - name: a list at its key's indentation\n"
        "      run: bin/a\n"
        "    - uses: actions/x@v1\n"
        "      with:\n"
        "        run: bin/an_input\n"
        "  test:\n"
        "      steps:\n"
        "        -\n"
        "          run: bin/b\n"
    )

    assert doc_check.workflow_commands(text) == ([("bin/a", 6), ("bin/b", 13)], [])


@pytest.mark.parametrize(
    ("workflow", "commands", "declined"),
    [
        (
            "jobs: {lint: {steps: [{run: bin/a}]}}\n",
            [],
            (1, "`jobs:` holds its value on the key's line"),
        ),
        (
            "jobs:\n  lint: {steps: [{run: bin/a}]}\n  test:\n    steps:\n      - run: bin/b\n",
            [("bin/b", 5)],
            (2, "job `lint` is written on its key's line"),
        ),
        (
            "jobs:\n  lint:\n    steps: [{run: bin/a}]\n  test:\n    steps:\n      - run: bin/b\n",
            [("bin/b", 6)],
            (3, "job `lint` holds its `steps:` on the key's line"),
        ),
        (
            "jobs:\n  lint:\n    steps:\n      run: bin/a\n"
            "  test:\n    steps:\n      - run: bin/b\n",
            [("bin/b", 7)],
            (4, "job `lint`'s `steps:` holds `run: bin/a` where a list entry belongs"),
        ),
    ],
)
def test_a_job_or_its_steps_in_a_form_this_reader_does_not_read_is_declined(
    workflow: str, commands: list[tuple[str, int]], declined: tuple[int, str]
) -> None:
    """Named at its line, and the jobs after it still read.

    Read a line at a time, the first three were no `run:` step and passed
    unread and unsaid, and the last read a mapping as a step.
    """
    read, unread = doc_check.workflow_commands(workflow)

    assert (read, [(step.line, step.why.partition(",")[0]) for step in unread]) == (
        commands,
        [declined],
    )


def test_a_declined_step_leaves_the_coverage_gate_uncompared(tmp_path: Path) -> None:
    """The coverage run may be the step CI's side could not read, so no difference is a fact.

    YAML folds this step into the Makefile's own command. Read a line at a
    time, its flag was a command of its own, and the gates read as differing.
    """
    root = _repo(tmp_path)
    (root / "Makefile").write_text(
        ".PHONY: check\ncheck:\n\tuv run pytest --cov-fail-under=100\n", encoding="utf-8"
    )
    _with_workflow(
        root,
        "name: quality\n\non: [push, pull_request]\n\njobs:\n  checks:\n"
        "    runs-on: ubuntu-latest\n    steps:\n"
        "      - run: >\n          uv run pytest\n          --cov-fail-under=100\n",
    )
    report = doc_check.Report()

    doc_check.check_coverage_gate(root, report)

    assert report.errors == []
    assert report.declined == [
        ".github/workflows/quality.yml:9: this `run:` step is a folded block (`>`), whose "
        "lines YAML joins into one before bash reads them, and this reader does not; write "
        "it as a literal block (`|`), so the coverage gate was not compared"
    ]


def test_a_repository_with_no_workflows_is_left_alone(tmp_path: Path) -> None:
    assert _errors(_repo(tmp_path)) == []


# --- the coverage gate, held identical between the Makefile and CI -----------
#
# Both files carry a comment saying the invocation has to stay the same, and
# nothing checked it. They are the local gate and the merge gate, so a drift
# means a session and CI stop asking the same question - silently, in the check
# that holds `core/` at 100% (`PL-D3M2`).

GATE = "uv run pytest -n auto --cov=demo.core --cov-branch --cov-fail-under=100"


def _gated(root: Path, *, make: str | None = GATE, ci: str | None = GATE) -> Path:
    """A repository whose Makefile and workflow each run a coverage gate."""
    recipe = f"\t{make}\n" if make else "\ttrue\n"
    (root / "Makefile").write_text(f".PHONY: check\ncheck:\n{recipe}", encoding="utf-8")
    steps = "      - run: bin/runner check\n"
    if ci:
        steps += f"      - run: {ci}\n"
    _with_workflow(
        root,
        "name: quality\n\non: [push, pull_request]\n\njobs:\n  checks:\n"
        "    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: actions/checkout@v7.0.1\n" + steps,
    )
    return root


def test_the_same_coverage_gate_in_both_places_is_quiet(tmp_path: Path) -> None:
    assert _errors(_gated(_repo(tmp_path))) == []


def test_a_coverage_gate_that_drifted_between_them_is_an_error(tmp_path: Path) -> None:
    # The failure this exists for: one side gains a flag and the other does
    # not, so the local gate and the merge gate stop matching without saying so.
    root = _gated(_repo(tmp_path), make=GATE.replace(" -n auto", ""))

    errors = _errors(root)

    assert any("the coverage gate differs between the Makefile and CI" in m for m in errors)


#: The same gate spelled for each file: Make doubles `$` in a recipe to pass one
#: through to the shell, so a command carrying a shell substitution genuinely
#: differs by that one character while being the same command.
SUBSTITUTED_CI = (
    "uv run pytest -n $(python3 -c 'import os; print(os.cpu_count() * 2)') "
    "--dist worksteal --cov=demo.core --cov-branch --cov-fail-under=100"
)
SUBSTITUTED_MAKE = SUBSTITUTED_CI.replace("$(", "$$(")


def test_makes_doubled_dollar_is_not_read_as_a_drift(tmp_path: Path) -> None:
    """The escape is Make's, not a difference in what runs (`PL-VZ8P`).

    Before this, moving the worker count from `-n auto` to a shell substitution
    failed the check on the one character Make requires - an error about the two
    gates disagreeing when they agree exactly.
    """
    root = _gated(_repo(tmp_path), make=SUBSTITUTED_MAKE, ci=SUBSTITUTED_CI)

    assert _errors(root) == []


def test_a_real_drift_inside_a_substituted_command_is_still_caught(tmp_path: Path) -> None:
    """The normalization must not become a way for drift to hide.

    Only `$$` collapses; everything else still compares exactly, so a threshold
    that moved on one side alone is an error however the line is spelled.
    """
    root = _gated(
        _repo(tmp_path),
        make=SUBSTITUTED_MAKE,
        ci=SUBSTITUTED_CI.replace("--cov-fail-under=100", "--cov-fail-under=99"),
    )

    assert any("the coverage gate differs between the Makefile and CI" in m for m in _errors(root))


def test_the_drift_error_names_both_commands(tmp_path: Path) -> None:
    # A reader has to see which side changed; naming only the rule would make
    # them diff two files by hand to find out.
    root = _gated(_repo(tmp_path), make=GATE.replace(" -n auto", ""))

    joined = " ".join(_errors(root))

    assert "Makefile:" in joined
    assert "quality.yml:" in joined


def test_a_gate_ci_runs_and_the_makefile_does_not_is_an_error(tmp_path: Path) -> None:
    # The more serious half, and it reads differently: this is not two commands
    # disagreeing, it is one gate being absent where it was promised.
    root = _gated(_repo(tmp_path), make=None)

    assert any("only one of the two gates gates coverage" in m for m in _errors(root))


def test_a_gate_the_makefile_runs_and_ci_does_not_is_an_error(tmp_path: Path) -> None:
    # The direction that matters most: green locally, ungated on merge.
    root = _gated(_repo(tmp_path), ci=None)

    assert any("only one of the two gates gates coverage" in m for m in _errors(root))


# CI may split the run into parts on several runners and hold their combined
# coverage to the threshold in a `coverage report` step (`PL-T9X9`). Each part
# is the Makefile's line with the threshold flag replaced at its end.
PART = GATE.replace(" --cov-fail-under=100", " --cov-report= --part {}")
REPORT = "uv run coverage report --show-missing --fail-under=100"


def _split(root: Path, *ci: str) -> Path:
    """A repository whose Makefile runs `GATE` and whose workflow runs each of `ci`."""
    (root / "Makefile").write_text(f".PHONY: check\ncheck:\n\t{GATE}\n", encoding="utf-8")
    _with_workflow(
        root,
        "name: quality\n\non: [push, pull_request]\n\njobs:\n  checks:\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v7.0.1\n"
        + "".join(f"      - run: {command}\n" for command in ci),
    )
    return root


def test_parts_that_fold_back_into_the_makefiles_gate_are_quiet(tmp_path: Path) -> None:
    root = _split(_repo(tmp_path), PART.format("1/2"), PART.format("2/2"), REPORT)
    assert _errors(root) == []


@pytest.mark.parametrize(
    "ci",
    [
        # A part that dropped a flag the Makefile keeps.
        (PART.format("1/2"), PART.format("2/2").replace(" -n auto", ""), REPORT),
        # A combined threshold below the Makefile's.
        (PART.format("1/2"), PART.format("2/2"), REPORT.replace("=100", "=99")),
    ],
)
def test_a_part_or_threshold_that_drifted_is_an_error(tmp_path: Path, ci: tuple[str, ...]) -> None:
    errors = _errors(_split(_repo(tmp_path), *ci))
    assert any("the coverage gate differs between the Makefile and CI" in m for m in errors)


def test_parts_that_leave_one_out_are_an_error(tmp_path: Path) -> None:
    errors = _errors(_split(_repo(tmp_path), PART.format("1/3"), PART.format("3/3"), REPORT))
    assert any("not numbered 1 to 3 once each" in m for m in errors), errors


def test_parts_whose_combined_coverage_nothing_holds_are_an_error(tmp_path: Path) -> None:
    errors = _errors(_split(_repo(tmp_path), PART.format("1/2"), PART.format("2/2")))
    assert any("no `uv run coverage report --fail-under` step" in m for m in errors), errors


def test_a_repository_with_no_coverage_gate_at_all_is_left_alone(tmp_path: Path) -> None:
    # Absence of a gate is not this check's business - it holds two statements
    # to each other and says nothing about whether they should exist.
    assert _errors(_gated(_repo(tmp_path), make=None, ci=None)) == []


def test_a_bare_pytest_step_elsewhere_is_not_compared(tmp_path: Path) -> None:
    # `drift.yml` runs a bare `uv run pytest` on purpose, because a coverage
    # failure there would report as a dependency break. A rule keyed on "every
    # pytest command" would fire on it every run (`PL-22Z3`).
    root = _gated(_repo(tmp_path))
    (root / ".github" / "workflows" / "drift.yml").write_text(
        "name: drift\n\non: [schedule]\n\njobs:\n  drift:\n    runs-on: ubuntu-latest\n"
        "    steps:\n      - run: uv run pytest\n",
        encoding="utf-8",
    )

    assert _errors(root) == []


# --- the ruff cache, which the local gate must not read ----------------------
#
# isort resolves a first-party import by probing the full dotted path under the
# `src` roots, so one file's verdict depends on whether another file exists,
# while ruff's cache keys a result to the linted file's mtime and permission
# bits alone. Deleting a module invalidates nothing, so `make check` replays a
# clean verdict on a tree CI's fresh checkout fails (`PL-QSJM`).


def _ruffed(root: Path, *, check: str | None, fix: str | None = None) -> Path:
    """A repository whose Makefile runs `ruff check` the given way."""
    recipe = f"\t{check}\n" if check else "\ttrue\n"
    body = f".PHONY: check fix\ncheck:\n{recipe}"
    if fix:
        body += f"fix:\n\t{fix}\n"
    (root / "Makefile").write_text(body, encoding="utf-8")
    return root


def test_a_cache_free_ruff_check_is_quiet(tmp_path: Path) -> None:
    root = _ruffed(_repo(tmp_path), check="uv run ruff check --no-cache .")

    assert _errors(root) == []


def test_a_cached_ruff_check_is_an_error(tmp_path: Path) -> None:
    # The failure this exists for: the gate keeps a stale clean verdict on every
    # file importing a module that has since been deleted, and passes where CI
    # fails.
    root = _ruffed(_repo(tmp_path), check="uv run ruff check .")

    errors = _errors(root)

    assert any("without `--no-cache`" in m for m in errors)


def test_the_error_names_the_line_and_the_command(tmp_path: Path) -> None:
    # A reader has to be able to go straight to it; naming the rule alone would
    # make them search a file whose recipes are mostly comment.
    root = _ruffed(_repo(tmp_path), check="uv run ruff check .")

    joined = " ".join(_errors(root))

    assert "Makefile:3" in joined
    assert "uv run ruff check ." in joined


def test_the_fixing_half_is_held_to_it_too(tmp_path: Path) -> None:
    """`make fix` is the invocation where a stale verdict does the most damage.

    A cached clean result makes `--fix` a no-op, so the target reports nothing
    to fix, `make check` agrees, and the import ruff would have rewritten
    reaches CI unsorted.
    """
    root = _ruffed(
        _repo(tmp_path), check="uv run ruff check --no-cache .", fix="uv run ruff check --fix ."
    )

    assert any("without `--no-cache`" in m for m in _errors(root))


def test_ruff_format_check_is_not_swept_in(tmp_path: Path) -> None:
    # `ruff format --check` carries the word but is a different command, and its
    # cache is sound: its output depends only on the file in front of it, so a
    # stale entry needs that file to have changed - which invalidates the entry.
    root = _ruffed(_repo(tmp_path), check="uv run ruff format --check .")

    assert _errors(root) == []


def test_a_makefile_that_runs_no_ruff_check_is_left_alone(tmp_path: Path) -> None:
    # The rule is about how an invocation is spelled, not about whether a
    # checkout ought to have one.
    assert _errors(_ruffed(_repo(tmp_path), check=None)) == []


def test_ci_is_not_held_to_the_flag(tmp_path: Path) -> None:
    """CI has no cache to go stale, so requiring the flag there requires a no-op.

    This is where the rule departs from `check_coverage_gate` above, which holds
    the Makefile and CI to the same command precisely because both run the gate.
    A fresh checkout restores uv's cache and never `.ruff_cache`, so CI's plain
    `ruff check` is the reference answer this rule exists to make the Makefile
    match - not a second site to correct.
    """
    root = _with_workflow(
        _ruffed(_repo(tmp_path), check="uv run ruff check --no-cache ."),
        "name: quality\n\non: [push, pull_request]\n\njobs:\n  checks:\n"
        "    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: actions/checkout@v7.0.1\n"
        "      - run: uv run ruff check .\n",
    )

    assert _errors(root) == []


@pytest.mark.parametrize("prefix", ["@", "-", "+", "@-", "@ - +"])
def test_a_recipe_prefix_is_stripped_before_the_command_is_read(
    tmp_path: Path, prefix: str
) -> None:
    """Make runs the line after its `@`, `-` and `+`, so the checks read that (`PL-QYF4`).

    `_recipe_commands` kept the prefix on the command, so an `@`-led cached
    `ruff check` passed the ruff-cache check, and an `@`-led coverage run read
    as differing from CI's identical one.
    """
    ruffed = _ruffed(_repo(tmp_path / "ruff"), check=f"{prefix}uv run ruff check .")
    gated = _gated(_repo(tmp_path / "gate"), make=f"{prefix}{GATE}")

    assert any("without `--no-cache`" in message for message in _errors(ruffed))
    assert _errors(gated) == []


def test_this_repository_runs_every_ruff_check_cache_free() -> None:
    # The rule against the real Makefile rather than a fixture: this is the one
    # that would catch the flag being dropped in a tidy-up.
    report = doc_check.Report()
    doc_check.check_ruff_cache(Path(__file__).resolve().parents[2], report)

    assert report.errors == []


# --- gate parity ------------------------------------------------------------


GATING_WORKFLOW = """name: quality

on:
  push:
    branches: [main]
  pull_request:

jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
{steps}"""

SCHEDULED_WORKFLOW = """name: drift

on:
  schedule:
    - cron: '0 6 1 * *'

jobs:
  drift:
    runs-on: ubuntu-latest
    steps:
{steps}"""


def _parity_repo(
    root: Path, *, local: list[str], workflows: dict[str, tuple[str, list[str]]]
) -> Path:
    """A repository whose `check:` target and workflows run the given scripts."""
    for command in local + [step for _, steps in workflows.values() for step in steps]:
        for token in command.split():
            if token.endswith(".py"):
                (root / token).parent.mkdir(parents=True, exist_ok=True)
                (root / token).write_text("", encoding="utf-8")
    recipe = "".join(f"\t{command}\n" for command in local)
    (root / "Makefile").write_text(f".PHONY: check\ncheck:\n{recipe}", encoding="utf-8")
    directory = root / ".github" / "workflows"
    directory.mkdir(parents=True, exist_ok=True)
    for name, (template, steps) in workflows.items():
        body = "".join(f"      - run: {step}\n" for step in steps)
        (directory / name).write_text(template.format(steps=body), encoding="utf-8")
    return root


def _parity(root: Path) -> list[str]:
    report = doc_check.Report()
    doc_check.check_gate_parity(root, report)
    return report.errors


def test_the_two_gates_running_one_set_of_scripts_is_quiet(tmp_path: Path) -> None:
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py", "uv run python tools/b_check.py"],
        workflows={
            "quality.yml": (
                GATING_WORKFLOW,
                ["python3 tools/a_check.py", "uv run python tools/b_check.py"],
            )
        },
    )

    assert _parity(root) == []


def test_how_a_script_is_invoked_is_not_a_drift(tmp_path: Path) -> None:
    """The floor section runs a tool bare and the sync'd half runs it under `uv`.

    Comparing command strings would report every such line as a divergence,
    which is why nothing ahead of the script is compared.
    """
    root = _parity_repo(
        _repo(tmp_path),
        local=["uv run python tools/a_check.py"],
        workflows={"quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py"])},
    )

    assert _parity(root) == []


def test_gate_parity_reads_a_quoted_script_as_one_word(tmp_path: Path) -> None:
    """`PL-CWBJ`'s other reader: split inside its quotes, the script was never seen at all."""
    root = _parity_repo(
        _repo(tmp_path),
        local=['python3 "tools/a check.py"', "python3 tools/b_check.py"],
        workflows={"quality.yml": (GATING_WORKFLOW, ["python3 tools/b_check.py"])},
    )
    (root / "tools" / "a check.py").write_text("", encoding="utf-8")

    assert any("runs tools/a check.py and no workflow" in message for message in _parity(root))


def test_a_script_only_the_local_gate_runs_is_an_error(tmp_path: Path) -> None:
    # The failure this exists for: a branch pushed without a local `make check`
    # merges green on a tree `make check` would refuse.
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py", "python3 tools/b_check.py"],
        workflows={"quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py"])},
    )

    assert any("tools/b_check.py and no workflow" in m for m in _parity(root))


def test_a_script_only_ci_runs_is_an_error_too(tmp_path: Path) -> None:
    # The other direction, and it costs a red CI run after review has started
    # rather than a silent pass.
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py"],
        workflows={
            "quality.yml": (
                GATING_WORKFLOW,
                ["python3 tools/a_check.py", "python3 tools/b_check.py"],
            )
        },
    )

    assert any("runs tools/b_check.py and `make check` does not" in m for m in _parity(root))


def test_gate_parity_reports_no_difference_once_a_make_check_line_is_declined(
    tmp_path: Path,
) -> None:
    """A `check:` line the shell reader declines may run what the workflow runs (`PL-5M36`).

    Only a declined workflow step stopped the comparison, so with the recipe's
    second line unreadable the run still reported that `make check` runs no
    `tools/b_check.py`, against the check's own comment that a difference is
    then no fact.
    """
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py", "python3 tools/b_check.py 'unclosed"],
        workflows={
            "quality.yml": (
                GATING_WORKFLOW,
                ["python3 tools/a_check.py", "python3 tools/b_check.py"],
            )
        },
    )
    report = doc_check.Report()

    doc_check.check_gate_parity(root, report)

    assert report.errors == []
    assert len(report.declined) == 1
    assert "`python3 tools/b_check.py 'unclosed` cannot be read" in report.declined[0]


#: A `case` construct above an unclosed quote, which bash refuses only at the
#: quote: read a line at a time, its word, arm and `esac` were commands (`PL-7CQ5`).
UNREADABLE_CASE_STEP = (
    '      - run: |\n          case "$M" in\n            check) make check ;;\n'
    '          esac\n          echo "unterminated\n'
)


def test_a_bold_title_inside_a_container_is_a_citable_section_title() -> None:
    """`PL-8NPN`: `MARKER_RE` read a bold title past a top-level bullet alone.

    After an ordered marker, a nested bullet or a block quote's `>` CommonMark
    renders the same bold lead, and a citation of it was refused as naming no
    section. An indented code block's bold run is a literal and names none.
    """
    text = (
        "1. **Ordered title.** Text.\n"
        "- top\n"
        "  - **Nested title.** Text.\n"
        "\n"
        "> **Quoted title.** Text.\n"
        "\n"
        "    **Code, not a title.** Text.\n"
    )

    assert doc_check._headings(text) == ["Ordered title", "Nested title", "Quoted title"]


def test_a_step_one_pass_cannot_read_is_declined_whole() -> None:
    """`PL-7CQ5`: the step is declined whole, at the line where the reading stops.

    The fallback read each line alone and declined only the unreadable one, so
    the commands `check`, `make check` and `esac` reached the gate-parity check
    as what CI runs.
    """
    runs, unread = doc_check.workflow_runs(STEP_JOB + UNREADABLE_CASE_STEP)

    assert runs == []
    assert [declined.line - STEP_JOB.count("\n") for declined in unread] == [5]
    assert unread[0].why.startswith("this `run:` step's script cannot be read to its end")


def test_gate_parity_declines_a_step_it_cannot_read_by_name(tmp_path: Path) -> None:
    """`PL-7CQ5`: the decline names the step and stops the comparison, as any decline does."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py"],
        workflows={"quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py"])},
    )
    workflow = root / ".github" / "workflows" / "quality.yml"
    workflow.write_text(
        workflow.read_text(encoding="utf-8") + UNREADABLE_CASE_STEP, encoding="utf-8"
    )
    report = doc_check.Report()

    doc_check.check_gate_parity(root, report)

    assert report.errors == []
    assert [message.partition(": ")[0] for message in report.declined] == [
        ".github/workflows/quality.yml:17"
    ]
    assert "step's script cannot be read to its end" in report.declined[0]


def _conditioned_parity(tmp_path: Path, steps: str) -> doc_check.Report:
    """Gate parity over a `check:` that runs `x_check.py` and `y_check.py`, and the given steps.

    `steps` is the first job's step list as written, and may go on to more jobs.
    """
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/x_check.py", "python3 tools/y_check.py"],
        workflows={"quality.yml": (GATING_WORKFLOW, [])},
    )
    (root / ".github" / "workflows" / "quality.yml").write_text(
        GATING_WORKFLOW.format(steps=steps), encoding="utf-8"
    )
    report = doc_check.Report()
    doc_check.check_gate_parity(root, report)
    return report


#: `y_check.py` with no condition, and `x_check.py` under `{condition}`.
CONDITIONED_STEPS = (
    "      - run: python3 tools/y_check.py\n"
    "      - run: python3 tools/x_check.py\n"
    "        if: {condition}\n"
)


def test_gate_parity_leaves_out_a_step_whose_if_excludes_pull_requests(tmp_path: Path) -> None:
    """`PL-ZXM1`'s reproduction: a script CI runs only on a push to `main` gates no merge.

    Before the step's `if:` was read, `x_check.py` passed as covered and the
    check reported nothing.
    """
    report = _conditioned_parity(
        tmp_path, CONDITIONED_STEPS.format(condition="github.event_name != 'pull_request'")
    )

    assert report.declined == []
    assert len(report.errors) == 1
    assert report.errors[0].startswith(
        "`make check` runs tools/x_check.py and no workflow triggered by a pull request does"
    )


def test_gate_parity_leaves_out_a_job_its_condition_keeps_off_pull_requests(tmp_path: Path) -> None:
    """A job's `if:` decides for every step it holds, as a step's does for one (`PL-ZQ3R`)."""
    steps = (
        "      - run: python3 tools/y_check.py\n"
        "  sweep:\n"
        "    if: ${{ github.event_name == 'push' }}\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - run: python3 tools/x_check.py\n"
    )
    report = _conditioned_parity(tmp_path, steps)

    assert report.declined == []
    assert [error.split(" and ")[0] for error in report.errors] == [
        "`make check` runs tools/x_check.py"
    ]


@pytest.mark.parametrize(
    "condition",
    [
        "github.event_name == 'pull_request'",
        "${{ github.event_name ==  'pull_request' }}",
        "github.event_name != 'push'  # every event but a push",
        "always()",
        "success()",
        "steps.scope.outputs.scope != 'items'",
    ],
)
def test_gate_parity_counts_a_step_every_pull_request_runs(tmp_path: Path, condition: str) -> None:
    """A condition that admits every pull request, or one `GATE_CONDITIONS` records, is coverage."""
    report = _conditioned_parity(tmp_path, CONDITIONED_STEPS.format(condition=condition))

    assert (report.errors, report.declined) == ([], [])


@pytest.mark.parametrize(
    ("condition", "why"),
    [
        (
            "github.actor == 'stuthedew'",
            "this step's `if:` is `github.actor == 'stuthedew'`, which this reader does not "
            "evaluate, so whether a pull request runs it is not known",
        ),
        (
            "\"github.event_name == 'pull_request'\"",
            "this step's `if:` is quoted, written as a block or carried past its line, which "
            "this reader does not read, so whether a pull request runs it is not known",
        ),
        (
            "github.event_name ==\n          'pull_request'",
            "this step's `if:` is quoted, written as a block or carried past its line, which "
            "this reader does not read, so whether a pull request runs it is not known",
        ),
    ],
)
def test_gate_parity_declines_a_condition_it_cannot_evaluate(
    tmp_path: Path, condition: str, why: str
) -> None:
    """A gate script under a condition this does not read is declined, never counted (`PL-ZQ3R`)."""
    report = _conditioned_parity(tmp_path, CONDITIONED_STEPS.format(condition=condition))

    assert report.errors == []
    assert report.declined == [
        f".github/workflows/quality.yml:14: {why}, so the scripts it runs were not compared"
    ]


def test_gate_parity_reads_no_condition_on_a_step_running_no_gate_script(tmp_path: Path) -> None:
    """Only a gate script's condition matters, so `quality.yml`'s ruff steps decline nothing."""
    steps = (
        "      - run: python3 tools/x_check.py\n      - run: python3 tools/y_check.py\n"
        "      - run: uv run ruff check .\n        if: github.actor == 'stuthedew'\n"
    )

    assert (_conditioned_parity(tmp_path, steps).declined) == []


def test_a_recipe_line_inside_a_conditional_runs_only_in_its_branch() -> None:
    """`PL-HSB3`: a reader of what a target runs declines the line, and the others keep it.

    GNU make 4.3 runs `@echo y` alone for this Makefile without `X`, and `@echo x`
    alone with it. Read with both branches taken, `make_targets` and
    `_target_recipes` gave `check` both commands. The coverage gate and the ruff
    cache check hold every command make might run, so `_recipe_commands` still
    gives both.
    """
    for read in (doc_check.make_targets, doc_check._target_recipes):
        with pytest.raises(doc_check.UnreadStatement) as declined:
            read(BRANCHED_RECIPE)
        assert (declined.value.line, declined.value.why) == (3, IN_A_BRANCH.format(2))
    assert list(doc_check._recipe_commands(BRANCHED_RECIPE)) == [("echo x", 3), ("echo y", 5)]


def test_gate_parity_declines_a_make_check_line_inside_a_conditional(tmp_path: Path) -> None:
    """`PL-HSB3`: make runs a recipe line in one branch only, so it is not every run's."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py"],
        workflows={"quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py"])},
    )
    (root / "Makefile").write_text(
        ".PHONY: check\ncheck:\nifdef FAST\n\tpython3 tools/a_check.py\nendif\n", encoding="utf-8"
    )
    report = doc_check.Report()

    doc_check.check_gate_parity(root, report)

    assert report.errors == []
    assert report.declined == [
        "Makefile:4: this recipe line sits inside the conditional on line 3, so make runs it "
        "only in that branch, and which branch make takes turns on variables this reader does "
        "not evaluate, so the scripts `make check` runs were not compared"
    ]


def test_a_recorded_asymmetry_is_accepted(tmp_path: Path) -> None:
    """`GATE_ONLY` is where the reason lives, and writing one is the whole ask."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py"],
        workflows={
            "quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py", "python3 tools/only.py"])
        },
    )
    doc_check.GATE_ONLY["tools/only.py"] = ("ci", "reads the API")
    try:
        assert _parity(root) == []
    finally:
        del doc_check.GATE_ONLY["tools/only.py"]


def test_a_recorded_asymmetry_is_accepted_on_its_own_side_only(tmp_path: Path) -> None:
    """A script recorded as CI-only that turns up missing from CI still fails."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py", "python3 tools/only.py"],
        workflows={"quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py"])},
    )
    doc_check.GATE_ONLY["tools/only.py"] = ("ci", "reads the API")
    try:
        assert any("tools/only.py and no workflow" in m for m in _parity(root))
    finally:
        del doc_check.GATE_ONLY["tools/only.py"]


def test_gate_parity_refuses_a_mode_only_one_gate_runs(tmp_path: Path) -> None:
    """`PL-RW3T`: matched by path, `--anchors` in `make check` passed as covered by `--check`.

    That is how `tools/pr_body_check.py --anchors` ran unenforced from `PL-73G8`
    until `PL-3PH2`. Both sides are refused, and each message names the mode the
    other gate does run, which is where a reader would otherwise go looking.
    """
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/x_check.py --anchors"],
        workflows={"quality.yml": (GATING_WORKFLOW, ["python3 tools/x_check.py --check"])},
    )

    errors = _parity(root)

    assert any(
        "runs tools/x_check.py --anchors and no workflow" in message
        and "only as tools/x_check.py --check," in message
        for message in errors
    )
    assert any("runs tools/x_check.py --check and `make check` does not" in m for m in errors)


def test_a_subcommand_is_part_of_the_mode(tmp_path: Path) -> None:
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py check"],
        workflows={"quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py fix"])},
    )

    assert any("runs tools/a_check.py check and no workflow" in m for m in _parity(root))


def test_an_option_value_and_the_order_of_options_are_not_a_mode(tmp_path: Path) -> None:
    """`--base origin/main` locally and `--base="$BASE"` in CI are one run."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py check --verify --base origin/main"],
        workflows={
            "quality.yml": (
                GATING_WORKFLOW,
                ['python3 tools/a_check.py check --base="$BASE" --verify'],
            )
        },
    )

    assert _parity(root) == []


def test_the_shell_around_a_script_is_not_its_mode(tmp_path: Path) -> None:
    """A pipe, the command after `&&`, a redirection's file and its descriptor are no arguments.

    Read as one run of words, `2>&1 | tee a.log` handed the script a subcommand
    `2` and an argument `tee`, and cutting at the `>` of `>b.log --check` lost
    the option written after it, which bash still passes.
    """
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py 2>&1 | tee a.log", "python3 tools/b_check.py --check"],
        workflows={
            "quality.yml": (
                GATING_WORKFLOW,
                ["python3 tools/a_check.py", "python3 tools/b_check.py >b.log --check && echo ok"],
            )
        },
    )

    assert _parity(root) == []


def test_a_record_excuses_its_own_mode_and_no_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`GATE_ONLY` is keyed by script and mode, so a record of `--discover` excuses no `--fast`."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py --discover", "python3 tools/a_check.py --fast"],
        workflows={"quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py"])},
    )
    monkeypatch.setitem(doc_check.GATE_ONLY, "tools/a_check.py --discover", ("local", "reads"))
    monkeypatch.setitem(doc_check.GATE_ONLY, "tools/a_check.py", ("ci", "reads the event"))

    errors = _parity(root)

    assert len(errors) == 1
    assert "runs tools/a_check.py --fast and no workflow" in errors[0]
    assert "record `tools/a_check.py --fast` in" in errors[0]


def test_a_scheduled_workflow_is_not_the_merge_gate(tmp_path: Path) -> None:
    """A branch can merge without a monthly run ever having looked at it."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py", "python3 tools/b_check.py"],
        workflows={
            "quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py"]),
            "drift.yml": (SCHEDULED_WORKFLOW, ["python3 tools/b_check.py"]),
        },
    )

    assert any("tools/b_check.py and no workflow" in m for m in _parity(root))


def test_a_second_pull_request_workflow_does_count(tmp_path: Path) -> None:
    """`pr-title.yml` is why: one script's whole coverage is a workflow of its own."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py", "python3 tools/title_check.py"],
        workflows={
            "quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py"]),
            "pr-title.yml": (GATING_WORKFLOW, ["python3 tools/title_check.py"]),
        },
    )

    assert _parity(root) == []


def test_the_inline_trigger_list_is_read_too(tmp_path: Path) -> None:
    """`on: [push, pull_request]` gates merges exactly as the block form does.

    Reading only the block form would have reported a workflow written this way
    as gating nothing, which is a wrong answer rather than a missing one.
    """
    inline = GATING_WORKFLOW.replace(
        "on:\n  push:\n    branches: [main]\n  pull_request:\n", "on: [push, pull_request]\n"
    )
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py"],
        workflows={
            "quality.yml": (inline, ["python3 tools/a_check.py", "python3 tools/b_check.py"])
        },
    )

    assert any("runs tools/b_check.py and `make check` does not" in m for m in _parity(root))


@pytest.mark.parametrize(
    "trigger",
    [
        "on:\n  - push\n  - pull_request\n",
        "on:\n  pull_request:  # every pull request\n",
        "on:\n  pull_request: {branches: [main]}\n",
        "on:  # what starts this workflow\n  pull_request:\n",
        "on: &triggers\n  pull_request:\n",
        "on: {push: {branches: [main]}, pull_request: }\n",
        "on:\n  [push, pull_request]\n",
        "on:\n    pull_request:\n",
    ],
)
def test_each_spelling_of_a_pull_request_trigger_is_the_merge_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, trigger: str
) -> None:
    """Each spelling YAML allows `on:` is read as the trigger it is (`PL-848V`).

    `PULL_REQUEST_TRIGGER_RE` matched a bare `pull_request:` key and nothing
    else, so a workflow spelled any of these ways gated nothing, and a script
    only it ran read as missing from the merge gate (`PL-PZP7`, `PL-S3XS`).
    """
    monkeypatch.setattr(doc_check, "default_branch", lambda root: "main")
    # Braces doubled, since `_parity_repo` formats the steps into the template.
    workflow = GATING_WORKFLOW.replace(
        "on:\n  push:\n    branches: [main]\n  pull_request:\n",
        trigger.replace("{", "{{").replace("}", "}}"),
    )
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py"],
        workflows={
            "quality.yml": (workflow, ["python3 tools/a_check.py", "python3 tools/b_check.py"])
        },
    )

    assert any("runs tools/b_check.py and `make check` does not" in m for m in _parity(root))


def test_a_branch_filter_leaving_the_default_branch_out_is_no_merge_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pull request onto the default branch never runs it, so it gates no merge (`PL-C72H`)."""
    monkeypatch.setattr(doc_check, "default_branch", lambda root: "main")
    release = GATING_WORKFLOW.replace(
        "  pull_request:\n", "  pull_request:\n    branches: ['releases/**']\n"
    )
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py", "python3 tools/b_check.py"],
        workflows={
            "quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py"]),
            "release.yml": (release, ["python3 tools/b_check.py"]),
        },
    )

    assert any(
        "runs tools/b_check.py and no workflow triggered by a pull request" in m
        for m in _parity(root)
    )


def test_a_branch_filter_with_no_default_branch_to_match_is_declined(tmp_path: Path) -> None:
    """A checkout naming no default branch cannot say whether the filter admits it.

    `_repo` builds no git repository, so the default branch is a guess here, and
    a guess is not matched against (`PL-C72H`).
    """
    release = GATING_WORKFLOW.replace(
        "  pull_request:\n", "  pull_request:\n    branches: [main]\n"
    )
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py"],
        workflows={"quality.yml": (release, ["python3 tools/b_check.py"])},
    )
    report = doc_check.Report()
    doc_check.check_gate_parity(root, report)

    assert report.errors == []
    assert any("no branch was named to match it against" in line for line in report.declined)


def test_a_path_that_does_not_exist_is_not_a_gate(tmp_path: Path) -> None:
    """The rule reads the tree, so a `.py` written as an argument is not swept in."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py"],
        workflows={"quality.yml": (GATING_WORKFLOW, ["python3 tools/a_check.py"])},
    )
    (root / "Makefile").write_text(
        ".PHONY: check\ncheck:\n\tpython3 tools/a_check.py\n\techo deleted/gone.py\n",
        encoding="utf-8",
    )

    assert _parity(root) == []


def test_third_party_programs_are_left_to_the_checks_that_compare_them(tmp_path: Path) -> None:
    """`ruff`, `mypy`, `pytest` and `uv` are reconciled line by line or not at all.

    `check_coverage_gate` holds the pytest line to CI's and `check_ruff_cache`
    holds the Makefile's `ruff check` to its flag. Sweeping them in here would
    report `uv sync` and `sudo apt-get install` as gates.
    """
    root = _parity_repo(
        _repo(tmp_path),
        local=["uv run mypy", "uv run ruff check --no-cache .", "python3 tools/a_check.py"],
        workflows={
            "quality.yml": (
                GATING_WORKFLOW,
                ["sudo apt-get install -y libegl1", "python3 tools/a_check.py"],
            )
        },
    )

    assert _parity(root) == []


def test_a_recipe_comment_does_not_end_the_target(tmp_path: Path) -> None:
    """This Makefile carries a paragraph of reasoning above almost every command.

    Reading a comment line as the end of the recipe would have found one script
    under `check` where there are fifteen, and reported the rest as CI-only.
    """
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py", "python3 tools/b_check.py"],
        workflows={
            "quality.yml": (
                GATING_WORKFLOW,
                ["python3 tools/a_check.py", "python3 tools/b_check.py"],
            )
        },
    )
    (root / "Makefile").write_text(
        ".PHONY: check\ncheck:\n\tpython3 tools/a_check.py\n"
        "# Why the next line is here, at length.\n#\n# And a second paragraph.\n"
        "\tpython3 tools/b_check.py\n",
        encoding="utf-8",
    )

    assert _parity(root) == []


def test_a_prerequisite_target_counts_as_part_of_the_gate(tmp_path: Path) -> None:
    """`check: sync` here, and what `sync` runs is part of what `make check` runs."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/a_check.py"],
        workflows={
            "quality.yml": (
                GATING_WORKFLOW,
                ["python3 tools/a_check.py", "python3 tools/b_check.py"],
            )
        },
    )
    (root / "Makefile").write_text(
        ".PHONY: sync check\nsync:\n\tpython3 tools/b_check.py\n"
        "check: sync\n\tpython3 tools/a_check.py\n",
        encoding="utf-8",
    )

    assert _parity(root) == []


def test_a_checkout_with_no_workflows_is_left_alone(tmp_path: Path) -> None:
    root = _parity_repo(_repo(tmp_path), local=["python3 tools/a_check.py"], workflows={})

    assert _parity(root) == []


def test_this_repository_runs_one_set_of_scripts_on_both_gates() -> None:
    # The rule against the real tree rather than a fixture: this is the one that
    # catches a check wired into `make check` and never added to CI, which three
    # of them were (`PL-PBP5`).
    report = doc_check.Report()
    doc_check.check_gate_parity(Path(__file__).resolve().parents[2], report)

    assert report.errors == []


# --- resident instructions --------------------------------------------------


SCOPED_RULE = """---
paths:
  - "src/**"
---

# Scoped

One line.
"""

UNSCOPED_RULE = """# Unscoped

One line.
"""

CLAUDE_BODY = "# Rules\n\nOne.\n"

# One line of body text long enough that adding or removing it is a rule
# arriving or leaving rather than a wording fix. Derived from the floor rather
# than written out, so these tests cannot drift away from the constant they are
# about.
RULE_LINE = "R" * doc_check.MATERIAL_RESIDENT_DELTA + "\n"


def _instructed(root: Path, *, claude: str = CLAUDE_BODY, **rules: str) -> Path:
    """Add the instruction files a session loads at launch."""
    (root / "CLAUDE.md").write_text(claude, encoding="utf-8")
    if rules:
        (root / ".claude" / "rules").mkdir(parents=True, exist_ok=True)
        for name, body in rules.items():
            (root / ".claude" / "rules" / f"{name}.md").write_text(body, encoding="utf-8")
    return root


def _resident_names(root: Path) -> set[str]:
    return {row.name for row in doc_check.measure_resident(root)}


def _on_main(root: Path) -> None:
    """Commit the current tree as the default branch this check compares against."""
    _git_init(root)
    subprocess.run(("git", "branch", "-M", "main"), cwd=root, check=True, capture_output=True)


def test_a_path_scoped_rule_is_not_resident(tmp_path: Path) -> None:
    """`paths:` frontmatter defers a rule to the sessions that match it."""
    root = _instructed(_repo(tmp_path), scoped=SCOPED_RULE, always=UNSCOPED_RULE)

    assert _resident_names(root) == {"CLAUDE.md", ".claude/rules/always.md"}


def test_frontmatter_without_a_paths_key_is_still_resident(tmp_path: Path) -> None:
    """Other frontmatter does not defer a rule; only `paths:` does."""
    root = _instructed(_repo(tmp_path), other="---\nname: x\n---\n\nBody.\n")

    assert ".claude/rules/other.md" in _resident_names(root)


def test_an_unterminated_frontmatter_block_is_not_read_as_scoped(tmp_path: Path) -> None:
    root = _instructed(_repo(tmp_path), broken="---\npaths:\n  - src\n\nBody with no close.\n")

    assert ".claude/rules/broken.md" in _resident_names(root)


def test_nested_rule_directories_are_measured(tmp_path: Path) -> None:
    """Claude Code discovers `.claude/rules/**.md` recursively, so this does too."""
    root = _instructed(_repo(tmp_path))
    nested = root / ".claude" / "rules" / "backend"
    nested.mkdir(parents=True)
    (nested / "api.md").write_text(UNSCOPED_RULE, encoding="utf-8")

    assert ".claude/rules/backend/api.md" in _resident_names(root)


def test_a_repository_with_no_instruction_files_reports_nothing(tmp_path: Path) -> None:
    assert doc_check.analyze(_repo(tmp_path)).resident is None


def test_growth_against_the_default_branch_is_an_advisory(tmp_path: Path) -> None:
    root = _instructed(_repo(tmp_path))
    _on_main(root)
    (root / "CLAUDE.md").write_text(CLAUDE_BODY + RULE_LINE * 2, encoding="utf-8")

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.growth == 2 * len(RULE_LINE)
    assert report.resident.deltas() == [("CLAUDE.md", 2 * len(RULE_LINE))]
    assert report.errors == []
    assert any("resident instructions grew 82 characters" in m for m in report.advisories)
    assert any("PL-H7XN" in m for m in report.advisories)
    assert any("PL-H7XN" in m and "docs/resident-instructions.md" in m for m in report.advisories)
    assert any("Never trim other resident text" in m for m in report.advisories)


def test_an_addition_inside_an_unwrapped_paragraph_cannot_report_as_unchanged(
    tmp_path: Path,
) -> None:
    """The defect this metric was moved off lines to fix, in its adding form.

    A resident file is not uniformly wrapped, so a paragraph on one physical
    line can absorb a rule's worth of new instruction without moving a single
    line. Measured on 2026-09-05, six commits in this repository's history had
    moved the resident text without moving a line at all, the largest of them
    by 409 characters (`PL-QV1F`).
    """
    paragraph = "# Rules\n\n" + "word " * 200 + "\n"
    root = _instructed(_repo(tmp_path), claude=paragraph)
    _on_main(root)
    (root / "CLAUDE.md").write_text(paragraph[:-1] + "and " * 100 + "\n", encoding="utf-8")

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.growth == 400
    assert report.resident.total_lines == 3, "the line count is the one that did not move"
    assert "unchanged against" not in doc_check.format_check(report)
    assert any("resident instructions grew 400 characters" in m for m in report.advisories)


def test_a_cut_inside_an_unwrapped_paragraph_is_visible(tmp_path: Path) -> None:
    """The same defect in its cutting form: routing text out earns credit.

    Landing `PL-6SBB` cut the largest paragraph in `CLAUDE.md` by 433
    characters and the line-based metric printed "unchanged", so the routing
    pass the growth advisory itself demands could not be seen to have worked.
    """
    paragraph = "# Rules\n\n" + "word " * 200 + "\n"
    root = _instructed(_repo(tmp_path), claude=paragraph)
    _on_main(root)
    (root / "CLAUDE.md").write_text(paragraph[:-434] + "\n", encoding="utf-8")

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.growth == -433
    assert report.resident.total_lines == 3
    assert report.advisories == []
    assert "433 fewer characters than main" in doc_check.format_check(report)


def test_a_wording_fix_below_the_floor_raises_no_advisory(tmp_path: Path) -> None:
    """Characters resolve a term swap, which is noise the advisory must not carry.

    Firing on every typo would cost attention on every later run and teach a
    session to skim the line a real finding appears on. The change is still
    printed exactly; only the demand for a routing justification is withheld.
    """
    root = _instructed(_repo(tmp_path))
    _on_main(root)
    (root / "CLAUDE.md").write_text(CLAUDE_BODY.replace("One.", "One or two."), encoding="utf-8")

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.growth == 7
    assert report.advisories == []
    assert "7 more characters than main" in doc_check.format_check(report)


def test_a_wording_fix_alongside_real_growth_is_not_read_as_a_trim(tmp_path: Path) -> None:
    """The floor applies per file, or every two-file edit reads as paying for room."""
    root = _instructed(_repo(tmp_path), always=UNSCOPED_RULE)
    _on_main(root)
    (root / "CLAUDE.md").write_text(CLAUDE_BODY + RULE_LINE * 2, encoding="utf-8")
    (root / ".claude" / "rules" / "always.md").write_text(
        UNSCOPED_RULE.replace("One line.", "One lin."), encoding="utf-8"
    )

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.growth == 2 * len(RULE_LINE) - 1
    assert report.resident.deltas() == [("CLAUDE.md", 82), (".claude/rules/always.md", -1)]
    assert report.resident.material_deltas() == [("CLAUDE.md", 82)]
    assert any("resident instructions grew 81 characters" in m for m in report.advisories)
    assert not any("both grew and shrank" in m for m in report.advisories)


def test_shrinking_is_reported_but_is_not_an_advisory(tmp_path: Path) -> None:
    """A routing pass that moves a rule out must not read as a finding."""
    root = _instructed(_repo(tmp_path), always="# Unscoped\n\n" + RULE_LINE)
    _on_main(root)
    (root / ".claude" / "rules" / "always.md").write_text(SCOPED_RULE, encoding="utf-8")

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.growth == -53
    assert report.advisories == []
    assert "53 fewer characters than main" in doc_check.format_check(report)


def test_a_trim_that_pays_for_an_addition_is_an_advisory_at_net_zero(tmp_path: Path) -> None:
    """The outcome a size limit would have forced, arriving without a limit.

    Growth and shrinkage sum into one total, so resident text cut to make room
    for an addition reports as no growth at all and the diff reads as free.
    """
    root = _instructed(_repo(tmp_path), always="# Unscoped\n" + RULE_LINE * 2)
    _on_main(root)
    (root / "CLAUDE.md").write_text(CLAUDE_BODY + RULE_LINE * 2, encoding="utf-8")
    (root / ".claude" / "rules" / "always.md").write_text("# Unscoped\n", encoding="utf-8")

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.growth == 0
    assert not any("grew 0 characters" in m for m in report.advisories)
    assert any("both grew and shrank" in m for m in report.advisories)
    assert any("PL-BKQW" in m for m in report.advisories)
    assert any("PL-BKQW" in m and "docs/resident-instructions.md" in m for m in report.advisories)
    assert report.errors == []


def test_growth_alongside_a_trim_raises_both_advisories(tmp_path: Path) -> None:
    """The trim is a finding on its own, not something the growth line covers."""
    root = _instructed(_repo(tmp_path), always="# Unscoped\n" + RULE_LINE)
    _on_main(root)
    (root / "CLAUDE.md").write_text(CLAUDE_BODY + RULE_LINE * 3, encoding="utf-8")
    (root / ".claude" / "rules" / "always.md").write_text("# Unscoped\n", encoding="utf-8")

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.growth == 2 * len(RULE_LINE)
    assert any("resident instructions grew 82 characters" in m for m in report.advisories)
    assert any("both grew and shrank" in m for m in report.advisories)


def test_an_unchanged_total_is_reported_as_unchanged(tmp_path: Path) -> None:
    root = _instructed(_repo(tmp_path))
    _on_main(root)

    report = doc_check.analyze(root)

    assert report.advisories == []
    assert "unchanged against main" in doc_check.format_check(report)


def test_a_checkout_with_no_default_branch_still_reports_the_total(tmp_path: Path) -> None:
    """The comparison goes missing, not the measurement, and it says so."""
    root = _instructed(_repo(tmp_path))

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.total == len(CLAUDE_BODY)
    assert report.resident.growth is None
    assert report.advisories == []
    assert "no default branch here to compare against" in doc_check.format_check(report)


def test_the_total_is_printed_even_when_nothing_else_fired(tmp_path: Path) -> None:
    report = doc_check.analyze(_instructed(_repo(tmp_path)))
    printed = doc_check.format_check(report)

    assert "resident instructions: 14 characters over 3 lines loaded at launch" in printed
    assert "chars/lines: CLAUDE.md 14/3" in printed
    assert "all resolve" in printed


def test_resident_line_names_the_instruction_file_subtotal(tmp_path: Path) -> None:
    """The line names the instruction files alone, the basis `CLAUDE.md`'s series is on.

    A skill's description is payload a session carries, and is counted in the
    total, but the series was taken before it was. Compared with the whole
    total, the description reads as growth (`PL-DXF0`).
    """
    root = _instructed(_repo(tmp_path))
    skill = root / ".claude" / "skills" / "demo" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: demo\ndescription: Use it to demo.\n---\n\nBody.\n")

    report = doc_check.analyze(root)
    printed = doc_check.format_check(report)

    assert report.resident is not None
    assert report.resident.instruction_total == len(CLAUDE_BODY)
    assert report.resident.total > report.resident.instruction_total
    assert (
        f"the instruction files alone come to {len(CLAUDE_BODY)} characters, against a cap of "
        f"{doc_check.RESIDENT_CAP}"
    ) in printed


def _cap_errors(report: doc_check.Report) -> list[str]:
    return [message for message in report.errors if "RESIDENT_CAP" in message]


def test_instruction_files_at_the_cap_pass_and_one_character_over_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cap is a count of characters, so one more character is over it (`PL-G3KZ`)."""
    monkeypatch.setattr(doc_check, "RESIDENT_CAP", len(CLAUDE_BODY))
    root = _instructed(_repo(tmp_path))

    assert _cap_errors(doc_check.analyze(root)) == []

    (root / "CLAUDE.md").write_text(CLAUDE_BODY + "x", encoding="utf-8")
    found = _cap_errors(doc_check.analyze(root))

    assert len(found) == 1
    assert (
        f"hold {len(CLAUDE_BODY) + 1} characters, 1 more than the cap of {len(CLAUDE_BODY)}"
        in (found[0])
    )
    assert "Do not delete a rule to reach the number, and do not raise the cap." in found[0]


def test_a_rule_with_no_paths_counts_against_the_cap_and_a_scoped_one_does_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(doc_check, "RESIDENT_CAP", len(CLAUDE_BODY))
    scoped = _instructed(_repo(tmp_path / "scoped"), scoped=SCOPED_RULE)
    unscoped = _instructed(_repo(tmp_path / "unscoped"), unscoped=UNSCOPED_RULE)

    assert _cap_errors(doc_check.analyze(scoped)) == []
    assert len(_cap_errors(doc_check.analyze(unscoped))) == 1


def test_a_skill_description_is_printed_and_not_counted_against_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The sort that set the cap covered the instruction files alone."""
    monkeypatch.setattr(doc_check, "RESIDENT_CAP", len(CLAUDE_BODY))
    root = _instructed(_repo(tmp_path))
    skill = root / ".claude" / "skills" / "demo" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: demo\ndescription: Use it to demo.\n---\n\nBody.\n")

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.total > doc_check.RESIDENT_CAP
    assert _cap_errors(report) == []


@pytest.mark.parametrize(
    ("now", "refused"),
    [(99, False), (100, False), (101, True)],
    ids=["lowered", "unchanged", "raised"],
)
def test_a_cap_above_the_default_branch_s_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, now: int, refused: bool
) -> None:
    """The cap only goes down, so the default branch's value is the most it can be."""
    root = _instructed(_repo(tmp_path))
    home = root / doc_check.RESIDENT_CAP_HOME
    home.parent.mkdir(parents=True, exist_ok=True)
    home.write_text("RESIDENT_CAP = 100\n", encoding="utf-8")
    _on_main(root)
    monkeypatch.setattr(doc_check, "RESIDENT_CAP", now)

    found = _cap_errors(doc_check.analyze(root))

    if refused:
        assert len(found) == 1
        assert "is 101, and main holds 100" in found[0]
        assert "set it to 100 or lower" in found[0]
    else:
        assert found == []


@pytest.mark.parametrize(
    "source",
    ["OTHER = 100\n", "RESIDENT_CAP = (\n", 'RESIDENT_CAP = "100"\n', "RESIDENT_CAP = True\n"],
    ids=["no cap", "does not parse", "not a number", "a boolean"],
)
def test_a_default_branch_that_states_no_cap_is_not_compared(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    """Every default branch from before the cap holds none, and that is not a raise."""
    root = _instructed(_repo(tmp_path))
    home = root / doc_check.RESIDENT_CAP_HOME
    home.parent.mkdir(parents=True, exist_ok=True)
    home.write_text(source, encoding="utf-8")
    _on_main(root)
    monkeypatch.setattr(doc_check, "RESIDENT_CAP", 10**6)

    assert _cap_errors(doc_check.analyze(root)) == []


def test_a_one_character_file_is_reported_in_the_singular(tmp_path: Path) -> None:
    """`_plural` sits two lines from this line and it did not always use it."""
    report = doc_check.analyze(_instructed(_repo(tmp_path), claude="x"))

    printed = doc_check.format_check(report)

    assert "resident instructions: 1 character over 1 line loaded at launch" in printed


@pytest.mark.reads_item_store
def test_this_repository_reports_its_own_resident_total(this_repository: doc_check.Report) -> None:
    """The real tree, not only a fixture: the number has to be about this file.

    `apparatus-standard.md` is the path-scoped exemplar rather than any other:
    `CLAUDE.md` requires it to stay out of the resident set (`PL-6SBB`), so it
    cannot drift into it the way `expert-review.md` did (`PL-WWDT`).
    """
    resident = this_repository.resident

    assert resident is not None
    measured = {row.name: row for row in resident.files}
    assert measured["CLAUDE.md"].characters > measured["CLAUDE.md"].lines > 0
    assert ".claude/rules/apparatus-standard.md" not in measured
    assert ".claude/rules/instruction-writing.md" in measured
    assert ".claude/rules/expert-review.md" in measured
    # No read comes before a brief, a commit or a reply, so a `paths:` scope
    # would silently stop the plain-writing rule reaching them (`PL-8ZTQ`).
    assert ".claude/rules/plain-writing.md" in measured


# Two payloads reach every session at launch and are resent on every turn, and
# until `PL-44DG` nothing counted either: the SessionStart hook's output and
# each skill's description frontmatter. Measured 2026-09-21 they were 4,169 and
# 625 characters against a reported total of 66,773, so the one gauge the
# project consults about resident size was 7.2% low.

SKILLED = """---
name: worked
description: A description a session is shown before it invokes anything.
---

# worked

A body, which loads only once the skill fires.
"""


def _with_skill(root: Path, name: str = "worked", text: str = SKILLED) -> Path:
    directory = root / ".claude" / "skills" / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "SKILL.md").write_text(text, encoding="utf-8")
    return root


def _with_digest(root: Path, emits: str = "queue: 3 open\n", exit_code: int = 0) -> Path:
    """A SessionStart hook that emits a known payload."""
    hooks = root / ".claude" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    # Emitted from a file rather than inlined into the script, so the payload
    # reaches stdout byte for byte: a shell quoting the text would be a test
    # of the quoting.
    (hooks / "payload.txt").write_text(emits, encoding="utf-8")
    hook = hooks / "docket-digest.sh"
    hook.write_text(
        f'#!/usr/bin/env bash\ncat "$(dirname "$0")/payload.txt"\nexit {exit_code}\n',
        encoding="utf-8",
    )
    hook.chmod(0o755)
    return root


def test_a_skill_description_is_resident_and_its_body_is_not(tmp_path: Path) -> None:
    """Claude Code lists every skill's description before one has been invoked.

    So the frontmatter loads at launch and the body does not, and counting the
    file would overstate the launch payload by eight times here.
    """
    root = _with_skill(_instructed(_repo(tmp_path)))

    rows = {row.name: row.characters for row in doc_check.measure_resident(root)}

    assert ".claude/skills/worked/SKILL.md (description)" in rows
    assert ".claude/skills/worked/SKILL.md" not in rows
    block = SKILLED.split("---\n")[1].rstrip("\n")
    assert rows[".claude/skills/worked/SKILL.md (description)"] == len(block)


def test_a_skill_file_with_no_frontmatter_is_not_resident(tmp_path: Path) -> None:
    """Nothing is listed for it, so nothing of it loads at launch."""
    root = _with_skill(_instructed(_repo(tmp_path)), text="# worked\n\nA body.\n")

    assert _resident_names(root) == {"CLAUDE.md"}


def test_a_skills_file_that_is_not_a_skill_md_is_not_resident(tmp_path: Path) -> None:
    """A mode file loads when the skill reads it, which is not at launch."""
    root = _with_skill(_instructed(_repo(tmp_path)))
    modes = root / ".claude" / "skills" / "worked" / "modes"
    modes.mkdir()
    (modes / "one.md").write_text("---\nname: x\n---\n\nBody.\n", encoding="utf-8")

    assert ".claude/skills/worked/modes/one.md (description)" not in _resident_names(root)
    assert ".claude/skills/worked/modes/one.md" not in _resident_names(root)


def test_a_widened_skill_description_is_growth_like_any_other(tmp_path: Path) -> None:
    """The half of the undercount a git ref can reproduce, so it is compared."""
    root = _with_skill(_instructed(_repo(tmp_path)))
    _on_main(root)
    _with_skill(root, text=SKILLED.replace("anything.", "anything, " + "D" * 80 + "."))

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.growth == 82
    assert any("grew 82 characters" in message for message in report.advisories)


def test_the_session_start_digest_is_counted(tmp_path: Path) -> None:
    """The payload that grows on its own, and that nothing counted.

    It carries the dead-ends list and scales with the store, so it is the one
    component of resident cost that can rise without any edit to an
    instruction file - which is exactly what a size gauge is for.
    """
    root = _with_digest(_instructed(_repo(tmp_path)), emits="branch: main\nqueue: 3 open\n")

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.total == len(CLAUDE_BODY) + len("branch: main\nqueue: 3 open\n")
    assert ".claude/hooks/docket-digest.sh (output) 27/2" in doc_check.format_check(report)
    assert report.declined == []


def test_the_digest_is_left_out_of_the_growth_comparison(tmp_path: Path) -> None:
    """A store that grew is not an instruction file that grew.

    `git show <ref>:<path>` returns a hook's source and never its output, so
    there is no baseline for this row. Compared, it would read as growth of
    its whole size on the first run and then forever; left out, the printed
    total is true and the advisory still means what it says.
    """
    root = _with_digest(_instructed(_repo(tmp_path)), emits="short\n")
    _on_main(root)
    _with_digest(root, emits="much longer output " + "L" * 400 + "\n")

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.growth == 0
    assert report.resident.total == len(CLAUDE_BODY) + len("much longer output " + "L" * 400 + "\n")
    assert report.advisories == []


def test_a_digest_that_will_not_run_is_declined_rather_than_dropped(tmp_path: Path) -> None:
    """A total short by four thousand characters with nothing saying so is the
    partial reading handed over as a complete one that the apparatus floor
    refuses."""
    root = _with_digest(_instructed(_repo(tmp_path)), emits="anything\n", exit_code=1)

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.resident.total == len(CLAUDE_BODY)
    assert any("docket-digest.sh adds to every session" in m for m in report.declined)
    assert "1 not checked" in doc_check.format_check(report)


def test_no_digest_leaves_the_hook_unrun_and_says_its_size_was_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The guard on a push asks for this, because the digest took 30 of its 100 s (`PL-52VK`)."""
    root = _with_digest(_instructed(_repo(tmp_path)))
    ran = root / "ran"
    hook = root / doc_check.DIGEST_HOOK
    hook.write_text(f'#!/usr/bin/env bash\ntouch "{ran}"\necho "queue: 3 open"\n', encoding="utf-8")

    assert doc_check.main(["check", "--root", str(root), "--no-digest"]) == 0

    printed = capsys.readouterr().out
    assert not ran.exists()
    assert (
        "what .claude/hooks/docket-digest.sh adds to every session: `--no-digest` says not to "
        "run it, so the resident total below counts the instruction files alone"
    ) in printed

    assert doc_check.main(["check", "--root", str(root)]) == 0
    assert ran.exists()


def test_a_run_asks_git_once_for_the_tracked_files_and_for_the_default_branch_s_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each git process costs about 55 ms in a project container (`PL-52VK`).

    One process per reader of the tree and one per instruction file came to 97
    of the 129 this tool started for itself on this repository.
    """
    root = _instructed(_repo(tmp_path), scoped=SCOPED_RULE, always=UNSCOPED_RULE)
    _on_main(root)
    started: list[list[str]] = []
    popen = subprocess.Popen

    class Counted(popen):  # type: ignore[valid-type, misc]
        def __init__(self, args: Sequence[str], *rest: Any, **options: Any) -> None:
            started.append(list(args))
            super().__init__(args, *rest, **options)

    monkeypatch.setattr(subprocess, "Popen", Counted)

    report = doc_check.analyze(root)

    asked = [args[1] for args in started if args[0] == "git"]
    assert asked.count("ls-files") == 1
    assert asked.count("cat-file") == 1
    assert "show" not in asked
    assert report.resident is not None
    assert report.resident.growth == 0


def test_a_tree_with_no_digest_hook_claims_nothing_about_one(tmp_path: Path) -> None:
    """Most projects have no such hook; that is not a reading that went missing."""
    report = doc_check.analyze(_instructed(_repo(tmp_path)))

    assert report.declined == []
    assert report.resident is not None
    assert report.resident.runtime == ()


def test_this_repository_still_has_the_hook_the_count_reads(tmp_path: Path) -> None:
    """A rename would drop four thousand characters out of the total in silence.

    `measure_digest` returns `None` for a hook that is not there, and the
    declined line is guarded on the file existing - correctly, since a project
    without one is owed no explanation. That leaves a rename here invisible,
    and this is the assertion that catches it. Paired with the settings entry,
    because a hook that exists and is not registered reaches no session
    either.
    """
    repo = Path(__file__).resolve().parents[2]

    assert (repo / doc_check.DIGEST_HOOK).is_file()
    settings = (repo / ".claude" / "settings.json").read_text(encoding="utf-8")
    assert doc_check.DIGEST_HOOK in settings
    assert "SessionStart" in settings


# --- instructions loaded on demand -------------------------------------------


SKILL_BODY = """---
name: thing
description: Do the thing.
---

# thing

One line.
"""


def _on_demand_names(root: Path) -> set[str]:
    return {row.name for row in doc_check.measure_on_demand(root)}


def _skilled(root: Path, name: str = "thing", body: str = SKILL_BODY) -> Path:
    directory = root / ".claude" / "skills" / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "SKILL.md").write_text(body, encoding="utf-8")
    return root


def test_a_skill_is_measured_on_demand_and_never_as_resident(tmp_path: Path) -> None:
    """The blind spot this exists to close: a skill loads, and nothing counted it."""
    root = _skilled(_instructed(_repo(tmp_path)))

    assert ".claude/skills/thing/SKILL.md" in _on_demand_names(root)
    assert ".claude/skills/thing/SKILL.md" not in _resident_names(root)


def test_a_rule_is_counted_in_exactly_one_of_the_two_sets(tmp_path: Path) -> None:
    """`paths:` decides which set a rule lands in, and nothing lands in both.

    Double-counting would not fail anything - neither total gates a build - so
    only a test says whether the two numbers can be read side by side at all.
    """
    root = _instructed(_repo(tmp_path), scoped=SCOPED_RULE, always=UNSCOPED_RULE)

    assert ".claude/rules/scoped.md" in _on_demand_names(root)
    assert ".claude/rules/scoped.md" not in _resident_names(root)
    assert ".claude/rules/always.md" in _resident_names(root)
    assert ".claude/rules/always.md" not in _on_demand_names(root)


def test_the_worker_instructions_are_measured_on_demand(tmp_path: Path) -> None:
    """A worker run loads them in full; no other session loads them at all."""
    root = _instructed(_repo(tmp_path))
    (root / "docs" / "worker.md").write_text("# Worker\n\nOne line.\n", encoding="utf-8")

    assert "docs/worker.md" in _on_demand_names(root)


def test_a_tree_with_nothing_loadable_on_demand_reports_nothing(tmp_path: Path) -> None:
    assert doc_check.analyze(_instructed(_repo(tmp_path))).on_demand is None


def test_a_rule_routed_into_a_skill_moves_both_totals(tmp_path: Path) -> None:
    """The exact move the resident advisory could not see (`PL-JQVB`).

    Routing a rule out of `CLAUDE.md` and into a skill is the answer
    `CLAUDE.md`'s four dispositions prefer, so nothing here is an advisory. The
    defect was that only one side of it was ever reported: the resident total
    fell and the text it held reappeared nowhere, which reads as a deletion.
    """
    root = _skilled(_instructed(_repo(tmp_path), claude=CLAUDE_BODY + RULE_LINE * 2))
    _on_main(root)
    (root / "CLAUDE.md").write_text(CLAUDE_BODY, encoding="utf-8")
    _skilled(root, body=SKILL_BODY + RULE_LINE * 2)

    report = doc_check.analyze(root)

    assert report.resident is not None
    assert report.on_demand is not None
    assert report.resident.growth == -2 * len(RULE_LINE)
    assert report.on_demand.growth == 2 * len(RULE_LINE)
    assert report.on_demand.deltas() == [(".claude/skills/thing/SKILL.md", 2 * len(RULE_LINE))]


def test_the_two_totals_are_reported_separately_and_never_summed(tmp_path: Path) -> None:
    """A skill that never fires costs a session nothing, so one figure would lie."""
    root = _skilled(_instructed(_repo(tmp_path)))

    rendered = doc_check.format_check(doc_check.analyze(root))

    assert "resident instructions:" in rendered
    assert "instructions loaded on demand:" in rendered


@pytest.mark.reads_item_store
def test_this_repository_measures_its_own_skill_on_demand(
    this_repository: doc_check.Report,
) -> None:
    """Run against the real tree: the `docket` skill is the text this was built for.

    Marked like the other two tests that read `this_repository`. The first of
    them to run does the analysis, which reads the store, and which test that
    is depends on how the run deals them (`PL-DXD4`).
    """
    on_demand = this_repository.on_demand

    assert on_demand is not None
    measured = {row.name: row for row in on_demand.files}
    assert ".claude/skills/docket/SKILL.md" in measured
    assert ".claude/rules/apparatus-standard.md" in measured
    assert ".claude/rules/instruction-writing.md" not in measured


# --- math delimiters --------------------------------------------------------


def _math_errors(root: Path, name: str, body: str) -> list[str]:
    """Errors from the math rules alone, for one markdown file added to a repo."""
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    report = doc_check.Report()
    doc_check.check_math_delimiters(root, report)
    return report.errors


def test_math_latex_inline_delimiters_are_reported(tmp_path: Path) -> None:
    r"""`\(t\)` reaches a GitHub page as the literal text `(t)`.

    CommonMark escapes the backslash before any math parser runs, so nothing
    raises and nothing looks wrong in the source - the rendered page simply
    shows parentheses where a symbol belongs.
    """
    errors = _math_errors(
        tmp_path / "repo", "docs/NOTE.md", "The step \\(\\Delta t\\) is explicit.\n"
    )

    assert len(errors) == 2
    assert all("docs/NOTE.md:1" in error for error in errors)
    assert any("does not render" in error for error in errors)


# --- list items a wrap opened -------------------------------------------------


def _wrapped_list_errors(root: Path, name: str, body: str) -> list[str]:
    """Errors from `check_wrapped_list_items` alone, for one Markdown file added to a repo."""
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    report = doc_check.Report()
    doc_check.check_wrapped_list_items(root, report)
    return report.errors


@pytest.mark.parametrize(
    ("body", "line"),
    [
        pytest.param(
            "It was decided on 2026-09-14. The design and its derivation\n"
            "landed on v0.4.x\n- `docs/MODEL.md` carries it.\n",
            3,
            id="a dash after a word, as PL-DSMK fixed in ROADMAP.md",
        ),
        pytest.param(
            "On Mapleson's rows, kidney + heart\n+ brain + liver is 3,820 ml/min.\n",
            2,
            id="a plus sign, as PL-T4FK fixed in docs/MODEL.md",
        ),
        pytest.param(
            "Each case, then *invalid at a version this build reads*\n- set aside unchanged.\n",
            2,
            id="a dash after emphasis, as docs/ARCHITECTURE.md held",
        ),
        pytest.param(
            "- **Kept.** the outgoing View's state is kept\n  - and not destroyed.\n",
            2,
            id="a one-line item carried on by a lower-case clause",
        ),
        pytest.param(
            "A paragraph.\n\nIt ends on the date (2026-09-05)\n- which was settled on fit.\n",
            4,
            id="a dash after a closing parenthesis",
        ),
    ],
)
def test_a_wrapped_clause_that_renders_as_a_list_item_is_refused(
    tmp_path: Path, body: str, line: int
) -> None:
    """`PL-LNNL`: a wrap that puts a list marker at a line start is refused at that line.

    CommonMark renders the rest of the sentence as a list item, which nothing
    in the raw text shows. Each case is the shape of a wrap fixed by hand.
    """
    errors = _wrapped_list_errors(tmp_path / "repo", "docs/NOTE.md", body)

    assert len(errors) == 1
    assert errors[0].startswith(f"docs/NOTE.md:{line} starts a line with a list marker")


@pytest.mark.parametrize(
    ("name", "body"),
    [
        pytest.param("docs/NOTE.md", "Captured on the way:\n- PL-8HSX: an audit.\n", id="a colon"),
        pytest.param(
            "docs/NOTE.md",
            "**Readers changed**\n- `app/controller.py`: `began_at_s`.\n",
            id="a label line, then code",
        ),
        pytest.param(
            "docs/NOTE.md",
            "**Riding along (queue only)**\n- Records `pr:` for six items.\n",
            id="a label line, then a capital",
        ),
        pytest.param(
            "docs/NOTE.md",
            "This is for the owner to decide, on the one-merge test.\n- Squash-merge it.\n",
            id="a sentence end",
        ),
        pytest.param(
            "docs/NOTE.md",
            "- PL-QYBW The axis is scaled by the peak - #959\n  - Its title is as filed.\n",
            id="a one-line item title, then a nested item",
        ),
        pytest.param(
            "docs/NOTE.md",
            "2. For each item, in turn:\n   - Do exactly what the brief says.\n",
            id="a numbered step that introduces its list",
        ),
        pytest.param(
            "docs/NOTE.md",
            "The design landed on v0.4.x\n\n- `docs/MODEL.md` carries it.\n",
            id="a blank line before the list",
        ),
        pytest.param(
            ".claude/rules/note.md",
            '---\npaths:\n  - "/src/**"\n---\n\n# Note\n',
            id="a YAML list in front matter",
        ),
        pytest.param(
            "docs/items/PL-T3ST-demo.md",
            "---\nid: PL-T3ST\nstatus: done\n---\n\nThe design landed on v0.4.x\n- and was kept.\n",
            id="a closed brief in the item store, left as a record",
        ),
    ],
)
def test_a_list_that_interrupts_a_paragraph_on_purpose_passes(
    tmp_path: Path, name: str, body: str
) -> None:
    """`PL-LNNL`: each form of the 21 lists that interrupt a paragraph on purpose passes.

    Each follows a line that ends a sentence or introduces the list, or a
    one-line label whose item opens with a capital or with code.
    """
    assert _wrapped_list_errors(tmp_path / "repo", name, body) == []


@pytest.mark.parametrize(
    ("status", "identifier", "refused"),
    [
        pytest.param("ready", "PL-T3ST", True, id="an open brief is refused"),
        pytest.param("blocked", "PL-B10K", True, id="a blocked brief is refused"),
        pytest.param("done", "PL-D0N3", False, id="a done brief is left as a record"),
        pytest.param("dropped", "PL-DRPD", False, id="a dropped brief is left as a record"),
    ],
)
def test_an_open_brief_with_a_wrapped_clause_is_refused_and_a_closed_one_passes(
    tmp_path: Path, status: str, identifier: str, refused: bool
) -> None:
    """`PL-XLYK`: the item store is read for wraps, but only its open briefs.

    A closed brief is a record of the tree its work was done against, which
    `.claude/rules/citation-drift.md` decides is not a finding. An open brief
    is where a session writes new prose, so a wrap there is refused at its line.
    """
    root = _repo(tmp_path)
    _item(
        root, f"{identifier}-demo", _brief(status, "The design landed on v0.4.x\n- and was kept.")
    )
    report = doc_check.Report()
    doc_check.check_wrapped_list_items(root, report)

    if refused:
        assert len(report.errors) == 1
        assert report.errors[0].startswith(
            f"docs/items/{identifier}-demo.md:7 starts a line with a list marker"
        )
    else:
        assert report.errors == []


# --- literal blocks that no page shows as prose (`PL-2B0B`) --------------------

#: A paragraph, then the same text as an indented code block and as an HTML
#: comment. CommonMark 0.31.2 reads the first block as code (§ 4.4) and the
#: second as an HTML block that GitHub does not render (§ 4.6).
LITERAL_BLOCKS = {
    "an indented code block": "An example:\n\n    {text}\n",
    "an HTML comment": "An example:\n\n<!--\n{text}\n-->\n",
}


def test_a_marker_in_an_indented_code_block_marks_nothing(tmp_path: Path) -> None:
    """`PL-2B0B`: an `absent:` marker shown as code is the format being shown.

    It neither declares the path absent nor is held to the tree. `PL-7454`
    (#1444) already made `_marker_lines` read a marker only where it opens an
    HTML block, so this pins that reading for an indented code block.
    """
    present = "The file `docs/MODEL.md` is here.\n\n    <!-- absent: docs/MODEL.md -->\n"
    assert _errors(_repo(tmp_path / "present", readme=f"{README}\n{present}")) == []

    missing = "There is no `setup.py` here.\n\n    <!-- absent: setup.py -->\n"
    errors = _errors(_repo(tmp_path / "missing", readme=f"{README}\n{missing}"))
    assert any("cites `setup.py`, which does not exist" in error for error in errors)


@pytest.mark.parametrize("block", sorted(LITERAL_BLOCKS))
def test_a_line_citation_in_an_indented_code_block_or_a_comment_is_not_held(
    tmp_path: Path, block: str
) -> None:
    """`PL-2B0B`: a line citation no page shows is not held to its file's length."""
    text = LITERAL_BLOCKS[block].format(text="see `src/anesthesia_sim/core/thing.py:900`")
    root = _repo(tmp_path, readme=f"{README}\n{text}")

    assert not [error for error in _errors(root) if "that file has" in error]


def test_tex_in_an_html_block_is_quiet(tmp_path: Path) -> None:
    """`PL-2B0B`: an HTML comment renders no math, so TeX inside it is not refused."""
    text = LITERAL_BLOCKS["an HTML comment"].format(text="The step \\(\\Delta t\\) is explicit.")

    assert _math_errors(tmp_path / "repo", "docs/NOTE.md", text) == []


@pytest.mark.parametrize("block", sorted(LITERAL_BLOCKS))
def test_a_claim_in_an_indented_code_block_or_a_comment_is_not_read(
    tmp_path: Path, block: str
) -> None:
    """`PL-2B0B`: a quotation no page shows claims nothing about the file it names."""
    text = LITERAL_BLOCKS[block].format(text='`docs/SRC.md`\'s "words it does not hold" is it.')
    root = _repo(tmp_path, readme=f"# Demo\n\n{text}")
    (root / "docs" / "SRC.md").write_text("## Heading\n\nOther words.\n", encoding="utf-8")

    assert _quotation_findings(root) == []


def test_a_worktree_under_claude_worktrees_is_not_walked(tmp_path: Path) -> None:
    """`PL-2P5L`: a worktree-isolated agent's copy failed the main checkout's run.

    The walk read the disk, so a file under `.claude/worktrees/` that git does
    not track was held to every rule as if the repository carried it. Read
    from the tracked files, the agent's copy is not this tree's, and the same
    text tracked here is still reported.
    """
    root = _repo(tmp_path)
    body = "The step \\(\\Delta t\\) is explicit.\n"
    (root / "docs" / "NOTE.md").write_text(body, encoding="utf-8")
    _git_init(root)
    copy = root / ".claude" / "worktrees" / "agent" / "docs" / "NOTE.md"
    copy.parent.mkdir(parents=True)
    copy.write_text(body, encoding="utf-8")

    report = doc_check.Report()
    doc_check.check_math_delimiters(root, report)

    assert report.errors
    assert all("docs/NOTE.md:1" in error for error in report.errors)
    assert not any(".claude/worktrees" in error for error in report.errors)


def test_math_latex_block_delimiters_are_reported(tmp_path: Path) -> None:
    errors = _math_errors(tmp_path / "repo", "docs/NOTE.md", "\\[F = 0.02\\]\n")

    assert len(errors) == 2


def test_frontmatter_is_not_scanned_for_math_delimiters(tmp_path: Path) -> None:
    """A `verify:` regex that escapes a parenthesis is a shell command, not LaTeX.

    GitHub hides frontmatter or shows it as a table, so there is no math there
    to render wrongly. Scanning it failed the run on `PL-6194`'s command and
    the only repair available was to contort a working regex (`PL-WTQ1`).
    """
    body = (
        "---\n"
        "id: PL-6194\n"
        "verify: uv run pytest && ! grep -rEq '=\\([a-z]*\\),?$' src/\n"
        "---\n"
        "\n"
        "**Problem.** x\n"
    )

    assert _math_errors(tmp_path / "repo", "docs/items/PL-6194-x.md", body) == []


def test_math_in_the_body_below_frontmatter_is_still_reported(tmp_path: Path) -> None:
    """The skip is the frontmatter's span and nothing else.

    A fix that silenced the whole file would be worse than the defect: the
    body of an item renders on GitHub like any other prose.
    """
    body = "---\nid: PL-6194\n---\n\nThe step \\(\\Delta t\\) is explicit.\n"

    errors = _math_errors(tmp_path / "repo", "docs/items/PL-6194-x.md", body)

    assert len(errors) == 2
    assert all("docs/items/PL-6194-x.md:5" in error for error in errors)


SUBJECT_PATTERN = 'SQUASH_SUBJECT_RE = r"\\(#(\\d+)\\)\\s*$"'


@pytest.mark.parametrize(
    ("name", "body"),
    [
        (
            "docs/NOTE.md",
            f"The subject pattern, indented as a code block:\n\n    {SUBJECT_PATTERN}\n",
        ),
        (
            "docs/items/PL-0000-demo.md",
            f"The subject pattern, indented as a code block:\n\n    {SUBJECT_PATTERN}\n",
        ),
        ("docs/NOTE.md", f"- An item, with a code block of its own:\n\n      {SUBJECT_PATTERN}\n"),
        ("docs/NOTE.md", f"- An item.\n\nThe list is closed.\n\n    {SUBJECT_PATTERN}\n"),
    ],
    ids=["document", "item", "inside a list item", "after a closed list"],
)
def test_math_in_an_indented_code_block_is_quiet(tmp_path: Path, name: str, body: str) -> None:
    """A regex shown as an indented code block is code, as a fenced one is.

    CommonMark defines the block: four columns past its container, not
    continuing a paragraph. Only fences were blanked, so the regex failed as
    LaTeX GitHub does not render (`PL-XGYH`). Inside a list item the four
    columns count from the item's content, so its code block sits at six.
    """
    assert _math_errors(tmp_path / "repo", name, body) == []


@pytest.mark.parametrize(
    "body",
    [
        "- An item.\n\n    Its second paragraph writes \\(t\\).\n",
        "- An item whose prose\n    wraps four in and writes \\(t\\).\n",
        "1. A step.\n\n    Its second paragraph writes \\(t\\).\n",
        "A paragraph\n    continued four in writes \\(t\\).\n",
    ],
    ids=["list item paragraph", "list item continuation", "ordered item", "paragraph continuation"],
)
def test_math_in_prose_indented_four_is_still_reported(tmp_path: Path, body: str) -> None:
    """Four spaces inside a list item, or under a paragraph, are prose, not code.

    The trap the indented-block rule has to avoid: blanking every line
    indented four would hide a real delimiter in an item's own paragraph, the
    way a false pass always hides - silently (`PL-XGYH`).
    """
    errors = _math_errors(tmp_path / "repo", "docs/NOTE.md", body)

    assert len(errors) == 2


def test_math_github_inline_syntax_is_quiet(tmp_path: Path) -> None:
    """The correct form must not fire: a checker that flags good writing gets disabled."""
    body = "The step $`\\Delta t`$ is explicit, and $`F_D`$ is the dialed fraction.\n"

    assert _math_errors(tmp_path / "repo", "docs/NOTE.md", body) == []


def test_math_expression_split_across_a_line_break_is_reported(tmp_path: Path) -> None:
    """Inline math is parsed within a line, so a reflowed span renders as text.

    This is the half of the defect that outlives the conversion: the delimiters
    are right, and a later paragraph rewrap breaks the render silently.
    """
    body = "Arterial blood holds no independent state: $`F_a \\equiv\nF_A`$ here.\n"

    errors = _math_errors(tmp_path / "repo", "docs/NOTE.md", body)

    assert len(errors) == 2
    assert "docs/NOTE.md:1" in errors[0]
    assert "docs/NOTE.md:2" in errors[1]
    assert all("split across a line break" in error for error in errors)


def test_math_broken_syntax_quoted_in_a_code_span_is_quiet(tmp_path: Path) -> None:
    """Writing *about* the defect is not committing it.

    The item recording this work quotes the broken delimiters a dozen times;
    a rule that cannot tell a quotation from a use would have to be deleted.
    """
    body = "Markdown wrote inline math as `` `\\(...\\)` ``, which GitHub ignores.\n"

    assert _math_errors(tmp_path / "repo", "docs/NOTE.md", body) == []


def test_a_math_span_a_wrapped_code_span_claims_reports_its_debris(tmp_path: Path) -> None:
    """A code span opened a line above closes on the math span's opening backtick.

    CommonMark reads the code span across the line ending (0.31.2 § 6.1), so
    the page shows `cmd --opt $` as code and the rest of the line as literal
    text, a backtick and a dollar included. Math spans were blanked a line at a
    time, before the code spans were read, so that debris went unreported
    (`PL-9TZH`).
    """
    body = "The `cmd\n--opt $`x`$ here.\n"

    errors = _math_errors(tmp_path / "repo", "docs/NOTE.md", body)

    assert len(errors) == 1
    assert errors[0].startswith("docs/NOTE.md:2 leaves ``$` unpaired")
    assert "a backtick a code span opened before it has claimed" in errors[0]


def test_dollars_in_two_code_spans_pair_as_no_math_span(tmp_path: Path) -> None:
    """The dollar ending one span and the one opening the next bracket prose, not math.

    A pattern for `$`...`$` read ahead of the code spans paired them and
    blanked the prose between, so a TeX delimiter there went unchecked
    (`PL-8NPN`). An inline expression is a code span with a `$` against each
    of its runs, and neither span here is one.
    """
    body = "Run `echo $` and then \\(t\\) `$ cost`.\n"

    errors = _math_errors(tmp_path / "repo", "docs/NOTE.md", body)

    assert len(errors) == 2
    assert all("writes math as" in error for error in errors)


def test_without_code_reads_a_span_wrapped_across_lines() -> None:
    """A wrapped span is blanked whole, and the prose after its close stays prose.

    `PL-Z8RS`. Read a line at a time, the wrapped span's closing run paired
    with the next span's opening run on its line, so the TeX delimiter between
    them was blanked as code and the math rules never saw it. The guard's math
    case below holds the same reading end to end, through the reported error.
    """
    lines = doc_check._without_code("A `wrapped\nspan` then \\(x\\) and `next`.\n")

    assert lines == [
        "A " + " " * len("`wrapped"),
        " " * len("span`") + " then \\(x\\) and " + " " * len("`next`") + ".",
    ]


def test_without_code_cuts_a_line_at_a_newline_alone() -> None:
    """A form feed or a U+2028 ends no line in CommonMark (0.31.2 § 2.1).

    Cut by `str.splitlines()`, the span holding the U+2028 was read as two
    lines, and every line the math rules reported below it stood one further
    down than it does (`PL-BBYJ`).
    """
    lines = doc_check._without_code("A `code\u2028span`\fthen prose.\nNext line.\n")

    assert lines == ["A " + " " * len("`code\u2028span`") + "\fthen prose.", "Next line."]


def test_math_fenced_sample_is_quiet(tmp_path: Path) -> None:
    body = "Before:\n\n```text\n\\(F_A\\) and \\[F = 0.02\\]\n```\n"

    assert _math_errors(tmp_path / "repo", "docs/NOTE.md", body) == []


@pytest.mark.parametrize(
    "body",
    [
        "The pattern\n``` `x` ``` cannot match.\nThe step \\(t\\) is read.\n\n```\ncode\n```\n",
        "```text\nnever closed\nThe step \\(t\\) is read.\n",
    ],
    ids=["code span at a line start", "fence nothing closes"],
)
def test_math_below_a_line_that_opens_no_block_is_still_reported(tmp_path: Path, body: str) -> None:
    """Neither line opens a fenced block, so the prose after it is read (`PL-92MY`).

    Toggled on either, the delimiter below went unread. A fence nothing closes
    costs at worst this loud error, which closing the fence repairs.
    """
    errors = _math_errors(tmp_path / "repo", "docs/NOTE.md", body)

    assert len(errors) == 2
    assert all("docs/NOTE.md:3" in error for error in errors)


def test_math_shell_snippet_is_not_an_unclosed_expression(tmp_path: Path) -> None:
    """A backtick against a dollar is ordinary in shell, and common in the queue."""
    body = 'Comparing `"$upstream..HEAD"` against a deleted tip overcounts.\n'

    assert _math_errors(tmp_path / "repo", "docs/NOTE.md", body) == []


def test_math_between_backtick_runs_of_unequal_length_is_reported(tmp_path: Path) -> None:
    r"""`PL-9L39`: two backticks are not closed by three, so the `\(t\)` is prose.

    The run-pairing regex closed a run with the first as long, inside a longer
    run as readily as alone, and blanked the delimiter GitHub renders as `(t)`.
    """
    body = "The step `` \\(t\\) ``` is read.\n"

    assert len(_math_errors(tmp_path / "repo", "docs/NOTE.md", body)) == 2


def test_math_display_fence_is_quiet(tmp_path: Path) -> None:
    """`$$` blocks are the supported block syntax and must not be touched."""
    body = "The circuit amount is:\n\n$$\nM_C = V_C F_C\n$$\n"

    assert _math_errors(tmp_path / "repo", "docs/NOTE.md", body) == []


def test_math_markdown_outside_the_documentation_globs_is_read(tmp_path: Path) -> None:
    """Rendering is not a claim held to the tree, so every markdown file counts.

    Seven queue items had copied the broken delimiters out of `docs/MODEL.md`,
    and `docs/items/` is not in `DOC_GLOBS`.
    """
    errors = _math_errors(tmp_path / "repo", "docs/items/PL-0000-demo.md", "Rate \\(Q_i\\).\n")

    assert len(errors) == 2
    assert all("docs/items/PL-0000-demo.md" in error for error in errors)


# --- frozen-list counts -----------------------------------------------------


GATE_SECTION = """## Next milestone: v0.4.0 - the teachable case

### Goal

To be teachable.

### Required scope

- Something.

### Debt gate: the frozen list

**Frozen 2026-08-25, the day this milestone was scoped, at two entries.**

Two entries were added later, per the note beneath this list.

*The loop is visibly broken without these — two entries:*

- PL-BBBB (S) The first thing
- PL-CCCC (S) The second thing

*Presentation safety — `safety`-classed, and the one entry that is not:*

*Stops new debt being introduced — three entries:*

- PL-DDDD (S) The third thing
- PL-FFFF **and PL-GGGG** (S) One problem under two ids
- PL-HHHH (S) The fifth thing

### Definition of done

- Everything above is done.

"""

GATE_ROADMAP = ROADMAP.replace("## Planned milestones", GATE_SECTION + "## Planned milestones")
VERSIONED_GATE_ROADMAP = VERSIONED_ROADMAP.replace(
    "## Planned milestones", GATE_SECTION + "## Planned milestones"
)


def _gate_errors(tmp_path: Path, roadmap: str = GATE_ROADMAP) -> list[str]:
    return [error for error in _errors(_repo(tmp_path, roadmap=roadmap)) if "frozen list" in error]


def test_the_gate_count_check_is_quiet_when_every_number_agrees(tmp_path: Path) -> None:
    assert _gate_errors(tmp_path) == []


def test_a_gate_group_holding_exactly_one_entry_may_say_so_in_the_singular(tmp_path: Path) -> None:
    """`1 entry` has to count, or a singleton group cannot be written at all.

    Requiring the plural left a one-item post-freeze addition with no correct
    form: `1 entries` is not English, and dropping the count stops the line
    being read as a heading, which silently folds its entry into the group
    above (`PL-L0K3`). Both halves are asserted here - the singular heading is
    accepted, and it is still held to what follows it.
    """
    roadmap = GATE_ROADMAP.replace(
        "- PL-HHHH (S) The fifth thing",
        "- PL-HHHH (S) The fifth thing\n\n"
        "*Added later — 1 entry:*\n\n"
        "- PL-JJJJ (S) The sixth thing",
    )

    assert _gate_errors(tmp_path, roadmap) == []


def test_a_singular_gate_group_heading_is_still_held_to_its_count(tmp_path: Path) -> None:
    """Accepting `entry` must not make the count unenforced under it."""
    roadmap = GATE_ROADMAP.replace(
        "- PL-HHHH (S) The fifth thing",
        "- PL-HHHH (S) The fifth thing\n\n"
        "*Added later — 1 entry:*\n\n"
        "- PL-JJJJ (S) The sixth thing\n"
        "- PL-KKKK (S) The seventh thing",
    )

    errors = _gate_errors(tmp_path, roadmap)

    assert any("says 1 entries, but 2 follow it" in error for error in errors)


def test_a_gate_group_heading_that_miscounts_the_entries_under_it_is_reported(
    tmp_path: Path,
) -> None:
    """The failure has to name both numbers, or it cannot be acted on."""
    roadmap = GATE_ROADMAP.replace("— three entries:*", "— four entries:*")

    errors = _gate_errors(tmp_path, roadmap)

    assert any("says 4 entries, but 3 follow it" in error for error in errors)


def test_a_gate_whose_group_counts_do_not_sum_to_the_list_is_reported(tmp_path: Path) -> None:
    """Every heading can be right about itself while the list has outgrown them.

    An entry admitted above the first group heading belongs to no group, so
    each heading still counts what follows it correctly and the total no
    longer matches.
    """
    roadmap = GATE_ROADMAP.replace(
        "*The loop is visibly broken without these — two entries:*",
        "- PL-JJJJ (S) Admitted into no group\n\n"
        "*The loop is visibly broken without these — two entries:*",
    )

    errors = _gate_errors(tmp_path, roadmap)

    assert any("count 5 entries between them, but the list holds 6" in error for error in errors)


def test_a_gate_heading_that_miscounts_item_ids_is_reported(tmp_path: Path) -> None:
    """Entries and ids are different numbers: one entry may hold two ids."""
    roadmap = GATE_ROADMAP.replace(
        "*Stops new debt being introduced — three entries:*",
        "*Stops new debt being introduced — three entries, three item ids:*",
    )

    errors = _gate_errors(tmp_path, roadmap)

    assert any("says 3 item ids, but the entries under it hold 4" in error for error in errors)


def test_a_stale_gate_count_in_the_version_table_is_reported(tmp_path: Path) -> None:
    roadmap = VERSIONED_GATE_ROADMAP.replace(
        "| v0.3.0 | Planned / scoped | Not out yet. |",
        "| v0.3.0 | Planned / scoped | Not out yet. |\n"
        "| v0.4.0 | Planned / scoped | Nine entries of teachable case. |",
    )

    errors = _gate_errors(tmp_path, roadmap)

    assert any(
        "the version table row for v0.4.0 says 9 entries, but its frozen list holds 5" in error
        for error in errors
    )


def test_a_stale_gate_count_in_the_timeline_is_reported(tmp_path: Path) -> None:
    roadmap = GATE_ROADMAP.replace(
        "| 2 | **v0.4.0 — the teachable case** | Scoped below. | 5 M |",
        "| 2 | **v0.4.0 — the teachable case** | Its own list of nine entries. | 5 M |",
    )

    errors = _gate_errors(tmp_path, roadmap)

    assert any(
        "the timeline row for v0.4.0 says 9 entries, but its frozen list holds 5" in error
        for error in errors
    )


def test_a_table_row_naming_another_release_gate_count_is_left_alone(tmp_path: Path) -> None:
    """A row may describe a list recorded under a different release.

    v0.3.0's timeline row says what Gate 0 holds, and Gate 0 is recorded under
    v0.4.0. Only the row's own naming cell decides which list it is claiming
    something about, so the number here is not read as v0.3.0's - which
    records no list at all - nor as v0.4.0's.
    """
    roadmap = GATE_ROADMAP.replace(
        "| 1 | **v0.3.0 — the foundation** | Gate 0. | 2 M |",
        "| 1 | **v0.3.0 — the foundation** | The nine entries of v0.4.0's gate. | 2 M |",
    )

    assert _gate_errors(tmp_path, roadmap) == []


def test_prose_about_some_entries_is_not_read_as_a_gate_count_heading(tmp_path: Path) -> None:
    """The count has to sit past the dash, where a heading puts it.

    "Two entries were added later" is a sentence about the list, not a heading
    over two of its entries, and reading it as one would report a list that is
    correct.
    """
    assert not any("says 2 entries" in error for error in _gate_errors(tmp_path))


def test_an_emphasised_note_stating_a_count_is_no_gate_group(tmp_path: Path) -> None:
    """`PL-8NPN`: the count has to sit inside the emphasis the line opens with.

    `GATE_GROUP_RE` ran past the closing `*` of `*Note.*`, so the sentence was
    read as a group heading over three entries and the list failed its counts.
    """
    roadmap = GATE_ROADMAP.replace(
        "- PL-HHHH (S) The fifth thing",
        "- PL-HHHH (S) The fifth thing\n\n"
        "*Note.* This list was frozen on 30 September - three entries were admitted later.",
    )

    assert _gate_errors(tmp_path, roadmap) == []


def test_a_group_heading_stating_no_gate_count_is_passed_over(tmp_path: Path) -> None:
    """Grouping the list without claiming a size is a shape the file uses."""
    errors = _gate_errors(tmp_path)

    assert errors == []
    assert "Presentation safety" in GATE_ROADMAP


def test_a_gate_count_written_in_digits_is_read(tmp_path: Path) -> None:
    """The file writes counts both ways; which one was reached for means nothing."""
    roadmap = GATE_ROADMAP.replace("— three entries:*", "— 4 entries:*")

    errors = _gate_errors(tmp_path, roadmap)

    assert any("says 4 entries, but 3 follow it" in error for error in errors)


def test_a_count_in_a_gate_subsection_heading_is_refused(tmp_path: Path) -> None:
    """A heading sits outside the only range `_gate_groups` reads.

    The frozen list stops at the first `###`, so a number written into a
    subsection heading below the gate is checked by nothing while reading
    exactly like the ones that are. `ROADMAP.md`'s declined subsection
    carried one through twenty hand edits to 228 against 128 entries listed
    and validated identically at 174, 191 and 999 (`PL-4RHP`).
    """
    roadmap = GATE_ROADMAP.replace(
        "### Definition of done",
        "### Declined to Gate 1 on the refilling-queue ground — 7 entries\n\n"
        "Deferred because pulling it in would refill the gate.\n\n"
        "- PL-ZZZZ (S) The deferred thing\n\n### Definition of done",
        1,
    )

    errors = _gate_errors(tmp_path, roadmap)

    assert any("states 7 entries, and nothing checks it" in error for error in errors)


def test_a_gate_subsection_heading_counting_one_entry_is_refused_too(tmp_path: Path) -> None:
    """The singular is the obvious way round, so it is read as a count.

    `ENTRY_COUNT_RE` is plural-only on purpose - it scans prose, where "the
    one entry a user cannot set" is a sentence. A heading holds no sentences,
    so the two regexes part company here and this pins which one applies.
    """
    roadmap = GATE_ROADMAP.replace(
        "### Definition of done",
        "### Declined to Gate 1 on the refilling-queue ground — 1 entry\n\n"
        "Deferred because pulling it in would refill the gate.\n\n"
        "- PL-ZZZZ (S) The deferred thing\n\n### Definition of done",
        1,
    )

    errors = _gate_errors(tmp_path, roadmap)

    assert any("states 1 entry, and nothing checks it" in error for error in errors)


def test_a_gate_subsection_stating_its_count_in_prose_is_left_alone(tmp_path: Path) -> None:
    """Prose keeps the reader's exemption; only the heading loses it.

    A heading carries no date and counts what is below it, so it goes stale on
    the next addition. A sentence can be a dated fact that must never change,
    which is why `check_gate_counts` refuses to guess at prose - and a check
    firing on a correct document every run is the failure this one would have.
    """
    roadmap = GATE_ROADMAP.replace(
        "### Definition of done",
        "### Declined to Gate 1 on the refilling-queue ground\n\n"
        "Deferred 2026-08-25, when this gate held three entries.\n\n"
        "- PL-ZZZZ (S) The deferred thing\n\n### Definition of done",
        1,
    )

    assert _gate_errors(tmp_path, roadmap) == []


# --- the self-cleared group, held to Required scope -------------------------

#: The fixture's gate with a self-cleared group holding one entry, and its
#: `Required scope` declaring exactly that entry - the arrangement the rule asks
#: for, which the two tests after the quiet one each break in one direction.
SELF_CLEARED_ROADMAP = VERSIONED_GATE_ROADMAP.replace(
    "- PL-HHHH (S) The fifth thing\n",
    "- PL-HHHH (S) The fifth thing\n\n"
    "**Cleared by v0.4.0 itself — one entry**\n\n"
    "- PL-JJJJ (S) The milestone's own debt\n",
).replace(
    "### Required scope\n\n- Something.", "### Required scope\n\n- Something (queue item PL-JJJJ)."
)


def _self_cleared(tmp_path: Path, roadmap: str) -> list[str]:
    return [e for e in _errors(_repo(tmp_path, roadmap=roadmap)) if "Cleared by v0.4.0 itself" in e]


def test_a_self_cleared_group_holding_what_required_scope_declares_is_quiet(tmp_path: Path) -> None:
    assert _self_cleared(tmp_path, SELF_CLEARED_ROADMAP) == []


def test_a_required_scope_entry_outside_the_self_cleared_group_is_reported(tmp_path: Path) -> None:
    """`PL-J6HP`: v0.6.0 filed `PL-CNCF` and `PL-PGZF` under "Cleared before".

    `#862` declared both in `Required scope` after `#850` had grouped the list,
    so the list told a reader the milestone did not clear two entries that the
    rule - and `bin/docket wave` - said it did. Every count agreed, because
    each group heading counted the entries under it correctly.
    """
    roadmap = SELF_CLEARED_ROADMAP.replace(
        "(queue item PL-JJJJ).", "(queue items PL-JJJJ and PL-DDDD)."
    )

    errors = _self_cleared(tmp_path, roadmap)

    assert len(errors) == 1
    assert "PL-DDDD is declared in v0.4.0's Required scope" in errors[0]
    assert 'under "Stops new debt being introduced — three entries:"' in errors[0]


def test_an_entry_under_the_self_cleared_group_that_scope_does_not_declare_is_reported(
    tmp_path: Path,
) -> None:
    """The other direction: the group claiming an entry the rule does not give it."""
    roadmap = SELF_CLEARED_ROADMAP.replace(" (queue item PL-JJJJ).", ".")

    errors = _self_cleared(tmp_path, roadmap)

    assert len(errors) == 1
    assert "PL-JJJJ sits under" in errors[0]
    assert "Required scope does not declare it" in errors[0]


def test_the_gate_rules_read_the_gate_wave_reads(tmp_path: Path) -> None:
    """`PL-J6HP`: one function names the current gate, for `wave` and here alike.

    They used to find it apart - `wave` in the release train's order, the gate
    rules in version order - and the two orders differ once a section recording
    a gate has no timeline row. v0.3.5's has none here, so the train puts it
    after v0.4.0, and every reader must hold the queue to v0.4.0's list: read in
    version order, `PL-QQQQ` looked placed by a list `wave` never reports.

    The re-entry rule is the reader held here, since the disposition rule moved
    into `bin/docket check` (`PL-WD5Z`), and that one reads the same
    `baseline_gate` through `MilestoneStates.gate`.
    """
    from docket.roadmap import milestone_states, wave

    roadmap = VERSIONED_GATE_ROADMAP.replace(
        "## Next milestone: v0.4.0",
        "## v0.3.5 - a gate the timeline never placed\n\n"
        "### Debt gate: the frozen list\n\n"
        "- PL-QQQQ (S) On this list and no other\n\n"
        "## Next milestone: v0.4.0",
    )
    root = _repo(tmp_path, roadmap=roadmap)
    _queue_item(root, "PL-QQQQ", classes="safety")

    plan = wave(roadmap, "0.2.5", frozenset(), frozenset(), {})
    states = milestone_states(roadmap)
    advisories = _reentry_advisories(root)

    assert plan.gate is not None and plan.gate.milestone.version == (0, 4, 0)
    assert states.gate is not None and states.gate.version == (0, 4, 0)
    assert any("v0.4.0's frozen list" in a and "PL-QQQQ" in a for a in advisories)


# --- gate re-entries, the queue read against the frozen list -----------------
#
# `check_gate_counts` above holds a frozen list's arithmetic to itself. These
# hold its *membership* to the queue: an open `safety`- or `science`-classed
# item re-enters the current gate regardless of when it was found, and until
# `PL-KTKP` nothing reconciled the two, so eleven qualifying items sat unlisted
# while every count in the file agreed.


def _queue_item(
    root: Path,
    identifier: str,
    *,
    classes: str,
    status: str = "ready",
    not_delegable: str = "",
    deferred_from: str = "",
) -> None:
    """Write one item into the fixture repository's store."""
    store = root / "docs" / "items"
    store.mkdir(parents=True, exist_ok=True)
    withheld = f"not-delegable: {not_delegable}\n" if not_delegable else ""
    withheld += f"deferred-from: {deferred_from}\n" if deferred_from else ""
    (store / f"{identifier}-demo.md").write_text(
        "---\n"
        f"id: {identifier}\n"
        "title: A thing\n"
        "priority: P1\n"
        "effort: S\n"
        f"status: {status}\n"
        f"classes: {classes}\n"
        f"{withheld}"
        "added: 2026-09-07\n"
        "---\n\n"
        "**Problem.** A thing.\n",
        encoding="utf-8",
    )


def _reentry_advisories(root: Path) -> list[str]:
    return [
        advisory
        for advisory in doc_check.analyze(root).advisories
        if "re-enter the current gate" in advisory
    ]


def test_a_safety_item_the_frozen_list_does_not_place_is_an_advisory(tmp_path: Path) -> None:
    """The failure `PL-KTKP` records, in its smallest form."""
    root = _repo(tmp_path, roadmap=VERSIONED_GATE_ROADMAP)
    _queue_item(root, "PL-ZZZZ", classes="safety, ux")

    advisories = _reentry_advisories(root)

    assert len(advisories) == 1
    assert "PL-ZZZZ (safety)" in advisories[0]
    assert "v0.4.0" in advisories[0]


def test_a_science_item_the_frozen_list_places_is_quiet(tmp_path: Path) -> None:
    root = _repo(tmp_path, roadmap=VERSIONED_GATE_ROADMAP)
    _queue_item(root, "PL-BBBB", classes="science")

    assert _reentry_advisories(root) == []


def test_a_safety_item_in_required_scope_is_quiet(tmp_path: Path) -> None:
    """An item the milestone clears itself is placed, and clears *with* it.

    This is the case the four `safety`/`science` items excluded from Gate 1's
    2026-09-07 group are in: named under `Required scope` rather than on the
    frozen list, which `scope_ids` reads as placement either way.
    """
    roadmap = VERSIONED_GATE_ROADMAP.replace("- Something.", "- Something (queue item PL-ZZZZ).")
    root = _repo(tmp_path, roadmap=roadmap)
    _queue_item(root, "PL-ZZZZ", classes="safety")

    assert _reentry_advisories(root) == []


def test_a_deferred_safety_item_still_re_enters_the_gate(tmp_path: Path) -> None:
    """A recorded deferral answers `bin/docket check`'s disposition rule and not this check.

    `PL-R0Q0`: the advisory offered a deferral as a third remedy and then
    refused it, so `PL-MN4J` and four `anticipated` area-model findings - each
    deferred in v0.5.0's `### Declined to Gate ...` subsection with its reason
    written out - advised on every `make check` under text that named no
    remedy it would accept. The refusal is the correct half: § "Deferring to
    the next gate" defers a `safety` or `science` entry only while it stays on
    the frozen list (`PL-8QMD`, `PL-8C8W`), and the frozen list takes a
    post-freeze re-entry with its date, as this gate's own `PL-GS3R` shows. It
    was the offer that had to go.

    `PL-83LS` then took the four out of this check's reach entirely, on their
    `anticipated` class rather than on their deferral - the test below pins
    that - and `PL-R7XK` placed `PL-MN4J` in `Required scope`. Neither touches
    what this test holds: a deferral, on its own, still leaves the item named.
    """
    root = _repo(tmp_path, roadmap=VERSIONED_GATE_ROADMAP)
    _queue_item(
        root,
        "PL-ZZZZ",
        classes="safety, ux",
        deferred_from="v0.4.0 - the milestone creates the display it is about",
    )

    advisories = _reentry_advisories(root)

    assert len(advisories) == 1
    assert "PL-ZZZZ (safety)" in advisories[0]
    assert "or defer it with a reason" not in advisories[0]


def test_an_anticipated_safety_item_is_quiet(tmp_path: Path) -> None:
    """`PL-83LS`'s carve-out: an unbuilt hazard is not debt this gate can clear.

    `ROADMAP.md` § "What counts" makes an
    `anticipated` `safety` or `science` finding not debt until the milestone
    that creates the hazard builds it (project owner, 2026-09-16, ratified).
    Ten area-model findings were in exactly this state and could take neither
    remedy the advisory named - nothing to clear, and a `Required scope` two
    milestones away - so it fired on every `make check` with no state a session
    could reach.

    The `blocked` status is load-bearing rather than incidental scenery, since
    `PL-ZF2G`: it is the half of the pair that lets the exemption end, and the
    two tests below take the other side of each half.
    """
    root = _repo(tmp_path, roadmap=VERSIONED_GATE_ROADMAP)
    _queue_item(root, "PL-ZZZZ", classes="safety, anticipated", status="blocked")

    assert _reentry_advisories(root) == []


def test_an_anticipated_safety_item_is_reported_once_it_is_no_longer_blocked(
    tmp_path: Path,
) -> None:
    """`PL-ZF2G`: the carve-out expires with the wait it was granted for.

    On the class alone the exclusion never stopped, so a finding written against
    an unbuilt milestone stayed invisible to the gate after that milestone
    shipped - a rule about *when* a hazard begins, unable to notice the one
    event it exists for. `status: blocked` is what an item stops saying once its
    wait is over, so promoting it off that status is what returns it to the gate
    (project owner, 2026-09-16, ratified).
    """
    root = _repo(tmp_path, roadmap=VERSIONED_GATE_ROADMAP)
    _queue_item(root, "PL-ZZZZ", classes="safety, anticipated", status="ready")

    advisories = _reentry_advisories(root)

    assert len(advisories) == 1
    assert "PL-ZZZZ (safety)" in advisories[0]


def test_a_blocked_safety_item_without_the_class_is_still_reported(tmp_path: Path) -> None:
    """The other half of the pair: `blocked` on its own exempts nothing.

    Most blocked items are merely sequenced - the blocker says what to do first,
    not that the hazard is unbuilt - which is `checks.py`'s "A blocked item where
    something is already wrong is the opposite case". Exempting on status alone
    would hand the carve-out to every one of them, and the class is what draws
    the distinction the status cannot.
    """
    root = _repo(tmp_path, roadmap=VERSIONED_GATE_ROADMAP)
    _queue_item(root, "PL-ZZZZ", classes="safety, ux", status="blocked")

    advisories = _reentry_advisories(root)

    assert len(advisories) == 1
    assert "PL-ZZZZ (safety)" in advisories[0]


def test_a_plain_safety_item_beside_an_anticipated_one_is_still_reported(tmp_path: Path) -> None:
    """The other direction, which is what keeps the carve-out narrow.

    The cost recorded with the decision is that `anticipated` now carries weight
    it did not: a `safety` item wrongly classed goes invisible to the gate,
    which is `PL-MVC2`'s shape. So the exclusion has to turn on the class being
    *present*, never on anything inferred from the item beside it.
    """
    root = _repo(tmp_path, roadmap=VERSIONED_GATE_ROADMAP)
    _queue_item(root, "PL-ZZZZ", classes="safety, anticipated", status="blocked")
    _queue_item(root, "PL-YYYY", classes="safety, ux")

    advisories = _reentry_advisories(root)

    assert len(advisories) == 1
    assert "PL-YYYY (safety)" in advisories[0]
    assert "PL-ZZZZ" not in advisories[0]
    assert "1 open item" in advisories[0]


def test_a_closed_safety_item_the_list_does_not_place_is_quiet(tmp_path: Path) -> None:
    """The rule is about open debt; a finished finding owes the gate nothing."""
    root = _repo(tmp_path, roadmap=VERSIONED_GATE_ROADMAP)
    _queue_item(root, "PL-ZZZZ", classes="safety", status="done")

    assert _reentry_advisories(root) == []


def test_an_unplaced_item_of_another_class_is_quiet(tmp_path: Path) -> None:
    """Only `safety` and `science` re-enter unconditionally.

    Every other class defers to the next gate unless its problem predates the
    freeze, which is a judgment this check must not make on a session's behalf.
    """
    root = _repo(tmp_path, roadmap=VERSIONED_GATE_ROADMAP)
    _queue_item(root, "PL-ZZZZ", classes="defect, infra")

    assert _reentry_advisories(root) == []


def test_the_advisory_names_every_unplaced_item_in_one_line(tmp_path: Path) -> None:
    """One advisory, not one per item: the eleven arrived as a group and are
    recorded as a group, and eleven lines would bury the rest of the report."""
    root = _repo(tmp_path, roadmap=VERSIONED_GATE_ROADMAP)
    _queue_item(root, "PL-ZZZZ", classes="safety")
    _queue_item(root, "PL-YYYY", classes="science, docs")

    advisories = _reentry_advisories(root)

    assert len(advisories) == 1
    assert "PL-ZZZZ (safety)" in advisories[0]
    assert "PL-YYYY (science)" in advisories[0]
    assert "2 open items" in advisories[0]


# --- reading the right table, and surviving a token glob cannot parse --------


def test_a_decoy_table_above_the_provenance_table_is_named_as_the_cause(tmp_path: Path) -> None:
    """One accurate error instead of one misleading error per stored constant.

    `PL-ZBZZ` and `PL-K997`: `table_rows` yields the rows of the *first* table
    under a heading, and `## Parameter provenance` is hundreds of lines of
    prose, so any table written above the real one displaced it. The check then
    walked the wrong rows and reported a missing-row error for every constant -
    each true of the table it read, each false of the document, and the remedy
    they suggested was to add rows to a citation list. Two sessions met it
    three days apart and both resolved it by not writing a table.
    """
    decoy = "\n".join(
        [
            "| Source | What it establishes |",
            "| --- | --- |",
            "| Yasuda et al. 1991 | Wash-in on volunteers |",
            "",
        ]
    )
    model = MODEL.replace(
        "| Parameter | Selected value | Unit | Source (data file · key path) |",
        decoy + "| Parameter | Selected value | Unit | Source (data file · key path) |",
        1,
    )
    errors = _errors(_repo(tmp_path, model=model))

    assert any("carry no provenance header" in error for error in errors), errors
    assert any("Source | What it establishes" in error for error in errors), errors
    # The misleading half is gone: no per-constant row errors are raised.
    assert not any("no provenance row for" in error for error in errors), errors


def test_a_table_below_the_provenance_table_does_not_displace_it(tmp_path: Path) -> None:
    """The fix must not trade one positional rule for another."""
    trailer = "\n| Note | Value |\n| --- | --- |\n| A | B |\n"
    model = MODEL.replace("\n## Known limitations", trailer + "\n## Known limitations", 1)

    assert not any("provenance header" in error for error in _errors(_repo(tmp_path, model=model)))


def test_a_citation_glob_refuses_is_reported_rather_than_raised(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A citation `glob` refuses to parse is a finding about that line, not a crash.

    `PL-0M7L`: `Path.glob` raised `NotImplementedError` for a non-relative
    pattern, and the call was unguarded - so one such token aborted the whole
    run on a traceback and the checker reported nothing at all about the
    several hundred citations around it. The failure also looked like a broken
    tool rather than a broken line.

    The raise is driven rather than staged, as the unstattable citation's is
    above. `PL-H0CF` reads a leading `/` from the repository root, so no
    absolute pattern reaches `glob` any more, and the shape still refused - a
    `**` inside a name, before 3.13 - parses under the interpreter running
    these tests.
    """
    unpatched = Path.glob

    # `rglob` calls `glob` with keyword options, so they pass through untouched.
    def refusing_glob(self: Path, pattern: str, **options: Any) -> Iterator[Path]:
        if "refused" in pattern:
            raise ValueError("Invalid pattern: '**' can only be an entire path component")
        return unpatched(self, pattern, **options)

    monkeypatch.setattr(Path, "glob", refusing_glob)
    model = MODEL + "\nEverything under `refused/**.md` is checked; `core/moved.py` is not.\n"

    report = doc_check.analyze(_repo(tmp_path, model=model))  # must not raise

    assert any("refused/**.md" in error for error in report.errors), report.errors
    assert any("cites `core/moved.py`" in error for error in report.errors), report.errors


#: `ROADMAP` with one scoped milestone section, so the two scope headings exist
#: to be compared. The base fixture carries a timeline and nothing else.
SCOPED_SECTION_ROADMAP = ROADMAP.replace(
    "## Planned milestones",
    """## v0.4.0 - the teachable case

### Goal

Make one case observable.

### Required scope

- **A displayed clinical unit** (queue item PL-MNPQ).

### Definition of done

The user can run one case.

### Explicitly out of scope for v0.4.0

- Horizontal panning of the chart (queue item PL-Z7LY).

## Planned milestones""",
)


def test_a_milestone_whose_two_scope_headings_agree_is_quiet(tmp_path: Path) -> None:
    """The correct form stays silent, or the check gets disabled."""
    root = _repo(tmp_path, roadmap=SCOPED_SECTION_ROADMAP)

    assert not [e for e in _errors(root) if "in scope and out of it" in e]
    assert not [a for a in _advisories(root) if "Required scope" in a]


def test_an_id_under_both_scope_headings_is_an_error(tmp_path: Path) -> None:
    """The exact half of `PL-NBCS`'s rule: the section contradicts itself.

    No judgment in it - the same id is named as scope and as excluded - so it
    fails hard rather than advising. This is the shape a later edit would
    reintroduce after the exclusion was moved, which is what makes it the rule
    that holds the fix in place.
    """
    roadmap = SCOPED_SECTION_ROADMAP.replace(
        "- **A displayed clinical unit** (queue item PL-MNPQ).",
        "- **A displayed clinical unit** (queue item PL-MNPQ).\n"
        "- **Horizontal panning** (queue item PL-Z7LY).",
    )
    root = _repo(tmp_path, roadmap=roadmap)

    errors = [e for e in _errors(root) if "in scope and out of it" in e]
    assert len(errors) == 1
    assert "PL-Z7LY" in errors[0]


def test_exclusion_language_in_a_scope_bullet_is_an_advisory(tmp_path: Path) -> None:
    """The keyword half, and the only rule that catches the original shape.

    Where the exclusion is written *only* in the scope bullet there is no
    contradiction to find, so the error above is silent and this is what fires.
    It is a keyword guess, admissible here because it changes no placement and
    only asks a person to move a sentence - the same guess was refused inside
    `docket`'s ranker, where a missed phrasing would print a wrong marking.
    """
    roadmap = SCOPED_SECTION_ROADMAP.replace(
        "- **A displayed clinical unit** (queue item PL-MNPQ).",
        "- **A displayed clinical unit** (queue item PL-MNPQ).\n"
        "- **Stage 3 is not in scope** (queue item PL-WXYZ): it stays at\n"
        "  Gate 1, because only v0.5.0 needs it.",
    )
    root = _repo(tmp_path, roadmap=roadmap)

    advisories = [a for a in _advisories(root) if "reads as scope" in a]
    assert len(advisories) == 1
    assert "PL-WXYZ" in advisories[0]
    assert not [e for e in _errors(root) if "in scope and out of it" in e]


def test_an_exclusion_sentence_naming_no_declared_id_is_left_alone(tmp_path: Path) -> None:
    """The half of the same rule `PL-HWW1` retired, and why it was retired.

    The advisory says the bullet's ids are read as scope, and that was true of
    every id under the heading until membership became a declaration. An id in
    the *sentence* now places nothing, so the same warning on this shape would
    report a hazard that no longer exists - and an advisory that fires without
    changing a decision costs attention on every run and trains a reader to
    skim the line where the real one appears.

    The entry still declares its own member, so it is not the undeclared-entry
    error either. What is left is a sentence a person may want to move, which
    is not a thing to fail a run over.
    """
    roadmap = SCOPED_SECTION_ROADMAP.replace(
        "- **A displayed clinical unit** (queue item PL-MNPQ).",
        "- **A displayed clinical unit** (queue item PL-MNPQ). Stage 3 is\n"
        "  **not** in scope: it is queue item PL-WXYZ and stays at Gate 1.",
    )
    root = _repo(tmp_path, roadmap=roadmap)

    assert not [a for a in _advisories(root) if "reads as scope" in a]
    assert not [e for e in _errors(root) if "Required scope" in e]


def test_a_required_scope_entry_declaring_no_queue_item_is_an_error(tmp_path: Path) -> None:
    """Membership is declared, so an entry that declares nothing places nothing.

    This is what holds the declaration rule in place. Without it the next entry
    written without a slot is scope to every reader and to no tool, silently -
    which is the shape `PL-HWW1` removed from the other direction, where an id
    cited in prose was scope to the tool and to no reader.
    """
    roadmap = SCOPED_SECTION_ROADMAP.replace(
        "- **A displayed clinical unit** (queue item PL-MNPQ).",
        "- **A displayed clinical unit** (queue item PL-MNPQ).\n"
        "- **A second thing this milestone requires**, described at length.",
    )
    root = _repo(tmp_path, roadmap=roadmap)

    errors = [e for e in _errors(root) if "declares no queue item" in e]
    assert len(errors) == 1
    assert "v0.4.0" in errors[0]


def test_a_section_declaring_nothing_at_all_is_not_held_to_the_rule(tmp_path: Path) -> None:
    """v0.1.0 and v0.2.0 were written before the queue existed.

    Their entries name no ids because there were none to name, and they place
    nothing under either reading. A rule that failed them would be asking for
    ids to be invented for a shipped milestone, so the rule holds a section to
    what that section already does: it fires only where the other entries
    declare.
    """
    roadmap = SCOPED_SECTION_ROADMAP.replace(
        "- **A displayed clinical unit** (queue item PL-MNPQ).",
        "- Add an alveolar compartment driven by alveolar ventilation.\n"
        "- Document the equations, units and assumptions.",
    )
    root = _repo(tmp_path, roadmap=roadmap)

    assert not [e for e in _errors(root) if "declares no queue item" in e]


def test_a_declared_scope_id_the_store_does_not_hold_is_an_error(tmp_path: Path) -> None:
    """A declaration places an item, so a typo in one places nothing.

    The same reading `GateStatus.unknown_ids` takes of a frozen list, applied
    to the structure beside it: an id no item answers to leaves the milestone's
    scope smaller than the document says, with nothing reporting the gap.
    """
    roadmap = SCOPED_SECTION_ROADMAP.replace(
        "- **A displayed clinical unit** (queue item PL-MNPQ).",
        "- **A displayed clinical unit** (queue item PL-MNPQ).\n"
        "- **A unit nobody filed** (queue item PL-ZZZZ).",
    )
    root = _repo(tmp_path, roadmap=roadmap)
    _queue_item(root, "PL-MNPQ", classes="feature")

    errors = [e for e in _errors(root) if "the queue does not hold" in e]
    assert len(errors) == 1
    assert "PL-ZZZZ" in errors[0]
    assert "PL-MNPQ" not in errors[0]


def _with_tests(root: Path, *names: str) -> Path:
    """Give a fixture repository a test suite defining `names`."""
    suite = root / "tests" / "unit"
    suite.mkdir(parents=True, exist_ok=True)
    body = "\n\n".join(f"def {name}() -> None:\n    pass" for name in names)
    (suite / "test_demo.py").write_text(body + "\n", encoding="utf-8")
    return root


def test_a_named_test_that_exists_is_quiet(tmp_path: Path) -> None:
    """The correct form stays silent, or the check gets disabled."""
    model = MODEL + "\n\nThe invariant is held by `test_the_thing_holds`.\n"
    root = _with_tests(_repo(tmp_path, model=model), "test_the_thing_holds")

    assert not [e for e in _errors(root) if "test_the_thing_holds" in e]


def test_a_named_test_that_no_longer_exists_is_an_error(tmp_path: Path) -> None:
    """A renamed or deleted test leaves the sentence reading as it did.

    That is the whole reason the check exists: `docs/MODEL.md` asserts an
    invariant or a mitigation is *held* by something, and the assertion decays
    silently when the something is gone.
    """
    model = MODEL + "\n\nThe invariant is held by `test_renamed_away`.\n"
    root = _with_tests(_repo(tmp_path, model=model), "test_something_else")

    errors = [e for e in _errors(root) if "test_renamed_away" in e]
    assert len(errors) == 1
    assert "unverified until the name resolves" in errors[0]


def test_no_test_directory_declines_rather_than_failing(tmp_path: Path) -> None:
    """A checkout with no suite has not disproved the citation, so it declines.

    `_repo` builds no `tests/`, which is the shape a bare or truncated checkout
    has. Erroring there would fail a citation nobody could have checked, and
    "not checked" and "wrong" are different results.
    """
    model = MODEL + "\n\nThe invariant is held by `test_absent_suite`.\n"
    root = _repo(tmp_path, model=model, tests=False)
    report = doc_check.analyze(root)

    assert not [e for e in report.errors if "test_absent_suite" in e]
    assert any("no test directory was found" in d for d in report.declined)


def test_a_test_name_cited_in_working_notes_is_resolved(tmp_path: Path) -> None:
    """Every standing document's test citations resolve, wrapped or not; the queue's do not.

    `check_named_tests` read `docs/MODEL.md` alone until `PL-6SRZ`, so a test
    deleted from under `docs/WORKING_NOTES.md` was reported by nothing, and a
    name a line wrap broke inside its span was never read. An item brief's name
    is a forward reference to work not yet done, so `docs/items/` stays quiet.
    """
    root = _with_tests(_repo(tmp_path), "test_the_thing_holds")
    (root / "docs" / "WORKING_NOTES.md").write_text(
        "# Notes\n\nHeld by `test_the_thing_\nholds`, and once by `test_renamed_away`.\n"
        "Also by `test_wrapped_\naway`.\n",
        encoding="utf-8",
    )
    store = root / "docs" / "items"
    store.mkdir()
    (store / "PL-ZZZZ-demo.md").write_text(
        "Its work adds `test_not_written_yet`.\n", encoding="utf-8"
    )

    errors = [e for e in _errors(root) if "names the test" in e]

    assert [error.split(", which")[0] for error in errors] == [
        "docs/WORKING_NOTES.md:4: names the test `test_renamed_away`",
        "docs/WORKING_NOTES.md:5: names the test `test_wrapped_away`",
    ]


# --- bound families, the question that comes before "does the name resolve" --
#
# `check_named_tests` asks whether a name resolves. These cover the prior
# question - whether the statement named anything at all - which is the one a
# specification written as prose cannot answer about itself (`PL-4FBP`). Four
# of them are the whole member rule: names its entity, declares none against an
# open item, declares none against an item that cannot carry the debt, names
# nothing. The fifth is the family going missing, which must not read as a pass.


def _family_model(held_by: str) -> str:
    """The fixture document with its one bound-family member's cell replaced."""
    return MODEL.replace(f"`{FAMILY_TEST}`", held_by)


def _family_repo(tmp_path: Path, held_by: str, items: dict[str, str] | None = None) -> Path:
    """A fixture repository whose bound-family member reads `held_by`.

    `items` maps an id to a status and builds a store when given; without one
    the checkout has no queue, which is what a declared absence cannot be
    resolved against.
    """
    root = _repo(tmp_path, model=_family_model(held_by))
    if items is None:
        return root
    (root / "docket.toml").write_text('items_dir = "docs/items"\n', encoding="utf-8")
    store = root / "docs" / "items"
    store.mkdir(parents=True, exist_ok=True)
    for identifier, status in items.items():
        (store / f"{identifier}-demo.md").write_text(
            f"---\nid: {identifier}\ntitle: Demo\npriority: P2\neffort: S\n"
            f"status: {status}\nadded: 2026-09-06\n---\n\n"
            "**Problem.** A thing.\n**Why it matters.** It does.\n**Done when.** Fixed.\n",
            encoding="utf-8",
        )
    return root


def _family_errors(root: Path) -> list[str]:
    return [e for e in _errors(root) if "Reasonably foreseeable misuse" in e]


def test_a_family_member_that_names_its_entity_is_quiet(tmp_path: Path) -> None:
    """The conforming form stays silent, or the check gets disabled."""
    assert _family_errors(_family_repo(tmp_path, f"`{FAMILY_TEST}`")) == []


def test_a_family_member_declaring_no_test_yet_against_an_open_item_is_quiet(
    tmp_path: Path,
) -> None:
    """A declared absence is a forward reference to work, and passes as one.

    This is the half the hazard table's own sentence lacked: it said a row may
    say plainly that it has none, and left "plainly" to the reader. The fixed
    parenthesis is what lets a script tell a declared absence from a forgotten
    link.
    """
    root = _family_repo(tmp_path, "no test yet (`PL-8888`)", items={"PL-8888": "ready"})

    assert _family_errors(root) == []


def test_a_family_member_declaring_no_test_yet_against_a_closed_item_is_an_error(
    tmp_path: Path,
) -> None:
    """Closing the item without adding the link turns the exemption into a hole.

    The forward reference was the whole of what made the absence acceptable, so
    it has to expire with the item rather than outlive it silently.
    """
    root = _family_repo(tmp_path, "no test yet (`PL-8888`)", items={"PL-8888": "done"})
    errors = _family_errors(root)

    assert len(errors) == 1
    assert "which is done" in errors[0]


def test_a_family_member_declaring_no_test_yet_against_an_absent_item_is_an_error(
    tmp_path: Path,
) -> None:
    """An id the queue never held is a hole with a plausible-looking label."""
    root = _family_repo(tmp_path, "no test yet (`PL-ZZZZ`)", items={"PL-8888": "ready"})
    errors = _family_errors(root)

    assert len(errors) == 1
    assert "the queue does not hold" in errors[0]


def test_a_family_member_naming_nothing_at_all_is_an_error(tmp_path: Path) -> None:
    """The case the whole convention exists for: a `must` with no link.

    The sentence reads exactly as it did when something held it up, which is
    why nothing short of requiring the name catches it.
    """
    errors = _family_errors(_family_repo(tmp_path, "the interface is careful about it"))

    assert len(errors) == 1
    assert "names no test and does not declare that it has none" in errors[0]


def test_a_declared_absence_is_declined_rather_than_failed_without_a_store(tmp_path: Path) -> None:
    """A checkout with no queue has not disproved the forward reference."""
    root = _family_repo(tmp_path, "no test yet (`PL-8888`)")
    report = doc_check.analyze(root)

    assert _family_errors(root) == []
    assert any("no queue in this checkout can resolve" in d for d in report.declined)


def test_a_bound_family_whose_heading_has_moved_is_an_error(tmp_path: Path) -> None:
    """A renamed heading must not retire the family quietly.

    `BOUND_FAMILIES` still claims to hold it, so reading no members as "nothing
    to check" would be the same silent decay the check exists to catch, one
    level up from the row.
    """
    model = MODEL.replace("## Reasonably foreseeable misuse, and the", "## Misuse and the")
    errors = [e for e in _errors(_repo(tmp_path, model=model)) if "bound family" in e]

    assert len(errors) == 1
    assert "the heading has moved or its entries are gone" in errors[0]


LIST_FAMILY_DOCUMENT = "\n".join(
    [
        "## Minimum displayed outputs",
        "",
        "The interface must show:",
        "",
        "- simulated time;",
        "- the rate simulated time is advancing at, held by",
        "  `test_the_clock_states_its_playback_rate`;",
        "- run state; and",
        "  - a nested note, which is part of the entry above rather than one of its own",
        "- why a run halted, whenever one has.",
        "",
        "A closing paragraph, which is not a member.",
        "",
        "### What this list requires once the layout is the reader's",
        "",
        "- a bullet under a subsection, which belongs to that subsection",
        "",
    ]
)


def _list_family(
    heading: str = "Minimum displayed outputs", level: int = 2
) -> doc_check.BoundFamily:
    """A list-shaped family over `LIST_FAMILY_DOCUMENT`, built here rather than
    read from `BOUND_FAMILIES`.

    The shape is what these tests are about, so they must keep answering after
    the tuple's entries change - and they have to be able to ask about a
    heading the document does not carry, which no real entry can.
    """
    return doc_check.BoundFamily(
        document=doc_check.MODEL,
        heading=heading,
        level=level,
        kind=doc_check.TEST_ENTITY,
        members=doc_check._list_members,
        promise="every entry names the test that holds it",
    )


def test_a_list_shaped_family_reads_one_member_per_top_level_entry() -> None:
    """Wrapped entries and nested bullets fold into the entry they belong to.

    A member of this shape routinely wraps, so a walker reading one line at a
    time would see an entity named on a bullet's second line as named by
    nothing - which is the forgotten-link error this check exists to report,
    raised against a member that is conforming.
    """
    members = list(doc_check._list_members(LIST_FAMILY_DOCUMENT, _list_family()))

    assert [line for line, _ in members] == [5, 6, 8, 10]
    assert "`test_the_clock_states_its_playback_rate`" in members[1][1]
    assert "a nested note" in members[2][1]


def test_a_list_shaped_family_stops_at_the_next_subsection() -> None:
    """The bullets of a following subsection are that subsection's, not this
    family's.

    § "Minimum displayed outputs" is closed by a subsection that carries
    bullets of its own, so a family reading to the end of the section would
    hold prose about the list to the promise the list makes.
    """
    members = list(doc_check._list_members(LIST_FAMILY_DOCUMENT, _list_family()))

    assert all("under a subsection" not in member for _, member in members)


def test_a_list_shaped_family_whose_heading_has_moved_reads_no_members() -> None:
    """Which `check_bound_families` reports as an error rather than a pass.

    The walker's own answer is emptiness; the decision that emptiness is a
    failure is made once, for every shape, where the family is checked.
    """
    assert list(doc_check._list_members(LIST_FAMILY_DOCUMENT, _list_family("Moved"))) == []
    assert list(doc_check._list_members(LIST_FAMILY_DOCUMENT, _list_family(level=3))) == []


#: The subsection shape, laid out as § "Required tests" is. It carries the
#: parts a reader could get wrong: prose before the first subsection, a deeper
#: heading inside a member, a `###` line inside a fence, and a later section
#: with subsections of its own.
SUBSECTION_FAMILY_DOCUMENT = "\n".join(
    [
        "# Model",
        "",
        "## Required tests",
        "",
        "Prose before the first subsection, which is not a member.",
        "",
        "### First test",
        "",
        "Held by `test_first`.",
        "",
        "#### A note inside the first",
        "",
        "Held also by `test_first_note`.",
        "",
        "### Second test",
        "",
        "```text",
        "### not a heading, inside a fence",
        "```",
        "",
        "### Third test",
        "",
        "Names nothing.",
        "",
        "## Runtime controls",
        "",
        "### A subsection of another section",
        "",
    ]
)


def _subsection_family(heading: str = "Required tests") -> doc_check.BoundFamily:
    """A subsection-shaped family over `SUBSECTION_FAMILY_DOCUMENT`, built here
    for the reason `_list_family` gives."""
    return doc_check.BoundFamily(
        document=doc_check.MODEL,
        heading=heading,
        level=2,
        kind=doc_check.TEST_ENTITY,
        members=doc_check._subsection_members,
        promise="every subsection names the test that holds it",
    )


def test_a_subsection_shaped_family_reads_one_member_per_subsection() -> None:
    """A member runs to the next subsection, and the family to the next section.

    A deeper heading belongs to the subsection that holds it, so a test named
    under it is named by that member. A `###` line inside a fence opens nothing.
    """
    members = list(doc_check._subsection_members(SUBSECTION_FAMILY_DOCUMENT, _subsection_family()))

    assert [line for line, _ in members] == [7, 15, 21]
    assert "`test_first_note`" in members[0][1]
    assert "inside a fence" in members[1][1]
    assert all("Prose before" not in member for _, member in members)
    assert all("another section" not in member for _, member in members)


def test_a_subsection_shaped_family_whose_heading_has_moved_reads_no_members() -> None:
    """Which `check_bound_families` reports as an error, as for the list shape."""
    family = _subsection_family("Moved")

    assert list(doc_check._subsection_members(SUBSECTION_FAMILY_DOCUMENT, family)) == []


def test_a_required_test_subsection_naming_nothing_is_an_error(tmp_path: Path) -> None:
    """The registered family fails a subsection that names no test.

    This is the failure `PL-2M9N` was filed for: a required test that was never
    written, or was deleted, while the section kept reading as before.
    """
    model = MODEL.replace(f"Held by `{SUBSECTION_FAMILY_TEST}`.", "Held by nothing.")
    line = MODEL.split("\n").index("### Empty-store test") + 1

    errors = [e for e in _errors(_repo(tmp_path, model=model)) if '"Required tests"' in e]

    assert len(errors) == 1
    assert errors[0].startswith(f'docs/MODEL.md:{line}: § "Required tests" promises that')
    assert "this member names no test" in errors[0]


NUMERIC_FAMILY_DOCUMENT = "\n".join(
    [
        "### Displayed precision",
        "",
        "Fat reads `0.0%` for 19.3 minutes and names nothing.",  # line 3
        "",
        "Muscle clears the last digit at 57 s, which",  # line 5
        "`test_muscle_clears_the_last_digit` computes.",
        "",
        "There are three agents and two decimals, so nothing here has a unit.",
        "",
        "Desflurane's muscle clears it after 2.9",  # line 10
        "minutes, the unit wrapping onto this line.",
        "",
        "The circuit holds 6 L.",  # line 13
        "<!-- provenance: data/machines/circle.json volume_l = 6 -->",
        "",
        "- A list entry stating 4 L/min,",  # line 16
        "- and a second one stating 2 L.",  # line 17
        "",
        "<!-- provenance: data/machines/circle.json fresh_gas_flow_l_min = 4, volume_l = 2 -->",
        "",
        "Measured 2026-10-18, the window opened at 1366 px and 8 s.",  # line 21
        "",
        "Eger's blood:gas SD is 5.7% (Anesth Analg 1987;66:971-973).",  # line 23
        "",
        "Mapleson 1963 gives 4 L/min, which is an author and a year alone.",  # line 25
        "",
        "A date quoted as code, `2026-10-18`, cites nothing at 2 L.",  # line 27
        "",
        "#### A deeper heading",
        "",
        "Its paragraph at 0.1 L belongs to the section.",  # line 31
        "",
        "### The next section",
        "",
        "A paragraph at 9 L that belongs to another section.",
        "",
    ]
)


def _numeric_family(heading: str = "Displayed precision") -> doc_check.BoundFamily:
    """A numeric-paragraph family over `NUMERIC_FAMILY_DOCUMENT`, built here
    for the reason `_list_family` gives."""
    return doc_check.BoundFamily(
        document=doc_check.MODEL,
        heading=heading,
        level=3,
        kind=doc_check.FIGURE_ENTITY,
        members=doc_check._numeric_paragraph_members,
        promise="every paragraph stating a number with a unit is held",
    )


def test_a_numeric_family_reads_each_paragraph_that_states_a_number_with_a_unit() -> None:
    """A member is a paragraph with a figure in a unit, to the next section.

    The paragraph whose numbers carry no unit is not a member, and one whose
    unit wraps onto its next line is. A list entry is
    a member of its own. A deeper heading's paragraph belongs to the section,
    and the next section's paragraph does not.
    """
    members = list(doc_check._numeric_paragraph_members(NUMERIC_FAMILY_DOCUMENT, _numeric_family()))

    assert [line for line, _ in members] == [3, 5, 10, 13, 16, 17, 21, 23, 25, 27, 31]


@pytest.mark.parametrize(
    ("prose", "unit"),
    [
        ("Fat's whole first hour spans under 4 px on the chart.", "px"),
        ("Sea-level pressure is 760 mmHg.", "mmHg"),
        ("Sea-level pressure is 101.3 kPa.", "kPa"),
        ("The vapour pressure is quoted at 1 atm.", "atm"),
        ("The liquid weighs 1.5203 g/mL.", "g/mL"),
        ("The molar mass is 184.49 g/mol.", "g/mol"),
        ("The blood volume is 70 mL/kg.", "mL/kg"),
        ("One count is 0.02 pp of sevoflurane.", "pp"),
        ("The share moves by 1.2 percentage points.", "percentage points"),
        ("The share moves by 1 percentage point.", "percentage point"),
        ("That blood holds about 0.18 mL.", "mL"),
        ("Davis and Mapleson's 1222 ml is the same object.", "ml"),
        ("The cardiac output is 6480 ml/min.", "ml/min"),
        ("The amount is stated at 20 °C.", "°C"),
    ],
    ids=[
        "pixels",
        "mmHg",
        "kPa",
        "atm",
        "density",
        "molar-mass",
        "per-kilogram",
        "pp",
        "percentage-points",
        "percentage-point",
        "millilitres",
        "lower-case-millilitres",
        "millilitres-per-minute",
        "celsius",
    ],
)
def test_a_figure_in_each_unit_the_documents_write_is_read_with_that_unit(
    prose: str, unit: str
) -> None:
    """Regression for `PL-XQXK`: a figure in px, mL, mmHg or percentage points was read bare.

    Read bare, it made its paragraph no member of a section held by its
    numeric paragraphs. `PL-8YBS`'s wrong claim that fat's first hour spans
    under 4 px sat in one such paragraph. A bare decimal could also be taken
    for a stored coefficient, so three `not-restated:` markers declared
    figures that were in mL or percentage points.
    """
    assert [written for _, written in doc_check._untied_figures(prose, prose)] == [unit]


def test_a_paragraph_stating_a_figure_in_pixels_is_a_numeric_paragraph_member() -> None:
    document = "\n".join(
        [
            "### Displayed precision",
            "",
            "Fat's whole first hour spans under 4 px on the chart.",  # line 3
            "",
        ]
    )

    members = list(doc_check._numeric_paragraph_members(document, _numeric_family()))

    assert [line for line, _ in members] == [3]


@pytest.mark.parametrize(
    ("number", "unit", "figure"),
    [
        ("1222", "ml", (1.222, "L")),
        ("10", "mL", (0.01, "L")),
        ("1.2", "percentage points", (1.2, "percentage points")),
        ("0.02", "pp", (0.02, "pp")),
        ("760", "mmHg", (760.0, "mmHg")),
    ],
    ids=["ml", "mL", "percentage-points", "pp", "mmHg"],
)
def test_a_millilitre_figure_is_read_in_litres_and_a_percentage_point_stays_one(
    number: str, unit: str, figure: tuple[float, str]
) -> None:
    """A stored volume is in liters, so a volume in milliliters is compared in liters.

    A percentage point is the difference between two percents, so it is never
    compared with a stored percent.
    """
    assert doc_check._prose_figure(number, unit) == figure


def test_a_volume_restated_in_millilitres_with_no_marker_is_refused(tmp_path: Path) -> None:
    """`docs/MODEL.md` restated the stored venous pool as "1222 ml", and nothing asked."""
    root = _repo(tmp_path, model=_model_with("The pool holds 500 mL."))
    (root / "src" / "anesthesia_sim" / "core" / "thing.py").write_text(
        "from typing import Final\n\nPOOL_L: Final = 0.5\n", encoding="utf-8"
    )

    untied = _untied(root)

    assert len(untied) == 1
    assert "500 mL equals core/thing.py POOL_L = 0.5" in untied[0]


@pytest.mark.parametrize(
    ("sentence", "constant", "expected"),
    [
        ("The liquid weighs 1.5203 g/mL.", "DENSITY_G_ML", "1.5203 g/mL"),
        ("The molar mass is 184.49 g/mol.", "MOLAR_MASS_G_MOL", "184.49 g/mol"),
        ("The density was measured at 20 °C.", "REFERENCE_TEMPERATURE_CELSIUS", "20 °C"),
    ],
    ids=["density", "molar-mass", "celsius"],
)
def test_a_density_or_molar_mass_restated_with_its_unit_and_no_marker_is_refused(
    tmp_path: Path, sentence: str, constant: str, expected: str
) -> None:
    """An agent file stores its liquid density in g/mL and its molar mass in g/mol.

    Reading "g" alone, as a unit no value is stored in, let a restated density
    go stale with nothing asking. The reference temperature is stored in °C,
    and "20 °C" read as a bare number let it go stale the same way (`PL-5L84`).
    """
    value = expected.split()[0]
    root = _repo(tmp_path, model=_model_with(sentence))
    (root / "src" / "anesthesia_sim" / "core" / "thing.py").write_text(
        f"from typing import Final\n\n{constant}: Final = {value}\n", encoding="utf-8"
    )

    untied = _untied(root)

    assert len(untied) == 1
    assert f"{expected} equals core/thing.py {constant} = {value}" in untied[0]


def test_a_numeric_family_holds_a_paragraph_by_each_form_a_writer_adds_on_purpose() -> None:
    """A test, a marker, a published source and a date each hold a paragraph.

    A marker under a list holds each entry above it, as `_marked_scope` reads
    a marker's reach. A paragraph with none of them is not held. An author and
    a year alone is not a source, and a date inside a code span is not a date.
    """
    members = dict(doc_check._numeric_paragraph_members(NUMERIC_FAMILY_DOCUMENT, _numeric_family()))
    held = {line for line, member in members.items() if doc_check._holds_its_figures(member)}

    assert held == {5, 13, 16, 17, 21, 23}


TIED_FIGURES_DOCUMENT = "\n".join(
    [
        "### Displayed precision",
        "",
        "The circuit holds 6 L and the dial reads 6 %.",  # line 3
        "<!-- provenance: data/machines/circle.json volume_l = 6 -->",
        "",
        "The flow is 4 L/min, which only coincides with a stored value.",  # line 6
        "<!-- not-restated: 4 L/min -->",
        "",
        "From 2.5 L at 4 L/min, the time constant is 37.5 s.",  # line 9
        "<!-- derived: 37.5 s from data/patients/adult.json alveolar_volume_l = 2.5, "
        "alveolar_ventilation_l_min = 4 -->",
        "",
        "The time constant is 37.5 s, and fat first reads at 781 s.",  # line 12
        "<!-- derived: 37.5 s from data/patients/adult.json alveolar_volume_l = 2.5 -->",
        "",
        "1.  A numbered entry at 2 L.",  # line 15
        "",
        "    Its second paragraph, indented four columns, states 3 L.",  # line 17
        "",
        "<!-- provenance: data/machines/circle.json volume_l = 2, reserve_l = 3 -->",
        "",
    ]
)


def test_a_marker_holds_a_numeric_paragraph_only_through_the_figures_it_ties() -> None:
    """Regression for `PL-TCD3`: a marker for one figure does not hold another beside it.

    A `provenance:` marker for 6 L does not hold "6 %", because it asserts a
    volume. A `not-restated:` marker holds nothing. A `derived:` marker holds
    the figure it computed and its inputs, but not a second figure it does not
    name. Before `PL-TCD3`, any marker held the whole paragraph, so lines 3, 6
    and 12 passed. The second paragraph of a list entry is indented four
    columns, and it is still read as a paragraph rather than as code.
    """
    members = dict(doc_check._numeric_paragraph_members(TIED_FIGURES_DOCUMENT, _numeric_family()))
    held = {line for line, member in members.items() if doc_check._holds_its_figures(member)}

    assert sorted(members) == [3, 6, 9, 12, 15, 17]
    assert held == {9, 15, 17}


@pytest.mark.parametrize(
    ("marker", "tied"),
    [
        ("<!-- provenance: data/machines/circle.json volume_l = 6 -->", {("6", "L")}),
        (
            "<!-- derived: 37.5 s from data/patients/adult.json alveolar_volume_l = 2.5 -->",
            {("37.5", "s")},
        ),
        # A derived figure ties only in the unit the marker writes, so "6 L"
        # does not tie "6 %" (both blind review passes on #1934).
        (
            "<!-- derived: 6 L from data/patients/adult.json alveolar_ventilation_l_min = 4 -->",
            {("6", "L")},
        ),
        ("<!-- not-restated: 6 L, 6 %, 37.5 s -->", set()),
    ],
)
def test_marker_held_figures_names_what_each_marker_kind_ties(
    marker: str, tied: set[tuple[str, str]]
) -> None:
    """Each marker kind ties only the figures it names, in the unit it names them."""
    paragraph = "The circuit holds 6 L, the dial reads 6 %, and the time constant is 37.5 s."
    figures = doc_check._unit_figures([paragraph], [paragraph])

    assert set(figures) == {("6", "L"), ("6", "%"), ("37.5", "s")}
    assert doc_check._marker_held_figures([paragraph, marker], figures) == tied


def test_a_figure_in_a_section_citation_is_no_figure_the_paragraph_states() -> None:
    """Regression for `PL-G05S`: a heading's "1 MAC" read as a figure of every citing paragraph."""
    paragraph = (
        'See § "MAC-awake and 1 MAC as chart references", and §§ "One 2 L heading", '
        '"Another 3 s heading", for the line at 1.8 %.'
    )

    assert doc_check._unit_figures([paragraph], [paragraph]) == [("1.8", "%")]


def test_a_quotation_after_a_single_section_mark_s_heading_is_still_read() -> None:
    """Only a double mark cites a list of headings, so a quoted figure after one heading is read."""
    paragraph = 'As § "One 2 L heading", "the flow of 4 L/min", is the default.'

    assert doc_check._unit_figures([paragraph], [paragraph]) == [("4", "L/min")]


def test_a_grouped_figure_is_read_whole_and_an_e_notation_one_as_no_figure() -> None:
    """Regression for `PL-TCD3`'s review: "86 400 s" read as "400 s", "9.6e-12 s" as "12 s".

    Read whole, the grouped figure is tied by a marker for 86400 s, as
    `check_prose_provenance` reads the same marker. A figure in e-notation is
    read as no figure, as a math span's exponent is not one.
    """
    paragraph = "The run is 86 400 s long, and the residual is 9.6e-12 s."
    marker = (
        "<!-- provenance: core/supported_ranges.py MAXIMUM_ELAPSED_SIMULATION_TIME_S = 86400 -->"
    )
    figures = doc_check._unit_figures([paragraph], [paragraph])

    assert figures == [("86400", "s")]
    assert doc_check._marker_held_figures([paragraph, marker], figures) == {("86400", "s")}


@pytest.mark.parametrize(
    "citation",
    [
        "doi:10.1213/00000539-199406000-00022",
        "https://doi.org/10.1097/00000542-197207000-00008",
        "PMID 8198275",
        "ISBN 978-0-19-852566-7",
        "Anesth Analg 1994;78(6):1152-3",
        "Br J Anaesth 1981;53:399–405",
    ],
)
def test_a_published_source_is_read_in_each_identifier_form(citation: str) -> None:
    """Each form `PUBLISHED_SOURCE_RE` names, written as `docs/MODEL.md` writes it."""
    assert doc_check._holds_its_figures(f"The coefficient is 0.42 at 37 s ({citation}).")


@pytest.mark.parametrize("text", ["Until 2026 it read 4 L.", "The 2019 run reached 4 L."])
def test_a_capitalised_word_and_a_year_is_not_a_source(text: str) -> None:
    """The shape an author-year citation shares with a sentence holds nothing."""
    assert not doc_check._holds_its_figures(text)


def test_a_numeric_paragraph_declaring_no_test_yet_is_resolved_against_the_queue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The declared-none form is `check_bound_families`' own, for this shape too.

    So a paragraph with no other form passes on an open item, and fails on a
    closed one, exactly as a table row or a subsection does.
    """
    monkeypatch.setattr(doc_check, "BOUND_FAMILIES", (_numeric_family(),))
    document = (
        "### Displayed precision\n\nFat reads 0.0% for 19.3 minutes, no test yet (`PL-8888`).\n"
    )
    for status, expected in (("ready", 0), ("done", 1)):
        report = _check_numeric_family(tmp_path / status, document, status)

        assert len(report.errors) == expected, report.errors
        assert report.declined == []


def _check_numeric_family(root: Path, document: str, status: str) -> doc_check.Report:
    """Run `check_bound_families` over `document` as `docs/MODEL.md`, beside one item.

    The item is `PL-8888`, at `status`, so a declared-none form naming it
    passes while it is open and fails once it is closed. The caller sets
    `BOUND_FAMILIES` to the family it is about.
    """
    (root / "docs" / "items").mkdir(parents=True)
    (root / doc_check.MODEL).write_text(document, encoding="utf-8")
    (root / "docket.toml").write_text('items_dir = "docs/items"\n', encoding="utf-8")
    (root / "docs" / "items" / "PL-8888-demo.md").write_text(
        f"---\nid: PL-8888\ntitle: Demo\npriority: P2\neffort: S\n"
        f"status: {status}\nadded: 2026-09-06\n---\n\n"
        "**Problem.** A thing.\n**Why it matters.** It does.\n**Done when.** Fixed.\n",
        encoding="utf-8",
    )
    report = doc_check.Report()
    doc_check.check_bound_families(root, report)
    return report


NOTE_HELD_DOCUMENT = "\n".join(
    [
        "### Displayed precision",
        "",
        "An older paragraph at 7 L that carries no form.",  # line 3
        "",
        "An older paragraph at 6 L with no test yet (`PL-8888`).",  # line 5
        "",
        "The sevoflurane step is 0.02 %, and the MAC step is 0.01 MAC.",  # line 7
        "",
        "- A list entry at 0.06 %.",  # line 9
        "",
        "**For developers.** Dividing 0.02 % by 2 % gives 0.01 MAC, and",  # line 11
        "`test_the_mac_resolution_is_derived_from_the_percent_",
        "resolution` repeats it.",
        "",
        "A paragraph below the first note at 4 L/min.",  # line 15
        "",
        "**For developers.** Measured 2026-11-03 at 2 L, naming no test.",  # line 17
        "",
        "A paragraph above a heading at 5 L.",  # line 19
        "",
        "#### A deeper heading",
        "",
        "A paragraph under the deeper heading at 3 L.",  # line 23
        "",
        "**For developers.** The 3 L figure has no test yet (`PL-8888`).",  # line 25
        "",
        "### The next section",
        "",
        "A paragraph at 9 L that belongs to another section.",
        "",
    ]
)


def test_a_developer_note_holds_the_passage_directly_above_it_and_none_below() -> None:
    """Regression for `PL-W8FL`: a test named in the note below a paragraph did not hold it.

    The note on line 11 holds the paragraph and the list entry directly
    above it, through a test name that wraps across a line. It holds nothing
    below it. Its reach stops at line 5, which declares its own test owed,
    so it does not hold line 5 or the older line 3 above it. The note on
    line 17 carries only a date, which holds the note itself and not the
    paragraph above it. Nothing is held across a heading, so line 19 is not.
    Before `PL-W8FL`, only lines 11 and 17 were held. Its first version also
    held lines 3 and 5, back to the section's heading.
    """
    members = dict(doc_check._numeric_paragraph_members(NOTE_HELD_DOCUMENT, _numeric_family()))
    held = {line for line, member in members.items() if doc_check._holds_its_figures(member)}

    assert sorted(members) == [3, 5, 7, 9, 11, 15, 17, 19, 23, 25]
    assert held == {7, 9, 11, 17}


def test_a_paragraph_held_only_by_its_markers_does_not_stop_a_developer_note() -> None:
    """Regression for `PL-5L84`: a marker under a paragraph cut off the note below it.

    Line 3 carries no form, and the note on line 8 names a test. Line 5
    states 10 L/min, and its marker ties that figure to a stored value. Before
    the fix, line 5 held itself through its marker, so the note's reach
    stopped there and nothing held line 3. Line 5 is passed over, as a
    paragraph with no figure is, so it does not take the note's test either.
    A paragraph that declares its own test still stops the note, as line 5
    of `NOTE_HELD_DOCUMENT` shows.
    """
    document = "\n".join(
        [
            "### Displayed precision",
            "",
            "One step of the display is 0.1 L of vapour.",  # line 3
            "",
            "The largest fresh gas flow is 10 L/min.",  # line 5
            "<!-- provenance: core/supported_ranges.py MAXIMUM_FRESH_GAS_FLOW_L_MIN = 10 -->",
            "",
            "**For developers.** `test_the_step_is_derived` repeats it.",  # line 8
            "",
        ]
    )

    members = dict(doc_check._numeric_paragraph_members(document, _numeric_family()))
    held = {line for line, member in members.items() if doc_check._holds_its_figures(member)}

    assert sorted(members) == [3, 5]
    assert held == {3, 5}
    assert "test_the_step_is_derived" in members[3]
    assert "test_the_step_is_derived" not in members[5]


@pytest.mark.parametrize(
    ("status", "refused"), [("ready", [3, 15, 19]), ("done", [3, 5, 15, 19, 23, 25])]
)
def test_a_developer_note_declaring_no_test_yet_holds_the_paragraph_above_it_while_owed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: str, refused: list[int]
) -> None:
    """A note's declared-none form holds the paragraph above it, as the paragraph's own would.

    So line 23 passes with the note on line 25 while `PL-8888` is open, and
    both fail once it is closed. Line 5's own declaration is still resolved
    against the queue, though the note on line 11 names a test: once
    `PL-8888` closes, line 5 fails. Lines 3, 15 and 19 fail either way,
    because no note holds them.
    """
    monkeypatch.setattr(doc_check, "BOUND_FAMILIES", (_numeric_family(),))

    report = _check_numeric_family(tmp_path, NOTE_HELD_DOCUMENT, status)

    assert sorted(int(error.split(":")[1]) for error in report.errors) == refused, report.errors
    assert report.declined == []


@pytest.mark.reads_item_store
def test_this_repository_holds_every_bound_family_to_its_members(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The families named in `BOUND_FAMILIES` conform here, not only in fixtures.

    A family joins that tuple only once its annotation pass has landed, so this
    is the assertion that the tuple never runs ahead of the document.

    It reads the item store, because a member declaring `no test yet` names
    the open item that owes its test. The hazard table's two cost rows have
    declared one against `PL-1P15` since `PL-VJZK`. Closing that item in a
    pull request that changes only item files must still run this test.
    """
    monkeypatch.setattr(doc_check, "BOUND_FAMILIES", REPOSITORY_BOUND_FAMILIES)
    report = doc_check.Report()
    doc_check.check_bound_families(Path(__file__).resolve().parents[2], report)

    assert report.errors == []
    assert report.declined == []
    assert report.declined == []


# --- paragraphs that describe the code (`PL-BLN0`) ---------------------------
#
# The fifth shape reads every paragraph of a section, and each must name the
# code it describes in a code span. An item id names work, not code, so a
# paragraph citing only an item id names nothing: that is how `PL-GPTN`'s
# paragraph read as open work after its code shipped.

PARAGRAPH_FAMILY_DOCUMENT = "\n".join(
    [
        "# Overview",
        "",
        "The run steps in `advance()`, in `core/uptake.py`.",  # line 3
        "",
        "- a list entry that names nothing",  # line 5
        "- a second entry, wrapped onto",  # line 6
        "  `core/thing.py`.",
        "",
        "```text",
        "a fenced diagram, which is not a paragraph",
        "```",
        "",
        "### A deeper heading",
        "",
        "A paragraph under it, citing only `PL-8888`.",  # line 15
        "",
        "# The next chapter",
        "",
        "Outside the family.",
        "",
    ]
)


def _paragraph_family() -> doc_check.BoundFamily:
    """Return a paragraph-shaped family over the fixture's "Overview", built here rather
    than read from `BOUND_FAMILIES`.

    It names `docs/MODEL.md` as its document only so that
    `_check_numeric_family` can write that file. The shape does not depend on
    which document holds it.
    """
    return doc_check.BoundFamily(
        document=doc_check.MODEL,
        heading="Overview",
        level=1,
        kind=doc_check.CODE_ENTITY,
        members=doc_check._paragraph_members,
        promise="every paragraph names the code it describes",
    )


def test_a_paragraph_family_reads_every_paragraph_down_to_the_next_chapter() -> None:
    """List entries and a deeper heading's paragraphs are members, and a fence is not."""
    members = list(doc_check._paragraph_members(PARAGRAPH_FAMILY_DOCUMENT, _paragraph_family()))

    assert [line for line, _ in members] == [3, 5, 6, 15]
    assert members[2][1] == "- a second entry, wrapped onto\n  `core/thing.py`."


@pytest.mark.parametrize(
    ("paragraph", "names"),
    [
        ("Built by `AgentUptakeSystem.for_agent()`.", True),
        ("Written by `core/thing.py`, after `PL-8888`.", True),
        ("Read from `data/patients/`.", True),
        ("Installed by `pyproject.toml`.", True),
        ("Recorded in `PL-8888`.", False),
        ("Recorded in `PL-8888` and `PL-TH35`.", False),
        ("Planned, no code yet (`PL-8888`).", False),
        ("No code span at all.", False),
        ("Blender's contract is `SpaceType`, as `PL-TH35` says.", False),
        ("Stated in `docs/MODEL.md` and `docs/items/`.", False),
        ("Saved by `SpaceType.blend_write`.", False),
    ],
)
def test_a_paragraph_names_code_only_with_a_name_the_code_defines(
    paragraph: str, names: bool
) -> None:
    """A Blender name, a document path and an item id name none of this project's code."""
    defined = {"AgentUptakeSystem", "for_agent", "save_state"}

    assert doc_check._names_code(paragraph, defined) is names


def test_the_code_names_are_what_the_tree_defines(tmp_path: Path) -> None:
    """Classes, functions, fields and attributes count, and a function's locals do not."""
    module = tmp_path / "src" / "anesthesia_sim" / "thing.py"
    module.parent.mkdir(parents=True)
    module.write_text(
        "LIMIT = 1\n"
        "class Thing:\n"
        "    width: int\n"
        "    def grow(self):\n"
        "        area = 2\n"
        "        self.height = area\n"
    )
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)

    names = doc_check._defined_code(tmp_path).names

    assert {"LIMIT", "Thing", "width", "grow", "height"} <= names
    assert "area" not in names


def test_a_declaration_is_resolved_even_where_the_paragraph_names_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A "no code yet" against a closed item fails though the paragraph names a module."""
    monkeypatch.setattr(doc_check, "BOUND_FAMILIES", (_paragraph_family(),))
    document = "# Overview\n\nThe chooser in `core/thing.py` is planned, no code yet (`PL-8888`).\n"
    for status, expected in (("ready", 0), ("done", 1)):
        report = _check_numeric_family(tmp_path / status, document, status)

        assert len(report.errors) == expected, report.errors


def test_a_paragraph_naming_no_code_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The list entry that names nothing fails, and so does the paragraph citing only an item."""
    monkeypatch.setattr(doc_check, "BOUND_FAMILIES", (_paragraph_family(),))
    report = _check_numeric_family(tmp_path, PARAGRAPH_FAMILY_DOCUMENT, "ready")

    assert [error.split(": §")[0] for error in report.errors] == [
        "docs/MODEL.md:5",
        "docs/MODEL.md:15",
    ]
    assert all("names no code" in error for error in report.errors)


def test_a_paragraph_declaring_no_code_yet_is_resolved_against_the_queue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A "no code yet" declaration passes on an open item and fails once the item closes."""
    monkeypatch.setattr(doc_check, "BOUND_FAMILIES", (_paragraph_family(),))
    document = "# Overview\n\nThe chooser is planned, no code yet (`PL-8888`).\n"
    for status, expected in (("ready", 0), ("done", 1)):
        report = _check_numeric_family(tmp_path / status, document, status)

        assert len(report.errors) == expected, report.errors


def test_the_review_list_gives_a_bound_paragraph_s_range_only_where_it_helps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A wrapped paragraph gets its line range.

    A one-line paragraph and a line outside the family get none.
    """
    monkeypatch.setattr(doc_check, "BOUND_FAMILIES", (_paragraph_family(),))
    paragraphs = doc_check._bound_paragraphs({doc_check.MODEL: PARAGRAPH_FAMILY_DOCUMENT})

    assert doc_check._candidate_line(doc_check.MODEL, 7, "thing", paragraphs) == (
        "    docs/MODEL.md:7  (thing); review the whole paragraph, lines 6-7"
    )
    assert doc_check._candidate_line(doc_check.MODEL, 3, "advance", paragraphs) == (
        "    docs/MODEL.md:3  (advance)"
    )
    assert doc_check._candidate_line(doc_check.MODEL, 19, "x", paragraphs) == (
        "    docs/MODEL.md:19  (x)"
    )


def test_candidates_gives_the_range_of_a_bound_paragraph_that_names_a_change(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A stale sentence is often a line away from the name that changed."""
    architecture = ARCHITECTURE.replace(
        "The map lists each module under `src/anesthesia_sim/`.\n",
        "The map lists each module under `src/anesthesia_sim/`. A run steps\n"
        "through `advance_thing`, which\nholds the clock.\n",
    )
    root = _repo(tmp_path, architecture=architecture)
    _git_init(root)
    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text("def advance_thing() -> None:\n    return None\n", encoding="utf-8")

    assert doc_check.main(["candidates", "--root", str(root), "--base", "HEAD"]) == 0
    assert (
        "docs/ARCHITECTURE.md:4  (advance_thing); review the whole paragraph, lines 3-5"
        in capsys.readouterr().out
    )


# --- the `not-delegable` subset count ----------------------------------------
#
# The three counts above state a list's *length*. This one states a property of
# its entries, and it is the only such count in the file that can be checked at
# all: `docket` reads `not-delegable:` off each item, so the number is a query
# over a field rather than a judgment about what an entry's work touches.
# `PL-GLBF` records why its two neighbors in the same section - "the two
# entries that change repository configuration" and "three entries reach into
# `src/`" - are left to the reader instead.

WITHHELD_GATE_ROADMAP = VERSIONED_GATE_ROADMAP.replace(
    "### Definition of done",
    "**Two entries are marked `not-delegable`,** which is worth knowing before\n"
    "the work is planned.\n\n### Definition of done",
)


def _withheld_errors(root: Path) -> list[str]:
    return [error for error in _errors(root) if "not-delegable" in error]


def _withheld_repo(tmp_path: Path, roadmap: str = WITHHELD_GATE_ROADMAP) -> Path:
    """A gate whose five entries hold two items withheld from delegation."""
    root = _repo(tmp_path, roadmap=roadmap)
    for identifier in ("PL-BBBB", "PL-CCCC", "PL-DDDD", "PL-FFFF", "PL-GGGG", "PL-HHHH"):
        _queue_item(root, identifier, classes="defect")
    _queue_item(root, "PL-BBBB", classes="defect", not_delegable="only a release proves it")
    _queue_item(root, "PL-DDDD", classes="defect", not_delegable="the setting is outside the tree")
    return root


def test_not_delegable_subset_count(tmp_path: Path) -> None:
    """A `not-delegable` count is held to the items, in both directions.

    The failure this closes is `PL-GLBF`'s: the sentence is hand-maintained, so
    it goes stale the next time an entry gains or loses the field, and until now
    nothing failed when it did.
    """
    root = _withheld_repo(tmp_path)

    assert _withheld_errors(root) == []

    stale = WITHHELD_GATE_ROADMAP.replace("**Two entries are marked", "**Four entries are marked")
    errors = _withheld_errors(_withheld_repo(tmp_path / "stale", roadmap=stale))

    assert len(errors) == 1
    assert "says 4 of v0.4.0's frozen entries" in errors[0]
    assert "but 2 of them hold an item carrying that field" in errors[0]


def test_a_not_delegable_count_counts_entries_rather_than_ids(tmp_path: Path) -> None:
    """One problem recorded under two ids is one entry, as everywhere else here.

    `PL-FFFF` and `PL-GGGG` share a line of the fixture's frozen list. Marking
    both leaves the count at three, not four - the same rule `GateEntry` states
    for the list's own size.
    """
    roadmap = WITHHELD_GATE_ROADMAP.replace("**Two entries are", "**Three entries are")
    root = _withheld_repo(tmp_path, roadmap=roadmap)
    for identifier in ("PL-FFFF", "PL-GGGG"):
        _queue_item(root, identifier, classes="defect", not_delegable="one problem, two ids")

    assert _withheld_errors(root) == []


def test_a_not_delegable_count_outside_the_gate_subsection_is_left_alone(tmp_path: Path) -> None:
    """Position fixes the meaning, so a sentence elsewhere counts nothing.

    A `Definition of done` bullet saying what a *later* milestone withholds is
    not a claim about this frozen list, and reading it as one would fail a
    correct sentence.
    """
    roadmap = WITHHELD_GATE_ROADMAP.replace(
        "- Everything above is done.",
        "- Everything above is done, and nine entries are marked `not-delegable` in v0.5.0.",
    )

    assert _withheld_errors(_withheld_repo(tmp_path, roadmap=roadmap)) == []


def test_a_not_delegable_count_is_declined_when_there_is_no_store(tmp_path: Path) -> None:
    """A store that is not there decides nothing, and says so rather than failing.

    `read_items` answers `[]` for an absent directory, which is right for the
    advisory that already reads it and would be a confident wrong answer here -
    every stated count would read as wrong by exactly its own size. A truncated
    checkout is the live case.
    """
    root = _withheld_repo(tmp_path)
    for item in (root / "docs" / "items").iterdir():
        item.unlink()
    (root / "docs" / "items").rmdir()

    report = doc_check.analyze(root)

    assert _withheld_errors(root) == []
    assert any("not-delegable" in line and "did not answer" in line for line in report.declined)


def test_a_not_delegable_count_is_declined_when_an_entry_id_has_no_item(tmp_path: Path) -> None:
    """A missing id makes the count uncomputable, not smaller.

    Read as "not withheld" it would fail a correct sentence and name the prose
    as the fault, on a tree whose real fault is the store. Nothing else in this
    file reports a frozen entry whose id has no item, so the decline is the
    only place that state is visible.
    """
    root = _withheld_repo(tmp_path)
    (root / "docs" / "items" / "PL-HHHH-demo.md").unlink()

    report = doc_check.analyze(root)

    assert _withheld_errors(root) == []
    assert any("not-delegable" in line and "did not answer" in line for line in report.declined)


# --- line citations ---------------------------------------------------------


def _items(root: Path, briefs: Mapping[str, str]) -> Path:
    """Write item briefs under `docs/items/`, keyed by the filename to write.

    A mapping rather than `**briefs`, because an id cannot be an identifier:
    the keyword form spelled it `PL_8888_open` and this helper put the hyphens
    back, which is the one spelling `tools/fixture_id_check.py` reads a rule
    of its own to see (`PL-L609`). Keyed this way the ids are ordinary string
    literals, which is the scan's main rule - and the closed-brief test below
    no longer needs `**{identifier: ...}` to pass an id that is not a name.
    """
    items = root / "docs" / "items"
    items.mkdir(parents=True, exist_ok=True)
    for name, body in briefs.items():
        (items / f"{name}.md").write_text(body, encoding="utf-8")
    return root


def _line_citation_errors(root: Path) -> list[str]:
    report = doc_check.Report()
    doc_check.check_line_citations(root, {}, report)
    return report.errors


def _brief(status: str, body: str, identifier: str = "PL-T3ST") -> str:
    """One item file as the store holds it: front matter, then the brief.

    Fenced, because the store reads a status from the front matter and nowhere
    else, and `_live_item_briefs` reads it through the store (`PL-X766`).
    """
    return f"---\nid: {identifier}\nstatus: {status}\n---\n\n**Problem.** {body}\n"


def test_a_line_citation_past_the_end_of_its_file_is_an_error(tmp_path: Path) -> None:
    """The one thing about a line citation that can be decided without judgment.

    Line 900 of a 1-line file cannot be what the sentence says, whatever the
    sentence says, so this is resolvability rather than truth - the same
    question `check_citations` asks of a path, one line finer.
    """
    root = _items(_repo(tmp_path), {"PL-8888-open": _brief("ready", "See `core/thing.py:900`.")})

    errors = _line_citation_errors(root)

    assert len(errors) == 1
    assert "core/thing.py:900" in errors[0]
    assert "has 0 lines" in errors[0]


def test_a_line_citation_inside_its_file_stays_quiet(tmp_path: Path) -> None:
    """Whether the line still holds the symbol is judgment, and is not decided here.

    A checker that fired on a citation it cannot evaluate would be disabled,
    which is the same as not having it.
    """
    root = _repo(tmp_path)
    (root / "src" / "anesthesia_sim" / "core" / "thing.py").write_text(
        "one\ntwo\nthree\n", encoding="utf-8"
    )
    _items(root, {"PL-8888-open": _brief("ready", "See `core/thing.py:2`.")})

    assert _line_citation_errors(root) == []


def test_a_closed_brief_is_exempt(tmp_path: Path) -> None:
    """`PL-G424`'s recorded decision, and the reason this check is worth having.

    A closed brief describes the tree as it was when the work was done. Holding
    one to today's tree would have raised 196 errors across this store that no
    session should act on - and a check nobody may act on trains a reader to
    skim the output where a real failure is printed.
    """
    root = _repo(tmp_path)
    # Spelled out rather than derived from the status, because `f"PL-{status.upper()}"`
    # mints `PL-DONE` and `PL-DROPPED`, neither of which is in `store.ID_ALPHABET`.
    for status, identifier in (("done", "PL-D0N3"), ("dropped", "PL-DRPD")):
        _items(root, {identifier: _brief(status, "See `core/thing.py:900`.", identifier)})

    assert _line_citation_errors(root) == []


def test_a_quoted_closed_status_is_read_as_the_store_reads_it(tmp_path: Path) -> None:
    """`PL-X766`: whether a brief is live is the store's reading of its status.

    `ITEM_STATUS_RE` took the first token after `status:`, so a quoted `"done"`
    came back with its quotes - a value in no status set - and the closed brief
    went under the live checks, where its stale citation was an error.
    """
    root = _items(_repo(tmp_path), {"PL-8888-done": _brief('"done"', "See `core/thing.py:900`.")})

    assert _line_citation_errors(root) == []


def test_one_analysis_reads_the_item_store_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`PL-LYH3`: every check that asks for the queue shares one read of it per run.

    Seven readers each parsed every item file for themselves: 16,289
    `parse_item` calls for 2,327 items in one analysis of this repository on
    2026-10-17, 2.0 s of a 32.4 s run. The second analysis reads the store
    again, so a store changed between two runs is never answered from the
    first run's read.
    """
    root = _items(_repo(tmp_path), {"PL-8888-open": _brief("ready", "It adds `core/thing.py`.")})
    reads: list[Path] = []
    real = doc_check.read_items

    def counted(directory: Path) -> list[doc_check.Item]:
        reads.append(directory)
        return real(directory)

    monkeypatch.setattr(doc_check, "read_items", counted)

    doc_check.analyze(root)
    first = len(reads)
    doc_check.analyze(root)

    assert (first, len(reads)) == (1, 2)


def test_an_item_may_quote_the_broken_citation_it_reports(tmp_path: Path) -> None:
    """An item whose subject is a stale citation must be able to show it.

    Without the escape, reporting the defect *is* the defect, and the only way
    to file the finding is to write it wrong.
    """
    root = _items(
        _repo(tmp_path),
        {"PL-8888-open": _brief("ready", "It still says:\n\n```text\ncore/thing.py:900\n```\n")},
    )

    assert _line_citation_errors(root) == []


def test_a_code_span_at_a_line_start_hides_no_citation_below_it(tmp_path: Path) -> None:
    """`PL-92MY`: a wrapped triple-backtick code span was read as a fence nothing closed.

    `PL-6SRZ`'s brief wraps one to a line's start, and no line citation below it
    was read while the check passed. A backtick fence's info string holds no
    backtick, so the line is a code span and opens nothing.
    """
    body = "The pattern\n``` `(test_\\w+)` ```, which cannot match.\n\nSee `core/thing.py:900`.\n"
    root = _items(_repo(tmp_path), {"PL-8888-open": _brief("ready", body)})

    errors = _line_citation_errors(root)

    assert len(errors) == 1
    assert "core/thing.py:900" in errors[0]


def test_a_fence_nothing_closes_hides_no_citation_below_it(tmp_path: Path) -> None:
    """A fence nothing closes is not a fence, so what follows it is still held to the tree."""
    body = "An example:\n\n```text\nnever closed\n\nSee `core/thing.py:900`.\n"
    root = _items(_repo(tmp_path), {"PL-8888-open": _brief("ready", body)})

    assert any("core/thing.py:900" in error for error in _line_citation_errors(root))


def test_an_ambiguous_bare_filename_declines(tmp_path: Path) -> None:
    """Two files of one name cannot say which line count the sentence meant.

    Picking either is a wrong answer stated confidently, which this tool holds
    to be worse than no answer.
    """
    root = _repo(tmp_path, modules=("core/thing.py", "app/thing.py"))
    _items(root, {"PL-8888-open": _brief("ready", "See `thing.py:900`.")})

    assert _line_citation_errors(root) == []


def test_a_line_citation_with_a_leading_slash_is_read_from_the_repository_root(
    tmp_path: Path,
) -> None:
    """`PL-H0CF`, one line finer: the file was looked for on the filesystem's root.

    So a citation of a file that is there was never compared with its length,
    and one of a file outside the checkout was stat'd as whoever ran the check.
    """
    root = _items(_repo(tmp_path), {"PL-8888-open": _brief("ready", "See `/core/thing.py:900`.")})

    assert any("/core/thing.py:900" in error for error in _line_citation_errors(root))


@pytest.mark.reads_item_store
def test_this_repository_resolves_every_live_line_citation() -> None:
    # The rule against the real store rather than a fixture: this is the one
    # that catches the third generation of a hand-repaired line number.
    report = doc_check.Report()
    root = Path(__file__).resolve().parents[2]
    doc_check.check_line_citations(root, doc_check.read_docs(root), report)

    assert report.errors == []


# --- path citations in item briefs ------------------------------------------


def _removed(tmp_path: Path, relative: str) -> Path:
    """A checkout whose history holds `relative` and whose tree no longer does."""
    root = _repo(tmp_path)
    removed = root / relative
    removed.parent.mkdir(parents=True, exist_ok=True)
    removed.write_text("", encoding="utf-8")
    _git_init(root)
    _git(root, "rm", "-q", relative)
    _git(root, "commit", "-qm", "remove it")
    return root


def _brief_path_report(root: Path) -> doc_check.Report:
    report = doc_check.Report()
    doc_check.check_citations(root, {}, report)
    return report


@pytest.mark.parametrize(
    ("relative", "token"),
    [
        ("src/anesthesia_sim/core/gone.py", "core/gone.py"),
        ("src/anesthesia_sim/core/gone.py", "src/anesthesia_sim/core/gone.py"),
        ("src/anesthesia_sim/core/gone.py", "/src/anesthesia_sim/core/gone.py"),
        ("src/anesthesia_sim/core/gone.py", "gone.py"),
        ("tools/retired/run.py", "tools/retired/"),
    ],
    ids=["package-relative", "repository-relative", "anchored", "bare", "directory"],
)
def test_a_path_citation_in_an_item_brief_is_resolved(
    tmp_path: Path, relative: str, token: str
) -> None:
    """`PL-1RTM`: a live brief citing a file the tree has lost is told so.

    The queue is where this project writes most of its prose and most of its
    paths, and no path citation in it was resolved. The removal is read from
    git rather than inferred, so the finding names the commit that made it.
    """
    root = _removed(tmp_path, relative)
    _items(root, {"PL-8888-open": _brief("ready", f"See `{token}`.")})
    commit = _git(root, "log", "-1", "--format=%h")

    errors = _brief_path_report(root).errors

    assert len(errors) == 1, errors
    assert f"cites `{token}`, which {commit} removed from the tree" in errors[0]


def test_a_brief_may_name_a_file_no_commit_ever_held(tmp_path: Path) -> None:
    """`PL-3NKZ`: a brief names the module its work will create, which is not drift.

    Measured 2026-10-03, most of the live queue's unresolved path citations
    were of this kind - planned files, examples, another repository's paths -
    and none of them was wrong. A complete history is what can say a path was
    never held, so a full checkout declines nothing.
    """
    root = _removed(tmp_path, "src/anesthesia_sim/core/gone.py")
    _items(root, {"PL-8888-open": _brief("ready", "It will add `core/planned.py`.")})

    report = _brief_path_report(root)

    assert report.errors == []
    assert report.declined == []


def test_a_closed_brief_citing_a_removed_file_is_not_held_to_the_tree(tmp_path: Path) -> None:
    """A closed brief records the tree its work was done against (`PL-G424`)."""
    root = _removed(tmp_path, "src/anesthesia_sim/core/gone.py")
    _items(root, {"PL-D0N3": _brief("done", "See `core/gone.py`.", "PL-D0N3")})

    assert _brief_path_report(root).errors == []


@pytest.mark.parametrize(
    "body",
    [
        "The port removed `core/gone.py`.\n<!-- absent: core/gone.py -->\n",
        "It still says:\n\n```text\nSee `core/gone.py`.\n```\n",
    ],
    ids=["marked", "fenced"],
)
def test_a_brief_naming_a_removal_on_purpose_can_say_so(tmp_path: Path, body: str) -> None:
    """A brief recording a rename or a removal names the old path deliberately.

    The `absent:` marker the documents use says so beside the sentence, and a
    fence shows a citation without making one, as for a stale line citation.
    """
    root = _removed(tmp_path, "src/anesthesia_sim/core/gone.py")
    _items(root, {"PL-8888-open": _brief("ready", body)})

    assert _brief_path_report(root).errors == []


def test_a_brief_s_unresolved_citations_are_declined_where_history_is_partial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unread or truncated history is said, never passed as a clean answer."""
    root = _items(_repo(tmp_path), {"PL-8888-open": _brief("ready", "It adds `core/planned.py`.")})

    unread = _brief_path_report(root)
    _git_init(root)
    monkeypatch.setattr(doc_check, "is_shallow", lambda *_: True)
    truncated = _brief_path_report(root)

    assert any(
        "git could not read" in line and "1 path citation " in line for line in unread.declined
    )
    assert any(
        "shallow clone" in line and "1 path citation " in line for line in truncated.declined
    )


def test_a_family_member_may_declare_no_test_yet_against_a_historical_id(tmp_path: Path) -> None:
    """The declared-none form took a four-character id only, so `PL-001` failed it.

    43 of the store's ids are three digits, and against one of them the fixed
    parenthesis that `docs/MODEL.md` prescribes for a missing test read as no declaration at
    all - a hard error on a row that had done exactly what the document asks
    (`PL-KYW3`).
    """
    root = _family_repo(tmp_path, "no test yet (`PL-001`)", items={"PL-001": "ready"})

    assert _family_errors(root) == []


# --- what a tag's span covers -----------------------------------------------


NOTES_0_2_4 = "## v0.2.4 - 2026-09-01\n\n### defect\n\n- PL-9WX1 The stamped one — #10\n"
NOTES_0_2_5 = "## v0.2.5 - 2026-09-08\n\n### defect\n\n- PL-7KD2 The late one — #11\n"


@pytest.mark.parametrize(
    ("cell", "reported"),
    [("| 1 items |", False), ("| 2 items |", True), ("", False)],
    ids=["agrees", "disagrees", "no-count"],
)
def test_a_version_row_item_count_is_held_to_its_notes(
    tmp_path: Path, cell: str, reported: bool
) -> None:
    """The row and the notes file are written by hand from the same items (`PL-S9X7`)."""
    roadmap = VERSIONED_ROADMAP.replace(
        "| v0.2.4 | Completed | The one before. |", f"| v0.2.4 | Completed | The one before. {cell}"
    ).replace(
        "| v0.2.5 | Completed / current baseline | The current one. |",
        "| v0.2.5 | Completed / current baseline | The current one. | 3 items |",
    )
    root = _versioned(tmp_path, roadmap=roadmap)
    (root / "docs" / "releases").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "releases" / "v0.2.4.md").write_text(NOTES_0_2_4, encoding="utf-8")
    report = doc_check.Report()

    doc_check.check_release_row_item_count(root, report)

    expected = ["ROADMAP.md:20: v0.2.4 says 2 items, but docs/releases/v0.2.4.md claims 1"]
    assert [e.split(";")[0] for e in report.errors] == (expected if reported else [])


def _git_run(root: Path, *command: str) -> None:
    # Real git, for the reason `_git_init` gives: what is under test is how
    # doc_check reads a checkout, so a stub would test the stub.
    subprocess.run(("git", *command), cwd=root, check=True, capture_output=True)


def _closed(pr: str, milestone: str) -> str:
    return f"status: done\nclosed: 2026-09-07\nmilestone: {milestone}\npr: {pr}\n"


def _span_repo(
    tmp_path: Path,
    history: Sequence[tuple[str, Mapping[str, str], str]],
    items: Mapping[str, str],
    *,
    name: str = "spans",
) -> Path:
    """A checkout whose history carries release tags, notes files and a store.

    `history` is one entry per commit, oldest first: its subject, the files it
    writes, and the release tag to put on it or `""` for none. Written this way
    rather than as a fixed fixture because every rule below turns on *where* in
    a span a commit sits, which only a real ordering can express.
    """
    root = tmp_path / name
    (root / "docs" / "items").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "releases").mkdir(parents=True, exist_ok=True)
    (root / "docket.toml").write_text('items_dir = "docs/items"\n', encoding="utf-8")
    for identifier, front in items.items():
        (root / "docs" / "items" / f"{identifier}-demo.md").write_text(
            f"---\nid: {identifier}\ntitle: Demo\npriority: P2\neffort: S\n{front}"
            "classes: docs\nadded: 2026-09-06\n---\n\n**Problem.** A thing.\n"
            "**Why it matters.** It does.\n**Done when.** Fixed.\n",
            encoding="utf-8",
        )
    _git_run(root, "init", "-q")
    _git_run(root, "config", "user.email", "test@example.invalid")
    _git_run(root, "config", "user.name", "Test")
    for subject, files, tag in history:
        for relative, text in files.items():
            written = root / relative
            written.parent.mkdir(parents=True, exist_ok=True)
            written.write_text(text, encoding="utf-8")
        _git_run(root, "add", "-A")
        _git_run(root, "commit", "-qm", subject)
        if tag:
            _git_run(root, "tag", tag)
    return root


#: The ordinary shape: v0.2.4 stamped `#10` and was cut in `#12`, while `#11`
#: merged before that cut without being stamped. v0.2.5 follows so that v0.2.4's
#: span is a closed one and therefore judged.
SPAN_HISTORY: tuple[tuple[str, dict[str, str], str], ...] = (
    ("PL-9WX1: the stamped one (#10)", {"work.txt": "a"}, ""),
    ("PL-7KD2: the late one (#11)", {"work.txt": "b"}, ""),
    ("PL-3NP4: cut v0.2.4 (#12)", {"docs/releases/v0.2.4.md": NOTES_0_2_4}, "v0.2.4"),
    ("PL-6RT5: cut v0.2.5 (#13)", {"docs/releases/v0.2.5.md": NOTES_0_2_5}, "v0.2.5"),
)

SPAN_ITEMS = {
    "PL-9WX1": _closed("10", "v0.2.4"),
    "PL-7KD2": _closed("11", "v0.2.5"),
    "PL-3NP4": _closed("12", "v0.2.5"),
    "PL-6RT5": "status: done\nclosed: 2026-09-14\npr: 13\n",
}


def _span_report(root: Path) -> doc_check.Report:
    report = doc_check.Report()
    doc_check.check_tag_span_covers_its_notes(root, report)
    return report


def test_a_closure_inside_a_span_its_notes_never_name_is_an_error(tmp_path: Path) -> None:
    """`PL-P669`: the two records disagree and neither points at the other.

    `#11` merged while v0.2.4 was being cut, so `git describe --contains`
    resolves it to v0.2.4 while v0.2.4's own notes stop short of it.
    """
    errors = _span_report(_span_repo(tmp_path, SPAN_HISTORY, SPAN_ITEMS)).errors

    assert len(errors) == 1
    assert errors[0].startswith("docs/releases/v0.2.4.md: 1 closing pull request")
    assert "(#11)" in errors[0]


def test_the_error_carries_the_line_that_clears_it(tmp_path: Path) -> None:
    """The message states the repair rather than the rule, so it can be pasted.

    `CLAUDE.md` asks a tool to print the few lines a decision needs instead of
    making the reader assemble them; here that is the bullet and the heading it
    belongs under, which is also what stops the line landing among what the cut
    stamped.
    """
    errors = _span_report(_span_repo(tmp_path, SPAN_HISTORY, SPAN_ITEMS)).errors

    assert doc_check.SPAN_HEADING in errors[0]
    assert "`- PL-7KD2 - #11 - described in v0.2.5`" in errors[0]


def test_naming_the_closure_in_the_notes_clears_it(tmp_path: Path) -> None:
    """The pointer is the whole requirement, and where it sits is the reader's.

    Both dispositions `PL-028F` left with a person satisfy this: a cut re-run
    that absorbs the work names it among the bullets, and a pointer section
    names it while leaving the cut's own account alone.
    """
    root = _span_repo(tmp_path, SPAN_HISTORY, SPAN_ITEMS)
    notes = root / "docs" / "releases" / "v0.2.4.md"
    notes.write_text(
        notes.read_text(encoding="utf-8")
        + f"\n{doc_check.SPAN_HEADING}\n\n"
        + doc_check.span_bullet(("PL-7KD2",), "11", "v0.2.5")
        + "\n",
        encoding="utf-8",
    )

    assert _span_report(root).errors == []


def test_a_span_whose_notes_name_every_closure_is_quiet(tmp_path: Path) -> None:
    """The common case, and the one that decides whether this check earns its place."""
    notes = NOTES_0_2_4 + "- PL-7KD2 The late one — #11\n"
    history = tuple(
        (subject, {"docs/releases/v0.2.4.md": notes}, tag)
        if tag == "v0.2.4"
        else (subject, files, tag)
        for subject, files, tag in SPAN_HISTORY
    )

    report = _span_report(_span_repo(tmp_path, history, SPAN_ITEMS))

    assert (report.errors, report.advisories, report.declined) == ([], [], [])


def test_a_span_note_names_its_pull_request_as_a_token(tmp_path: Path) -> None:
    """`PL-M9R6`: `#11` is not named by a note naming `#110` or `#111`.

    Read as a substring of the file it was, so a span holding a closure its
    notes never name passed whenever the number was a prefix of a longer one
    they carry. Both places a note names a pull request are held to the token:
    a claimed bullet's ` — #N` tail, and a pointer under `SPAN_HEADING`.
    """
    notes = (
        NOTES_0_2_4
        + "- PL-4MV8 A longer number — #110\n"
        + f"\n{doc_check.SPAN_HEADING}\n\n"
        + doc_check.span_bullet(("PL-5HQ3",), "111", "v0.2.5")
        + "\n"
    )
    history = tuple(
        (subject, {"docs/releases/v0.2.4.md": notes}, tag)
        if tag == "v0.2.4"
        else (subject, files, tag)
        for subject, files, tag in SPAN_HISTORY
    )

    errors = _span_report(_span_repo(tmp_path, history, SPAN_ITEMS)).errors

    assert len(errors) == 1
    assert "(#11)" in errors[0]


def _notes_span_report(tmp_path: Path, notes: str) -> doc_check.Report:
    """The span report over `SPAN_HISTORY` with v0.2.4's notes written as given."""
    history = tuple(
        (subject, {"docs/releases/v0.2.4.md": notes}, tag)
        if tag == "v0.2.4"
        else (subject, files, tag)
        for subject, files, tag in SPAN_HISTORY
    )
    return _span_report(_span_repo(tmp_path, history, SPAN_ITEMS))


#: `#11` named after a title wrapped onto an indented line, in each place a
#: note names a pull request: a claimed bullet, and a pointer.
WRAPPED_CLAIM = (
    NOTES_0_2_4 + "- PL-7KD2 The late one, whose title runs long\n  enough to wrap — #11\n"
)
WRAPPED_POINTER = (
    NOTES_0_2_4 + f"\n{doc_check.SPAN_HEADING}\n\n- PL-7KD2 - #11 - described\n  in v0.2.5\n"
)
#: The claimed bullet carried on from the margin instead.
LAZY_CLAIM = NOTES_0_2_4 + "- PL-7KD2 The late one, whose title runs long\nenough to wrap — #11\n"


def test_a_releases_own_cut_is_not_a_closure_its_notes_owe_a_line(tmp_path: Path) -> None:
    """Inside its own span by construction, and stamped by the next release every time.

    `#12` cut v0.2.4 and `PL-3NP4` carries `milestone: v0.2.5`, which is the
    convention `ROADMAP.md` § "Tags" writes down. It accounted for 40 of the 63
    span-crossing closures in this repository on 2026-09-22, so reporting it
    would bury the 23 that are findings.
    """
    errors = _span_report(_span_repo(tmp_path, SPAN_HISTORY, SPAN_ITEMS)).errors

    assert not any("#12" in message for message in errors)


def test_the_cut_is_found_from_the_notes_it_added_not_from_its_subject(tmp_path: Path) -> None:
    """A release whose cut is worded another way keeps its exemption.

    "cut v0.2.4" is prose and nothing holds a subject to it; the commit that
    *added* `docs/releases/v0.2.4.md` is a fact about the tree.
    """
    history = tuple(
        ("PL-3NP4: ship it (#12)", files, tag) if tag == "v0.2.4" else (subject, files, tag)
        for subject, files, tag in SPAN_HISTORY
    )

    errors = _span_report(_span_repo(tmp_path, history, SPAN_ITEMS)).errors

    assert not any("#12" in message for message in errors)


def test_the_newest_spans_strangers_are_not_reported_yet(tmp_path: Path) -> None:
    """Its pointer would have to name a release that has not been cut.

    Requiring it would turn `make check` red on a state nobody can clear, which
    is the failure `PL-8HJ2` removed and the one `check_tags` stays silent on
    for the same reason. `#13` cut v0.2.5 and is stamped by nothing yet.
    """
    errors = _span_report(_span_repo(tmp_path, SPAN_HISTORY, SPAN_ITEMS)).errors

    assert not any("v0.2.5.md" in message for message in errors)


def test_the_newest_spans_strangers_are_reported_once_the_next_release_has_notes(
    tmp_path: Path,
) -> None:
    """The cut that writes the next notes is told what the last notes owe (`PL-JLYG`).

    The newest tag's span was skipped until the next tag existed. So the v0.5.6
    cut was never asked for v0.5.5's pointer, and `make check` turned red on
    `main` for every session once the owner pushed the v0.5.6 tag. Here
    v0.2.5's cut is committed and not yet tagged, so v0.2.4 is the newest tag.
    """
    cut = ("PL-6RT5: cut v0.2.5 (#13)", {"docs/releases/v0.2.5.md": NOTES_0_2_5}, "")
    errors = _span_report(_span_repo(tmp_path, (*SPAN_HISTORY[:3], cut), SPAN_ITEMS)).errors

    assert len(errors) == 1
    assert errors[0].startswith("docs/releases/v0.2.4.md: 1 closing pull request")
    assert "(#11)" in errors[0]
    assert "`- PL-7KD2 - #11 - described in v0.2.5`" in errors[0]


def test_the_newest_spans_strangers_wait_while_no_newer_release_has_notes(tmp_path: Path) -> None:
    """With v0.2.4 the newest tag and no later notes, no release exists to name yet."""
    assert _span_report(_span_repo(tmp_path, SPAN_HISTORY[:3], SPAN_ITEMS)).errors == []


def test_a_dropped_items_pull_request_is_not_a_closure(tmp_path: Path) -> None:
    """Nothing shipped, so no release's notes owe it a line."""
    items = dict(SPAN_ITEMS)
    items["PL-7KD2"] = "status: dropped\nclosed: 2026-09-07\nreason: Superseded.\npr: 11\n"

    assert _span_report(_span_repo(tmp_path, SPAN_HISTORY, items)).errors == []


def test_a_closure_whose_subject_carries_no_number_is_invisible(tmp_path: Path) -> None:
    """A floor on what the span read can prove, not a rule about it.

    85 of this store's recorded pull requests are in that state, all numbered 3
    to 105, from before the squash-subject convention. Saying nothing is the
    honest answer: the commit cannot be placed in a span at all.
    """
    history = tuple(
        ("PL-7KD2: the late one", files, tag) if "#11" in subject else (subject, files, tag)
        for subject, files, tag in SPAN_HISTORY
    )

    assert _span_report(_span_repo(tmp_path, history, SPAN_ITEMS)).errors == []


def test_a_truncated_clone_declines_instead_of_reporting_a_span_it_cannot_walk(
    tmp_path: Path,
) -> None:
    """A shallow clone that finds a short span declines instead of reporting it.

    A shallow clone holds some tags and not the commits between them, so a span
    it cannot walk and one whose notes are genuinely short look identical from
    inside it.
    """
    origin = _span_repo(tmp_path, SPAN_HISTORY, SPAN_ITEMS, name="origin")
    clone = tmp_path / "shallow"
    subprocess.run(
        ("git", "clone", "-q", "--depth", "3", "--no-local", origin.as_uri(), str(clone)),
        check=True,
        capture_output=True,
    )

    report = _span_report(clone)

    assert report.errors == []
    assert any("shallow clone" in message for message in report.declined)


def test_a_truncated_clone_with_no_finding_still_says_it_could_not_walk_its_spans(
    tmp_path: Path,
) -> None:
    """A clean result from a shallow clone is no answer, so it declines (`PL-9GBS`).

    Cloned two commits deep, the checkout holds neither `#11` nor `#10`, so it
    finds nothing missing from v0.2.4's notes, while the full history finds
    `#11` missing. Before this, the shallow clone reported nothing at all.
    """
    origin = _span_repo(tmp_path, SPAN_HISTORY, SPAN_ITEMS, name="origin")
    clone = tmp_path / "shallow"
    subprocess.run(
        ("git", "clone", "-q", "--depth", "2", "--no-local", origin.as_uri(), str(clone)),
        check=True,
        capture_output=True,
    )

    report = _span_report(clone)

    assert doc_check.is_shallow(clone), "the fixture must actually truncate the clone"
    assert _span_report(origin).errors, "the full history must find what the clone cannot"
    assert report.errors == []
    assert [line for line in report.declined if "shallow clone" in line] == [
        "docs/releases: the checkout is a shallow clone, so a closure older than its history "
        "holds may be missing from its release's notes without this check seeing it; "
        "`git fetch --unshallow --tags` makes the question answerable"
    ]


def test_a_truncated_clone_that_holds_no_tag_declines_rather_than_passing(tmp_path: Path) -> None:
    """A depth-1 clone of an untagged commit fetches no tag, and still declines (`PL-9GBS`).

    The full history finds `#11` missing from v0.2.4's notes. Cloned one commit
    deep at a commit after v0.2.5, the checkout holds no tag at all, and the
    check used to return before it asked whether the clone was shallow, so it
    reported neither an error nor a decline.
    """
    history = (*SPAN_HISTORY, ("PL-8QW3: after the cut (#14)", {"work.txt": "c"}, ""))
    origin = _span_repo(tmp_path, history, SPAN_ITEMS, name="origin")
    clone = tmp_path / "shallow"
    subprocess.run(
        ("git", "clone", "-q", "--depth", "1", "--no-local", origin.as_uri(), str(clone)),
        check=True,
        capture_output=True,
    )

    report = _span_report(clone)

    assert doc_check.tags(clone).names == frozenset(), "the fixture must fetch no tag"
    assert _span_report(origin).errors, "the full history must find what the clone cannot"
    assert report.errors == []
    assert report.declined == [
        "docs/releases: the checkout is a shallow clone and holds no release tag, so no tag "
        "span was compared against its notes; `git fetch --unshallow --tags` makes the "
        "question answerable"
    ]


def test_a_store_that_will_not_read_declines(tmp_path: Path) -> None:
    """A check that never ran is never reported as one that passed (`PL-XCYB`)."""
    root = _span_repo(tmp_path, SPAN_HISTORY, SPAN_ITEMS)
    for brief in (root / "docs" / "items").glob("*.md"):
        brief.unlink()
    (root / "docs" / "items").rmdir()

    report = _span_report(root)

    assert report.errors == []
    assert any("item store would not read" in message for message in report.declined)


def test_one_pull_request_stamped_by_two_releases_gets_a_line_for_each(tmp_path: Path) -> None:
    """`#225` closed `PL-SZ56`, stamped by v0.3.0, and `PL-21GS`, stamped by v0.4.15.

    One bullet naming both releases would leave the reader to work out which id
    is described where, which is the lookup the pointer exists to remove.
    """
    items = dict(SPAN_ITEMS)
    items["PL-9WX1"] = _closed("11", "v0.3.0")
    notes = NOTES_0_2_4.replace("- PL-9WX1 The stamped one — #10\n", "")
    history = tuple(
        (subject, {"docs/releases/v0.2.4.md": notes}, tag)
        if tag == "v0.2.4"
        else (subject, files, tag)
        for subject, files, tag in SPAN_HISTORY
    )

    errors = _span_report(_span_repo(tmp_path, history, items)).errors

    assert len(errors) == 1
    assert "`- PL-7KD2 - #11 - described in v0.2.5`" in errors[0]
    assert "`- PL-9WX1 - #11 - described in v0.3.0`" in errors[0]


def test_a_repository_that_writes_no_release_notes_is_told_nothing(tmp_path: Path) -> None:
    """Silence rather than a decline, the shape `release.is_untagged` uses.

    Adopting the practice is the project's decision and not this tool's, so a
    checkout that keeps no notes is told nothing at all. A decline there would
    report an unrun check on every run of every such checkout, which costs
    attention forever and changes no decision.
    """
    root = _span_repo(tmp_path, SPAN_HISTORY, SPAN_ITEMS, name="bare")
    for notes in (root / "docs" / "releases").glob("*.md"):
        notes.unlink()
    (root / "docs" / "releases").rmdir()

    report = _span_report(root)

    assert (report.errors, report.declined) == ([], [])


def _seeded(root: Path) -> Path:
    """A real checkout holding one committed file, `seed.txt`."""
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    _git_init(root)
    return root


def test_changed_paths_names_an_untracked_non_ascii_file_as_written(tmp_path: Path) -> None:
    """`ls-files` quoted an untracked `new é.py` that the diff beside it did not (`PL-Y2L6`).

    Read bare, the sweep's untracked half named it `"new \\303\\251.py"`, a file
    no document can cite, so a stale citation of it was never searched for.
    """
    root = _seeded(tmp_path)
    (root / "seed.txt").write_text("changed\n", encoding="utf-8")
    (root / "new é.py").write_text("VALUE = 1\n", encoding="utf-8")

    assert doc_check._changed_paths(root, "HEAD") == ["new é.py", "seed.txt"]


def test_git_names_a_failed_read_by_its_subcommand(tmp_path: Path) -> None:
    """An argv opening with an option named its failure `git -c` (`PL-0T5X`)."""
    root = _seeded(tmp_path)

    with pytest.raises(doc_check.GitUnanswered, match=r"^`git diff` exited 128: "):
        doc_check._git_output(root, "-c", "core.quotePath=false", "diff", "--name-only", "nowhere")


def test_git_answers_an_undecodable_path_as_unanswered(tmp_path: Path) -> None:
    """A path git writes in bytes that are not UTF-8 is unread, not a traceback (`PL-0T5X`).

    Under `-z` git prints a Latin-1 `café.py` as the byte `\\351`, which the
    decode `subprocess.run(text=True)` makes raises on; `vcs._run_git` already
    answered it as a silence (`PL-8HSX`).
    """
    root = _seeded(tmp_path)
    blob = _git(root, "hash-object", "-w", "seed.txt").encode()
    # Through the index alone, so no filesystem is asked to hold the name.
    cacheinfo = b"100644," + blob + b",caf\xe9.py"
    subprocess.run(
        [b"git", b"update-index", b"--add", b"--cacheinfo", cacheinfo], cwd=root, check=True
    )
    _git(root, "commit", "-qm", "add a Latin-1 name")

    with pytest.raises(
        doc_check.GitUnanswered, match=r"^`git diff` printed output this cannot read"
    ):
        doc_check._git_output(root, "diff", "--no-renames", "-z", "--name-only", "HEAD~1", "HEAD")


# --- statements a format carries across lines (`PL-R417`) --------------------
#
# Each reader below once took a physical line for a statement its format lets
# run on: CommonMark continues a paragraph across a soft break (0.31.2 § 4.8,
# § 6.8) and a code span across a line ending (§ 6.1), and make continues a line
# ending in a backslash (GNU make manual, "Splitting Long Lines", "Splitting
# Recipe Lines"). The guard hands every reader its format's continuation forms
# and holds it to reading the statement whole, or refusing it by name. The YAML
# readers join it with the slice that teaches them.


def _gate_heading_wrapped(tmp_path: Path) -> list[str]:
    """A group heading wrapped before its count, and the count now wrong."""
    roadmap = GATE_ROADMAP.replace(
        "*The loop is visibly broken without these — two entries:*",
        "*The loop is visibly broken without these —\nthree entries:*",
    )
    return _gate_errors(tmp_path, roadmap)


def _withheld_sentence_wrapped(tmp_path: Path) -> list[str]:
    """A `not-delegable` count wrapped mid-sentence, and the count now wrong."""
    roadmap = WITHHELD_GATE_ROADMAP.replace(
        "**Two entries are marked `not-delegable`,**",
        "**Three entries are\nmarked `not-delegable`,**",
    )
    return _withheld_errors(_withheld_repo(tmp_path, roadmap))


def _split_marker_errors(root: Path) -> list[str]:
    return [error for error in _errors(root) if "does not close on its line" in error]


def _provenance_marker_split(tmp_path: Path) -> list[str]:
    model = MODEL + (
        "\nThe fraction is 0.5.\n"
        "<!-- provenance: data/agents/demo.json\n"
        "blood_gas_partition_coefficient = 0.5 -->\n"
    )
    return _split_marker_errors(_repo(tmp_path, model=model))


def _absent_marker_split(tmp_path: Path) -> list[str]:
    readme = README + "\nA `tools/planned.py` will do it.\n<!-- absent:\ntools/planned.py -->\n"
    return _split_marker_errors(_repo(tmp_path, readme=readme))


def _lazy_family_member(tmp_path: Path) -> list[str]:
    """A list member whose second line lost its indent."""
    model = MODEL.replace(f"  (`{LIST_FAMILY_TEST}`).", f"(`{LIST_FAMILY_TEST}`).")
    return [error for error in _errors(_repo(tmp_path, model=model)) if "bound family" in error]


def _lazy_milestone_entry(tmp_path: Path, entry: str, carried: str) -> list[str]:
    """A frozen-list or `Required scope` entry carried on by a line with no indent."""
    roadmap = GATE_ROADMAP.replace(entry, carried)
    errors = _errors(_repo(tmp_path, roadmap=roadmap))
    return [error for error in errors if "not read whole" in error]


def _wrapped_family_member(_: Path) -> bool:
    """A list member naming its test in a code span the wrap broke."""
    document = LIST_FAMILY_DOCUMENT.replace(
        "`test_the_clock_states_its_playback_rate`", "`test_the_clock_states_\n  its_playback_rate`"
    )
    members = list(doc_check._list_members(document, _list_family()))
    return doc_check._names_a_test(members[1][1])


#: CI's coverage run, continued as `_continued_coverage_gate`'s Makefile continues it.
CONTINUED_RUN = (
    "|\n          uv run pytest -n auto \\\n"
    "            --cov=demo.core --cov-branch --cov-fail-under=100"
)
#: The same run on one line.
ONE_LINE_RUN = "uv run pytest -n auto --cov=demo.core --cov-branch --cov-fail-under=100"


def _continued_coverage_gate(tmp_path: Path, run: str) -> list[str]:
    """One coverage run continued in the Makefile, and CI's `run:` step spelled as given."""
    root = _repo(tmp_path)
    (root / "Makefile").write_text(
        ".PHONY: check\ncheck:\n\tuv run pytest -n auto \\\n"
        "\t  --cov=demo.core --cov-branch --cov-fail-under=100\n",
        encoding="utf-8",
    )
    _with_workflow(
        root,
        "name: quality\n\non: [push, pull_request]\n\njobs:\n  checks:\n"
        f"    runs-on: ubuntu-latest\n    steps:\n      - run: {run}\n",
    )
    return [error for error in _errors(root) if "coverage" in error]


def _continued_parity(tmp_path: Path) -> tuple[list[str], list[str]]:
    """A script run with an option the next recipe line carries, as CI runs it."""
    root = _parity_repo(
        _repo(tmp_path),
        local=["python3 tools/b_check.py", "python3 tools/a_check.py \\\n\t--strict"],
        workflows={
            "quality.yml": (
                GATING_WORKFLOW,
                ["python3 tools/a_check.py --strict", "python3 tools/b_check.py"],
            )
        },
    )
    report = doc_check.Report()
    doc_check.check_gate_parity(root, report)
    return report.errors, report.declined


def _ruff_errors(tmp_path: Path, check: str) -> list[str]:
    return [error for error in _errors(_ruffed(_repo(tmp_path), check=check)) if "ruff" in error]


#: The job a step is read under, since `workflow_commands` reads only a job's steps (`PL-S3XS`).
STEP_JOB = "jobs:\n  checks:\n    steps:\n"


def _step_commands(
    step: str, unread: list[doc_check.UnreadStatement] | None = None
) -> list[tuple[str, int]]:
    """What `workflow_commands` reads from `step` under `STEP_JOB`, at the step's own lines.

    The steps it declines go on `unread` where one is passed, and must be none
    where it is not.
    """
    below = STEP_JOB.count("\n")
    commands, declined = doc_check.workflow_commands(STEP_JOB + step)
    if unread is None:
        assert declined == []
    else:
        unread += declined
    return [(command, line - below) for command, line in commands]


def _run_step(step: str) -> tuple[list[tuple[str, int]], list[tuple[int, str]]]:
    """The commands `workflow_commands` reads from a step, and each step it declines, by form."""
    unread: list[doc_check.UnreadStatement] = []
    commands = _step_commands(step, unread)
    return commands, [
        (
            declined.line - STEP_JOB.count("\n"),
            declined.why.removeprefix("this `run:` step is ").partition(",")[0],
        )
        for declined in unread
    ]


def _step_runs(step: str) -> list[tuple[str, ...]]:
    """The simple commands `workflow_runs` reads from `step` under `STEP_JOB`, as the gate does."""
    report = doc_check.Report()
    runs, unread = doc_check.workflow_runs(STEP_JOB + step)
    doc_check._decline_steps(report, Path("ci.yml"), unread, "unread")
    assert not report.declined and not unread
    return runs


def _refused(read: Callable[[], object]) -> object:
    """A reader's answer, or the form it names in declining to give one."""
    try:
        return read()
    except (
        doc_check.UnreadStatement,
        rules_paths_check.Unreadable,
        rcc.Undecidable,
        UnreadFrontMatter,
    ) as unread:
        return f"declined: {str(unread).partition(',')[0]}"


def _job_names(*name: str) -> list[str]:
    """The check names `required_checks_check` reads off a `checks` job with these lines."""
    lines = ["jobs:", "  checks:", *name, "    runs-on: ubuntu-latest"]
    return [job.check_name for job in rcc._jobs(lines, "quality.yml")]


def _relaxed_pin(tmp_path: Path, pyproject: str) -> str:
    """The `requires-python` drift.yml's relax-the-pin step leaves, or what it refused with.

    Runs the step's own script, cut out of the workflow at its heredoc, in a
    directory holding `pyproject` alone (`PL-FCQP`).
    """
    root = Path(__file__).resolve().parents[2]
    lines = (root / ".github" / "workflows" / "drift.yml").read_text(encoding="utf-8").split("\n")
    step = lines.index("      - name: relax the interpreter pin for this run only")
    start = next(i for i in range(step, len(lines)) if lines[i].strip() == "python3 - <<'PY'")
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "PY")
    (tmp_path / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    ran = subprocess.run(
        [sys.executable, "-c", textwrap.dedent("\n".join(lines[start + 1 : end]))],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    if ran.returncode:
        return f"refused: {ran.stderr.strip()}"
    written = tomllib.loads((tmp_path / "pyproject.toml").read_text(encoding="utf-8"))
    return str(written["project"]["requires-python"])


#: A rule's front matter whose description is a literal block holding `---`.
INDENTED_RULE = '---\ndescription: |\n  ---\n  more\npaths:\n  - "/src/**"\n---\nbody\n'
#: A rule whose quoted description carries a line opening `paths:`, which
#: YAML reads as the description's and no key (`PL-BM8T`). The line is indented
#: past the key's column, since YAML refuses it at the first column (`PL-P6LL`).
QUOTED_PATHS_RULE = (
    '---\ndescription: "Loads at launch, since no\n paths: key defers it"\n---\nbody\n'
)
#: A front matter whose keys carry two dates, each its own record (`PL-2MLT`).
DATED_FRONT_MATTER = (
    "---\nname: example\ndescription: Decided by the project owner on 2026-06-01\n"
    "paths: src/**, re-checked 2026-10-04\n---\n\nBody.\n"
)


TEX_ERROR = (
    "docs/NOTE.md:2 writes math as `{}`, which GitHub does not render; use `$`...`$` inline "
    "or a `$$` fence for a block"
)
LAZY_LIST_ERROR = (
    "{}: a list entry of the v0.4.0 section was not read whole, so the gate and scope "
    "docket reads there may be short: this line carries on the entry above it without an "
    "indent, which CommonMark reads as part of that entry and the list walker does not; "
    "indent it to keep it in the entry, or put a blank line before it"
)
SPLIT_MARKER_ERROR = (
    "{}: this `{}:` marker does not close on its line; a marker is read a line at a time, so "
    "this one was read as nothing - write it on one line"
)


def _citation_findings(tmp_path: Path, readme: str, brief: str = "") -> list[str]:
    """What the citation checks say of `readme`, with `brief` as `PL-T3ST`'s where given.

    A refusal of a quotation its paragraph never closes is among them (`PL-T73L`).
    """
    root = _repo(tmp_path, readme=readme)
    if brief:
        _item(root, "PL-T3ST-demo", _brief("done", brief))
    return _quotation_findings(root)


def _live_brief_findings(tmp_path: Path, item: str) -> list[str]:
    """What the citation checks say of `item`, written whole as `PL-T3ST`'s live file."""
    root = _repo(tmp_path)
    _item(root, "PL-T3ST-demo", item)
    return _quotation_findings(root)


def _docstring_findings(tmp_path: Path, body: str) -> list[str]:
    """What the citation checks say of `body`, written as a module's docstring."""
    root = _repo(tmp_path)
    _docstringed(root, body)
    return _quotation_findings(root)


def _quotation_findings(root: Path) -> list[str]:
    """What the citation checks say of the sections and quotations `root` cites."""
    report = doc_check.analyze(root)
    said = ("cites section", "names a section", "quotes ", "opens a quotation")
    return [
        finding for finding in report.errors + report.advisories if any(s in finding for s in said)
    ]


def _brief_path_sites(tmp_path: Path, removed: str, item: str) -> list[str]:
    """Where the brief path check says `item`, `PL-T3ST`'s live file, cites `removed`, deleted."""
    root = _removed(tmp_path, removed)
    _item(root, "PL-T3ST-demo", item)
    return [error.partition(": cites")[0] for error in _brief_path_report(root).errors]


#: A live brief whose title leaves a backtick open and whose payoff cites a
#: path git history shows deleted (`PL-CZ28`).
STRAY_BACKTICK_BRIEF = (
    "---\nid: PL-T3ST\nstatus: ready\ntitle: The reader counts a stray ` backtick\n"
    "payoff: no brief cites `tools/gone.py` once it is gone\n---\n\n**Problem.** x\n"
)
#: A live brief whose title opens a quotation that a later field closes.
SPLIT_QUOTATION_BRIEF = (
    '---\nid: PL-T3ST\nstatus: ready\ntitle: It holds `docs/MODEL.md` § "Known\n'
    'priority: P3\nsummary: limitations" to that file\n---\n\n**Problem.** x\n'
)
#: A section quoted across a soft break, between a thematic break and the `---`
#: underlining its paragraph as a setext heading (CommonMark 0.31.2 §§ 4.1,
#: 4.3), as a passage holds them; read as a document, the two lines were a
#: front matter's fences (`PL-WX79`).
RULED_QUOTATION = '---\nIt holds `docs/MODEL.md` § "Known\nlimitations" to that file.\n---\n'


#: A live brief whose `reason` quotes `README.md` across the lines `{lines}`
#: hold, which `docket.model._fold` reads on through (`PL-4J5H`).
FOLDED_BRIEF = (
    "---\nid: PL-T3ST\nstatus: ready\nreason: it holds `README.md`'s \"Alpha\n"
    '{lines}\n  beta gamma." as written\n---\n\n**Problem.** x\n'
)
#: Each line a field continues on where CommonMark 0.31.2 opens a block at the
#: margin and so ends the paragraph `_fold` reads on through, by the block. The
#: fence is closed, since `docket.markdown` reads one nothing closes as written.
OPENS_A_BLOCK = {
    "a list item": "  - delta",
    "a fence": "  ```\n  ```",
    "an HTML tag": "  <div>",
    "a thematic break": "  ***",
}
#: Each line inside a field `_fold` reads past and no Markdown paragraph can
#: cross, or one the citation readers read otherwise: declined by name. A
#: comment line is not one, since it ends the field above it (`PL-B53Y`).
DECLINED_FIELD = {
    "a blank line": ("  delta\n", "holds a blank or unread line"),
    "a block quote": ("  > delta", "continues on a line opening with `>`"),
}


@pytest.mark.parametrize("form", [*OPENS_A_BLOCK, *DECLINED_FIELD])
def test_a_front_matter_field_reaches_the_markdown_readers_as_one_statement(
    tmp_path: Path, form: str
) -> None:
    """`PL-4J5H`: a field is read as `_fold` reads it, one statement, or declined by name.

    Handed over as written, a continuation line opening a list item, a fence,
    an HTML block or a thematic break ended the field's paragraph, so a
    quotation `_fold` and YAML read closed was refused as unclosed at the cut.
    A blank line no paragraph crosses, and a `>` the citation readers drop
    as a block quote's marker, decline the field instead.
    """
    if form in OPENS_A_BLOCK:
        line, why = OPENS_A_BLOCK[form], ""
    else:
        line, why = DECLINED_FIELD[form]
    brief = FOLDED_BRIEF.format(lines=line)
    words = " ".join(parse_item(brief, "x.md").reason.split('"')[1].split())
    root = _repo(tmp_path, readme=f"# Demo\n\n{words}\n")
    _item(root, "PL-T3ST-demo", brief)
    report = doc_check.analyze(root)
    said = ("cites section", "names a section", "quotes ", "opens a quotation")

    assert [f for f in report.errors + report.advisories if any(s in f for s in said)] == []
    declined = [entry for entry in report.declined if "`reason`" in entry]
    if why:
        assert declined and all(why in entry for entry in declined), report.declined
        return
    assert declined == []
    pieces = doc_check._brief_pieces(brief, Path("x.md"), "quotation", [])
    field = next(piece for first, piece in pieces if first == 4)
    statements = list(docket_markdown.statement_lines(field.splitlines()))
    assert statements == [(0, len(field.splitlines()))]


def _possessive_sites(tmp_path: Path, readme: str) -> list[str]:
    return possessive_section_check.sites(_repo(tmp_path, readme=readme), [])


def _passage_of(body: str) -> str:
    """The passage a superseded marker at the start of `body` covers."""
    start, end = docket_checks._passage(body, 0)
    return body[start:end]


def _threads(tmp_path: Path, notes: str) -> list[tuple[str, int]]:
    """The working-notes threads `notes` holds, as each one's title and line."""
    path = tmp_path / "WORKING_NOTES.md"
    path.write_text(notes, encoding="utf-8")
    return [(thread.title, thread.line) for thread in read_threads(path)]


def _cue_ids(body: str) -> list[str]:
    """The ids a brief's prose names as prerequisites, in the order it names them."""
    found = docket_checks._prerequisite_matches(body, docket_checks.PROSE_DEPENDENCY)
    return [match.group(1) for match in found]


def _entry_spans(text: str) -> tuple[list[tuple[int, int]], list[int]]:
    """Each top-level list entry's span of lines, and the line of each one declined."""
    spans, unread = document_entry_lines(text.splitlines())
    return list(spans), [entry.line for entry in unread]


def _fence_spans(text: str) -> list[tuple[int, int]]:
    """Each closed fence in `text`, as the index of its opening line and of its last."""
    return [(block.start, block.end) for block in fence_blocks(text)]


#: A milestone whose exclusions sit under a setext heading, which ends the
#: section rather than leaving its entry to be read as scope.
SETEXT_EXCLUSION = (
    "## v9.9.0 \u2014 Demo\n\n### Required scope\n\n- Something (queue item `PL-CCCC`).\n\n"
    "Explicitly out of scope for v9.9.0\n==================================\n\n"
    "- Something else (queue item `PL-BBBB`).\n"
)
#: A milestone section kept as a template inside a comment.
COMMENTED_MILESTONE = (
    "<!--\n## v9.9.9 \u2014 Old\n\n### Required scope\n\n- X (queue item `PL-MNPQ`).\n-->\n"
)


#: An item whose `recurrences:` value wraps onto an indented line.
WRAPPED_RECURRENCES = (
    "---\nid: PL-B2B2\ntitle: The other\nstatus: ready\n"
    "recurrences: 2026-09-01 PL-B1B1, 2026-09-02 PL-BBBB,\n  2026-09-03 PL-CCCC\n---\n\nBody.\n"
)


def _queue_edit(tmp_path: Path, edit: Callable[[str], str], base: str = WRAPPED_RECURRENCES) -> str:
    """How the queue-edit audit classifies `edit` made to `base`, by default wrapped recurrences."""
    root = tmp_path / "queue"
    item = root / "docs" / "items" / "PL-B2B2-the-other.md"
    item.parent.mkdir(parents=True)
    item.write_text(base, encoding="utf-8")
    _git_init(root)
    item.write_text(edit(base), encoding="utf-8")
    _git(root, "commit", "-qam", "PL-K7QX capture a finding")
    return sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), "docs/items/PL-B2B2-the-other.md")


def _queue_capture(tmp_path: Path, text: str) -> str:
    """How the queue-edit audit classifies a commit creating an item file holding `text`."""
    root = tmp_path / "queue"
    root.mkdir()
    (root / "README.md").write_text("Demo.\n", encoding="utf-8")
    _git_init(root)
    item = root / "docs" / "items" / "PL-N3W1-noticed.md"
    item.parent.mkdir(parents=True)
    item.write_text(text, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX capture a finding")
    return sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), "docs/items/PL-N3W1-noticed.md")


def _suppressions(source: str) -> list[str]:
    """The logical lines of `source` that the suppression check reads as suppressions."""
    return [line.shown for line in read_logical_lines(source) if is_suppression_statement(line)]


#: A statement every interpreter tokenizes and none parses, standing in for
#: syntax newer than the bare `python3` docket runs on (`PL-TC2D`).
NEWER_SYNTAX = "\n\nnewer = = 'syntax this interpreter cannot parse'\n"


def _integrity(tmp_path: Path, before: str, after: str) -> list[str]:
    """What `docket verify`'s suppression check says of a test file rewritten from `before`.

    Its detail, then the lines under it, a file named as read another way cut
    before the reason, which names a commit.
    """
    root = tmp_path / "audited"
    test = root / "tests" / "test_x.py"
    test.parent.mkdir(parents=True)
    test.write_text(before, encoding="utf-8")
    _git_init(root)
    test.write_text(after, encoding="utf-8")
    _git(root, "commit", "-qam", "PL-K7QX rewrite it")
    commits = (_git(root, "rev-parse", "HEAD"),)
    added = docket_verify._net_line_changes(root, "HEAD~1", commits)
    found = suppression_check(added_suppressions(root, "HEAD~1", commits, added))
    return [found.detail] + [
        line.partition(" - ")[0] if line.startswith("read ") else line for line in found.lines
    ]


def _test_citations(tmp_path: Path, suite: str, name: str) -> list[str]:
    """What `check_named_tests` says of one citation of `name`, `suite` a test file beside it."""
    root = _repo(tmp_path)
    (root / "tests" / "unit" / "test_suite.py").write_text(suite, encoding="utf-8")
    (root / "docs" / "WORKING_NOTES.md").write_text(
        f"# Notes\n\nHeld by `{name}`.\n", encoding="utf-8"
    )
    report = doc_check.analyze(root)
    return [
        f"{kind}: {line.split(', which')[0]}"
        for kind, lines in (("error", report.errors), ("declined", report.declined))
        for line in lines
        if f"`{name}`" in line
    ]


def _changed_terms(tmp_path: Path, before: str, after: str) -> list[str]:
    """The terms the close-out sweep takes from a module rewritten from `before` to `after`.

    Then each file it read a line at a time, cut before the interpreter's
    version and the tokenizer's reason, which differ by interpreter.
    """
    root = _repo(tmp_path)
    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text(before, encoding="utf-8")
    _git_init(root)
    module.write_text(after, encoding="utf-8")
    unread: list[str] = []
    terms = doc_check.changed_tokens(root, "HEAD", doc_check.read_docs(root), unread)
    return sorted(terms["src/anesthesia_sim/core/thing.py"]) + [
        f"{note.split(': Python ')[0]}: {note.rpartition('), ')[2]}" for note in unread
    ]


#: Python 3.11's tokenizer reads this as one statement and raises nothing, so
#: `test_ghost` is no definition there, while its parser refuses the file.
#: Python 3.12 and later read three statements (PEP 701) (`PL-LCBQ`).
NESTED_QUOTE_FSTRING = 'x = f"{"(" + s}"\ndef test_ghost(): pass\ny = f"{")" + s}"\n'
#: Read whole by the tokenizer and refused by the parser on every interpreter.
UNPARSED_SUITE = "def test_ghost(): pass\nx = (1 +)\n"
#: What the close-out sweep says of a changed copy that the parser refuses.
PARSER_REFUSED = (
    "src/anesthesia_sim/core/thing.py: so its tokenizer's reading may be short, and its "
    "changed lines were also read a line at a time"
)


@pytest.mark.parametrize(
    ("suite", "refused"),
    [(NESTED_QUOTE_FSTRING, sys.version_info < (3, 12)), (UNPARSED_SUITE, True)],
    ids=["a nested quote, refused on 3.11", "a syntax error, refused everywhere"],
)
def test_a_file_the_running_interpreter_cannot_parse_is_named_by_the_definition_readers(
    tmp_path: Path, suite: str, refused: bool
) -> None:
    """Each definition reader names a file the parser refuses, as `verify` does.

    On Python 3.11 the tokenizer merges the nested-quote file into one
    statement with no error. Before the fix, `check_named_tests` then
    reported the cited `test_ghost` as missing, and the close-out sweep
    dropped it from the changed definitions, each without a word.
    """
    (tmp_path / "cited").mkdir()
    (tmp_path / "changed").mkdir()
    cited = suite.replace("def test_ghost(): pass", "# test_ghost was here")

    citations = _test_citations(tmp_path / "cited", cited, "test_ghost")
    terms = _changed_terms(tmp_path / "changed", "", suite)

    if refused:
        assert citations == ["declined: docs/WORKING_NOTES.md:3: names the test `test_ghost`"]
        assert terms == ["test_ghost", "thing", "thing.py", PARSER_REFUSED]
    else:
        assert citations == ["error: docs/WORKING_NOTES.md:3: names the test `test_ghost`"]
        assert terms == ["test_ghost", "thing", "thing.py"]


def _bump_refusal(tmp_path: Path) -> str:
    """What `prepare_bump` says of a version TOML continues across lines, or "" if it bumps."""
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nversion = """\n0.5.22"""\n', encoding="utf-8")
    try:
        prepare_bump(pyproject, "0.5.23")
    except ValueError as error:
        return str(error).removeprefix(f"{tmp_path}/")
    return ""


def _link_errors(tmp_path: Path, readme: str, model: str = MODEL) -> list[str]:
    """What the link check says of `readme`'s links, `model` the document they may name."""
    report = doc_check.analyze(_repo(tmp_path, model=model, readme=readme))
    return [error for error in report.errors if "links to" in error]


def _marker_opened_above(tmp_path: Path, kind: str) -> list[str]:
    """A marker whose `<!--` stands alone on the line above its kind."""
    if kind == "absent":
        readme = README + "\nA `tools/planned.py` will do it.\n<!--\nabsent: tools/planned.py -->\n"
        return _split_marker_errors(_repo(tmp_path, readme=readme))
    model = MODEL + (
        "\nThe fraction is 0.5.\n<!--\n"
        "provenance: data/agents/demo.json blood_gas_partition_coefficient = 0.5 -->\n"
    )
    return _split_marker_errors(_repo(tmp_path, model=model))


#: A comment opened to set a paragraph and its marker aside, which the marker's
#: own `-->` closes: `PL-7454`'s form.
SET_ASIDE = "<!-- an old note, kept for the record:\n"
#: What the citation check says of `tools/planned.py` once nothing marks it absent.
UNMARKED_ABSENT = (
    "README.md:6: cites `tools/planned.py`, which does not exist; a sentence naming it as "
    "absent, planned, deleted or elsewhere says so under its paragraph: "
    "<!-- absent: tools/planned.py -->"
)


def _marker_closing_a_comment(tmp_path: Path, kind: str) -> list[str]:
    """Everything the check says of a marker set aside inside a comment its line closes."""
    if kind == "absent":
        readme = README + (
            f"\nA `tools/planned.py` will do it.\n{SET_ASIDE}<!-- absent: tools/planned.py -->\n"
        )
        return _errors(_repo(tmp_path, readme=readme))
    marker = MARKER.format("0.9") if kind == "provenance" else DERIVED.format("a figure", "0.9")
    model = MODEL + f"\n{SET_ASIDE}The coefficient was 0.9.\n{marker}\n"
    return _errors(_repo(tmp_path, model=model))


def _split_marker_set_aside(tmp_path: Path) -> list[str]:
    """A marker opened inside a comment and closed with it, which is the comment's."""
    model = MODEL + (
        f"\n{SET_ASIDE}The fraction was 0.5.\n<!-- provenance: data/agents/demo.json\n"
        "blood_gas_partition_coefficient = 0.5 -->\n"
    )
    return _split_marker_errors(_repo(tmp_path, model=model))


@pytest.mark.parametrize(
    ("kind", "expected"), [("provenance", []), ("derived", []), ("absent", [UNMARKED_ABSENT])]
)
def test_a_marker_line_closing_a_longer_comment_is_not_read_as_a_marker(
    kind: str, expected: list[str], tmp_path: Path
) -> None:
    """A comment runs to the first line holding a `-->`, so a marker closing one is its (`PL-7454`).

    Set aside with the paragraph it was about, a provenance or derived marker
    was held to its data file and failed a correct document, and an absent
    marker excused a path the page no longer showed. Read with the comment as
    nothing, it leaves the hidden paragraph's path held to the tree again, and
    a split marker inside such a comment is the comment's too.
    """
    assert _marker_closing_a_comment(tmp_path, kind) == expected
    assert _split_marker_set_aside(tmp_path) == []


def _notes_claimed(tmp_path: Path, notes: str) -> dict[str, frozenset[str]]:
    """The ids `notes_by_version` reads from one release's notes, written as `notes`."""
    directory = tmp_path / "docs" / "releases"
    directory.mkdir(parents=True)
    (directory / "v0.2.6.md").write_text(notes, encoding="utf-8")
    return notes_by_version(tmp_path)


def _symbol_rows(text: str) -> list[tuple[int, str]]:
    """The Symbols table's rows `core_vocabulary_check` reads, as each one's line and symbol."""
    return [(cell.line, cell.symbol) for cell in core_vocabulary_check.symbol_cells(text)]


def _hook_commands(command: str) -> list[list[str]]:
    """The commands the hooks' `shell_split` finds in `command`, each as its words."""
    return [list(words) for words in shell_split.commands(command)]


def _make_lines_refusal(text: str) -> tuple[int, str] | list[tuple[str, int]]:
    """Where `_make_lines` declines `text` and why, or every line it read where it declines none."""
    try:
        return list(doc_check._make_lines(text))
    except doc_check.UnreadStatement as statement:
        return statement.line, statement.why


def _reading_refusal(read: Callable[[str], object], text: str) -> object:
    """Where a Makefile reader declines `text` and why, or what it reads where it declines none."""
    try:
        return read(text)
    except doc_check.UnreadStatement as statement:
        return statement.line, statement.why


#: A rule whose recipe a conditional splits.
BRANCHED_RECIPE = "check:\nifdef X\n\t@echo x\nelse\n\t@echo y\nendif\n"
#: Why a reader of what a target runs declines a recipe line inside a conditional.
IN_A_BRANCH = (
    "this recipe line sits inside the conditional on line {}, so make runs it only in that "
    "branch, and which branch make takes turns on variables this reader does not evaluate"
)
#: Why `_make_lines` declines a line led by a tab where no rule is open.
NO_RULE_OPEN = (
    "this line is led by a tab where no rule is open, and is no assignment, directive or "
    'conditional, which make refuses where it reads the line ("recipe commences before first '
    'target")'
)
#: Why `_make_lines` declines a Makefile that assigns `.RECIPEPREFIX`.
RECIPEPREFIX_ASSIGNED = (
    "this line assigns `.RECIPEPREFIX`, after which make opens a recipe line with that "
    "character instead of a tab, and this reader knows a recipe line only by its tab"
)
#: Why it declines one after a branch that changed which rule is open.
BRANCH_CHANGED_THE_RULE = (
    "a branch of the conditional on line {} changes which rule is open, so which rule this "
    "line belongs to turns on the branch make takes, which this reader does not evaluate"
)


def _joined_fixture_ids(tmp_path: Path) -> list[tuple[int, str]]:
    """What the fixture id check reports in a hook script that carries ids across lines."""
    script = tmp_path / "hook.sh"
    script.write_text("echo PL-K7\\\nQX\necho PL-K7QX\\\nZ\n", encoding="utf-8")  # not-an-id
    return [(found.line, found.token) for found in fixture_id_check.scan_text(script)]


def _fixture_ids(tmp_path: Path, name: str, text: str) -> list[tuple[int, str]]:
    """What the fixture id check reports in a file under `.claude/` named `name` holding `text`."""
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return [(found.line, found.token) for found in fixture_id_check.scan_text(path)]


def _superseded_copy(tmp_path: Path, path: str, base: str, branch: str) -> set[str]:
    """What `vcs._superseded` makes of `path`, held as `base` on the base, `branch` on a branch."""
    root = tmp_path / "repo"
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(base, encoding="utf-8")
    _git_init(root)
    _git(root, "tag", "base")
    _git(root, "checkout", "-qb", "branch")
    (root / path).write_text(branch, encoding="utf-8")
    _git(root, "commit", "-qam", "the branch's copy")
    return docket_vcs._superseded("branch", "base", (path,), root, docket_vcs._run_git)


def _item_copy(body: str) -> str:
    """One item file's copy, its body `body`, as `vcs._standing` compares two."""
    return f"---\nid: PL-K7QX\ntitle: An item\nstatus: ready\n---\n\n{body}"


def _provenance_under(above: str) -> tuple[list[tuple[int, list[str]]], str]:
    """What `_provenance_rows` reads of its section holding `above`, then the table."""
    return doc_check._provenance_rows(
        f"## Parameter provenance\n\n{above}| Parameter | Selected value | Unit | Source |\n"
        "| --- | --- | --- | --- |\n| a | 1 | - | x |\n"
    )


def _both_scope_places(tmp_path: Path, roadmap: str) -> list[str]:
    """Where the error naming an id under both of a milestone's scope headings points."""
    errors = _errors(_repo(tmp_path, roadmap=roadmap))
    return [error.split(": ", 1)[0] for error in errors if "in scope and out of it" in error]


def _left_status_names(status: str, body: str) -> list[str]:
    """The statuses `docket check` reads a brief at `status` as saying its item is at."""
    found = docket_checks._left_statuses(parse_item(_brief(status, body), "PL-T3ST-demo.md"))
    return [message.split("says it is at `", 1)[1].split("`", 1)[0] for _, message in found]


def _reference_file_errors(tmp_path: Path, index: str) -> list[str]:
    """What the reference check says of `index`, written as the reference index."""
    references = tmp_path / "docs" / "references"
    references.mkdir(parents=True)
    (references / "README.md").write_text(index, encoding="utf-8")
    report = doc_check.Report()
    doc_check._check_reference_files_exist(tmp_path, report)
    return report.errors


def _front_matter_keys(*block: str) -> list[tuple[str, int, int]]:
    """Each key `docket.frontmatter.keys` reads in `block`: its name, its line, and its end."""
    return [(key.name, key.line, key.end) for key in front_matter_keys(block)]


def _missing_path_citations(tmp_path: Path, readme: str) -> list[str]:
    """Each path `readme` cites that resolves to nothing: where the check names it, and the path."""
    report = doc_check.analyze(_repo(tmp_path, readme=readme))
    return [error.split(", ", 1)[0] for error in report.errors if ": cites `" in error]


def _json_key_terms(tmp_path: Path, before: str, after: str) -> list[str]:
    """The terms the close-out sweep takes from a data file rewritten from `before` to `after`.

    Each copy the sweep could not read as `json` follows them, as far as the
    error `json` gave, whose wording moves between Python versions.
    """
    root = _repo(tmp_path)
    data = root / "src" / "anesthesia_sim" / "data" / "agents" / "demo.json"
    data.write_text(before, encoding="utf-8")
    _git_init(root)
    data.write_text(after, encoding="utf-8")
    unread: list[str] = []
    terms = doc_check.changed_tokens(root, "HEAD", doc_check.read_docs(root), unread)
    said = [line.split(" (", 1)[0] for line in unread]
    return sorted(terms["src/anesthesia_sim/data/agents/demo.json"]) + said


def _absent_findings(tmp_path: Path, readme: str) -> list[str]:
    """What the citation checks say of `readme`'s `absent:` markers."""
    report = doc_check.analyze(_repo(tmp_path, readme=readme))
    return [finding for finding in report.errors if "absent, but" in finding]


def _removed_heading_terms(tmp_path: Path, before: str, after: str) -> list[str]:
    """The terms the close-out sweep takes from a README rewritten from `before` to `after`."""
    root = _repo(tmp_path, readme=before)
    _git_init(root)
    (root / "README.md").write_text(after, encoding="utf-8")
    terms = doc_check.changed_tokens(root, "HEAD", doc_check.read_docs(root), [])
    return sorted(terms["README.md"])


def test_a_setext_heading_changed_from_outside_its_rows_is_a_removed_title(tmp_path: Path) -> None:
    """`PL-F6T5`: a heading counted as removed only where the patch removed one of its rows.

    A line added under `Keep Title` and the blank line above `Other Head`
    removed retitle both - CommonMark reads `Keep Title now longer` and
    `Text. Other Head` - while every row of each stays.
    """
    before = "Intro para.\n\nKeep Title\n==========\n\nText.\n\nOther Head\n----------\n"
    after = "Intro para.\n\nKeep Title\nnow longer\n==========\n\nText.\nOther Head\n----------\n"

    assert _removed_heading_terms(tmp_path, before, after) == ["Keep Title", "Other Head"]


def test_a_document_the_base_does_not_have_lost_no_heading(tmp_path: Path) -> None:
    """Asked about every changed document, the sweep reads no base copy of a new one."""
    root = _repo(tmp_path)
    _git_init(root)
    (root / "docs" / "NEW.md").write_text("# New\n\nText.\n", encoding="utf-8")
    subprocess.run(("git", "add", "docs/NEW.md"), cwd=root, check=True, capture_output=True)

    terms = doc_check.changed_tokens(root, "HEAD", doc_check.read_docs(root), [])

    assert terms.get("docs/NEW.md", set()) == set()


#: A milestone with a `Required scope` and a frozen list, each filled by a case.
DECLARING_MILESTONE = (
    "## v9.9.9 \u2014 Old\n\n### Required scope\n\n{scope}\n"
    "### Debt gate: the frozen list\n\n{gate}\n"
)


def _declarations(scope: str, gate: str = "- PL-BBBB (S) The one entry\n") -> object:
    """What the roadmap reads a milestone as declaring: its own scope, each entry's, the gate's."""
    (section,) = parse_milestones(DECLARING_MILESTONE.format(scope=scope, gate=gate))
    return (
        section.own_scope_ids,
        [entry.ids for entry in section.scope_entries],
        [entry.ids for entry in section.gate_entries],
    )


def _scope_entry_names(scope: str) -> list[str]:
    """The name `docket picks` gives each of a milestone's `Required scope` entries."""
    (section,) = parse_milestones(
        DECLARING_MILESTONE.format(scope=scope, gate="- PL-BBBB (S) The one entry\n")
    )
    return [docket_picks.entry_name(entry) for entry in section.scope_entries]


def _claimed_ids(between: str) -> list[str]:
    """The ids a notes file claims where `between` stands between its title and its bullets."""
    text = (
        f"## v1.0.0\n\n{between}\n- PL-BC12 The first\n- PL-CD34 The second\n\n"
        f"{SPAN_HEADING}\n\n- PL-DF56 Another release's\n"
    )
    head, _ = notes_claims(text)
    return [line.split()[1] for line in head.splitlines() if line.startswith("- ")]


def _blocks(text: str) -> list[tuple[str, int, int]]:
    """Each leaf block `docket.markdown` reads in `text`, as its kind and its span of lines."""
    found = docket_markdown.read(text.splitlines()).blocks
    return [(block.kind, block.start, block.end) for block in found]


#: A brief whose `Done when` heading never closes, over another heading and last.
UNCLOSED_HEADING = (
    "**Problem.** x\n\n**Why it matters.** y\n\n**Done when. The suite passes.\n\n"
    "**Generator check.** None.\n"
)


#: What the citation readers say of a quotation its paragraph never closes
#: (`PL-T73L`), after the citation's place and what opened the quotation.
UNCLOSED = (
    "{}: {} opens a quotation its paragraph never closes, so {} was not read; "
    "close it before the paragraph ends"
)


#: A rule CommonMark carries across three lines, and the same with its middle
#: line cut: what is left is a rule the base never stated.
RULE = "**Decision.** Run the full suite\nbefore every commit,\nexcept one touching only docs.\n"
NARROWED = RULE.replace("before every commit,\n", "")
#: Two one-row tables, and the same with the lines between them cut, which GFM
#: 0.29 § 4.10 reads as one table holding both rows (`PL-NGKW`).
TWO_TABLES = "| allowed |\n| --- |\n| a |\n\n| refused |\n| --- |\n| b |\n"
TWO_TABLES_JOINED = "| allowed |\n| --- |\n| a |\n| b |\n"
#: A front matter whose folded value starts with `<!--`, which YAML reads as
#: text and CommonMark 0.31.2 § 4.6 as an HTML block running to the next `-->`:
#: the body's own `absent:` marker, past the paragraph it covers (`PL-WX79`).
FRONT_MATTER_COMMENT = (
    "---\nname: demo\ndescription: >\n  <!-- a note the description carries\n"
    "when: the owner asks\n---\n\nThe demo once read `docs/gone.md`.\n"
    "<!-- absent: docs/gone.md -->\n"
)


#: The Symbols table's header and delimiter rows, and one row under them.
SYMBOLS = "| Symbol | Meaning | Unit | Code |\n| --- | --- | --- | --- |\n| a | A | - | `X.a` |\n"


#: How `_run_step` names a line deeper than its `run:` key and short of the
#: literal block's content (`PL-5M36`).
SHORT_OF_THE_BLOCK = (
    "this line stands deeper than the `run:` key above it and short of its literal block's content"
)


#: Each reader, a statement its format carries across a line break,
#: and what the reader must make of it: the statement read whole, or refused by
#: name. Keyed by reader, so a failure names the one that read a fragment.
CONTINUED_STATEMENTS: dict[str, tuple[Callable[[Path], object], object]] = {
    # The close-out sweep's search, `mentions`.
    "candidates, a paragraph's soft break": (
        lambda _: doc_check.mentions("Known limitations", 'See § "Known\nlimitations".\n'),
        [1],
    ),
    "candidates, a list item's continuation": (
        lambda _: doc_check.mentions("Known limitations", '- See § "Known\n  limitations".\n'),
        [1],
    ),
    "candidates, a blockquote's continuation": (
        lambda _: doc_check.mentions("Known limitations", '> See § "Known\n> limitations".\n'),
        [1],
    ),
    "candidates, a blank line ends the phrase": (
        lambda _: doc_check.mentions("Known limitations", "Known\n\nlimitations\n"),
        [],
    ),
    "candidates, a list item interrupts the phrase": (
        lambda _: doc_check.mentions("Known limitations", "Known\n- limitations\n"),
        [],
    ),
    "candidates, a fence's line break is no soft break": (
        lambda _: doc_check.mentions("Known limitations", "```text\nKnown\nlimitations\n```\n"),
        [],
    ),
    # `_marks_code` (`PL-Z8RS`): a wrapped span's closing run no longer pairs
    # with the next span's opening one, so the word between them is prose.
    "code marking, prose after a wrapped span": (
        lambda _: doc_check.mentions("token", "A `wrapped\nspan` then token and `next`.\n"),
        [],
    ),
    "code marking, a word inside a wrapped span": (
        lambda _: doc_check.mentions("token", "A `wrapped\ntoken` here.\n"),
        [2],
    ),
    # `_without_code` (`PL-Z8RS`): the delimiter after the wrapped span's close
    # reaches the math rule instead of being blanked as code.
    "math prose, a TeX delimiter after a wrapped span": (
        lambda root: _math_errors(
            root / "repo", "docs/NOTE.md", "A `wrapped\nspan` then \\(x\\) and `next`.\n"
        ),
        [TEX_ERROR.format("\\("), TEX_ERROR.format("\\)")],
    ),
    # `check_named_tests` and `check_bound_families` (`PL-6SRZ`).
    "named tests, a name wrapped inside its span": (
        lambda _: list(doc_check._named_tests("Held by `test_the_clock_states_\nits_rate`.\n")),
        [(1, "test_the_clock_states_its_rate")],
    ),
    "bound family, a member's name wrapped inside its span": (_wrapped_family_member, True),
    "bound family, a lazy continuation is refused": (
        _lazy_family_member,
        [
            'docs/MODEL.md:31: § "Minimum displayed outputs" is a bound family, and its '
            "members were not read: this line carries on the entry above it without an "
            "indent, which CommonMark reads as part of that entry and the list walker does "
            "not; indent it to keep it in the entry, or put a blank line before it"
        ],
    ),
    # The lists docket reads a milestone's gate and scope from, an entry at a
    # time, through the same walker (`PL-MFVV`).
    "frozen list, a lazy continuation is refused": (
        lambda tmp_path: _lazy_milestone_entry(
            tmp_path, "- PL-FFFF **and PL-GGGG** (S)", "- PL-FFFF **and**\nPL-GGGG (S)"
        ),
        [LAZY_LIST_ERROR.format("ROADMAP.md:43")],
    ),
    "required scope, a lazy continuation is refused": (
        lambda tmp_path: _lazy_milestone_entry(
            tmp_path, "- Something.", "- Something, in a title long enough\nto wrap (PL-BBBB)."
        ),
        [LAZY_LIST_ERROR.format("ROADMAP.md:25")],
    ),
    # The section titles a citation may name, and the links it may follow.
    "section titles, a wrapped bold title": (
        lambda _: "A title that wraps" in doc_check._headings("**A title that\nwraps.** Body.\n"),
        True,
    ),
    "section titles, a bold run opening a continuation line is its paragraph's text": (
        lambda _: doc_check._headings("A paragraph that wraps\n**Not a title.** It goes on.\n"),
        [],
    ),
    "section titles, a bold run opening a list item": (
        lambda _: doc_check._headings("Prose.\n\n- **An entry title.** Its body.\n"),
        ["An entry title"],
    ),
    # A heading is one where CommonMark renders one (`PL-T1X0`): a `#` line a
    # fence or a comment holds is that block's, and an underline makes a
    # paragraph one. Frontmatter is GitHub's table, not a setext heading.
    "section titles, a # line inside a fence is none": (
        lambda _: doc_check._headings("# Guide\n\n```bash\n# make sure the venv exists\n```\n"),
        ["Guide"],
    ),
    "section titles, a # line inside a comment is none": (
        lambda _: doc_check._headings("# Guide\n\n<!--\n# Not yet written\n-->\n"),
        ["Guide"],
    ),
    "section titles, a setext heading": (
        lambda _: doc_check._headings("Known limitations\n-----------------\n\nNone.\n"),
        ["Known limitations"],
    ),
    "section titles, frontmatter is no setext heading": (
        lambda _: doc_check._headings("---\nname: guide\ndescription: A guide.\n---\n\n# Guide\n"),
        ["Guide"],
    ),
    # The six other readers of where a section starts and ends (`PL-0Y7J`): a
    # `#` line a fence or a comment holds opens and ends none.
    "provenance rows, a # line inside a fence is no heading": (
        lambda _: _provenance_under("```sh\n## a shell comment\n```\n\n"),
        ([(9, ["a", "1", "-", "x"])], ""),
    ),
    "provenance rows, a table inside a fence is none": (
        lambda _: _provenance_under(
            "```markdown\n| Parameter | Selected value | Unit | Source |\n"
            "| --- | --- | --- | --- |\n| fake | 9 | - | y |\n```\n\n"
        ),
        ([(11, ["a", "1", "-", "x"])], ""),
    ),
    "subsection end, a # line inside a fence is no heading": (
        lambda tmp_path: _gate_errors(
            tmp_path,
            GATE_ROADMAP.replace(
                "- PL-CCCC (S) The second thing\n",
                "- PL-CCCC (S) The second thing\n\n```sh\n### not a heading\n```\n",
            ),
        ),
        [],
    ),
    "uncheckable heading counts, a # line inside a fence is no heading": (
        lambda tmp_path: _gate_errors(
            tmp_path,
            GATE_ROADMAP.replace(
                "- Everything above is done.\n",
                "- Everything above is done.\n\n```markdown\n### Later - three entries\n```\n",
            ),
        ),
        [],
    ),
    "uncheckable heading counts, a # line inside a comment is no heading": (
        lambda tmp_path: _gate_errors(
            tmp_path,
            GATE_ROADMAP.replace(
                "- Everything above is done.\n",
                "- Everything above is done.\n\n<!--\n### Later - three entries\n-->\n",
            ),
        ),
        [],
    ),
    "subsection line, a # line inside a fence is no heading": (
        lambda tmp_path: _both_scope_places(
            tmp_path,
            SCOPED_SECTION_ROADMAP.replace(
                "Make one case observable.\n",
                "Make one case observable.\n\n```sh\n## not a section\n```\n",
            ).replace(
                "- **A displayed clinical unit** (queue item PL-MNPQ).",
                "- **A displayed clinical unit** (queue item PL-MNPQ).\n"
                "- **Horizontal panning** (queue item PL-Z7LY).",
            ),
        ),
        ["ROADMAP.md:26"],
    ),
    "list members, a # line inside a fence is no heading": (
        lambda _: [
            line
            for line, _ in doc_check._list_members(
                "```markdown\n## Minimum displayed outputs\n```\n\n" + LIST_FAMILY_DOCUMENT,
                _list_family(),
            )
        ],
        [9, 10, 12, 14],
    ),
    "tags region, a # line inside a fence is no heading": (
        lambda _: doc_check._tags_region(
            "**Tags.** Each is tagged.\n\n```sh\n# c\n```\n\n"
            "**One version is untagged**: v0.1.0.\n\n## Next\n"
        ),
        (
            1,
            "**Tags.** Each is tagged.\n\n```sh\n# c\n```\n\n"
            "**One version is untagged**: v0.1.0.\n",
        ),
    ),
    "links, wrapped link text": (
        lambda _: [link.destination for link in doc_check._links("[the\nnotes](x.md)")],
        ["x.md"],
    ),
    # A destination as CommonMark 0.31.2 § 6.3 reads one (`PL-KT0H`).
    "links, a destination with a title": (
        lambda _: [link.destination for link in doc_check._links('[a](x.md "T")')],
        ["x.md"],
    ),
    "links, a destination whose ) or title follows on the next line": (
        lambda _: [link.destination for link in doc_check._links('[a](x.md\n)\n[b](y.md\n"T")')],
        ["x.md", "y.md"],
    ),
    "links, a destination two line endings from its ) is no link": (
        lambda _: [link.destination for link in doc_check._links("[a](x.md\n\n)")],
        [],
    ),
    "links, a destination holding a pair of parentheses": (
        lambda _: [link.destination for link in doc_check._links("[a](x(1).md)")],
        ["x(1).md"],
    ),
    "links, an angle-bracket destination": (
        lambda _: [link.destination for link in doc_check._links("[a](<my x.md>)")],
        ["my x.md"],
    ),
    "links, an angle-bracket destination that is missing is reported": (
        lambda tmp_path: _link_errors(
            tmp_path, README + '\nSee [the notes](<missing notes.md>\n"The notes").\n'
        ),
        ["README.md:6: links to missing notes.md, which does not exist"],
    ),
    "links, an anchor naming a # line inside a fence is reported": (
        lambda tmp_path: _link_errors(
            tmp_path,
            "# Demo\n\nSee [the setup](docs/MODEL.md#make-sure-the-venv-exists).\n",
            MODEL + "\n```bash\n# make sure the venv exists\n```\n",
        ),
        [
            "README.md:3: links to docs/MODEL.md#make-sure-the-venv-exists, but docs/MODEL.md "
            "has no such heading"
        ],
    ),
    # The counts a frozen list states about itself.
    "gate counts, a wrapped group heading": (
        _gate_heading_wrapped,
        [
            "ROADMAP.md:32: this group heading of v0.4.0's frozen list says 3 entries, but 2 "
            "follow it",
            "ROADMAP.md:26: the group headings of v0.4.0's frozen list count 6 entries between "
            "them, but the list holds 5",
        ],
    ),
    "gate counts, a wrapped not-delegable sentence": (
        _withheld_sentence_wrapped,
        [
            "ROADMAP.md:60: this sentence says 3 of v0.4.0's frozen entries are marked "
            "`not-delegable`, but 2 of them hold an item carrying that field"
        ],
    ),
    # A statement opens a group heading or the Tags region, never a line a
    # soft break carries one onto (`PL-VQBY`).
    "gate groups, an emphasis run a soft break carries onto a line heads no group": (
        lambda tmp_path: _gate_errors(
            tmp_path,
            GATE_ROADMAP.replace(
                "Two entries were added later, per the note beneath this list.",
                "Two entries were added later, per the note\n*beneath this list - two entries:*.",
            ),
        ),
        [],
    ),
    "tags region, a mark a soft break carries onto a line opens none": (
        lambda _: doc_check._tags_region(
            "A line that wraps\n**Tags.** in passing.\n\n**Tags.** Each is tagged.\n\n## Next\n"
        ),
        (4, "**Tags.** Each is tagged.\n"),
    ),
    # The tag claims cross a block quote's soft break, and a list ends with its
    # statement (`PL-4ZDZ`).
    "untagged claims, a claim wrapped inside a block quote": (
        lambda _: doc_check._version_claim(
            doc_check.UNTAGGED_CLAIM_RE,
            "untagged",
            "> **Two versions\n> are untagged**: v0.1.0\n> and v0.2.0.\n",
            1,
            Path("ROADMAP.md"),
        ),
        (frozenset({"0.1.0", "0.2.0"}), [], 1),
    ),
    "untagged claims, a version list ends with its statement": (
        lambda _: doc_check._version_claim(
            doc_check.UNTAGGED_CLAIM_RE,
            "untagged",
            "**One version is untagged**: v0.1.0\n\nv0.2.0 went out tagged.\n",
            1,
            Path("ROADMAP.md"),
        ),
        (frozenset({"0.1.0"}), [], 1),
    ),
    "stale-version claims, a claim wrapped inside a block quote": (
        lambda _: doc_check._version_claim(
            doc_check.STALE_VERSION_CLAIM_RE,
            "with a stale version file",
            "> **One version shipped with a stale\n> version file**: v0.1.0.\n",
            1,
            Path("ROADMAP.md"),
        ),
        (frozenset({"0.1.0"}), [], 1),
    ),
    # Markers are syntax, read a line at a time, so a split one is refused.
    "markers, a provenance marker split across lines": (
        _provenance_marker_split,
        [SPLIT_MARKER_ERROR.format(f"docs/MODEL.md:{MODEL.count(chr(10)) + 3}", "provenance")],
    ),
    "markers, an absent marker split across lines": (
        _absent_marker_split,
        [SPLIT_MARKER_ERROR.format("README.md:7", "absent")],
    ),
    # A comment read as the HTML block it is (`PL-GT0J`).
    "markers, a marker whose comment opens on the line above: provenance": (
        lambda tmp_path: _marker_opened_above(tmp_path, "provenance"),
        [SPLIT_MARKER_ERROR.format(f"docs/MODEL.md:{MODEL.count(chr(10)) + 3}", "provenance")],
    ),
    "markers, a marker whose comment opens on the line above: absent": (
        lambda tmp_path: _marker_opened_above(tmp_path, "absent"),
        [SPLIT_MARKER_ERROR.format("README.md:7", "absent")],
    ),
    # The Makefile (`PL-G2FY`), read through `_make_lines`: a recipe line keeps
    # the backslash-newline and loses the continuation's tab, any other line
    # becomes one, a comment included.
    "recipe commands, a backslash continues a recipe line": (
        lambda _: list(doc_check._recipe_commands("check:\n\tpython3 a.py \\\n\t  --strict\n")),
        [("python3 a.py \\\n  --strict", 2)],
    ),
    "recipe commands, a comment a backslash continues takes the next line": (
        lambda _: list(doc_check._recipe_commands("check:\n# C:\\\n\techo gone\n\techo kept\n")),
        [("echo kept", 4)],
    ),
    "target recipes, a continued prerequisite list": (
        lambda _: doc_check._target_recipes("check: sync \\\n\tlint\n\tpytest\n"),
        ({"check": ["pytest"]}, {"check": ["sync", "lint"]}),
    ),
    "make targets, a continued prerequisite list is no recipe": (
        lambda _: doc_check.make_targets(".PHONY: docket\ndocket: sync \\\n\tlint\n"),
        (frozenset({"docket"}), frozenset()),
    ),
    "make targets, a continued .PHONY list": (
        lambda _: doc_check.make_targets(".PHONY: a \\\n\tb\nb:\n\ttrue\n"),
        (frozenset({"a", "b"}), frozenset({"b"})),
    ),
    # A `define` (`PL-4MLK`) is one statement through the `endef` closing it,
    # its body a variable's value: no rule, recipe line or command is in it.
    # Each form was run through GNU make 4.3 on 2026-10-05, which answered "No
    # rule to make target" for every target a body names and ran only the
    # commands outside one.
    "make targets, a define body is the variable's value, no rule": (
        lambda _: doc_check.make_targets(
            "define DEPLOY_HELP\ndeploy:\n\t./scripts/deploy.sh --check\nendef\n"
            ".PHONY: check\ncheck:\n\ttrue\n"
        ),
        (frozenset({"check"}), frozenset({"check"})),
    ),
    "make targets, a nested define closes at its own endef": (
        lambda _: doc_check.make_targets(
            "define OUTER\ndefine INNER\nendef\ndeploy:\n\ttrue\nendef\ncheck:\n\ttrue\n"
        ),
        (frozenset({"check"}), frozenset({"check"})),
    ),
    "make targets, `define :=` assigns a variable named define": (
        lambda _: doc_check.make_targets("define := x\ndeploy:\n\ttrue\n"),
        (frozenset({"deploy"}), frozenset({"deploy"})),
    ),
    "target recipes, a define ends the target above it": (
        lambda _: doc_check._target_recipes("check:\n\techo a\ndefine HELP\n\techo b\nendef\n"),
        ({"check": ["echo a"]}, {"check": []}),
    ),
    "target recipes, an endef led by a tab is the body's": (
        lambda _: doc_check._target_recipes(
            "define HELP\n\tendef\ndeploy:\n\ttrue\nendef\ncheck:\n\ttrue\n"
        ),
        ({"check": ["true"]}, {"check": []}),
    ),
    "target recipes, an endef a backslash carries onto is the body's": (
        lambda _: doc_check._target_recipes(
            "define HELP\nnote \\\nendef\ndeploy:\n\ttrue\nendef\n"
        ),
        ({}, {}),
    ),
    "recipe commands, a define body is no command": (
        lambda _: list(
            doc_check._recipe_commands(
                "define HELP\n\tpytest --cov-fail-under=100\nendef\ncheck:\n\techo ok\n"
            )
        ),
        [("echo ok", 5)],
    ),
    "recipe commands, a modifier ahead of define": (
        lambda _: list(
            doc_check._recipe_commands(
                "override define HELP\n\techo body\nendef\ncheck:\n\techo ok\n"
            )
        ),
        [("echo ok", 5)],
    ),
    "recipe commands, an endef before a comment closes": (
        lambda _: list(
            doc_check._recipe_commands("define HELP\nx\nendef # done\ncheck:\n\techo ok\n")
        ),
        [("echo ok", 5)],
    ),
    "recipe commands, endef# closes no define": (
        lambda _: list(
            doc_check._recipe_commands(
                "define HELP\nendef#\n\techo body\nendef\ncheck:\n\techo ok\n"
            )
        ),
        [("echo ok", 6)],
    ),
    # One make refuses is declined by name at the directive's line.
    "make lines, a define no endef closes": (
        lambda _: _make_lines_refusal("define HELP\ndeploy:\n\ttrue\n"),
        (
            1,
            "this `define` is closed by no `endef`, which make refuses as an unterminated `define`",
        ),
    ),
    "make lines, a define naming no variable": (
        lambda _: _make_lines_refusal("check:\n\ttrue\ndefine # none\nx\nendef\n"),
        (3, "this `define` names no variable, which make refuses as an empty name"),
    ),
    # A line led by a tab is a recipe line only while a rule is open
    # (`PL-BMZN`), and a comment, a blank line or a conditional's directive ends
    # no rule (`PL-TDVJ`), as `eval` in GNU make 4.3's `src/read.c` reads them.
    # Each form was run through make 4.3 on 2026-10-06.
    "make targets, a comment line ends no rule": (
        lambda _: doc_check.make_targets(
            ".PHONY: check\ncheck:\n# run the gate\n\t@echo CHECK-RAN\n"
        ),
        (frozenset({"check"}), frozenset({"check"})),
    ),
    # Read with both branches taken, `check` ran `echo x` and `echo y`, where
    # make runs one of them (`PL-HSB3`).
    "make targets, a recipe line in a conditional is declined": (
        lambda _: _reading_refusal(doc_check.make_targets, BRANCHED_RECIPE),
        (3, IN_A_BRANCH.format(2)),
    ),
    "target recipes, a recipe line in a conditional is declined": (
        lambda _: _reading_refusal(doc_check._target_recipes, BRANCHED_RECIPE),
        (3, IN_A_BRANCH.format(2)),
    ),
    "target recipes, the else branch's line names the conditional": (
        lambda _: _reading_refusal(
            doc_check._target_recipes, "check:\n\t@echo a\nifdef X\nelse\n\t@echo y\nendif\n"
        ),
        (5, IN_A_BRANCH.format(3)),
    ),
    "make targets, a conditional holding no recipe line ends no rule": (
        lambda _: doc_check.make_targets("check:\nifdef X\nendif\n\t@echo x\n"),
        (frozenset({"check"}), frozenset({"check"})),
    ),
    "make targets, a rule line led by spaces": (
        lambda _: doc_check.make_targets("  check:\n\t@echo ok\n"),
        (frozenset({"check"}), frozenset({"check"})),
    ),
    "recipe commands, a tab-led assignment above the first rule is no command": (
        lambda _: list(
            doc_check._recipe_commands(
                "\tGATE := pytest --cov-fail-under=100\nall:\n\t@echo $(GATE)\n"
            )
        ),
        [("echo $(GATE)", 3)],
    ),
    "recipe commands, a tab-led assignment after a variable is no command": (
        lambda _: list(
            doc_check._recipe_commands("all:\n\t@echo a\nX = 1\n\tY = 2\nshow:\n\t@echo $(Y)\n")
        ),
        [("echo a", 2), ("echo $(Y)", 6)],
    ),
    "make lines, a continued tab-led assignment is joined as an assignment": (
        lambda _: _make_lines_refusal(
            "\tGATE := pytest \\\n\t--cov-fail-under=100\nall:\n\t@echo ok\n"
        ),
        [("GATE := pytest --cov-fail-under=100", 1), ("all:", 3), ("\t@echo ok", 4)],
    ),
    "make lines, a define led by a tab where no rule is open": (
        lambda _: _make_lines_refusal("\tdefine HELP\nx\nendef\n"),
        [("define HELP\nx\nendef", 1)],
    ),
    "recipe commands, a define led by a tab in a rule is a recipe line": (
        lambda _: list(doc_check._recipe_commands("all:\n\tdefine HELP\n")),
        [("define HELP", 2)],
    ),
    "recipe commands, a rule naming no target drops its recipe": (
        lambda _: list(doc_check._recipe_commands(": c\n\t@echo dropped\nall:\n\t@echo all\n")),
        [("echo all", 4)],
    ),
    "recipe commands, a colon in a reference is not the rule's": (
        lambda _: list(doc_check._recipe_commands("SRC = a.c\n$(SRC:.c=.o):\n\t@echo built\n")),
        [("echo built", 3)],
    ),
    # Under `.ONESHELL` a recipe is one script, which no reader of recipe
    # lines reads, so the Makefile is declined by name (`PL-X43T`).
    "recipe commands, a .ONESHELL recipe is refused by name": (
        lambda _: _refused(
            lambda: list(
                doc_check._recipe_commands(
                    ".ONESHELL:\ncheck:\n\tcat <<'EOF' > notes.txt\n\truff check src\n\tEOF\n"
                    "\tuv run ruff check --no-cache src\n"
                )
            )
        ),
        "declined: line 1: this Makefile names `.ONESHELL`",
    ),
    "make lines, a tab-led line where no rule is open": (
        lambda _: _make_lines_refusal("\t@echo hi\nall:\n\t@echo all\n"),
        (1, NO_RULE_OPEN),
    ),
    "make lines, an assignment to .RECIPEPREFIX is refused by name": (
        lambda _: _make_lines_refusal(".RECIPEPREFIX = >\ncheck:\n>@echo ran\n"),
        (1, RECIPEPREFIX_ASSIGNED),
    ),
    "make lines, an overriding define of .RECIPEPREFIX is refused by name": (
        lambda _: _make_lines_refusal("override define .RECIPEPREFIX\n>\nendef\n"),
        (1, RECIPEPREFIX_ASSIGNED),
    ),
    "make lines, a reference to .RECIPEPREFIX is read": (
        lambda _: _make_lines_refusal("X := $(.RECIPEPREFIX)\n"),
        [("X := $(.RECIPEPREFIX)", 1)],
    ),
    "make lines, a target-specific variable opens no rule": (
        lambda _: _make_lines_refusal("check: X = 1\n\t@echo hi\n"),
        (2, NO_RULE_OPEN),
    ),
    "make lines, a branch that changes which rule is open": (
        lambda _: _make_lines_refusal("all:\nifdef X\nY = 1\nendif\n\t@echo b\n"),
        (5, BRANCH_CHANGED_THE_RULE.format(2)),
    ),
    "make lines, an else after a branch that changed the rule": (
        lambda _: _make_lines_refusal("ifdef X\na:\nelse\n\t@echo y\nendif\n"),
        (4, BRANCH_CHANGED_THE_RULE.format(1)),
    ),
    "coverage gate, one run continued alike in both files": (
        lambda root: _continued_coverage_gate(root, CONTINUED_RUN),
        [],
    ),
    # The strict rule `PL-D3M2` chose holds for a continued run too: split in
    # one file alone, it is the same run spelled differently, and a drift.
    "coverage gate, one run split in the Makefile alone": (
        lambda root: _continued_coverage_gate(root, ONE_LINE_RUN),
        [
            "the coverage gate differs between the Makefile and CI, so the local gate and the "
            "merge gate are not asking the same question - Makefile:3: `uv run pytest -n auto "
            "\\\n  --cov=demo.core --cov-branch --cov-fail-under=100`, "
            f".github/workflows/quality.yml:9: `{ONE_LINE_RUN}`"
        ],
    ),
    "gate parity, an option on a continuation line": (_continued_parity, ([], [])),
    "ruff cache, the flag on a continuation line": (
        lambda root: _ruff_errors(root, "uv run ruff check \\\n\t--no-cache ."),
        [],
    ),
    "ruff cache, a continuation between ruff and check": (
        lambda root: _ruff_errors(root, "uv run ruff \\\n\tcheck ."),
        [
            "Makefile:3 runs `uv run ruff check .` without `--no-cache`, so a module deleted "
            "since the last run leaves a stale clean result on every file that imports it "
            "and the local gate passes where CI fails"
        ],
    ),
    "make mentions, `make` continued in a shell fence": (
        lambda _: list(doc_check._make_mentions("```bash\nmake \\\n  lint\n```\n")),
        [("lint", 2)],
    ),
    "make mentions, a code span wrapped inside a block quote": (
        lambda _: list(doc_check._make_mentions("> Run `make\n> check` first.\n")),
        [("check", 1)],
    ),
    # A fence read as its block quote holds it, and a `make` placed on its own
    # line inside a substitution carried across lines (`PL-5M36`).
    "make mentions, a fence inside a block quote": (
        lambda _: list(doc_check._make_mentions("> ```bash\n> make check\n> ```\n")),
        [("check", 2)],
    ),
    "make mentions, a block-quoted fence its quote's end closes": (
        lambda _: list(doc_check._make_mentions("> ```bash\n> make check\n\nAfter.\n")),
        [("check", 2)],
    ),
    # A fence's last line is content where its list item's end closes it, not a
    # closing fence, so the package-map tree reads it too (`PL-D23H`).
    "fenced blocks, a list item's fence its item's end closes": (
        lambda _: list(doc_check._fenced_blocks("- item\n\n  ```text\n  a\n  b\nafter\n")),
        [(3, ["a", "b"])],
    ),
    "make mentions, a here-document in a list item's fence": (
        lambda _: list(
            doc_check._make_mentions(
                "- step:\n\n  ```bash\n  cat <<EOF\n  make nosuch\n  EOF\n  make check\n  ```\n"
            )
        ),
        [("check", 7)],
    ),
    "make mentions, `make` on a later line of a substitution": (
        lambda _: list(doc_check._make_mentions("```bash\nx=$(\n  make check\n)\n```\n")),
        [("check", 3)],
    ),
    # The two shell lexers, each case run through bash 5.2.21 (`PL-97CF`,
    # `PL-2JYP`): a backslash-newline inside an operator, an unquoted
    # here-document's body read in logical lines, a `${...}` read to its `}`,
    # and in docket's a `case`, `(( ))` or `[[ ]]` carried across lines.
    "hook commands, an operator a backslash-newline splits is one operator": (
        lambda _: shell_split.segments("make check &\\\n& tail -5 log"),
        [(["make", "check"], "&&"), (["tail", "-5", "log"], None)],
    ),
    "hook commands, a continuation inside `<<-` leaves its body where bash ends it": (
        lambda _: _hook_commands("cat <<\\\n-EOF\n\thello\n\tEOF\ngit fetch --prune"),
        [["cat"], ["git", "fetch", "--prune"]],
    ),
    "hook commands, a delimiter a continuation joins ends the body": (
        lambda _: _hook_commands("cat <<EOF\nabc\nEO\\\nF\ngit fetch --prune"),
        [["cat"], ["git", "fetch", "--prune"]],
    ),
    "hook commands, a body line a continuation joins to the delimiter ends nothing": (
        lambda _: _hook_commands("cat <<EOF\nabc\\\nEOF\ngit fetch --prune\nEOF\n"),
        [["cat"]],
    ),
    "hook commands, a parameter expansion carried across lines opens no body": (
        lambda _: _hook_commands("echo ${x:-<<EOF\n}\ngit fetch --prune\nEOF\n"),
        [["echo", "${x:-<<EOF\n}"], ["git", "fetch", "--prune"], ["EOF"]],
    ),
    "hook commands, a substitution inside a parameter expansion carried across lines": (
        lambda _: _hook_commands("echo ${x:-\n$(git fetch --prune)}"),
        [["echo", "${x:-\n$(git fetch --prune)}"], ["git", "fetch", "--prune"]],
    ),
    "hook commands, a quote inside a parameter expansion in double quotes": (
        lambda _: _hook_commands('echo "${x:-"\'"}"; git fetch --prune; echo \'#\''),
        [["echo", '${x:-"\'"}'], ["git", "fetch", "--prune"], ["echo", "#"]],
    ),
    "hook commands, a `$` reaches the quote it opens past a continuation": (
        lambda _: _hook_commands("echo $\\\n'\\''; git fetch --prune #'"),
        [["echo", "'"], ["git", "fetch", "--prune"]],
    ),
    "shell lines, a case pattern does not close its substitution": (
        lambda _: script_lines("x=$(case a in\n  a) echo A;;\nesac)\necho after\n"),
        (("x=$(case a in\n  a) echo A;;\nesac)", 0), ("echo after", 34)),
    ),
    "shell lines, an operator a backslash-newline splits is one operator": (
        lambda _: script_lines("cat <<\\\n-EOF\n\tbody\n\tEOF\necho after\n"),
        (("cat <<\\\n-EOF", 0), ("echo after", 24)),
    ),
    "shell lines, an unquoted here-document's body is read in logical lines": (
        lambda _: script_lines("cat <<EOF\na\\\nEOF\necho inside-body\nEOF\necho after\n"),
        (("cat <<EOF", 0), ("echo after", 38)),
    ),
    "shell lines, a parameter expansion carried across lines": (
        lambda _: script_lines("echo ${y:-three\nfour}\necho after\n"),
        (("echo ${y:-three\nfour}", 0), ("echo after", 22)),
    ),
    "shell lines, an arithmetic command carried across lines": (
        lambda _: script_lines("(( x = 1 +\n 2 ))\necho after\n"),
        (("(( x = 1 +\n 2 ))", 0), ("echo after", 17)),
    ),
    "shell lines, a shift inside arithmetic opens no here-document": (
        lambda _: script_lines("x=$((1 << 2))\necho after\n"),
        (("x=$((1 << 2))", 0), ("echo after", 14)),
    ),
    "shell lines, a conditional carried across lines": (
        lambda _: script_lines("[[\n a == a ]]\necho after\n"),
        (("[[\n a == a ]]", 0), ("echo after", 14)),
    ),
    # A process substitution nests as a `$( )` does, and an array assignment's
    # `(` holds its line open to the `)` (`PL-VJPH`).
    "shell lines, a process substitution carried across lines": (
        lambda _: script_lines("echo <(echo a\n) tools/doc_check.py\necho after\n"),
        (("echo <(echo a\n) tools/doc_check.py", 0), ("echo after", 35)),
    ),
    "shell lines, an output process substitution carried across lines": (
        lambda _: script_lines("tee >(cat\n) < /dev/null tools/doc_check.py\necho after\n"),
        (("tee >(cat\n) < /dev/null tools/doc_check.py", 0), ("echo after", 43)),
    ),
    "shell lines, an array assignment carried across lines": (
        lambda _: script_lines(
            'files=(\n  tools/doc_check.py\n  tools/dead_ends.py\n)\necho "${files[@]}"\n'
        ),
        (("files=(\n  tools/doc_check.py\n  tools/dead_ends.py\n)", 0), ('echo "${files[@]}"', 52)),
    ),
    "fixture ids, an id a backslash-newline joins": (
        _joined_fixture_ids,
        [(3, "PL-K7QXZ")],  # not-an-id
    ),
    # Three more forms join a token across a line (`PL-HKR5`). In each, the
    # valid id split after `PL-K7` passes and the unmintable one is found.
    "fixture ids, an id a fenced shell sample joins": (
        lambda tmp_path: _fixture_ids(
            tmp_path,
            "sample.md",
            "```bash\nbin/docket show PL-K7\\\nQX\nbin/docket set PL-\\\nAAAA\n```\n",  # not-an-id
        ),
        [(4, "PL-AAAA")],  # not-an-id
    ),
    "fixture ids, an id a TOML multi-line string joins": (
        lambda tmp_path: _fixture_ids(
            tmp_path,
            "ruff.toml",
            'note = """see PL-K7\\\n  QX"""\nbad = """PL-\\\n  AAAA"""\n',  # not-an-id
        ),
        [(3, "PL-AAAA")],  # not-an-id
    ),
    "fixture ids, an id a front matter quoted scalar joins": (
        lambda tmp_path: _fixture_ids(
            tmp_path,
            "SKILL.md",
            '---\ndescription: "see PL-K7\\\n  QX, or PL-\\\n  AAAA."\n---\n',  # not-an-id
        ),
        [(3, "PL-AAAA")],  # not-an-id
    ),
    # YAML (`PL-6P6H`), read through `_run_script`: a literal block is read with
    # its header and ends where its content does; every form YAML folds or
    # resolves before bash reads it is refused by name.
    "workflow commands, a folded block is refused by name": (
        lambda _: _run_step("      - run: >\n          python3 tools/x.py\n          --flag\n"),
        ([], [(1, "a folded block (`>`)")]),
    ),
    "workflow commands, a plain scalar carried onto the next line is refused by name": (
        lambda _: _run_step("      - run: python3 tools/x.py\n          --flag\n"),
        ([], [(1, "a plain scalar carried onto the line after it")]),
    ),
    "workflow commands, a value opening on the line after the key is refused by name": (
        lambda _: _run_step("      - run:\n          echo a\n          echo b\n"),
        ([], [(1, "a plain scalar opening on the line after it")]),
    ),
    "workflow commands, a quoted scalar carried across lines is refused by name": (
        lambda _: _run_step('      - run: "python3 tools/x.py\n          --flag"\n'),
        ([], [(1, "a quoted scalar")]),
    ),
    # `docket.frontmatter.plain` is the one reading of which node is a plain
    # scalar (`PL-8MHZ`): `|x` is a header YAML refuses, handed to bash as `|x`.
    "workflow commands, a header YAML refuses is refused by name": (
        lambda _: _run_step("      - run: |x\n"),
        ([], [(1, "a YAML node opening `|`")]),
    ),
    "workflow commands, an indentation indicator places the block's content": (
        lambda _: _run_step("      - run: |2\n            deeper\n          python3 tools/x.py\n"),
        ([("deeper", 2), ("python3 tools/x.py", 3)], []),
    ),
    "workflow commands, a block header carrying a comment": (
        lambda _: _run_step("      - run: | # why\n          python3 tools/x.py\n"),
        ([("python3 tools/x.py", 2)], []),
    ),
    "workflow commands, a sibling key after a literal block ends it": (
        lambda _: _run_step("      - run: |\n          python3 tools/x.py\n        shell: bash\n"),
        ([("python3 tools/x.py", 2)], []),
    ),
    # A line deeper than the key and short of the block's content, which PyYAML
    # 6.0.3 refuses unless it is a comment (`PL-5M36`): read as the block's end,
    # its first lines were the whole script.
    "workflow commands, a comment short of a literal block's content ends it": (
        lambda _: _run_step(
            "      - run: |\n          echo a\n         # why\n        shell: bash\n"
        ),
        ([("echo a", 2)], []),
    ),
    "workflow commands, a line short of a literal block's content is refused by name": (
        lambda _: _run_step("      - run: |\n          echo a\n         echo b\n"),
        ([], [(3, SHORT_OF_THE_BLOCK)]),
    ),
    "workflow commands, a line after a comment short of a literal block's content": (
        lambda _: _run_step("      - run: |\n          echo a\n         # why\n          echo b\n"),
        ([], [(4, SHORT_OF_THE_BLOCK)]),
    ),
    # Where a step's `run:` key is (`PL-S3XS`), read from the job's `steps:`
    # list through `required_checks_check.steps`: a line of another key's block
    # scalar is that scalar's, and a step YAML carries across lines as a flow
    # mapping is refused by name, the steps after it read on.
    "workflow commands, a run key inside another block scalar is no step": (
        lambda _: _run_step(
            "      - uses: actions/github-script@v7\n        with:\n          script: |\n"
            "            run: python3 tools/not_a_step.py\n"
            "      - run: python3 tools/real_step.py\n"
        ),
        ([("python3 tools/real_step.py", 5)], []),
    ),
    "workflow commands, a flow mapping step carried across lines is refused by name": (
        lambda _: _run_step(
            "      - {name: x,\n         run: python3 tools/real_step.py}\n      - run: bin/next\n"
        ),
        ([("bin/next", 3)], [(1, "this step is written as a flow collection (`{`)")]),
    ),
    # A step's script read whole, as the merge gate reads the scripts it runs
    # (`PL-M3M4`): a `case` construct's word, patterns and `esac` are no commands.
    "workflow commands, a case construct runs only the commands in its arms": (
        lambda _: _step_runs(
            '      - run: |\n          case "$1" in\n            check) make check ;;\n'
            "            *) exit 1 ;;\n          esac\n"
        ),
        [("make", "check"), ("exit", "1")],
    ),
    "pull request trigger, a flow collection carried past its line is refused by name": (
        lambda _: _refused(lambda: doc_check._gates_pull_requests("on: [push,\n  pull_request]\n")),
        "declined: line 1: `on:` holds a flow collection carried past its line",
    ),
    # The merge gate's trigger, read through `required_checks_check`'s one
    # reader of `on:` (`PL-848V`): a comment or an anchor after the key leaves
    # its value on the lines below, where it is read, and a value opening on the
    # line after the key is read there.
    "pull request trigger, an on: key carrying a comment": (
        lambda _: doc_check._gates_pull_requests("on:  # what starts it\n  pull_request:\n"),
        True,
    ),
    "pull request trigger, an on: key carrying an anchor": (
        lambda _: doc_check._gates_pull_requests("on: &triggers\n  pull_request:\n"),
        True,
    ),
    "pull request trigger, a flow list on the line after the key": (
        lambda _: doc_check._gates_pull_requests("on:\n  [push, pull_request]\n"),
        True,
    ),
    "front matter, an indented `---` is a line of the value above it": (
        lambda _: doc_check.is_path_scoped(INDENTED_RULE),
        True,
    ),
    "rules paths, an indented `---` is a line of the value above it": (
        lambda _: rules_paths_check.entries(rules_paths_check.frontmatter(INDENTED_RULE) or []),
        ["/src/**"],
    ),
    "rules paths, a comment between two items": (
        lambda _: rules_paths_check.entries(["paths:", '  - "/a/**"', "  # why", '  - "/b/**"']),
        ["/a/**", "/b/**"],
    ),
    "rules paths, a glob on the line after the key is refused by name": (
        lambda _: _refused(lambda: rules_paths_check.entries(["paths:", '  "/src/**"'])),
        'declined: `"/src/**"` under `paths:` is no `- ` item',
    ),
    "rules paths, a glob carried onto the line after it is refused by name": (
        lambda _: _refused(lambda: rules_paths_check.entries(["paths: /src/**", "  /more"])),
        "declined: `paths:` carries its glob onto the line after it",
    ),
    "rules paths, a flow collection is refused by name": (
        lambda _: _refused(lambda: rules_paths_check.entries(['paths: ["/a/**",', '  "/b/**"]'])),
        "declined: `paths:` is a flow collection",
    ),
    # `PL-PPNV`: a dash deeper than the list's is a line of the glob above it.
    "rules paths, an over-indented dash is refused by name": (
        lambda _: _refused(
            lambda: rules_paths_check.entries(["paths:", "  - /src/**", "    - /tests/**"])
        ),
        "declined: `- /tests/**` under `paths:` is indented past the list's first `- `",
    ),
    # `PL-BM8T`: a quoted glob its own line leaves open is refused by name, where
    # a `#`-led line YAML carries it onto was read as a comment, and the glob
    # from its first line; so is a block scalar, and a continuation at the first
    # column or at the item's own column, which a lenient parser reads too.
    "rules paths, a hash-led line inside a quoted value is refused by name": (
        lambda _: _refused(lambda: rules_paths_check.entries(['paths: "/src/**', '  #x"'])),
        "declined: `paths:` opens a quoted glob its line does not close",
    ),
    "rules paths, a hash-led line inside a quoted list item is refused by name": (
        lambda _: _refused(
            lambda: rules_paths_check.entries(["paths:", '  - "/src/**', '    #x"'])
        ),
        'declined: `- "/src/**` under `paths:` opens a quoted glob its line does not close',
    ),
    "rules paths, a hash-led line inside a single-quoted list item is refused by name": (
        lambda _: _refused(
            lambda: rules_paths_check.entries(["paths:", "  - '/docs", "    #/x'", "  - /tools/**"])
        ),
        "declined: `- '/docs` under `paths:` opens a quoted glob its line does not close",
    ),
    "rules paths, a block scalar is refused by name": (
        lambda _: _refused(lambda: rules_paths_check.entries(["paths: >-", "  #/src/**"])),
        "declined: `paths:` is a block scalar",
    ),
    # `PL-P6LL`: YAML refuses a quoted glob carried on at or before the column of
    # its key or its item's `-`, so the front matter is refused before the glob
    # is read. Carried on past that column, the glob itself is refused.
    "rules paths, a quoted glob continued at the first column is refused by name": (
        lambda _: _refused(lambda: rules_paths_check.entries(['paths: "/src/**', '/x"'])),
        'declined: `/x"` carries a quoted scalar or a flow collection on at or before the '
        "column of the key or `- ` holding it",
    ),
    "rules paths, a quoted item continued at the item's column is refused by name": (
        lambda _: _refused(
            lambda: rules_paths_check.entries(["paths:", '  - "/src/**', '  - /tests/**"'])
        ),
        'declined: `- /tests/**"` carries a quoted scalar or a flow collection on at or '
        "before the column of the key or `- ` holding it",
    ),
    "rules paths, a quoted glob continued past the key's column is refused by name": (
        lambda _: _refused(lambda: rules_paths_check.entries(['paths: "/src/**', ' /x"'])),
        "declined: `paths:` opens a quoted glob its line does not close",
    ),
    "rules paths, a paths line inside another key's quoted value is no key": (
        lambda _: rules_paths_check.entries(rules_paths_check.frontmatter(QUOTED_PATHS_RULE) or []),
        [],
    ),
    "rules paths, is_path_scoped reads no key inside another key's quoted value": (
        lambda _: doc_check.is_path_scoped(QUOTED_PATHS_RULE),
        False,
    ),
    # `PL-YQ9G`: a quoted scalar or a flow collection opened on the line below
    # its key, or after a list item's `- ` there, runs to its own close. So a
    # key-shaped line inside it is no key, though it is shallower than where the
    # node opened. Followed by indentation alone, a first-column one was read
    # as a `paths:` key. YAML refuses that one, and so does this reader now
    # (`PL-P6LL`).
    "front matter, a double-quoted value opened below its key": (
        lambda _: _front_matter_keys(
            "description:", '  "Loads at launch, since no', ' paths: key defers it"', "name: x"
        ),
        [("description", 0, 3), ("name", 3, 4)],
    ),
    "front matter, a single-quoted value opened below its key": (
        lambda _: _front_matter_keys(
            "description:", "  'Loads at launch, since no", " paths: key defers it'", "name: x"
        ),
        [("description", 0, 3), ("name", 3, 4)],
    ),
    "front matter, a flow mapping opened below its key": (
        lambda _: _front_matter_keys(
            "description:", "  {why: loads at launch,", " paths: no key}", "name: x"
        ),
        [("description", 0, 3), ("name", 3, 4)],
    ),
    "front matter, a flow sequence opened below its key": (
        lambda _: _front_matter_keys(
            "description:", "  [loads at launch,", " paths: no key]", "name: x"
        ),
        [("description", 0, 3), ("name", 3, 4)],
    ),
    "front matter, a quoted list item under its key": (
        lambda _: _front_matter_keys(
            "description:",
            '  - "Loads at launch, since no',
            '   paths: key defers it"',
            "paths:",
            '  - "/src/**"',
        ),
        [("description", 0, 3), ("paths", 3, 5)],
    ),
    "front matter, a quoted value carried on at the first column is refused by name": (
        lambda _: _refused(
            lambda: _front_matter_keys(
                "description:", '  "Loads at launch, since no', 'paths: key defers it"', "name: x"
            )
        ),
        'declined: `paths: key defers it"` carries a quoted scalar or a flow collection on at '
        "or before the column of the key or `- ` holding it",
    ),
    "front matter, a flow collection carried on at the first column is refused by name": (
        lambda _: _refused(
            lambda: _front_matter_keys("description:", "  [loads at launch,", "paths: no key]")
        ),
        "declined: `paths: no key]` carries a quoted scalar or a flow collection on at or "
        "before the column of the key or `- ` holding it",
    ),
    # `PL-WX79`: a YAML front matter is no Markdown. Each key's value is a
    # statement of its own and the body is read from the line after the front
    # matter closes, where read as Markdown the keys were one setext heading and
    # a fence-shaped line in a block scalar opened a fence into the body.
    "citations, a stray backtick in one front-matter key pairs with nothing in the next": (
        lambda tmp_path: _missing_path_citations(
            tmp_path,
            "---\nname: demo\n"
            "description: Run the demo whenever the owner asks; a ` alone marks nothing\n"
            "when: the owner names `docs/gone.md` as the reason\n---\n\n# Demo\n",
        ),
        ["README.md:4: cites `docs/gone.md`"],
    ),
    "quoted sources, a quotation one front-matter key leaves open is refused there": (
        lambda tmp_path: _citation_findings(
            tmp_path,
            '---\nname: demo\ndescription: It is `docs/MODEL.md` § "A thread that was deleted\n'
            'when: it is `docs/MODEL.md` § "Gone section" too\n---\n\n# Demo\n',
        ),
        [
            UNCLOSED.format(
                "README.md:3", "this citation of docs/MODEL.md", "whether the file holds the words"
            ),
            'README.md:4: quotes docs/MODEL.md § "Gone section", which is no heading of '
            "docs/MODEL.md",
        ],
    ),
    "host claims, a front matter key is dated by no other key": (
        lambda tmp_path: _host_claim_errors(
            tmp_path,
            {
                "docs/NOTE.md": (
                    "---\ndescription: `doi.org` is blocked by the proxy\n"
                    "when: probed on 2026-10-06\n---\n\nBody.\n"
                )
            },
        ),
        [
            "docs/NOTE.md:2 names `doi.org` beside a refusal in a sentence that carries no "
            "date: whether a host answers through the egress proxy is a probe on a day, so "
            "write the date it was probed in the same sentence (`PL-CLW5`)"
        ],
    ),
    # A comment, a docstring and a brief's body are passages of their file,
    # where only a document opens a front matter (`_as_passage`).
    "host claims, a comment between two `---` banners opens no front matter": (
        lambda tmp_path: _host_claim_errors(
            tmp_path,
            {
                "ci.yml": (
                    "# ---\n# api.example.com is blocked by the egress proxy, probed\n"
                    "# 2026-10-01.\n# ---\non: push\n"
                )
            },
        ),
        [],
    ),
    "quoted sources, a docstring between two `---` lines opens no front matter": (
        lambda tmp_path: _docstring_findings(tmp_path, RULED_QUOTATION),
        [],
    ),
    "quoted sources, a brief's body between two `---` lines opens no front matter": (
        lambda tmp_path: _live_brief_findings(
            tmp_path, "---\nid: PL-T3ST\nstatus: ready\ntitle: Demo\n---\n" + RULED_QUOTATION
        ),
        [],
    ),
    "math, a fence-shaped line in a front matter opens no fence": (
        lambda root: _math_errors(
            root / "repo",
            "docs/NOTE.md",
            "---\ndescription: |\n  ```\n  quoted\n---\n\nBody writes \\(x\\) here.\n\n"
            "```\ncode\n```\n",
        ),
        [
            f"docs/NOTE.md:7 writes math as `{delimiter}`, which GitHub does not render; use "
            "`$`...`$` inline or a `$$` fence for a block"
            for delimiter in ("\\(", "\\)")
        ],
    ),
    # `PL-VX3Q`: a changed JSON file's keys are read from both copies' `json`
    # parse, where read off each changed line a value under a key that stands
    # on another line seeded no key.
    "json keys, a value changed inside an array seeds its key": (
        lambda tmp_path: _json_key_terms(
            tmp_path,
            '{\n    "blood_gas_partition": [\n        0.65,\n        0.69\n    ]\n}\n',
            '{\n    "blood_gas_partition": [\n        0.65,\n        0.70\n    ]\n}\n',
        ),
        ["blood_gas_partition", "demo", "demo.json"],
    ),
    "json keys, a key whose colon stands on the next line": (
        lambda tmp_path: _json_key_terms(
            tmp_path,
            '{\n    "renamed_key"\n        : 2\n}\n',
            '{\n    "renamed_key"\n        : 3\n}\n',
        ),
        ["demo", "demo.json", "renamed_key"],
    ),
    "json keys, a value changed under a nested key seeds every key above it": (
        lambda tmp_path: _json_key_terms(
            tmp_path,
            '{\n    "mac_awake": {\n        "fraction_of_mac": 0.36\n    }\n}\n',
            '{\n    "mac_awake": {\n        "fraction_of_mac": 0.34\n    }\n}\n',
        ),
        ["demo", "demo.json", "fraction_of_mac", "mac_awake"],
    ),
    "json keys, a copy json cannot read is declined by name": (
        lambda tmp_path: _json_key_terms(
            tmp_path, '{\n    "dose": 1\n}\n', '{\n    "dose": 2,\n}\n'
        ),
        [
            "demo",
            "demo.json",
            "dose",
            "src/anesthesia_sim/data/agents/demo.json: json cannot read its copy in the "
            "working tree",
        ],
    ),
    # Read as RFC 8259 reads a copy, not as `json`'s defaults do (`_json_reading`).
    "json keys, a name one object holds twice is declined by name": (
        lambda tmp_path: _json_key_terms(
            tmp_path,
            '{\n    "dose": 1,\n    "dose": 2\n}\n',
            '{\n    "dose": 3,\n    "dose": 2\n}\n',
        ),
        [
            "demo",
            "demo.json",
            "dose",
            "src/anesthesia_sim/data/agents/demo.json: json cannot read its copy at HEAD",
        ],
    ),
    "json keys, a NaN, which equals nothing, is declined by name": (
        lambda tmp_path: _json_key_terms(
            tmp_path,
            '{\n    "dose": NaN,\n    "rate": 1\n}\n',
            '{\n    "dose": NaN,\n    "rate": 2\n}\n',
        ),
        [
            "demo",
            "demo.json",
            "rate",
            "src/anesthesia_sim/data/agents/demo.json: json cannot read its copy at HEAD",
        ],
    ),
    "json keys, two numbers past a float's range still differ": (
        lambda tmp_path: _json_key_terms(
            tmp_path, '{\n    "dose": 1e400\n}\n', '{\n    "dose": 2e400\n}\n'
        ),
        ["demo", "demo.json", "dose"],
    ),
    "removed headings, a front matter is no heading": (
        lambda tmp_path: _removed_heading_terms(
            tmp_path,
            "---\ndescription: The old one\n---\n\n# Demo\n",
            "---\ndescription: The new one\n---\n\n# Demo\n",
        ),
        [],
    ),
    "absent markers, a comment a front-matter value opens hides no paragraph": (
        lambda tmp_path: (
            _absent_findings(tmp_path, FRONT_MATTER_COMMENT)
            + _missing_path_citations(tmp_path, FRONT_MATTER_COMMENT)
        ),
        [],
    ),
    "required checks, a flow collection carried past its line is refused by name": (
        lambda _: _refused(lambda: rcc.triggers(["on: [push,", "  pull_request]", "jobs:"])),
        "declined: `on:` holds a flow collection carried past its line",
    ),
    "required checks, a flow list carried past a filter's line is refused by name": (
        lambda _: _refused(
            lambda: rcc.triggers(["on:", "  pull_request:", "    branches: [main,", "      dev]"])
        ),
        "declined: `branches:` holds a flow collection carried past its line",
    ),
    "required checks, an event folded into a block scalar is refused by name": (
        lambda _: _refused(lambda: rcc.triggers(["on: >-", "  pull_request", "jobs:"])),
        "declined: `on:` holds a block scalar (`>`)",
    ),
    "required checks, an event carried onto the next line is refused by name": (
        lambda _: _refused(lambda: rcc.triggers(["on: pull_request", "  push", "jobs:"])),
        "declined: `on:` continues onto a line indented under it",
    ),
    "required checks, a jobs flow mapping carried past its line is refused by name": (
        lambda _: _refused(
            lambda: rcc._jobs(["jobs: {lint: {name: Lint,", "  runs-on: x}}"], "quality.yml")
        ),
        "declined: `jobs:` holds its value on the key's line",
    ),
    "required checks, an event on the line after the key is read there": (
        lambda _: sorted(rcc.triggers(["on:", "  # why", "  pull_request", "jobs:"])),
        ["pull_request"],
    ),
    # A job's display name (`PL-TMX9`), read through `_job_name`: the check name
    # is a plain scalar on the key's line, and a value YAML carries past it is
    # refused by name rather than reconciled as its first line.
    "required checks, a job name in a folded block is refused by name": (
        lambda _: _refused(lambda: _job_names("    name: >", "      quality gate")),
        "declined: job `checks` writes its `name:` as a block scalar (`>`)",
    ),
    "required checks, a job name carried onto the next line is refused by name": (
        lambda _: _refused(lambda: _job_names("    name: quality", "      gate")),
        "declined: job `checks` writes its `name:` as a plain scalar carried onto the line "
        "after it",
    ),
    "required checks, a job name opening on the line after the key is refused by name": (
        lambda _: _refused(lambda: _job_names("    name:", "      quality gate")),
        "declined: job `checks` writes its `name:` as a plain scalar opening on the line after it",
    ),
    "required checks, a job name quoted across lines is refused by name": (
        lambda _: _refused(lambda: _job_names('    name: "quality', '      gate"')),
        "declined: job `checks` writes its `name:` as a quoted scalar carried past the key's line",
    ),
    "required checks, a job name a comment line follows is read whole": (
        lambda _: _job_names("    name: quality gate", "      # why"),
        ["quality gate"],
    ),
    # `PL-CK3F`: a job's values are passed over by indentation, so a tab-led
    # line inside a block or quoted scalar is content, and only a structural
    # line meets the tab guard.
    "required checks, a tab-led line in a block scalar is the value's": (
        lambda _: _refused(
            lambda: _job_names(
                "    steps:",
                "      - run: |",
                "          cat <<-EOF",
                "          \thello",
                "          EOF",
            )
        ),
        ["checks"],
    ),
    "required checks, a tab-led line in a quoted scalar is the value's": (
        lambda _: _refused(
            lambda: _job_names("    env:", '      GREETING: "hello', '        \tworld"')
        ),
        ["checks"],
    ),
    # drift.yml's relax-the-pin step (`PL-FCQP`): a TOML multi-line string
    # holds its lines whole, one shaped like the key included, so the step
    # reads its rewrite back with `tomllib` before writing it.
    "drift pin, a requires-python line inside a multi-line string is refused": (
        lambda tmp_path: _relaxed_pin(
            tmp_path,
            '[project]\nname = "x"\ndescription = """\nrequires-python = "anything"\n"""\n'
            'requires-python = ">=3.14,<3.15"\n',
        ),
        "refused: the line rewritten is not the key TOML reads, whose requires-python is "
        "'>=3.14,<3.15': a multi-line string may hold a line shaped like it - fix it here "
        "rather than letting the job silently test the pinned version",
    ),
    "drift pin, the project's own pin is relaxed": (
        lambda tmp_path: _relaxed_pin(
            tmp_path,
            (Path(__file__).resolve().parents[2] / "pyproject.toml").read_text(encoding="utf-8"),
        ),
        ">=3.15",
    ),
    # Markdown's paragraph, read by the soft break every `GAP` reader takes:
    # neither a placeholder nor a code span opens a block that ends it.
    "soft break, a line opening with a placeholder": (
        lambda _: doc_check.mentions("wraps <PL-GGGG> here", "It wraps\n<PL-GGGG> here.\n"),
        [1],
    ),
    "soft break, a line opening with a code span": (
        lambda _: doc_check.mentions("wraps ```x``` here", "It wraps\n```x``` here.\n"),
        [1],
    ),
    "frozen list, a lazy line opening with a placeholder is refused": (
        lambda tmp_path: _lazy_milestone_entry(
            tmp_path, "- PL-FFFF **and PL-GGGG** (S)", "- PL-FFFF **and**\n<PL-GGGG> (S)"
        ),
        [LAZY_LIST_ERROR.format("ROADMAP.md:43")],
    ),
    # The instruction audit's dated sentence (`PL-B1D0`), read through
    # `markdown.statement_lines`: one assertion, dated by its newest date.
    "instruction audit, a dated record wrapped across a soft break": (
        lambda _: [
            (dated.line, str(dated.when))
            for dated in dated_assertions(
                "CLAUDE.md", "Held (measured 2026-06-01,\nre-verified 2026-10-04).\n"
            )
        ],
        [(2, "2026-10-04")],
    ),
    # `PL-2MLT`: a front matter is no Markdown, so its keys are no paragraph its
    # closing `---` underlines as a heading. Each key is one statement, dated by
    # its own newest date, and none opens a notes thread.
    "instruction audit, a front matter's keys are statements of their own": (
        lambda _: [
            (dated.line, str(dated.when))
            for dated in dated_assertions(".claude/rules/demo.md", DATED_FRONT_MATTER)
        ],
        [(3, "2026-06-01"), (4, "2026-10-04")],
    ),
    "notes, a front matter opens no thread": (
        lambda tmp_path: _threads(
            tmp_path,
            "---\ntitle: Working notes\nsee: PL-BBBB\n---\n\n## Open thread: PL-CCCC\n\nBody.\n",
        ),
        [("Open thread: PL-CCCC", 6)],
    ),
    # The passage a superseded marker covers (`PL-XYJF`): only an item numbered
    # 1 interrupts a paragraph, and a pipe line opens a table only over a
    # delimiter row.
    "passage, a line opening with a later number": (
        lambda _: _passage_of("A claim that stopped at\n17. It is left.\n"),
        "A claim that stopped at\n17. It is left.\n",
    ),
    "passage, a pipe line with no delimiter row": (
        lambda _: _passage_of("A claim that stopped at\n| it is left.\n"),
        "A claim that stopped at\n| it is left.\n",
    ),
    # The superseded marker itself (`PL-TY1Z`): a soft break may fall between
    # its keyword and its date, and a blank line may not.
    "superseded marker, wrapped before its date": (
        lambda _: docket_checks._standing(
            "[superseded\n2026-09-30: answered] Left at `needs-decision`.\n", 40
        ),
        False,
    ),
    "superseded marker, a blank line ends it": (
        lambda _: docket_checks._standing(
            "[superseded\n\n2026-09-30: answered] Left at `needs-decision`.\n", 40
        ),
        True,
    ),
    # A brief's prerequisite cues (`PL-WF35`): a cue and its id are one clause
    # across a soft break, and never across a blank line or a block's start.
    "prerequisite cues, a cue wrapped before its id": (
        lambda _: _cue_ids("**Depends on.** This item is blocked on\n`PL-GHJK`, which is open.\n"),
        ["PL-GHJK"],
    ),
    "prerequisite cues, a continuation wrapped before its id": (
        lambda _: _cue_ids("Blocked on `PL-GHJK` and on\n`PL-MNPQ`.\n"),
        ["PL-GHJK", "PL-MNPQ"],
    ),
    "prerequisite cues, a blank line ends the clause": (
        lambda _: _cue_ids("This item is blocked on\n\n`PL-GHJK`, which is unrelated.\n"),
        [],
    ),
    "prerequisite cues, a list item's start ends the clause": (
        lambda _: _cue_ids("- This item is blocked on\n- `PL-GHJK`, which is unrelated.\n"),
        [],
    ),
    # Where a statement ends (`PL-FP7J`): a code span, an emphasis run and a cued
    # clause each end with the statement holding them, so a stray delimiter
    # costs its own statement and no more.
    "paragraph ends, a recommendation below a stray backtick": (
        lambda _: docket_checks._marks_recommendation(
            "Whether a stray ` backtick matters.\n\nRecommendation: take `x`, as it is cheaper.\n"
        ),
        True,
    ),
    "paragraph ends, a continuation cue in the next list item": (
        lambda _: _cue_ids(
            "- Blocked on `PL-GHJK` until it lands.\n"
            "- This reports on `PL-MNPQ` and on `PL-ZZZZ`.\n"
        ),
        ["PL-GHJK"],
    ),
    "paragraph ends, an answer below a stray asterisk's list item": (
        lambda _: docket_checks._answered_beneath(
            "**Decision needed.** Which?\n\n- 2*3 is six\n- *Answered 2026-09-30.*\n"
        ),
        "Answered 2026-09-30.",
    ),
    "paragraph ends, a code span after a stray backtick's paragraph": (
        lambda _: [
            span["content"]
            for span in doc_check._code_spans(
                "A stray ` backtick in prose\n- an item with `code`\n"
            )
        ],
        ["code"],
    ),
    "paragraph ends, a TeX delimiter in the list item below a stray backtick": (
        lambda root: _math_errors(root / "repo", "docs/NOTE.md", "Run `a\n- \\(F_D\\) b` here.\n"),
        [TEX_ERROR.format("\\("), TEX_ERROR.format("\\)")],
    ),
    # The headings docket reads sections, threads and answers under (`PL-HKHP`):
    # none inside a comment or a fence, and a setext heading is one.
    "docket headings, a baseline heading inside a comment is none": (
        lambda _: baseline_heading(
            "<!--\n## Current baseline: v9.9.9\n-->\n\n## Current baseline: v0.5.22\n"
        ),
        (5, "0.5.22"),
    ),
    "docket headings, a milestone heading inside a comment is none": (
        lambda _: [section.title for section in parse_milestones(COMMENTED_MILESTONE)],
        [],
    ),
    "docket headings, a setext heading ends a milestone's scope": (
        lambda _: [section.own_scope_ids for section in parse_milestones(SETEXT_EXCLUSION)],
        [("PL-CCCC",)],
    ),
    "docket headings, a thread heading inside a fence is none": (
        lambda tmp_path: _threads(
            tmp_path, "## Open thread: PL-GHJK\n\n```\n## Not a thread\n```\n"
        ),
        [("Open thread: PL-GHJK", 1)],
    ),
    "docket headings, a setext thread heading": (
        lambda tmp_path: _threads(
            tmp_path, "Open thread: PL-GHJK\n--------------------\n\nOn PL-BBBB.\n"
        ),
        [("Open thread: PL-GHJK", 1)],
    ),
    "docket headings, an answer heading inside a comment is none": (
        lambda _: docket_checks._answered_beneath(
            "**Decision needed.** Which?\n\n<!--\n## Answers 2026-09-30\n-->\n"
        ),
        None,
    ),
    "docket headings, a setext answer heading": (
        lambda _: docket_checks._answered_beneath(
            "**Decision needed.** Which?\n\nAnswers 2026-09-30\n------------------\n\nTake it.\n"
        ),
        "Answers 2026-09-30",
    ),
    # Where a fence is (`PL-J0C6`): at most three columns into its container,
    # inside a block quote or a list item as readily as outside, and ended by
    # its container's end; one nothing closes is read as written.
    "fences, one behind a block quote's marker": (
        lambda _: _fence_spans("> ```\n> ## not a heading\n> ```\n"),
        [(0, 2)],
    ),
    "fences, one indented to sit inside its list item": (
        lambda _: _fence_spans("- An entry.\n\n    ```\n    code\n    ```\n"),
        [(2, 4)],
    ),
    "fences, one indented four columns past its container is none": (
        lambda _: _fence_spans("Prose.\n\n    ```\n    code\n    ```\n"),
        [],
    ),
    "fences, its container's end closes it": (
        lambda _: _fence_spans("> ```\n> code\nafter\n"),
        [(0, 1)],
    ),
    "fences, one nothing closes is read as written": (lambda _: _fence_spans("```\nopen\n"), []),
    # A list's entries (`PL-YSMD`), as CommonMark reads its top-level items.
    "list entries, a later paragraph is the entry's": (
        lambda _: _entry_spans("- First.\n\n  Second paragraph.\n- Next.\n"),
        ([(0, 3), (3, 4)], []),
    ),
    "list entries, an ordered marker past 1 under a paragraph carries it on": (
        lambda _: _entry_spans("- Entry text that\n  17. carries on.\n"),
        ([(0, 2)], []),
    ),
    "list entries, an item opening on an empty marker line": (
        lambda _: _entry_spans("-\n  Entry on the next line.\n- Next.\n"),
        ([(0, 2), (2, 3)], []),
    ),
    "list entries, a marker inside a fence is none": (
        lambda _: _entry_spans("- Entry.\n\n  ```\n  - not an entry\n  ```\n- Next.\n"),
        ([(0, 5), (5, 6)], []),
    ),
    "list entries, a thematic break is none": (
        lambda _: _entry_spans("- Entry.\n\n* * *\n"),
        ([(0, 1)], []),
    ),
    "list entries, any bullet or ordered marker": (
        lambda _: _entry_spans("+ One.\n1) Two.\n"),
        ([(0, 1), (1, 2)], []),
    ),
    "list entries, a line carried on from the margin is declined by name": (
        lambda _: _entry_spans("- An entry that\nwraps.\n"),
        ([(0, 1)], [2]),
    ),
    # A table's rows (`PL-5NC3`), as GitHub Flavored Markdown 0.29 reads them.
    "table rows, a row without its outer pipes": (
        lambda _: list(table_rows("## T\n\n| a | b |\n| - | - |\nc | d\n", "T")),
        [(5, ["c", "d"])],
    ),
    "table rows, an escaped pipe inside a cell": (
        lambda _: list(table_rows("## T\n\n| a | b |\n| - | - |\n| x \\| y | z |\n", "T")),
        [(5, ["x | y", "z"])],
    ),
    "table rows, a block's start ends the table": (
        lambda _: list(table_rows("## T\n\n| a |\n| - |\n| x |\n> quoted |\n", "T")),
        [(5, ["x"])],
    ),
    # The Symbols table `core_vocabulary_check` resolves, read by the same
    # table reader (`PL-FBWD`).
    "vocabulary symbols, a row inside a comment is none": (
        lambda _: _symbol_rows(f"### Symbols\n\n{SYMBOLS}<!--\n| b | B | - | `X.b` |\n-->\n"),
        [(5, "a")],
    ),
    "vocabulary symbols, a second table after a blank line is not this one": (
        lambda _: _symbol_rows(f"### Symbols\n\n{SYMBOLS}\n{SYMBOLS}"),
        [(5, "a")],
    ),
    "vocabulary symbols, a row without its leading pipe": (
        lambda _: _symbol_rows(f"### Symbols\n\n{SYMBOLS}b | B | - | `X.b`\n"),
        [(5, "a"), (6, "b")],
    ),
    # The table is a level-three subsection since `PL-48MX`, which a setext
    # heading cannot be, so a level-two setext heading of the same name is not it.
    "vocabulary symbols, a level-two setext heading is not the section": (
        lambda _: _symbol_rows(f"Symbols\n-------\n\n{SYMBOLS}"),
        [],
    ),
    # `docs/dead-ends.md`, an entry at a time through docket's list walker (`PL-F5B9`).
    "dead ends, a title wrapped onto an indented line": (
        lambda _: dead_ends.emitted("- **One shared\n  queue document** — rejected.\n"),
        f"{dead_ends.HEADER}\n- **One shared queue document** — rejected.",
    ),
    "dead ends, a title carried on from the margin is named in its place": (
        lambda _: dead_ends.emitted("- **One shared\nqueue document** — rejected.\n"),
        f"{dead_ends.HEADER}\n- docs/dead-ends.md:1: not printed, since line 2 carries it on "
        "from the margin and it would read short; read it in the file.",
    ),
    # A release's notes, a bullet at a time through the same walker (`PL-CL8R`).
    "release notes, a reference after a wrapped title": (
        lambda _: unreferenced("- PL-2222 A title long enough\n  to wrap — #48\n"),
        (),
    ),
    "release notes, a list nested under a bullet is not its text": (
        lambda _: unreferenced("- PL-2222 A title — #48\n  - A note on it.\n"),
        (),
    ),
    "release notes, an empty bullet holds no text": (
        lambda _: unreferenced("- PL-2222 A title\n-\n"),
        ("PL-2222",),
    ),
    # Which items a release claims, read through the same walker (`PL-BLKJ`).
    "notes by version, a bullet inside a comment claims nothing": (
        lambda tmp_path: _notes_claimed(
            tmp_path, "## v0.2.6\n\n<!--\n- PL-CCCC Withdrawn\n\n-->\n- PL-BBBB Kept\n"
        ),
        {"v0.2.6": frozenset({"PL-BBBB"})},
    ),
    "notes by version, a bullet inside a fence claims nothing": (
        lambda tmp_path: _notes_claimed(
            tmp_path, "## v0.2.6\n\n```\n- PL-CCCC Shown\n```\n\n- PL-BBBB Kept\n"
        ),
        {"v0.2.6": frozenset({"PL-BBBB"})},
    ),
    "notes by version, a bullet opening on its own marker line": (
        lambda tmp_path: _notes_claimed(tmp_path, "## v0.2.6\n\n-\n  PL-CCCC A title — #5\n"),
        {"v0.2.6": frozenset({"PL-CCCC"})},
    ),
    "notes by version, a bullet carried on from the margin keeps its leader": (
        lambda tmp_path: _notes_claimed(
            tmp_path, "## v0.2.6\n\n- PL-BBBB One\n- PL-CCCC Two that\nwraps.\n"
        ),
        {"v0.2.6": frozenset({"PL-BBBB", "PL-CCCC"})},
    ),
    "tag span, a pull request named after a wrapped title": (
        lambda tmp_path: _notes_span_report(tmp_path, WRAPPED_CLAIM).errors,
        [],
    ),
    "tag span, a pointer wrapped onto an indented line": (
        lambda tmp_path: _notes_span_report(tmp_path, WRAPPED_POINTER).errors,
        [],
    ),
    "tag span, a bullet carried on from the margin is refused by name": (
        lambda tmp_path: _notes_span_report(tmp_path, LAZY_CLAIM).declined,
        [
            "docs/releases/v0.2.4.md:7: v0.2.4's tag span was not compared against its notes, "
            f"since a bullet there was not read whole: {LAZY_ENTRY}"
        ],
    ),
    # A citation's gaps (`PL-XW87`): a blockquote carries a paragraph past the
    # next line's `>`, so each gap is a `GAP` rather than `[ \n]*`.
    "citations, a section mark wrapped in a blockquote": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\n> See §\n> "Renamed limitations" for what it omits.\n'
        ),
        [
            'README.md:3: cites section "Renamed limitations", which no documentation file has '
            "(§ names a section of these documents; write an outside source's section without "
            "the mark)"
        ],
    ),
    "citations, a direction wrapped in a blockquote": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\n> See § "Known limitations"\n> below for what it omits.\n'
        ),
        ['README.md:3: cites section "Known limitations" in this file, which has no such heading'],
    ),
    "citations, an unmarked one wrapped in a blockquote": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\n> See\n> "Known limitations" for what it omits.\n'
        ),
        [
            'README.md:3: "Known limitations" names a section without the mark, so a rename of '
            'it would pass unreported; write § "Known limitations"'
        ],
    ),
    "citations, a mark wrapped in a blockquote before a direction": (
        lambda tmp_path: _citation_findings(
            tmp_path,
            '# Demo\n\n## Known limitations\n\nNone.\n\n> Read §\n> "Known limitations" above.\n',
        ),
        [],
    ),
    "quoted sources, a section mark wrapped in a blockquote": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\n> It is `docs/MODEL.md` §\n> "A thread that was deleted".\n'
        ),
        [
            'README.md:3: quotes docs/MODEL.md § "A thread that was deleted", which is no heading '
            "of docs/MODEL.md"
        ],
    ),
    "quoted sources, an item's section mark wrapped in a blockquote": (
        lambda tmp_path: _citation_findings(
            tmp_path,
            '# Demo\n\n> Who holds an item is `PL-T3ST` §\n> "Design round".\n',
            "**Other holds.** The recorded claim decides.",
        ),
        [
            'README.md:3: quotes PL-T3ST as "Design round", which is not in '
            "docs/items/PL-T3ST-demo.md"
        ],
    ),
    # A quotation ends with its paragraph (`PL-T73L`): a blank line between two
    # halves leaves the citation's quotation open, and one its paragraph never
    # closes is refused by name, where `[^"]` joined the halves or, with no
    # mark after, read nothing. Each joined case names a heading or a passage
    # the fixture holds, so the joined reading passed.
    "section citations, a blank line ends the quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\nSee § "Known\n\nlimitations" for what it omits.\n'
        ),
        [UNCLOSED.format("README.md:3", "this §", "the section it names")],
    ),
    "section citations, a quotation never closed is refused": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\nSee § "Known limitations for what it omits.\n\nNone.\n'
        ),
        [UNCLOSED.format("README.md:3", "this §", "the section it names")],
    ),
    "unmarked citations, a blank line ends the quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\nSee "Known\n\nlimitations" for what it omits.\n'
        ),
        [UNCLOSED.format("README.md:3", 'this "See"', "whether it names a section")],
    ),
    "unmarked citations, a quotation never closed is refused": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\nSee "Known limitations for what it omits.\n\nNone.\n'
        ),
        [UNCLOSED.format("README.md:3", 'this "See"', "whether it names a section")],
    ),
    "unmarked citations, a blank line ends a directed quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path,
            '# Demo\n\n## Known limitations\n\nNone.\n\nRead "Known\n\nlimitations" above.\n',
        ),
        [],
    ),
    "quoted sources, a blank line ends the quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\nIt is `docs/MODEL.md` § "Known\n\nlimitations".\n'
        ),
        [
            UNCLOSED.format(
                "README.md:3", "this citation of docs/MODEL.md", "whether the file holds the words"
            )
        ],
    ),
    "quoted sources, a quotation never closed is refused": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\nIt is `docs/MODEL.md` § "Known limitations.\n\nNone.\n'
        ),
        [
            UNCLOSED.format(
                "README.md:3", "this citation of docs/MODEL.md", "whether the file holds the words"
            )
        ],
    ),
    # `PL-CZ28`: a live brief is read a front-matter field at a time, so a
    # quotation one field leaves open is refused there rather than read on into
    # the next field, and a backtick one leaves open hides nothing in the next.
    "quoted sources, a quotation one front-matter field leaves open is refused there": (
        lambda tmp_path: _live_brief_findings(tmp_path, SPLIT_QUOTATION_BRIEF),
        [
            UNCLOSED.format(
                "docs/items/PL-T3ST-demo.md:4",
                "this citation of docs/MODEL.md",
                "whether the file holds the words",
            )
        ],
    ),
    "brief paths, a stray backtick in one front-matter field hides no path the next cites": (
        lambda tmp_path: _brief_path_sites(tmp_path, "tools/gone.py", STRAY_BACKTICK_BRIEF),
        ["docs/items/PL-T3ST-demo.md:5"],
    ),
    "quoted sources, a quotation never closed after a comma is an advisory": (
        lambda tmp_path: _advisories(
            _repo(tmp_path, readme='# Demo\n\nAs `docs/MODEL.md`, "Nothing yet.\n\nNone.\n')
        ),
        [
            UNCLOSED.format(
                "README.md:3", "this citation of docs/MODEL.md", "whether the file holds the words"
            )
        ],
    ),
    "item sections, a blank line ends the quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path,
            '# Demo\n\nWho holds an item is `PL-T3ST` § "Other\n\nholds".\n',
            "**Other holds.** The recorded claim decides.",
        ),
        [
            UNCLOSED.format(
                "README.md:3", "this citation of PL-T3ST", "whether its brief holds the words"
            )
        ],
    ),
    "item sections, a quotation never closed is refused": (
        lambda tmp_path: _citation_findings(
            tmp_path,
            '# Demo\n\nWho holds an item is `PL-T3ST` § "Other holds.\n\nNone.\n',
            "**Other holds.** The recorded claim decides.",
        ),
        [
            UNCLOSED.format(
                "README.md:3", "this citation of PL-T3ST", "whether its brief holds the words"
            )
        ],
    ),
    "possessive citations, wrapped in a blockquote": (
        lambda tmp_path: _possessive_sites(
            tmp_path, '# Demo\n\n> As `docs/MODEL.md`\'s\n> "Known limitations" says.\n'
        ),
        [
            'README.md:3: `docs/MODEL.md`\'s "Known limitations" names a section; write it as '
            '`docs/MODEL.md` § "Known limitations"'
        ],
    ),
    # A quotation's own wraps (`PL-BYJ5`): a soft break carries it on, in a
    # blockquote or a list item as at the margin, and a blank line ends it with
    # its paragraph, in a blockquote or out of one.
    "possessive citations, a quotation a soft break wraps": (
        lambda tmp_path: _possessive_sites(
            tmp_path, '# Demo\n\nAs `docs/MODEL.md`\'s "Known\nlimitations" says.\n'
        ),
        [
            'README.md:3: `docs/MODEL.md`\'s "Known limitations" names a section; write it as '
            '`docs/MODEL.md` § "Known limitations"'
        ],
    ),
    "possessive citations, a quotation wrapped inside a blockquote": (
        lambda tmp_path: _possessive_sites(
            tmp_path, '# Demo\n\n> As `docs/MODEL.md`\'s "Known\n> limitations" says.\n'
        ),
        [
            'README.md:3: `docs/MODEL.md`\'s "Known limitations" names a section; write it as '
            '`docs/MODEL.md` § "Known limitations"'
        ],
    ),
    "possessive citations, a quotation wrapped inside a list item": (
        lambda tmp_path: _possessive_sites(
            tmp_path, '# Demo\n\n- As `docs/MODEL.md`\'s "Known\n  limitations" says.\n'
        ),
        [
            'README.md:3: `docs/MODEL.md`\'s "Known limitations" names a section; write it as '
            '`docs/MODEL.md` § "Known limitations"'
        ],
    ),
    "possessive citations, a blank line ends the quotation": (
        lambda tmp_path: _possessive_sites(
            tmp_path, '# Demo\n\nAs `docs/MODEL.md`\'s "Known\n\nlimitations" says.\n'
        ),
        [],
    ),
    "possessive citations, a blank line inside a blockquote ends the quotation": (
        lambda tmp_path: _possessive_sites(
            tmp_path, '# Demo\n\n> As `docs/MODEL.md`\'s "Known\n>\n> limitations" says.\n'
        ),
        [],
    ),
    # The queue-edit audit (`PL-J503`): `docket new` appends at the end of the
    # last line the reader folds into `recurrences:`, an indented one where the
    # value wraps, and a line carrying no key is no `recurrences:` line.
    "queue edit, an append onto a value continued on an indented line": (
        lambda tmp_path: _queue_edit(
            tmp_path,
            lambda text: with_front_matter_field(
                text, "recurrences", "2026-10-04 PL-DDDD", append=True
            ),
        ),
        "recurrence",
    ),
    "queue edit, an entry rewritten on the continuation line is no append": (
        lambda tmp_path: _queue_edit(
            tmp_path,
            lambda text: text.replace(
                "2026-09-03 PL-CCCC", "2026-09-03 PL-ZZZZ, 2026-10-04 PL-DDDD"
            ),
        ),
        "",
    ),
    # The `pr` and capture forms (`PL-24MT`) read the item too: a `pr:` line
    # between a value and its continuation cuts the value's tail into `pr`, a
    # fenced line in the brief is prose, and a diff shows a removed thematic
    # break as `----`, which is no file header.
    "queue edit, a pr line cutting a continued value is no pr write": (
        lambda tmp_path: _queue_edit(
            tmp_path, lambda text: text.replace(",\n  2026-09-03", ",\npr: 12\n  2026-09-03")
        ),
        "",
    ),
    "queue edit, a fenced untriaged status in a brief is no capture": (
        lambda tmp_path: _queue_capture(
            tmp_path,
            "---\nid: PL-N3W1\ntitle: Noticed\nstatus: ready\n---\n\n"
            "A new item starts as:\n\n```yaml\nstatus: untriaged\n```\n",
        ),
        "",
    ),
    "queue edit, a removed thematic break beside a pr write is an edit to the brief": (
        lambda tmp_path: _queue_edit(
            tmp_path,
            lambda text: text.replace("\n---\n\nMore", "\n\nMore").replace(
                "status: ready\n", "status: ready\npr: 5\n"
            ),
            base=WRAPPED_RECURRENCES.replace("Body.\n", "Body.\n\n---\n\nMore.\n"),
        ),
        "",
    ),
    # The suppression check (`PL-CFWP`): a marker is written in a statement,
    # which Python continues after a backslash and inside brackets.
    "suppressions, a mark split by a backslash": (
        lambda _: _suppressions("@pytest.mark.\\\n    skip(reason='flaky')\ndef test_a(): ...\n"),
        ["@pytest.mark.\\ skip(reason='flaky')"],
    ),
    "suppressions, a mark split inside brackets": (
        lambda _: _suppressions("@(pytest.mark\n  .skip(reason='flaky'))\ndef test_a(): ...\n"),
        ["@(pytest.mark .skip(reason='flaky'))"],
    ),
    "suppressions, a mark inside a string continued across lines is none": (
        lambda _: _suppressions('NOTE = """\n@pytest.mark.skip\n"""\n'),
        [],
    ),
    # From 3.12 the tokenizer hands an f-string over in parts, its fields' code
    # among them; blanked whole, it reads as 3.11's one string does.
    "suppressions, a field of a formatted string continued across lines is none": (
        lambda _: _suppressions('NOTE = f"""\n{pytest.mark.skip}\n"""\n'),
        [],
    ),
    # The suppression check again, on a file the parser refuses and the
    # tokenizer reads (`PL-TC2D`): through the tokenizer, a marker split by a
    # backslash is one statement, so it is no fragment.
    "suppressions, a mark split by a backslash where the parser refuses": (
        lambda tmp_path: _integrity(
            tmp_path,
            "def test_b(): ...\n" + NEWER_SYNTAX,
            "@pytest.mark.\\\n    skip(reason='flaky')\ndef test_b(): ...\n" + NEWER_SYNTAX,
        ),
        [
            "1 line(s)",
            "@pytest.mark.\\ skip(reason='flaky')",
            "read through the tokenizer, not parsed: tests/test_x.py",
        ],
    ),
    # `check_named_tests` (`PL-V2HK`): a test is a `def` statement, which a
    # string does not hold, and a file the tokenizer refuses is declined.
    "test definitions, a def inside a string continued across lines is none": (
        lambda tmp_path: _test_citations(
            tmp_path, 'FIXTURE = """\ndef test_ghost():\n    pass\n"""\n', "test_ghost"
        ),
        ["error: docs/WORKING_NOTES.md:3: names the test `test_ghost`"],
    ),
    "test definitions, an async def test is one": (
        lambda tmp_path: _test_citations(
            tmp_path, "async def test_awaited() -> None:\n    pass\n", "test_awaited"
        ),
        [],
    ),
    "test definitions, a file the tokenizer refuses declines what only it may define": (
        lambda tmp_path: _test_citations(
            tmp_path, "def test_maybe():\n    pass\n\nLEFT = 'open\n", "test_maybe"
        ),
        ["declined: docs/WORKING_NOTES.md:3: names the test `test_maybe`"],
    ),
    # The close-out sweep's terms, `changed_tokens` (`PL-V2HK`): a changed row
    # counts toward the definition whose statement holds it.
    "changed definitions, a def or class inside a string is none": (
        lambda tmp_path: _changed_terms(
            tmp_path,
            'FIXTURE = """\nclass Old:\n    def _old(self):\n        pass\n"""\n',
            'FIXTURE = """\nclass SimulationView:\n'
            '    def _refresh_view(self):\n        pass\n"""\n',
        ),
        ["thing", "thing.py"],
    ),
    "changed definitions, a parameter on a wrapped signature's continuation line": (
        lambda tmp_path: _changed_terms(
            tmp_path,
            "def advance(\n    state: int,\n    step: int,\n) -> int:\n    return state\n",
            "def advance(\n    state: int,\n    step: float,\n) -> int:\n    return state\n",
        ),
        ["advance", "thing", "thing.py"],
    ),
    "changed definitions, a file the tokenizer refuses is read a line at a time and said so": (
        lambda tmp_path: _changed_terms(
            tmp_path,
            "def kept():\n    pass\n",
            "def kept():\n    pass\n\n\ndef added_here():\n    LEFT = 'open\n",
        ),
        [
            "added_here",
            "thing",
            "thing.py",
            "src/anesthesia_sim/core/thing.py: so its changed lines were read a line at a time",
        ],
    ),
    # The version reader (`PL-3DD9`): TOML carries a string across lines, and a
    # bump its one-line substitution cannot make is refused by name.
    "project version, a multi-line string": (
        lambda _: version_in('[project]\nname = "x"\nversion = """\n0.5.22"""\n'),
        "0.5.22",
    ),
    "project version, a bump the version line cannot make is refused by name": (
        _bump_refusal,
        'pyproject.toml: declares version 0.5.22, but not on its first `version = "..."` line, '
        "which is the one line a bump rewrites; write the declaration on that line to bump it",
    ),
    # docket's removal reads (`PL-F7Z6`): a change from the base that only
    # removes lines leaves the base holding more only where the branch's copy
    # holds no statement the base's lacks, read in the file's own format.
    "superseded, a line cut out of a continued paragraph": (
        lambda tmp_path: _superseded_copy(tmp_path, "notes.md", RULE, NARROWED),
        set(),
    ),
    "superseded, a line cut out of a fence": (
        lambda tmp_path: _superseded_copy(
            tmp_path,
            "notes.md",
            "```sh\nmake check\nmake docket\n```\n",
            "```sh\nmake check\n```\n",
        ),
        set(),
    ),
    "superseded, a list item's line cut from over its sub-item": (
        lambda tmp_path: _superseded_copy(
            tmp_path,
            "notes.md",
            "- Never merge unread, except:\n  - a docs-only change\n",
            "  - a docs-only change\n",
        ),
        set(),
    ),
    "superseded, a front-matter value's continuation cut": (
        lambda tmp_path: _superseded_copy(
            tmp_path,
            "notes.md",
            "---\nreason: held until\n  the gate freezes\n---\n",
            "---\nreason: held until\n---\n",
        ),
        set(),
    ),
    "superseded, an element cut out of a bracketed list": (
        lambda tmp_path: _superseded_copy(
            tmp_path,
            "allowed.py",
            'ALLOWED = (\n    "a",\n    "b",\n)\n',
            'ALLOWED = (\n    "a",\n)\n',
        ),
        set(),
    ),
    "superseded, a clause header cut from over its suite": (
        lambda tmp_path: _superseded_copy(
            tmp_path,
            "rule.py",
            "if docs_only:\n    skip()\nelse:\n    run_suite()\n",
            "if docs_only:\n    skip()\n    run_suite()\n",
        ),
        set(),
    ),
    "superseded, a decorator cut from its definition": (
        lambda tmp_path: _superseded_copy(
            tmp_path, "test_x.py", "@skip\ndef test_it():\n    pass\n", "def test_it():\n    pass\n"
        ),
        set(),
    ),
    "superseded, a whole paragraph cut": (
        lambda tmp_path: _superseded_copy(tmp_path, "notes.md", "One.\n\nTwo.\n", "One.\n"),
        {"notes.md"},
    ),
    "superseded, a whole definition cut": (
        lambda tmp_path: _superseded_copy(
            tmp_path,
            "rule.py",
            "def a():\n    pass\n\n\ndef b():\n    pass\n",
            "def a():\n    pass\n",
        ),
        {"rule.py"},
    ),
    "standing, a line cut out of a continued paragraph": (
        lambda _: docket_vcs._standing(_item_copy(RULE), _item_copy(NARROWED)),
        "ahead",
    ),
    "standing, a whole paragraph cut": (
        lambda _: docket_vcs._standing(_item_copy("One.\n\nTwo.\n"), _item_copy("One.\n")),
        "behind",
    ),
    # `PL-NGKW`: a Markdown statement is a whole leaf block, tagged with its
    # kind, so a ref that cuts the lines between two tables or two code runs
    # holds a block the base never held, where read a row or a run at a time
    # it read as holding nothing more.
    "superseded, two tables joined into one": (
        lambda tmp_path: _superseded_copy(tmp_path, "notes.md", TWO_TABLES, TWO_TABLES_JOINED),
        set(),
    ),
    "superseded, a paragraph line made a table row": (
        lambda tmp_path: _superseded_copy(
            tmp_path,
            "notes.md",
            "| allowed |\n| --- |\n| a |\n\n| b |\n",
            "| allowed |\n| --- |\n| a |\n| b |\n",
        ),
        set(),
    ),
    "superseded, two code runs joined into one": (
        lambda tmp_path: _superseded_copy(
            tmp_path,
            "notes.md",
            "    run one\n\nBetween.\n\n    run two\n",
            "    run one\n\n    run two\n",
        ),
        set(),
    ),
    "superseded, a whole table cut": (
        lambda tmp_path: _superseded_copy(
            tmp_path, "notes.md", TWO_TABLES, "| allowed |\n| --- |\n| a |\n"
        ),
        {"notes.md"},
    ),
    "standing, two tables joined into one": (
        lambda _: docket_vcs._standing(_item_copy(TWO_TABLES), _item_copy(TWO_TABLES_JOINED)),
        "ahead",
    ),
    # `tools/pr_body_check.py` (`PL-4ZVH`): git folds a trailer as RFC 822 does.
    "appended trailers, a trailer folded onto a second line": (
        lambda _: pr_body_check.normalise(
            "Why.\n\nCo-authored-by: A Long Name\n <a@example.com>\n"
        ),
        "Why.",
    ),
    # `PL-R417`'s Markdown members, link 20: each reader moved onto
    # `docket.markdown`'s reading of where a statement or a block ends.
    # The brief-prose readers read a statement with its container markers
    # blanked (`PL-YCJJ`), so a quoted form reads as its top-level form does.
    "brief prose, a negation wrapped inside a block quote": (
        lambda _: _cue_ids(
            "> This item is not\n> blocked by `PL-BBBB`; it only reads its output.\n"
        ),
        [],
    ),
    "brief prose, a blocker list wrapped inside a block quote": (
        lambda _: _cue_ids("> **Blocked on `PL-BBBB` and\n> `PL-CCCC`.**\n"),
        ["PL-BBBB", "PL-CCCC"],
    ),
    "brief prose, a continuation wrapped inside a block quote": (
        lambda _: _cue_ids("> Blocked on `PL-BBBB` and\n> on `PL-CCCC`.\n"),
        ["PL-BBBB", "PL-CCCC"],
    ),
    "brief prose, a cue wrapped inside a block quote": (
        lambda _: _cue_ids("> This item depends\n> on `PL-BBBB`, which is open.\n"),
        ["PL-BBBB"],
    ),
    "brief prose, an own status wrapped inside a block quote": (
        lambda _: _left_status_names(
            "ready", "x\n\n> It is left at\n> `needs-decision` until the owner answers.\n"
        ),
        ["needs-decision"],
    ),
    "brief prose, a question label wrapped inside a block quote": (
        lambda _: docket_checks._answered_beneath(
            "**Answered 2026-10-01.** Yes.\n\n> **Decision\n> needed.** Which one?\n"
        ),
        None,
    ),
    "brief prose, a * bullet marks no recommendation": (
        lambda _: docket_checks._marks_recommendation("* We recommend nothing yet.\n"),
        False,
    ),
    # An own-status phrase is read a statement at a time (`PL-5ZZT`).
    "left statuses, a phrase inside a fence is a literal": (
        lambda _: _left_status_names(
            "ready", "x\n\n```text\nIt is left at `needs-decision` until the owner answers.\n```\n"
        ),
        [],
    ),
    "left statuses, a heading's last word does not read into the paragraph under it": (
        lambda _: _left_status_names(
            "ready", "x\n\n## What remains\n\nUntriaged captures go to the next pass.\n"
        ),
        [],
    ),
    # A required heading's closer is looked for in its own statement (`PL-M890`).
    "brief sections, an unclosed heading has nothing under it wherever it stands": (
        lambda _: tuple(
            docket_checks._section_text(body, docket_checks.DONE_WHEN)
            for body in (UNCLOSED_HEADING, UNCLOSED_HEADING.split("\n\n**Generator")[0] + "\n")
        ),
        ("", ""),
    ),
    # A closing tag of any name opens an HTML block of § 4.6's seventh kind (`PL-B83V`).
    "markdown blocks, a closing pre tag over a heading": (
        lambda _: _blocks("</pre>\n# Not a heading\n"),
        [("html", 0, 2)],
    ),
    "markdown blocks, a closing script tag over a block quote": (
        lambda _: _blocks("</script>\n> Not a quotation\n"),
        [("html", 0, 2)],
    ),
    "markdown blocks, a closing style tag over a list item": (
        lambda _: _blocks("</style>\n- Not an entry\n"),
        [("html", 0, 2)],
    ),
    "markdown blocks, a closing textarea tag over a fence": (
        lambda _: _blocks("</textarea>\n```\nNot a fence\n```\n"),
        [("html", 0, 4)],
    ),
    # The span heading is the one `markdown.headings` reads (`PL-2CDW`).
    "release notes, a span heading inside a comment ends no claims": (
        lambda _: _claimed_ids(f"<!--\n{SPAN_HEADING}\n-->\n"),
        ["PL-BC12", "PL-CD34"],
    ),
    "release notes, a span heading inside a fence ends no claims": (
        lambda _: _claimed_ids(f"```text\n{SPAN_HEADING}\n```\n"),
        ["PL-BC12", "PL-CD34"],
    ),
    # A declaration slot and a run of leading ids end with their paragraph (`PL-VQ50`).
    "roadmap declarations, a slot left open at a paragraph's end": (
        lambda _: _declarations(
            "Ships the reader (queue items `PL-BC12`,\n\n`PL-CD34` is cited only as background.\n"
        ),
        (("PL-BC12",), [], [("PL-BBBB",)]),
    ),
    "roadmap declarations, a slot left open at an entry's end": (
        lambda _: _declarations(
            "* **The reader.** Ships it (queue items `PL-BC12` and\n* `PL-CD34` is another entry.\n"
        ),
        (("PL-BC12",), [("PL-BC12",), ()], [("PL-BBBB",)]),
    ),
    "roadmap declarations, a slot left open before an entry's later paragraph": (
        lambda _: _declarations(
            "- **The reader.** Ships it (queue items `PL-BC12`,\n\n"
            "  `PL-CD34` opens a later paragraph.\n"
        ),
        (("PL-BC12",), [("PL-BC12",)], [("PL-BBBB",)]),
    ),
    "roadmap declarations, a gate entry's ids end with its lead paragraph": (
        lambda _: _declarations(
            "- X (queue item `PL-BBBB`).\n",
            "- PL-BC12 and\n\n  PL-CD34 is a later paragraph of a debt-gate entry.\n",
        ),
        (("PL-BBBB",), [("PL-BBBB",)], [("PL-BC12",)]),
    ),
    # A build line names an entry by its lead paragraph alone (`PL-P00H`).
    "picks, a nested item's bold run names no entry": (
        lambda _: _scope_entry_names(
            "- The View contract and its two classes (queue item PL-F1F1):\n"
            "  - **Data views**, which read the run.\n  - **Control views**, which change it.\n"
        ),
        ["The View contract and its two classes (queue item PL-F1F1):"],
    ),
    "picks, a later paragraph is no part of an entry's name": (
        lambda _: _scope_entry_names(
            "- Keep the layout model free of Qt (queue item PL-F2F2)\n\n"
            "  It is pure Python. Nothing in it imports Qt.\n"
        ),
        ["Keep the layout model free of Qt (queue item PL-F2F2)"],
    ),
    "picks, a bold pair a blank line splits is literal": (
        lambda _: _scope_entry_names(
            "- **The adapter (queue item PL-F3F3), one module.\n\n"
            "  The only importer of QSplitter.** Nothing else.\n"
        ),
        ["**The adapter (queue item PL-F3F3), one module."],
    ),
    # A frozen list's group heading is the span `statement_lines` gave it (`PL-V7CG`).
    "gate groups, a heading wrapped before a year reads whole": (
        lambda tmp_path: _gate_errors(
            tmp_path,
            GATE_ROADMAP.replace(
                "*Stops new debt being introduced \u2014 three entries:*",
                "*Stops new debt, each one found after the freeze of 30 September\n"
                "2026. \u2014 three entries:*",
            ),
        ),
        [],
    ),
    # An indented code block is `markdown`'s reading of one (`PL-K77Q`).
    "math, an indented line under an ATX heading is code": (
        lambda _: doc_check._without_code("## Heading\n    \\(\\d+\\)\n")[1],
        "",
    ),
    "math, an indented line under a thematic break is code": (
        lambda _: doc_check._without_code("---\n    \\(\\d+\\)\n")[1],
        "",
    ),
    "math, an indented line under a one-line HTML comment is code": (
        lambda _: doc_check._without_code("<!-- a note -->\n    \\(\\d+\\)\n")[1],
        "",
    ),
    # A link is read from the prose alone (`PL-M2J4`).
    "links, one inside a fence is no link": (
        lambda tmp_path: _link_errors(tmp_path, "# Demo\n\n```text\n[guide](docs/guide.md)\n```\n"),
        [],
    ),
    "links, one inside an HTML comment is no link": (
        lambda tmp_path: _link_errors(tmp_path, "# Demo\n\n<!--\n[guide](docs/guide.md)\n-->\n"),
        [],
    ),
    # A marker's paragraph is the prose block `markdown` reads above it (`PL-JZNV`).
    "marked span, a tight list's other item is no part of the paragraph": (
        lambda _: doc_check._marked_span(
            [
                "- Sevoflurane is 0.65.",
                "- Desflurane is 0.42.",
                "  <!-- provenance: agents.json desflurane.x = 0.65 -->",
            ],
            2,
        ),
        (1, 2),
    ),
    "marked span, a heading above is no part of the paragraph": (
        lambda _: doc_check._marked_span(
            [
                "## Coefficient 0.65",
                "The value is 0.42.",
                "<!-- provenance: agents.json desflurane.x = 0.65 -->",
            ],
            2,
        ),
        (1, 2),
    ),
    "marked span, a stray backtick above pairs with nothing in it": (
        lambda tmp_path: _absent_findings(
            tmp_path,
            "# Demo\n\n- A stray ` backtick here.\n- It cites `tools/gone.py`.\n"
            "  <!-- absent: tools/gone.py -->\n",
        ),
        [],
    ),
    # A removed heading is one `markdown.headings` reads in the base copy (`PL-B47B`).
    "removed headings, a setext heading and a fenced comment": (
        lambda tmp_path: _removed_heading_terms(
            tmp_path,
            "# Demo\n\nSetting up the checkout\n-----------------------\n\n"
            "```bash\n# make sure the venv exists\n```\n",
            "# Demo\n",
        ),
        ["Setting up the checkout"],
    ),
    # Every `GAP` and `QUOTATION_CHAR` reader matches within one statement
    # (`PL-Z1R7`): a block quote, a setext underline or a table under a
    # paragraph ends it, and an ATX heading ends on its own line.
    "soft break, a block quote under a paragraph ends its quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\nSee § "Known\n> limitations" for what it omits.\n'
        ),
        [UNCLOSED.format("README.md:3", "this §", "the section it names")],
    ),
    "soft break, a setext underline ends its heading's quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\nSee § "Known\n=\nlimitations" for what it omits.\n'
        ),
        [UNCLOSED.format("README.md:3", "this §", "the section it names")],
    ),
    "soft break, a table under a paragraph ends its quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\nSee § "Known\nlimitations" | x\n--- | ---\na | b\n'
        ),
        [UNCLOSED.format("README.md:3", "this §", "the section it names")],
    ),
    "soft break, an ATX heading ends on its own line": (
        lambda _: doc_check.mentions(
            "Dosing limits", "## Dosing\nlimits are read from the agent's data file.\n"
        ),
        [],
    ),
    "soft break, an ATX heading takes no direction from the paragraph under it": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\n## Read § "Known limitations"\nabove all, it omits x.\n'
        ),
        [],
    ),
    # A line only an ordered list starting at 1 could interrupt, a pipe line no
    # delimiter row follows, and a block opener four columns in each carry the
    # paragraph on (CommonMark 0.31.2 § 4.8, § 5.3; GFM 0.29 § 4.10), and a
    # backslash carries a link's title over a line ending (§ 6.3) (`PL-BCZQ`).
    "soft break, a line opening with an ordered marker past 1 continues its quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path,
            "# Demo\n\n## Released in October 2026. Notes follow\n\n"
            'The rule is in § "Released in October\n2026. Notes follow", which holds it.\n',
        ),
        [],
    ),
    "soft break, a pipe line continues its quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path,
            '# Demo\n\n## A heading with a | pipe\n\nSee § "A heading with a\n| pipe" now.\n',
        ),
        [],
    ),
    "soft break, a block opener indented four columns continues its quotation": (
        lambda tmp_path: _citation_findings(
            tmp_path, '# Demo\n\n## Steps - in order\n\nSee § "Steps\n    - in order" for them.\n'
        ),
        [],
    ),
    "links, link text continued over an ordered marker past 1": (
        lambda tmp_path: _link_errors(
            tmp_path, README + "\nSee [the notes of\n2026. Here](missing-file.md) for more.\n"
        ),
        ["README.md:6: links to missing-file.md, which does not exist"],
    ),
    "links, a title continued after a backslash": (
        lambda tmp_path: _link_errors(
            tmp_path,
            README + '\nSee [the notes](missing.md "a title ending in a backslash\\\n'
            'and going on") here.\n',
        ),
        ["README.md:6: links to missing.md, which does not exist"],
    ),
    "section titles, a bold title continued over an ordered marker past 1": (
        lambda _: (
            "The heading decided in October 2026. Applies"
            in doc_check._headings("**The heading decided in October\n2026. Applies.** Text.\n")
        ),
        True,
    ),
    # A link's statement is the document's, read before any code span is
    # blanked: blanked first, a line holding only a span was a blank line and a
    # span opening a paragraph made it indented code (`PL-Q6HR`).
    "links, a line holding only a code span inside link text": (
        lambda tmp_path: _link_errors(
            tmp_path,
            README + "\nSee [the notes of\n`docket check`\nfor the rule](missing-file.md) here.\n",
        ),
        ["README.md:6: links to missing-file.md, which does not exist"],
    ),
    "links, after a code span opening its paragraph": (
        lambda tmp_path: _link_errors(
            tmp_path, README + "\n`docs/MODEL.md` is the spec; see [the notes](missing-file.md).\n"
        ),
        ["README.md:6: links to missing-file.md, which does not exist"],
    ),
    # The reference index's filenames are code spans read a statement at a
    # time, so one carried across a line ending is one span (`PL-P6D5`).
    "reference files, a code span carried across a line ending": (
        lambda tmp_path: _reference_file_errors(
            tmp_path, "# Refs\n\nA `wrapped\nspan`x.pdf` tail.\n\nThe paper, `y.pdf`.\n"
        ),
        [
            "docs/references/README.md:6 names y.pdf, which is not in docs/references/; drop "
            "the filename and keep the citation if the text was deliberately removed, since "
            "citing a work is not redistributing it"
        ],
    ),
}


@pytest.mark.parametrize("reader", sorted(CONTINUED_STATEMENTS))
def test_each_reader_reads_its_formats_continued_statement_whole(
    reader: str, tmp_path: Path
) -> None:
    """Every reader takes a continued statement whole, or refuses it by name.

    `PL-R417`'s guard. Six readers took a physical line for the statement of a
    format that continues one across lines, and each fix taught one reader one
    rule; this holds them all to their format's continuation forms at once, so
    a reader that reads a fragment fails here under its own name.
    """
    read, expected = CONTINUED_STATEMENTS[reader]

    assert read(tmp_path) == expected


#: A section title longer than the bound each citation pattern held until
#: `PL-WJF2`: 160 characters after the mark, `see` or `under`, and 200 after a
#: quoted source or an item's mark. 256 characters.
LONG_TITLE = "A section title that " + "goes on and on " * 15 + "to its end"
#: The fixture README with `LONG_TITLE` as a heading, so a citation of it on
#: line 7, after `then`, names a section the documents hold.
LONG_HEADED = f"# Demo\n\n## {LONG_TITLE}\n\nNone.\n\n{{}}\n"

#: Each citation pattern, a closed quotation longer than its old bound, and what
#: its reader makes of it: compared as a quotation of any length is, where the
#: bound passed over it without a word (`PL-WJF2`).
LONG_QUOTATIONS: dict[str, tuple[Callable[[Path], object], object]] = {
    "section citations, a long title no heading has": (
        lambda tmp_path: _citation_findings(tmp_path, f'# Demo\n\nSee § "{LONG_TITLE}".\n'),
        [
            f'README.md:3: cites section "{LONG_TITLE}", which no documentation file has '
            "(§ names a section of these documents; write an outside source's section without "
            "the mark)"
        ],
    ),
    "section citations, a long title a heading has": (
        lambda tmp_path: _citation_findings(tmp_path, LONG_HEADED.format(f'See § "{LONG_TITLE}".')),
        [],
    ),
    "unmarked citations, a long title after see": (
        lambda tmp_path: _citation_findings(
            tmp_path, LONG_HEADED.format(f'See "{LONG_TITLE}" for it.')
        ),
        [
            f'README.md:7: "{LONG_TITLE}" names a section without the mark, so a rename of '
            f'it would pass unreported; write § "{LONG_TITLE}"'
        ],
    ),
    "unmarked citations, a long title before a direction": (
        lambda tmp_path: _citation_findings(
            tmp_path, LONG_HEADED.format(f'Read "{LONG_TITLE}" above.')
        ),
        [
            f'README.md:7: "{LONG_TITLE}" names a section without the mark, so a rename of '
            f'it would pass unreported; write § "{LONG_TITLE}"'
        ],
    ),
    "quoted sources, a long quotation the file lacks": (
        lambda tmp_path: _citation_findings(
            tmp_path, f'# Demo\n\nIt is `docs/MODEL.md` § "{LONG_TITLE}".\n'
        ),
        [
            f'README.md:3: quotes docs/MODEL.md § "{LONG_TITLE}", which is no heading of '
            "docs/MODEL.md"
        ],
    ),
    "item sections, a long quotation the brief lacks": (
        lambda tmp_path: _citation_findings(
            tmp_path,
            f'# Demo\n\nWho holds an item is `PL-T3ST` § "{LONG_TITLE}".\n',
            "**Other holds.** The recorded claim decides.",
        ),
        [
            f'README.md:3: quotes PL-T3ST as "{LONG_TITLE}", which is not in '
            "docs/items/PL-T3ST-demo.md"
        ],
    ),
    "possessive citations, a long title a heading has": (
        lambda tmp_path: _possessive_sites(
            tmp_path, LONG_HEADED.format(f'As `README.md`\'s "{LONG_TITLE}" says.')
        ),
        [
            f'README.md:7: `README.md`\'s "{LONG_TITLE}" names a section; write it as '
            f'`README.md` § "{LONG_TITLE}"'
        ],
    ),
}


#: Makefiles whose every rule names one target, each with a line make reads on
#: past, a line a tab leads outside any rule, or a recipe on the rule's own
#: line, as GNU make 4.3 read them on 2026-10-06.
AGREEING_MAKEFILES = {
    "a comment line in a rule": ".PHONY: check\ncheck:\n# run the gate\n\t@echo CHECK-RAN\n",
    "a blank line in a rule": "check:\n\t@echo a\n\n\t@echo b\n",
    "a conditional holding no recipe line in a rule": "check:\nifdef X\nendif\n\t@echo a\n",
    "a tab-led assignment above the first rule": (
        "\tGATE := pytest --cov-fail-under=100\nall:\n\t@echo $(GATE)\n"
    ),
    "a tab-led assignment after an assignment": (
        "all:\n\t@echo a\nX = 1\n\tY = 2\nshow:\n\t@echo $(Y)\n"
    ),
    "a define between two rules": (
        "a:\n\t@echo a\ndefine HELP\n\t@echo body\nendef\nb:\n\t@echo b\n"
    ),
    "an inline recipe": "inline: lint ; @echo RAN\nlint:\n\t@echo lint\n",
}


@pytest.mark.parametrize("reader", sorted(LONG_QUOTATIONS))
def test_each_citation_reader_reads_a_closed_quotation_of_any_length(
    reader: str, tmp_path: Path
) -> None:
    """A closed quotation past a pattern's old bound is compared, never passed over (`PL-WJF2`)."""
    read, expected = LONG_QUOTATIONS[reader]

    assert read(tmp_path) == expected


def test_a_quotation_never_closed_fails_its_match_without_backtracking() -> None:
    """Each citation pattern reads a quotation possessively (`PL-WJF2`).

    A lazy repetition of `QUOTATION_CHAR` tries every split of a line's
    trailing spaces between its two halves before a match fails - three ways
    per hard break, inside the old 160-character bound as past it - so the
    thirty short lines here outlast the timeout under either lazy form, where
    possessive they take microseconds. In a subprocess, because a regular
    expression cannot be interrupted in the process running it.
    """
    script = f"""
import sys
sys.path.insert(0, {str(Path(__file__).resolve().parents[2] / "tools")!r})
import doc_check, possessive_section_check
body = "A" + "".join(f"word {{i}}  \\n" for i in range(30)) + "\\n"
for opener in ('See § "', 'See "', '"', '`docs/MODEL.md` § "', '`PL-T3ST` § "',
               "`docs/MODEL.md`'s \\""):
    for pattern in (doc_check.CITATION_RE, doc_check.UNMARKED_CITATION_RE,
                    doc_check.QUOTED_SOURCE_RE, doc_check.ITEM_SECTION_RE,
                    possessive_section_check.POSSESSIVE_RE):
        list(pattern.finditer(opener + body))
"""

    subprocess.run([sys.executable, "-c", script], check=True, timeout=20)


@pytest.mark.parametrize("makefile", sorted(AGREEING_MAKEFILES))
def test_the_makefile_readers_agree_about_recipe_lines(makefile: str) -> None:
    """`make_targets`, `_target_recipes` and `_recipe_commands` find the same recipe lines.

    `PL-TDVJ` and `PL-BMZN`: each reader once had a say of its own over where a
    rule ends, so one ended a rule at a comment another read past, and one took
    a tab-led assignment for a command the others did not. Read from one
    `_make_lines` and `_make_rule`, the three agree wherever each rule names
    one target, since a recipe line is then one target's.
    """
    text = AGREEING_MAKEFILES[makefile]
    _, with_recipe = doc_check.make_targets(text)
    recipes, _ = doc_check._target_recipes(text)
    commands = [command for command, _ in doc_check._recipe_commands(text)]

    assert {target for target, lines in recipes.items() if lines} == with_recipe
    assert sorted(line for lines in recipes.values() for line in lines) == sorted(commands)


def test_recipe_commands_join_a_backslash_continuation() -> None:
    """A continued recipe line is the one command make hands the shell (`PL-G2FY`).

    The recipe and the expected spelling are what GNU make 4.3 printed for them
    on 2026-10-04: each continuation loses its leading tab and nothing else,
    one with no tab is kept as written, and the backslash-newline pairs stay
    for the shell to read.
    """
    recipe = 'check:\n\techo "a" \\\n\t  b \\\nc\n\techo next\n'

    assert list(doc_check._recipe_commands(recipe)) == [
        ('echo "a" \\\n  b \\\nc', 2),
        ("echo next", 5),
    ]


def test_an_even_run_of_backslashes_continues_no_recipe_line() -> None:
    """In an even run each backslash escapes the next, so the line ends there."""
    recipe = "check:\n\techo a \\\\\n\techo next\n"

    assert list(doc_check._recipe_commands(recipe)) == [("echo a \\\\", 2), ("echo next", 3)]


#: A Makefile whose `define` no `endef` closes, which GNU make 4.3 refuses
#: whole ("missing 'endef', unterminated 'define'"). Read up to the `define`,
#: it has a `ruff check` without the flag, and the body has a coverage run.
UNTERMINATED_DEFINE = (
    ".PHONY: check\ncheck:\n\tuv run ruff check .\ndefine HELP\n\tpytest --cov-fail-under=100\n"
)


@pytest.mark.parametrize(
    ("check", "unchecked"),
    [
        (
            lambda root, report: doc_check.check_make_targets(
                root, {root / "README.md": "Run `make deploy`.\n"}, report
            ),
            "no documented `make` command was checked against it",
        ),
        (doc_check.check_coverage_gate, "the coverage gate was not compared"),
        (
            doc_check.check_ruff_cache,
            "whether the Makefile runs `ruff check` without the flag was not decided",
        ),
        (doc_check.check_gate_parity, "the scripts `make check` runs were not compared"),
    ],
    ids=["make targets", "coverage gate", "ruff cache", "gate parity"],
)
def test_each_makefile_check_declines_a_define_no_endef_closes(
    check: Callable[[Path, doc_check.Report], None], unchecked: str, tmp_path: Path
) -> None:
    """Each check says what went unchecked, at the `define`'s line, and finds nothing (`PL-4MLK`).

    make runs nothing in a file it refuses, so an answer read from the lines
    above the `define` would be a partial reading handed over as a whole one.
    """
    root = _with_workflow(_repo(tmp_path))
    (root / "Makefile").write_text(UNTERMINATED_DEFINE, encoding="utf-8")
    report = doc_check.Report()

    check(root, report)

    assert (report.errors, report.declined) == (
        [],
        [
            "Makefile:4: this `define` is closed by no `endef`, which make refuses as an "
            f"unterminated `define`, so {unchecked}"
        ],
    )


#: A Makefile that sets the recipe prefix, which GNU make 4.3 runs: `make check`
#: prints `ran` (`PL-GSJ6`). Read by tab, it has a `check` with no recipe.
RECIPEPREFIX_MAKEFILE = ".PHONY: check\n.RECIPEPREFIX = >\ncheck:\n>uv run ruff check .\n"


@pytest.mark.parametrize(
    ("check", "unchecked"),
    [
        (
            lambda root, report: doc_check.check_make_targets(
                root, {root / "README.md": "Run `make check`.\n"}, report
            ),
            "no documented `make` command was checked against it",
        ),
        (doc_check.check_coverage_gate, "the coverage gate was not compared"),
        (
            doc_check.check_ruff_cache,
            "whether the Makefile runs `ruff check` without the flag was not decided",
        ),
        (doc_check.check_gate_parity, "the scripts `make check` runs were not compared"),
    ],
    ids=["make targets", "coverage gate", "ruff cache", "gate parity"],
)
def test_a_makefile_that_sets_recipeprefix_is_declined_by_each_check(
    check: Callable[[Path, doc_check.Report], None], unchecked: str, tmp_path: Path
) -> None:
    """Each check declines at the assignment rather than read every recipe as missing.

    Before the fix, `check_make_targets` read `check` as a target with no
    recipe, and the other three compared no command and said nothing.
    """
    root = _with_workflow(_repo(tmp_path))
    (root / "Makefile").write_text(RECIPEPREFIX_MAKEFILE, encoding="utf-8")
    report = doc_check.Report()

    check(root, report)

    assert (report.errors, report.declined) == (
        [],
        [
            "Makefile:2: this line assigns `.RECIPEPREFIX`, after which make opens a recipe "
            "line with that character instead of a tab, and this reader knows a recipe line "
            f"only by its tab, so {unchecked}"
        ],
    )


def test_a_fence_bash_cannot_read_is_still_read_a_line_at_a_time() -> None:
    """An apostrophe in prose leaves the fence unreadable to bash from that line.

    Its lines are then read one at a time, as every fence was before `PL-R417`,
    so a `make` command after it is still held to the Makefile.
    """
    fence = "```text\nIt's done.\nmake lint\n```\n"

    assert list(doc_check._make_mentions(fence)) == [("lint", 3)]


# --- whether a host answers through the egress proxy, and when (`PL-CLW5`) ----


def _host_claim_report(root: Path, files: Mapping[str, str]) -> doc_check.Report:
    """The host-claim rule's report alone, for `files` written into an empty tree."""
    for name, body in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    report = doc_check.Report()
    doc_check.check_host_claims(root, report)
    return report


def _host_claim_errors(root: Path, files: Mapping[str, str]) -> list[str]:
    return _host_claim_report(root, files).errors


def test_a_host_block_claim_without_its_probe_date_is_refused(tmp_path: Path) -> None:
    """A host called blocked with no date reads as a property of the environment.

    It is a probe on a day: the owner changes the allowed domains in settings
    no file reads, so the sentence goes false without anything in the tree
    moving, and a session reading it works around a route that answers.
    """
    errors = _host_claim_errors(
        tmp_path, {"docs/NOTE.md": "Nothing was checked: `doi.org` is blocked by the proxy.\n"}
    )

    assert errors == [
        "docs/NOTE.md:1 names `doi.org` beside a refusal in a sentence that carries no date: "
        "whether a host answers through the egress proxy is a probe on a day, so write the "
        "date it was probed in the same sentence (`PL-CLW5`)"
    ]


def test_a_host_claim_below_a_backslash_newline_is_reported_on_its_own_line(tmp_path: Path) -> None:
    """`PL-PV73`: a docstring's claim is numbered from the source, not the evaluated value.

    A backslash-newline removes a source line from the value, so counting its
    newlines named source line 4 for a claim that stands on line 5.
    """
    source = (
        'def f() -> None:\n    """One sentence \\\n    wraps.\n\n'
        '    Nothing was checked: `doi.org` is blocked by the proxy.\n    """\n'
    )
    errors = _host_claim_errors(tmp_path, {"tools/m.py": source})

    assert len(errors) == 1
    assert errors[0].startswith("tools/m.py:5 names `doi.org` beside a refusal")


@pytest.mark.parametrize(
    "sentence",
    [
        "`doi.org` was refused at CONNECT on 2026-09-04.",
        "On 2026-10-06 `www.w3.org` still returned `EGRESS_BLOCKED`.",
        "`github.blog` was blocked (probed 2026-10-06), so the schema was read instead.",
    ],
    ids=["date after", "date before", "date in a parenthesis"],
)
def test_a_host_block_claim_dated_in_its_own_sentence_is_quiet(
    tmp_path: Path, sentence: str
) -> None:
    assert _host_claim_errors(tmp_path, {"docs/NOTE.md": sentence + "\n"}) == []


@pytest.mark.parametrize(
    "sentence",
    [
        "Held to https://github.com/executablebooks/markdown-it-py, the reference its block "
        "reading is held to.",
        "The example from `github.com` sits in a code block below.",
        "The egress block that stopped it is still in place for `docs.github.com`.",
        "The engine is fetched from `www.gstatic.com`, which the network policy blocks.",
    ],
    ids=["a block reading", "a code block", "an egress block", "a policy that blocks"],
)
def test_block_beside_a_host_is_an_advisory_rather_than_refused(
    tmp_path: Path, sentence: str
) -> None:
    """`block` and `blocks` name a block of text as often as a refusal (`PL-79DP`).

    A docstring citing markdown-it-py's repository beside "its block reading"
    was refused while `PL-0C2S`'s test was written, and was reworded to drop
    the URL. Across the tree on 2026-10-12, dated records included, four
    sentences named a host beside one of the two words and no other word of
    refusal: two were claims, an egress block and a policy that blocks, and two
    named blocks of text. The wording cannot tell them apart, so each is an
    advisory: a claim still reaches its writer, and a code block is not refused.
    """
    report = _host_claim_report(tmp_path, {"docs/NOTE.md": sentence + "\n"})

    assert report.errors == []
    assert [advisory.split(" names ")[0] for advisory in report.advisories] == ["docs/NOTE.md:1"]


def test_the_block_advisory_names_the_word_and_both_readings(tmp_path: Path) -> None:
    report = _host_claim_report(
        tmp_path, {"docs/NOTE.md": "The example from `github.com` sits in a code block below.\n"}
    )

    assert report.advisories == [
        "docs/NOTE.md:1 names `github.com` beside `block` in a sentence that carries no "
        "date: if it says the host was blocked, write the date it was probed in the same "
        "sentence (`PL-CLW5`); if it names a block of text, such as a code block, nothing "
        "to do (`PL-79DP`)"
    ]


@pytest.mark.parametrize(
    "sentence",
    [
        "`github.com` is blocked, so the code block below was typed in by hand.",
        "The code block below was refused by `pypi.org`.",
        "`doi.org` was blocking the fenced block's source.",
    ],
    ids=["blocked", "refused", "blocking"],
)
def test_a_word_only_a_refusal_has_beside_a_block_is_still_refused(
    tmp_path: Path, sentence: str
) -> None:
    """`blocked`, `blocking` and the other words of refusal have no sense of text (`PL-79DP`).

    So a block of text in the same sentence changes nothing, and an undated
    claim worded with one of them is refused as it was.
    """
    errors = _host_claim_errors(tmp_path, {"docs/NOTE.md": sentence + "\n"})

    assert [error.split(" names ")[0] for error in errors] == ["docs/NOTE.md:1"]


def test_a_dated_block_beside_a_host_is_quiet(tmp_path: Path) -> None:
    report = _host_claim_report(
        tmp_path,
        {"docs/NOTE.md": "On 2026-10-06 the egress block was still in place for `doi.org`.\n"},
    )

    assert (report.errors, report.advisories) == ([], [])


def test_a_date_in_another_sentence_does_not_date_the_claim(tmp_path: Path) -> None:
    """The references record's own shape, before 2026-10-06 (`PL-P5NB`).

    Its paragraph dated a `pdftotext` reading, and a later sentence of the same
    paragraph called two hosts blocked with no date of its own: read a
    paragraph at a time, the unrelated date passed the claim.
    """
    errors = _host_claim_errors(
        tmp_path,
        {
            "docs/NOTE.md": (
                "Every field was read with `pdftotext` on 2026-09-14. The PDF prints no\n"
                "DOI, and `doi.org` is blocked by the proxy, so nothing was checked.\n"
            )
        },
    )

    assert [error.split(" names ")[0] for error in errors] == ["docs/NOTE.md:2"]


def test_a_claim_wrapped_over_lines_is_read_as_one_sentence(tmp_path: Path) -> None:
    """A paragraph goes on across its soft breaks, and so does its sentence (`PL-R417`).

    The date two lines below the host still dates it, and an undated claim is
    reported at the line its host stands on rather than where the sentence began.
    """
    report = _host_claim_report(
        tmp_path,
        {
            "docs/DATED.md": "The registry\n`doi.org` was refused at CONNECT\non 2026-09-04.\n",
            "docs/UNDATED.md": "> The registry\n> `doi.org` is\n> blocked by the proxy.\n",
        },
    )

    assert [error.split(" names ")[0] for error in report.errors] == ["docs/UNDATED.md:2"]


@pytest.mark.parametrize(
    ("name", "body", "line"),
    [
        (
            "tools/demo.py",
            'def f() -> None:\n    """Do it.\n\n'
            '    `w3.org` returns `EGRESS_BLOCKED` here.\n    """\n',
            4,
        ),
        ("tools/demo.py", "VALUE = 1\n# `w3.org` is refused\n#: by the proxy.\nOTHER = 2\n", 2),
        ("tools/demo.py", "VALUE = 1  # `w3.org` is refused by the proxy\n", 1),
        (
            ".github/workflows/ci.yml",
            "on: push\n  # Read from the schema, because `github.blog` is\n"
            "  # blocked.\njobs: {}\n",
            2,
        ),
        (
            "src/anesthesia_sim/data/agents/demo.json",
            '{\n    "note": "Read in full. `pmc.ncbi.nlm.nih.gov` is refused by the proxy."\n}\n',
            2,
        ),
    ],
    ids=["docstring", "comment run", "trailing comment", "workflow comment", "data note"],
)
def test_a_host_block_claim_outside_the_documents_is_refused(
    tmp_path: Path, name: str, body: str, line: int
) -> None:
    """Two of the four sites standing on 2026-10-05 were docstrings and one a workflow comment.

    The sweep that `PL-M701` ran read the documents alone, and `PL-B3MK` was a
    re-entry in a workflow comment nine days later; the 2026-10-06 sweep found
    a fifth in a data file's provenance note. So every place this tree writes
    prose a later session reads as the present is read, each by its format's
    own reading: a docstring with its body dedented, so it is not taken for an
    indented code block, and a run of comments as one text.
    """
    errors = _host_claim_errors(tmp_path, {name: body})

    assert [error.split(" names ")[0] for error in errors] == [f"{name}:{line}"]


def test_a_toml_or_makefile_comment_is_not_read_for_host_claims(tmp_path: Path) -> None:
    """TOML and make write a comment as YAML does, and no claim has stood in either's (`PL-PBNK`).

    Every committed version of the tree's TOML and Makefile was read on
    2026-10-17 and none held one, so neither is read: reading their comments
    right would take a comment-preserving reader of each, which no library
    supplies, for a reach that has held nothing. A workflow's comment held a
    real one until `#1387` (`PL-B3MK`), so YAML, read on the same count, is.
    """
    comment = "# `github.blog` is blocked by this container's proxy.\n"

    errors = _host_claim_errors(
        tmp_path,
        {
            "pyproject.toml": comment + "[project]\n",
            "Makefile": comment + "all:\n\ttrue\n",
            ".github/workflows/ci.yml": comment + "on: push\n",
        },
    )

    assert [error.split(" names ")[0] for error in errors] == [".github/workflows/ci.yml:1"]


#: An undated host claim, written as a `#` comment, with no quote to pair with a script's.
HASH_CLAIM = "# `github.blog` is blocked by the egress proxy."


def test_a_hash_line_inside_a_here_document_or_a_quoted_string_is_no_comment(
    tmp_path: Path,
) -> None:
    """A shell script's comments are those bash discards, read through `docket.shell` (`PL-W9VC`).

    A `#`-led line in a here-document's body is input bash hands the command,
    and one inside a quoted string is the string's, so neither is a claim to
    date; read a physical line at a time, each was refused as an undated one.
    A comment after a command is one, which that reading never read. Where the
    script stops being readable, the comments above that line are read and the
    rest are declined by name.
    """
    report = _host_claim_report(
        tmp_path,
        {
            "tools/demo.sh": (
                f"cat <<EOF\n{HASH_CLAIM}\nEOF\n"
                f"echo 'a\n{HASH_CLAIM}\nb'\n"
                f"echo done  {HASH_CLAIM}\n"
                f"{HASH_CLAIM}\n"
                f"echo 'never closed\n{HASH_CLAIM}\n"
            )
        },
    )

    assert [error.split(" names ")[0] for error in report.errors] == [
        "tools/demo.sh:7",
        "tools/demo.sh:8",
    ]
    assert [entry.split(": ")[0] for entry in report.declined] == ["tools/demo.sh:9"]


def test_a_hash_line_inside_a_yaml_block_or_quoted_scalar_is_no_comment(tmp_path: Path) -> None:
    """A YAML file's comments are the ones `docket.frontmatter.comments` places (`PL-W9VC`).

    A `#`-led line in a block scalar's content or a quoted scalar's is text YAML
    hands its reader, so it is no claim to date; a comment after a value is one.
    """
    errors = _host_claim_errors(
        tmp_path,
        {
            "CITATION.cff": (
                f"abstract: >\n  Text.\n  {HASH_CLAIM}\n"
                f"title: 'A\n  {HASH_CLAIM}\n  B'\n"
                f"version: 1  {HASH_CLAIM}\n"
            )
        },
    )

    assert [error.split(" names ")[0] for error in errors] == ["CITATION.cff:7"]


def test_a_workflow_run_script_has_its_comments_read_as_bash_reads_them(tmp_path: Path) -> None:
    """A `run:` script is a block scalar's content, so its comments are bash's (`PL-W9VC`).

    Read as YAML they are no comments at all, so a claim in one is read through
    `docket.shell`, where a here-document's body is none either. A comment after
    an inline `run:` value is YAML's, which hands bash the value without it, so
    it is read once rather than as both.
    """
    workflow = (
        "on: push\n"
        "jobs:\n"
        "  check:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        f"      {HASH_CLAIM}\n"
        "      - run: |\n"
        f"          {HASH_CLAIM}\n"
        "          cat <<EOF\n"
        f"          {HASH_CLAIM}\n"
        "          EOF\n"
        f"      - run: make check  {HASH_CLAIM}\n"
    )

    report = _host_claim_report(tmp_path, {".github/workflows/ci.yml": workflow})

    rows = sorted(int(error.split(" names ")[0].rsplit(":", 1)[1]) for error in report.errors)
    assert rows == [6, 8, 12]
    assert report.declined == []


@pytest.mark.parametrize(
    ("files", "why"),
    [
        (
            {
                ".claude/hooks/no-prune-guard.sh": "",
                "docs/NOTE.md": "`no-prune-guard.sh` refuses it.\n",
            },
            "a file in the tree",
        ),
        ({"docs/NOTE.md": "`docket.markdown` refuses a heading inside a fence.\n"}, "a module"),
        (
            {"docs/NOTE.md": "GitHub refuses it ([issue](https://github.com/o/r/issues/1)).\n"},
            "a link destination",
        ),
        ({"docs/NOTE.md": "```sh\ncurl -sS https://doi.org/  # refused\n```\n"}, "a fence"),
        ({"docs/NOTE.md": "`doi.org` answered through the proxy.\n"}, "no refusal"),
        ({"tools/demo.py": 'MESSAGE = "`w3.org` is refused by the proxy"\n'}, "a string"),
    ],
    ids=[
        "a file in the tree",
        "a module",
        "a link destination",
        "a fence",
        "no refusal",
        "a string",
    ],
)
def test_a_sentence_naming_no_host_beside_a_refusal_is_quiet(
    tmp_path: Path, files: Mapping[str, str], why: str
) -> None:
    """What is not a host-block claim, each for the reason `why` names.

    A name a file in the tree carries is that file, so a hook refusing a
    command is not a host; a module path ends in no top-level domain; a link's
    destination is where the citation points, not what the sentence says; a
    fence is a literal; a host that answered is not refused; and a string that
    is not a docstring is the program's text, not prose a session reads.
    """
    assert _host_claim_errors(tmp_path, files) == []


def test_records_are_not_read_for_host_claims(tmp_path: Path) -> None:
    """A brief, a release's notes and a recovered pull-request body are dated records.

    Each carries the day it was written - `added:` on a brief, which `bin/docket
    show` prints above it, the release on its notes, the merge on a body - so a
    sentence in one is a probe on that day by construction rather than a claim
    about the present, and reading them would refuse records nobody rewrites.
    """
    claim = "`doi.org` is blocked by the proxy.\n"

    assert (
        _host_claim_errors(
            tmp_path,
            {
                "docs/items/PL-0000-demo.md": claim,
                "docs/releases/v0.1.0.md": claim,
                "docs/pr-bodies/1.md": claim,
            },
        )
        == []
    )


def test_a_source_the_parser_refuses_declines_its_docstrings(tmp_path: Path) -> None:
    """A file this interpreter cannot parse is named as unread, never passed silently (`PL-MB3F`).

    Its comments are still read, since the tokenizer reads further than the
    parser does.
    """
    report = _host_claim_report(
        tmp_path,
        {
            "tools/demo.py": (
                '"""`w3.org` is refused by the proxy."""\n# `w3.org` is refused.\nx = = 1\n'
            )
        },
    )

    assert [error.split(" names ")[0] for error in report.errors] == ["tools/demo.py:2"]
    assert len(report.declined) == 1
    assert report.declined[0].startswith("tools/demo.py:3: Python ")
    assert "so no host claim in its docstrings was checked" in report.declined[0]


def test_the_resident_baseline_reads_a_non_ascii_rule_file(tmp_path: Path) -> None:
    """`PL-JTCQ`: the default branch's rule files are listed by their real names.

    Without `-z` git listed `.claude/rules/café.md` as
    `".claude/rules/caf\\303\\251.md"`, quotes included, which ends in `"`
    rather than `.md`, so the baseline left the file out and measured the
    default branch's resident set as smaller than it is.
    """
    root = tmp_path / "repo"
    (root / ".claude" / "rules").mkdir(parents=True)
    (root / ".claude" / "rules" / "café.md").write_text("# A rule\n", encoding="utf-8")
    _git_run(root, "init", "-q")
    _git_run(root, "config", "user.email", "test@example.invalid")
    _git_run(root, "config", "user.name", "Test")
    _git_run(root, "add", "-A")
    _git_run(root, "commit", "-qm", "a rule")
    _git_run(root, "update-ref", "refs/remotes/origin/main", "HEAD")

    baseline = doc_check._resident_baseline(root)

    assert baseline is not None
    assert [row.name for row in baseline[1]] == [".claude/rules/café.md"]


def _raising_docstring_errors(tmp_path: Path, source: str) -> doc_check.Report:
    """Run `check_raising_docstrings` over a package holding one module."""

    package = tmp_path / doc_check.PACKAGE_ROOT
    package.mkdir(parents=True)
    (package / "module.py").write_text(textwrap.dedent(source), encoding="utf-8")
    report = doc_check.Report()
    doc_check.check_raising_docstrings(tmp_path, report)
    return report


def test_a_public_function_that_raises_names_the_failure_in_its_docstring(tmp_path: Path) -> None:
    """A public function or method that raises must say so (`PL-GZPX`).

    A private function, a private class's method and a function nested inside
    another need not, since none of them is public.
    """

    report = _raising_docstring_errors(
        tmp_path,
        '''
        def silent(value):
            """Return the value."""
            if value < 0:
                raise ValueError(value)
            return value


        def stated(value):
            """Return the value.

            Raises:
                ValueError: the value is negative.
            """
            if value < 0:
                raise ValueError(value)
            return value


        def outer(value):
            """Return the value, and reject a negative one."""

            def inner():
                raise ValueError(value)

            return inner


        def _private(value):
            raise ValueError(value)


        class Holder:
            """A public class."""

            def method(self):
                """Do nothing useful."""
                raise RuntimeError("no")

            def _hidden(self):
                raise RuntimeError("no")


        class _Hidden:
            def method(self):
                raise RuntimeError("no")
        ''',
    )

    assert [error.split(" raises,")[0] for error in report.errors] == [
        f"{doc_check.PACKAGE_ROOT}/module.py:2 `silent`",
        f"{doc_check.PACKAGE_ROOT}/module.py:36 `method`",
    ]
    assert report.declined == []


def test_a_public_class_s_special_method_that_raises_names_the_failure(tmp_path: Path) -> None:
    """A constructor that refuses a value must say so, in its own or its class's docstring.

    Most of the simulator's refusals are raised in `__post_init__` or
    `__init__`, which a caller meets by building the class. A blind review
    found that the rule first skipped them as private names, and that
    `PlaybackRate.__post_init__` raised with neither docstring saying so.
    """

    report = _raising_docstring_errors(
        tmp_path,
        '''
        class Silent:
            """A public class."""

            def __post_init__(self):
                raise ValueError("no")


        class StatedOnTheClass:
            """A public class.

            Raises:
                ValueError: always.
            """

            def __post_init__(self):
                raise ValueError("no")


        class StatedOnTheMethod:
            """A public class."""

            def __init__(self):
                """Refuse every value."""
                raise ValueError("no")


        class _Hidden:
            def __init__(self):
                raise ValueError("no")
        ''',
    )

    assert [error.split(" raises,")[0] for error in report.errors] == [
        f"{doc_check.PACKAGE_ROOT}/module.py:5 `__post_init__`"
    ]


def test_a_module_the_interpreter_cannot_parse_is_declined_not_failed(tmp_path: Path) -> None:
    """A file the bare `python3` cannot parse is listed as not checked (`PL-GZPX`)."""

    report = _raising_docstring_errors(tmp_path, "def broken(:\n    pass\n")

    assert report.errors == []
    assert len(report.declined) == 1
    assert "cannot parse this file" in report.declined[0]


def test_a_section_mark_naming_the_wrong_specification_document_is_refused(tmp_path: Path) -> None:
    """A section that moved to `docs/INTERFACE.md` is not cited as `docs/MODEL.md`'s.

    The model document points at the moved section by name, so it holds the
    heading's words, and containment alone passed the stale citation
    (`PL-CTXZ`, found by a blind review pass).
    """
    model = MODEL + '\nThe display rules are in `docs/INTERFACE.md` § "Shown values".\n'
    stale = README + '\nSee `docs/MODEL.md` § "Shown values".\n'
    root = _repo(tmp_path, model=model, readme=stale)
    (root / "docs" / "INTERFACE.md").write_text(
        "# Interface\n\n## Shown values\n\nThe demo value is shown.\n", encoding="utf-8"
    )

    assert [error for error in _errors(root) if "is a section of" in error] == [
        'README.md:6: cites docs/MODEL.md § "Shown values", which is a section of '
        "docs/INTERFACE.md and not of docs/MODEL.md"
    ]

    current = README + '\nSee `docs/INTERFACE.md` § "Shown values".\n'
    (root / "README.md").write_text(current, encoding="utf-8")
    assert [error for error in _errors(root) if "Shown values" in error] == []


#: A document with one section, cited by each form below, and the same document
#: after that section is renamed.
NOTES = "# Notes\n\n## Old title\n\nThe body names the old title words.\n"
RENAMED_NOTES = "# Notes\n\n## New title\n\nThe body names the old title words.\n"


@pytest.mark.parametrize(
    "source",
    [
        '# See `docs/notes.md` § "Old title".\nVALUE = 1\n',
        '#: See `docs/notes.md` § "Old title".\nVALUE = 1\n',
        'VALUE = 1  # `docs/notes.md` § "Old title"\n',
        '"""See `docs/notes.md`\'s § "Old title"."""\n',
        '"""Read `docs/notes.md` for this.\n\n§ "Old title" says why.\n"""\n',
        '# Read docs/notes.md for this.\n# § "Old title" says why.\nVALUE = 1\n',
        '"""See § "Old title"."""\n',
        '"""See `docs/notes.md`, § "Old title"."""\n',
        '# The rest is `docs/notes.md` (§ "Old title").\nVALUE = 1\n',
        '# See `docs/notes.md` § "Old\n# title".\nVALUE = 1\n',
        '#: See `docs/notes.md` § "Old\n#: title".\nVALUE = 1\n',
    ],
    ids=[
        "comment",
        "attribute comment",
        "comment after code",
        "possessive",
        "bare mark after the document",
        "bare mark after a bare path",
        "bare mark naming no document",
        "mark after a comma",
        "mark in parentheses",
        "quotation wrapped across two comment lines",
        "quotation wrapped across two attribute comment lines",
    ],
)
def test_a_section_mark_in_python_is_refused_once_its_heading_is_renamed(
    tmp_path: Path, source: str
) -> None:
    """Each way this repository writes a § citation in Python is held to the cited headings.

    A comment, a possessive and a bare mark were read by nothing, so a section
    move stranded them without a word (`PL-LPCB`). Each passes while the
    heading stands and is refused once it is renamed. A quotation wrapped onto
    a second comment line is read as one (`PL-N321`).
    """
    root = _repo(tmp_path)
    (root / "docs" / "notes.md").write_text(NOTES, encoding="utf-8")
    (root / "tools" / "cites.py").write_text(source, encoding="utf-8")

    assert [error for error in _errors(root) if error.startswith("tools/cites.py")] == []

    (root / "docs" / "notes.md").write_text(RENAMED_NOTES, encoding="utf-8")
    refused = [error for error in _errors(root) if error.startswith("tools/cites.py")]
    assert len(refused) == 1
    assert '"Old title"' in refused[0]


def test_a_section_mark_naming_words_that_are_no_heading_is_refused(tmp_path: Path) -> None:
    """A mark is held to the cited document's headings, not to its words anywhere.

    `ROADMAP.md`'s "v0.6.0 - the layout is the reader's" became "Completed:
    v0.6.0 - the layout is the reader's", which still holds the old words, so a
    containment test passed the stale citation (`PL-Q2DK`, `PL-LPCB`).
    """
    root = _repo(tmp_path)
    (root / "docs" / "notes.md").write_text(NOTES, encoding="utf-8")
    (root / "tools" / "cites.py").write_text(
        '"""See `docs/notes.md` § "the old title words"."""\n', encoding="utf-8"
    )

    assert [error for error in _errors(root) if error.startswith("tools/cites.py")] == [
        'tools/cites.py:1: quotes docs/notes.md § "the old title words", which is no heading '
        "of docs/notes.md"
    ]


def test_a_mark_after_a_document_and_a_comma_is_held_to_its_headings(tmp_path: Path) -> None:
    """In a Markdown document, a mark after a document and a comma names that document's section.

    `QUOTED_SOURCE_RE` takes one connective and `check_citations` left a mark
    after a code-spanned source to it, so nothing read this form (`PL-LPCB`,
    found by a blind review pass).
    """
    readme = README + '\nThe rest is in `docs/notes.md`, § "Old title".\n'
    root = _repo(tmp_path, readme=readme)
    (root / "docs" / "notes.md").write_text(NOTES, encoding="utf-8")
    assert [error for error in _errors(root) if "Old title" in error] == []

    (root / "docs" / "notes.md").write_text(RENAMED_NOTES, encoding="utf-8")
    assert [error for error in _errors(root) if "Old title" in error] == [
        'README.md:6: quotes docs/notes.md § "Old title", which is no heading of docs/notes.md'
    ]


def test_a_bare_mark_names_the_document_its_passage_named_last(tmp_path: Path) -> None:
    """A bare mark after a document that lacks the heading is refused, and told where it is.

    `preferences.py` named `docs/MODEL.md`, and on the next line cited the
    section on the reader's price with a bare mark, after that section had
    moved to `docs/INTERFACE.md` (`PL-10BC`, `PL-LPCB`).
    """
    root = _repo(tmp_path)
    (root / "docs" / "notes.md").write_text(NOTES, encoding="utf-8")
    (root / "tools" / "cites.py").write_text(
        '"""Read `docs/MODEL.md` for this.\n\n§ "Old title" says why.\n"""\n', encoding="utf-8"
    )

    assert [error for error in _errors(root) if error.startswith("tools/cites.py")] == [
        'tools/cites.py:3: cites § "Old title" after naming docs/MODEL.md, which has no such '
        "heading; it is a section of docs/notes.md. A bare mark names the document its passage "
        "named last, so name the document directly before the mark"
    ]


def test_a_section_mark_in_a_code_span_or_an_outside_source_without_it_is_not_read(
    tmp_path: Path,
) -> None:
    """A mark inside a code span is a literal, and an outside source's section carries no mark.

    `check_citations` reads a Markdown document's marks the same way.
    """
    root = _repo(tmp_path)
    (root / "tools" / "cites.py").write_text(
        '"""Write `` `doc.md` § "X" `` to cite a section.\n\n'
        'The hooks page, section "Timeouts", says so.\n"""\n',
        encoding="utf-8",
    )

    assert [error for error in _errors(root) if error.startswith("tools/cites.py")] == []


def test_an_absent_marker_under_a_list_covers_its_first_item(tmp_path: Path) -> None:
    """A marker under a list speaks for every item in it, as a `provenance:` marker does.

    A marker cannot stand inside a list item, so under the list is the only
    place that can tie a path in an earlier item. Read with the block above it
    alone, the marker covered only the last item, and `PL-SG93`'s brief had no
    placement the check accepted (`PL-HXF0`).
    """
    readme = (
        f"{README}\n- This project has no `setup.py`.\n- Its build is declared elsewhere.\n"
        "\n<!-- absent: setup.py -->\n"
    )

    assert _errors(_repo(tmp_path, readme=readme)) == []


def test_a_bound_family_paragraph_whose_code_only_an_unparsable_file_defines_is_declined(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A paragraph naming code only an unparsable file could define is neither passed nor failed.

    The parser cannot say whether the file defines the name, so the check
    declines the paragraph and names the file, rather than reporting the
    family as held to code it never read (`PL-1Y3L`).
    """
    monkeypatch.setattr(doc_check, "BOUND_FAMILIES", (_paragraph_family(),))
    broken = tmp_path / "src" / "anesthesia_sim" / "broken.py"
    broken.parent.mkdir(parents=True)
    broken.write_text("def only_here(:\n    pass\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)

    report = _check_numeric_family(
        tmp_path, "# Overview\n\nThe gauge reads `only_here`.\n", "ready"
    )

    assert report.errors == []
    assert any(
        d.startswith("src/anesthesia_sim/broken.py: the parser refuses it") for d in report.declined
    )
    assert any(
        "names code only a file this Python cannot parse may define" in d for d in report.declined
    )


def _model_reader_errors(tmp_path: Path, body: str) -> list[str]:
    """Errors from the check of `docs/MODEL.md`'s shown text alone, for one document body."""
    path = tmp_path / "repo" / "docs" / "MODEL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    report = doc_check.Report()
    doc_check.check_model_reader_text(tmp_path / "repo", report)
    return report.errors


def test_a_decision_record_in_a_paragraph_for_a_clinician_is_refused(tmp_path: Path) -> None:
    """`PL-RLRG`: `docs/MODEL.md` held 20 decision records for a clinician to read past."""
    errors = _model_reader_errors(
        tmp_path,
        "# Model\n\nThe circuit holds 6 L\n(project owner, 2026-09-04, ratified, over 8 L).\n",
    )

    assert errors == [
        "docs/MODEL.md:4 records a decision, `(project owner, 2026-09-04`, in text written "
        "for a clinician; move the record to the item and keep only the fact here"
    ]


def test_an_item_id_in_a_list_item_or_table_of_the_model_document_is_refused(
    tmp_path: Path,
) -> None:
    """An id in a list item, a table cell or a code span is shown, so each is refused."""
    errors = _model_reader_errors(
        tmp_path,
        "# Model\n\n- The step is one second (`PL-SZ6G`).\n\n"
        "| Value | Why |\n| --- | --- |\n| 6 L | PL-036 |\n",
    )

    assert [error.split(" names the item ")[1].split(",")[0] for error in errors] == [
        "`PL-SZ6G`",
        "`PL-036`",
    ]
    assert errors[0].startswith("docs/MODEL.md:3 ")
    assert errors[1].startswith("docs/MODEL.md:7 ")


def test_an_item_id_or_a_date_the_model_document_does_not_show_is_not_refused(
    tmp_path: Path,
) -> None:
    """A comment is not shown, and a date without the owner's name records no decision."""
    errors = _model_reader_errors(
        tmp_path,
        "# Model\n\nThe tables were measured on 2026-11-22.\n"
        "<!-- PL-RLRG (project owner, 2026-11-10) -->\n\n"
        "The HPL-ABCD pump is not an item.\n",
    )

    assert errors == []


@pytest.mark.parametrize(
    "wrapped",
    [
        "(project\nowner, 2026-09-04, ratified, over 8 L).\n",
        "(project owner,\n2026-09-04, ratified, over 8 L).\n",
    ],
    ids=["after-project", "after-owner"],
)
def test_a_decision_record_split_by_a_line_wrap_is_refused(tmp_path: Path, wrapped: str) -> None:
    """A hard wrap inside the record renders as one space, so the record is still shown.

    Read a line at a time, the check passed both wraps (blind review of #2237).
    The error gives the line on which the record starts.
    """
    errors = _model_reader_errors(tmp_path, f"# Model\n\nThe circuit holds 6 L\n{wrapped}")

    assert len(errors) == 1
    assert errors[0].startswith("docs/MODEL.md:4 records a decision, `(project")


#: A module whose docstring has one section, which `MODULE_SECTION_RE` cites.
SECTIONED_MODULE = '"""What the module does.\n\n## The state vector\n\nSix fractions.\n"""\n'


@pytest.mark.parametrize(
    "citation",
    [
        '# See `core/thing.py` § "The state vector".\nVALUE = 1\n',
        '"""See `core/thing.py`\'s § "The state vector"."""\n',
    ],
    ids=["mark", "possessive"],
)
def test_a_section_mark_after_a_module_is_held_to_its_docstring_headings(
    tmp_path: Path, citation: str
) -> None:
    """A module's docstring is cited by its Markdown headings, so a rename is refused (`PL-MWL0`).

    A mark after a code-spanned Python file was read by nothing, so renaming the
    heading left the citation pointing at nothing without a word.
    """
    root = _repo(tmp_path)
    module = root / "src" / "anesthesia_sim" / "core" / "thing.py"
    module.write_text(SECTIONED_MODULE, encoding="utf-8")
    (root / "tools" / "cites.py").write_text(citation, encoding="utf-8")

    assert [error for error in _errors(root) if error.startswith("tools/cites.py")] == []

    module.write_text(SECTIONED_MODULE.replace("The state vector", "The state"), encoding="utf-8")
    assert [error for error in _errors(root) if error.startswith("tools/cites.py")] == [
        'tools/cites.py:1: quotes core/thing.py § "The state vector", which is no heading of '
        "its module docstring"
    ]


def test_a_mark_after_a_module_that_is_absent_unparsable_or_quoted_as_an_example(
    tmp_path: Path,
) -> None:
    """An absent module is refused, one Python cannot parse is declined, and an example is not read.

    The example is a citation written out inside a code span, as a brief
    describing the form writes one.
    """
    root = _repo(tmp_path)
    (root / "src" / "anesthesia_sim" / "core" / "thing.py").write_text("def (:\n", encoding="utf-8")
    (root / "tools" / "cites.py").write_text(
        '# See `core/thing.py` § "The state vector".\n'
        '# See `core/absent.py` § "The state vector".\n'
        '# Write `` `core/absent.py` § "Any heading" `` to cite one.\n'
        "VALUE = 1\n",
        encoding="utf-8",
    )

    report = doc_check.analyze(root)

    assert [error for error in report.errors if error.startswith("tools/cites.py")] == [
        "tools/cites.py:2: quotes core/absent.py, which does not exist"
    ]
    assert [line for line in report.declined if line.startswith("tools/cites.py")] == [
        'tools/cites.py:1: cites core/thing.py § "The state vector", but Python cannot parse '
        "core/thing.py (invalid syntax, line 1), so its docstring's headings were not read"
    ]


@pytest.mark.parametrize(
    "citation",
    [
        'Gate 1 places `PL-T3ST` under § "{title}".',
        'The decision (`PL-T3ST`, § "{title}") holds.',
        'It stops at the cap (`SimulationView._halt`, § "{title}").',
        'The check keeps numpy out (`core/thing.py` (§ "{title}")).',
    ],
    ids=[
        "item, then under",
        "item, then a comma",
        "symbol, then a comma",
        "module, then a parenthesis",
    ],
)
def test_a_mark_after_a_connective_that_claims_nothing_names_a_section_of_its_document(
    tmp_path: Path, citation: str
) -> None:
    """After an item, a module or any other code span and a connective, the mark is the text's own.

    Every such mark in the tree on 2026-11-27 named a section of the document
    around it, as `ROADMAP.md`'s `` `PL-B9PY` under § "Cleared by v0.5.0
    itself" `` does. While any code span before the mark handed it on to a
    reader of that source, none of them was read (`PL-MWL0`).
    """
    readme = f"# Demo\n\n## Known limitations\n\n{citation.format(title='Known limitations')}\n"
    root = _repo(tmp_path, readme=readme)

    assert [error for error in _errors(root) if error.startswith("README.md")] == []

    stale = f"# Demo\n\n## Known limitations\n\n{citation.format(title='Unknown limits')}\n"
    root = _repo(tmp_path / "stale", readme=stale)
    assert [error for error in _errors(root) if error.startswith("README.md")] == [
        'README.md:5: cites section "Unknown limits", which no documentation file has (§ names a '
        "section of these documents; write an outside source's section without the mark)"
    ]


# --- scoping records ----------------------------------------------------------
#
# The owner chooses a milestone's direction in their own words, and v0.8.0's
# section was written from a reply that only commented on one candidate. The
# `scope-milestone` skill keeps the owner's answers in a record, and
# `check_scoping_records` refuses an unshipped scoped section that no complete
# record backs. The form comes from the skill's own file, so these tests copy it.

SCOPED_SECTION = """## v0.3.0 - the foundation

### Goal

To be a foundation.

### Required scope

- Something.

### Definition of done

- Everything above is done.

### Explicitly out of scope for v0.3.0

- Nothing else.

"""

SCOPED_ROADMAP = VERSIONED_ROADMAP.replace(
    "## Planned milestones", SCOPED_SECTION + "## Planned milestones"
)
#: The real form, as the skill has a session copy it.
SCOPING_FORM = (Path(__file__).resolve().parents[2] / doc_check.SCOPING_RECORD).read_text(
    encoding="utf-8"
)


def _filled_record(version: str, *, recorded_as: str = "(project owner, 2026-12-11)") -> str:
    """The form with every field filled, for `version`, and its direction recorded as given."""
    lines = []
    for line in SCOPING_FORM.splitlines():
        if line.startswith("- Milestone:"):
            line = f"- Milestone: {version}"
        elif line.startswith("- Recorded as: (project owner, YYYY-MM-DD)"):
            line = f"- Recorded as: {recorded_as}"
        elif line.startswith("- ") and line[2:3].isupper():
            for placeholder in doc_check._placeholders(line):
                line = line.replace(placeholder, "filled")
        lines.append(line)
    return "\n".join(lines) + "\n"


def _scoping_repo(tmp_path: Path, roadmap: str = SCOPED_ROADMAP) -> Path:
    """A versioned repository at v0.2.5 that holds the record's form."""
    root = _versioned(tmp_path, roadmap=roadmap)
    form = root / doc_check.SCOPING_RECORD
    form.parent.mkdir(parents=True, exist_ok=True)
    form.write_text(SCOPING_FORM, encoding="utf-8")
    return root


def _scoping_item(root: Path, identifier: str, record: str) -> None:
    """Write a scoping item whose brief holds `record`."""
    store = root / "docs" / "items"
    store.mkdir(parents=True, exist_ok=True)
    (store / f"{identifier}-scope.md").write_text(
        "---\n"
        f"id: {identifier}\n"
        "title: Scope v0.3.0 in ROADMAP.md and file its build items\n"
        "priority: P2\n"
        "effort: M\n"
        "status: ready\n"
        "classes: planning\n"
        "added: 2026-12-11\n"
        "---\n\n"
        "**Problem.** Scope it.\n\n" + record,
        encoding="utf-8",
    )


def _scoping_report(root: Path) -> doc_check.Report:
    report = doc_check.Report()
    doc_check.check_scoping_records(root, report)
    return report


def test_the_repository_form_has_one_key_and_a_fixed_form_for_the_direction() -> None:
    """The check depends on the form's shape, so an edit that breaks it fails here."""
    form = doc_check._scoping_form(Path(__file__).resolve().parents[2])

    assert form is not None
    assert form.key == "Milestone"
    direction = dict(form.sections["1. Direction"])
    assert direction["Recorded as"] == "(project owner, YYYY-MM-DD)"


def test_a_scoped_section_backed_by_a_complete_record_passes(tmp_path: Path) -> None:
    root = _scoping_repo(tmp_path)
    _scoping_item(root, "PL-SC0P", _filled_record("v0.3.0"))

    report = _scoping_report(root)

    assert report.errors == []
    assert report.declined == []


def test_a_scoped_section_with_no_record_fails(tmp_path: Path) -> None:
    """The v0.8.0 failure: four headings, and nothing that shows the owner chose."""
    root = _scoping_repo(tmp_path)
    _scoping_item(root, "PL-0THR", _filled_record("v0.4.0"))

    errors = _scoping_report(root).errors

    assert len(errors) == 1
    assert "v0.3.0's section is written" in errors[0]
    assert '"- Milestone: v0.3.0"' in errors[0]
    assert "scope-milestone skill" in errors[0]


def test_a_record_with_a_field_left_as_the_form_fails_and_names_the_field(tmp_path: Path) -> None:
    root = _scoping_repo(tmp_path)
    record = _filled_record("v0.3.0").replace(
        '- Reply: "filled"\n- When and where: filled, filled\n- Recorded as: (project owner, 2026',
        '- Reply: "<the owner\'s words that choose, exactly>"\n'
        "- When and where: filled, filled\n- Recorded as: (project owner, 2026",
    )
    _scoping_item(root, "PL-SC0P", record)

    errors = _scoping_report(root).errors

    assert len(errors) == 1
    assert "in PL-SC0P is not complete" in errors[0]
    assert '§ "1. Direction" still has the form\'s placeholder in "Reply"' in errors[0]


def test_a_record_with_an_empty_field_fails(tmp_path: Path) -> None:
    root = _scoping_repo(tmp_path)
    record = _filled_record("v0.3.0").replace("- Shown: filled, filled", '- Shown: ""')
    _scoping_item(root, "PL-SC0P", record)

    errors = _scoping_report(root).errors

    assert len(errors) == 1
    assert '§ "Read-back" leaves "Shown" empty' in errors[0]


def test_a_record_missing_a_section_fails(tmp_path: Path) -> None:
    root = _scoping_repo(tmp_path)
    record = _filled_record("v0.3.0").split("### Read-back")[0]
    _scoping_item(root, "PL-SC0P", record)

    errors = _scoping_report(root).errors

    assert len(errors) == 1
    assert '§ "Read-back" is missing' in errors[0]


def test_a_direction_recorded_as_ratified_fails(tmp_path: Path) -> None:
    """The owner's direction is their own choice, never approval of a recommendation."""
    root = _scoping_repo(tmp_path)
    record = _filled_record("v0.3.0", recorded_as="(project owner, 2026-12-11, ratified)")
    _scoping_item(root, "PL-SC0P", record)

    errors = _scoping_report(root).errors

    assert len(errors) == 1
    expected = "'(project owner, 2026-12-11, ratified)', not as '(project owner, YYYY-MM-DD)'"
    assert expected in errors[0]


@pytest.mark.parametrize("written", ["(project owner, 2026-13-40)", "(project owner, 20261211)"])
def test_a_direction_with_no_calendar_date_fails(tmp_path: Path, written: str) -> None:
    root = _scoping_repo(tmp_path)
    _scoping_item(root, "PL-SC0P", _filled_record("v0.3.0", recorded_as=written))

    assert len(_scoping_report(root).errors) == 1


def test_one_complete_record_is_enough_beside_an_incomplete_one(tmp_path: Path) -> None:
    """A re-scope leaves the first scoping's record in place, and either may be the full one."""
    root = _scoping_repo(tmp_path)
    _scoping_item(root, "PL-DDDD", _filled_record("v0.3.0").split("### Read-back")[0])
    _scoping_item(root, "PL-BBBB", _filled_record("v0.3.0"))

    assert _scoping_report(root).errors == []


def test_a_shipped_milestone_needs_no_record(tmp_path: Path) -> None:
    """Sections for v0.2.5 and earlier are history, written before the record existed."""
    shipped = SCOPED_SECTION.replace("v0.3.0", "v0.2.4")
    root = _scoping_repo(
        tmp_path,
        VERSIONED_ROADMAP.replace("## Planned milestones", shipped + "## Planned milestones"),
    )

    assert _scoping_report(root).errors == []


def test_an_exempt_milestone_needs_no_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(doc_check, "SCOPED_WITHOUT_A_RECORD", {(0, 3, 0): "written before"})
    root = _scoping_repo(tmp_path)

    assert _scoping_report(root).errors == []


def test_an_exempt_milestone_that_gains_a_complete_record_must_leave_the_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The list only shrinks: a re-scoped milestone comes off it."""
    monkeypatch.setattr(doc_check, "SCOPED_WITHOUT_A_RECORD", {(0, 3, 0): "written before"})
    root = _scoping_repo(tmp_path)
    _scoping_item(root, "PL-SC0P", _filled_record("v0.3.0"))

    errors = _scoping_report(root).errors

    assert len(errors) == 1
    assert "PL-SC0P now holds a complete record" in errors[0]
    assert "remove v0.3.0 from SCOPED_WITHOUT_A_RECORD" in errors[0]


def test_an_exempt_milestone_that_has_shipped_must_leave_the_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(doc_check, "SCOPED_WITHOUT_A_RECORD", {(0, 2, 4): "written before"})
    root = _scoping_repo(tmp_path)
    _scoping_item(root, "PL-SC0P", _filled_record("v0.3.0"))

    errors = _scoping_report(root).errors

    assert errors == [
        "tools/doc_check.py: v0.2.4 has shipped, so its entry in SCOPED_WITHOUT_A_RECORD does "
        "nothing; remove it"
    ]


def test_a_missing_form_is_declined_rather_than_passed(tmp_path: Path) -> None:
    root = _versioned(tmp_path, roadmap=SCOPED_ROADMAP)

    report = _scoping_report(root)

    assert report.errors == []
    assert len(report.declined) == 1
    assert doc_check.SCOPING_RECORD in report.declined[0]


def test_a_quoted_entry_is_not_a_field() -> None:
    """The entries under "Other replies" open with a quote, so the form asks nothing of them."""
    assert doc_check._record_field('- "Sounds good", 2026-12-11 21:40Z, thread: asked') is None
    assert doc_check._record_field('- Reply: "Go with nitrous."') == ("Reply", '"Go with nitrous."')
    assert doc_check._record_field("- no colon here") is None
