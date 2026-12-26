"""`tools/package_map_check.py` must draw each map from the files, and refuse one that differs.

The direction that matters most is the false green: a map that no longer says
what its files say, passed in CI (`PL-RNPK`).
"""

from __future__ import annotations

from pathlib import Path

import package_map_check
import pytest
from package_map_check import MAPS, main, package_map

PACKAGE = MAPS["docs/ARCHITECTURE.md"]

#: Each file of the fixture tree, with what it holds.
FILES = {
    f"{PACKAGE}/__init__.py": '"""The package."""\n',
    f"{PACKAGE}/core/__init__.py": '"""The model."""\n',
    f"{PACKAGE}/core/thing.py": '#!/bin/sh\n# A comment.\n\n"""One thing.\n\nMore."""\n',
    f"{PACKAGE}/data/__init__.py": '"""The data."""\n',
    f"{PACKAGE}/data/demo.json": "{}\n",
    f"{PACKAGE}/main.py": '"""The entry point."""\n',
    "tools/check.py": 'r"""Check \\d things."""\n',
    "tools/ruff.toml": "# Settings for ruff.\n#\n# More.\nline-length = 100\n",
}

PACKAGE_MAP = [
    f"{PACKAGE}/",
    "├── core/  # The model.",
    "│   └── thing.py  # One thing.",
    "├── data/  # The data.",
    "│   └── demo.json",
    "└── main.py  # The entry point.",
]


def _document(directory: str) -> str:
    return f"# Map\n\n```text\n{directory}/\n```\n\nAfter.\n"


def _tree(root: Path, **changed: str) -> Path:
    files = FILES | {document: _document(directory) for document, directory in MAPS.items()}
    for name, text in (files | changed).items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return root


def _refusal(root: Path, capsys: pytest.CaptureFixture[str], *arguments: str) -> str:
    assert main(["--root", str(root), *arguments]) == 1
    return capsys.readouterr().err


def test_a_map_gives_each_file_and_directory_its_own_summary(tmp_path: Path) -> None:
    assert package_map(_tree(tmp_path), PACKAGE) == PACKAGE_MAP


def test_write_fills_the_maps_and_leaves_the_text_around_them(tmp_path: Path) -> None:
    root = _tree(tmp_path)

    assert main(["--root", str(root), "--write"]) == 0

    held = (root / "docs/ARCHITECTURE.md").read_text(encoding="utf-8")
    assert held == "# Map\n\n```text\n" + "\n".join(PACKAGE_MAP) + "\n```\n\nAfter.\n"
    assert "└── ruff.toml  # Settings for ruff." in (root / "docs/apparatus.md").read_text(
        encoding="utf-8"
    )
    assert main(["--root", str(root)]) == 0


@pytest.mark.parametrize(
    ("name", "text", "line"),
    [
        (f"{PACKAGE}/new.py", '"""A new module."""\n', "+└── new.py  # A new module."),
        (f"{PACKAGE}/main.py", '"""Something else."""\n', "+└── main.py  # Something else."),
        (f"{PACKAGE}/main.py", None, "-└── main.py  # The entry point."),
    ],
    ids=["added", "redescribed", "deleted"],
)
def test_a_map_that_differs_from_the_files_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, text: str | None, line: str
) -> None:
    root = _tree(tmp_path)
    assert main(["--root", str(root), "--write"]) == 0
    if text is None:
        (root / name).unlink()
    else:
        (root / name).write_text(text, encoding="utf-8")

    refusal = _refusal(root, capsys)

    assert "docs/ARCHITECTURE.md: the map" in refusal
    assert "docs/apparatus.md" not in refusal
    assert "package_map_check.py --write" in refusal
    assert line in refusal


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("import sys\n", "open it with one line"),
        ("", "open it with one line"),
        ('"""\n"""\n', "open it with one line"),
        ('"""One thing,\nand another."""\n', "longer than one line"),
        ('"""Never closed.\n', "cannot be read"),
    ],
    ids=["code-first", "empty", "blank-docstring", "two-lines", "unreadable"],
)
def test_a_module_that_does_not_describe_itself_in_one_line_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], text: str, why: str
) -> None:
    root = _tree(tmp_path, **{f"{PACKAGE}/main.py": text})

    refusal = _refusal(root, capsys, "--write")

    assert f"{PACKAGE}/main.py: " in refusal
    assert why in refusal


@pytest.mark.parametrize(
    "document",
    ["# Map\n\nNo tree.\n", _document(PACKAGE) * 2, "```text\n```\n"],
    ids=["none", "two", "empty-fence"],
)
def test_a_document_without_exactly_one_map_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], document: str
) -> None:
    root = _tree(tmp_path, **{"docs/ARCHITECTURE.md": document})

    assert "needs exactly one" in _refusal(root, capsys, "--write")
    assert (root / "docs/ARCHITECTURE.md").read_text(encoding="utf-8") == document


def test_a_directory_that_does_not_describe_itself_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path, **{"tools/harness/run.py": '"""Run it."""\n'})

    assert "tools/harness/__init__.py: cannot be read" in _refusal(root, capsys, "--write")


def test_a_checkout_git_cannot_list_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path)
    (root / ".git").mkdir()

    assert "`git ls-files` did not answer" in _refusal(root, capsys, "--write")


def test_a_missing_document_and_an_empty_directory_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _tree(tmp_path)
    (root / "docs/apparatus.md").unlink()
    for name in FILES:
        if name.startswith(PACKAGE):
            (root / name).unlink()

    refusal = _refusal(root, capsys)

    assert f"{PACKAGE}/ holds no tracked file" in refusal
    assert "docs/apparatus.md: the map of tools/ cannot be built or found" in refusal


def test_a_module_newer_than_the_running_python_is_still_described(tmp_path: Path) -> None:
    """The floor's interpreter cannot parse the simulator's newest syntax, and need not."""
    module = tmp_path / "newer.py"
    module.write_text('"""Newer."""\n\nthis is no syntax at all\n', encoding="utf-8")

    assert package_map_check.docstring(module) == "Newer."
