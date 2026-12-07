"""What `tools/us_spelling_check.py` reports, and what it leaves alone.

The check reads prose only. A British form in a docstring, a comment or a
specification document is reported. An identifier, a path, a code span, a
string literal and a recorded quotation of a source keep their spelling.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import us_spelling_check


def _repo(tmp_path: Path, files: dict[str, str]) -> Path:
    for path, text in files.items():
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    return tmp_path


def test_a_british_form_in_a_docstring_is_reported_at_its_line(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {"src/anesthesia_sim/app/panel.py": '"""A panel.\n\nIt draws a Colour per trace.\n"""\n'},
    )
    assert us_spelling_check.sites(root, []) == [
        'src/anesthesia_sim/app/panel.py:3: "Colour" is British spelling; write "Color"'
    ]


def test_a_british_form_in_a_run_of_comment_is_reported_at_its_line(tmp_path: Path) -> None:
    source = "x = 1\n# The amount is\n# in litres of vapour.\n"
    root = _repo(tmp_path, {"tests/unit/test_amount.py": source})
    assert us_spelling_check.sites(root, []) == [
        'tests/unit/test_amount.py:3: "litres" is British spelling; write "liters"',
        'tests/unit/test_amount.py:3: "vapour" is British spelling; write "vapor"',
    ]


def test_a_stem_covers_each_word_built_on_it(tmp_path: Path) -> None:
    """`PL-FPGG` found `agent-coloured` and `colour-vision` that a word list left."""
    root = _repo(
        tmp_path, {"tests/unit/test_x.py": "# An agent-coloured, colour-vision surface.\n"}
    )
    found = us_spelling_check.sites(root, [])
    assert [site.split(": ", 1)[1] for site in found] == [
        '"coloured" is British spelling; write "colored"',
        '"colour" is British spelling; write "color"',
    ]


def test_identifiers_paths_code_spans_and_literals_keep_their_spelling(tmp_path: Path) -> None:
    source = (
        '"""Read `colour_of` and test_published_vapour_to_liquid.py, and the\n'
        "behaviour/ folder, and LITRES_PER_CUBIC_METRE.\n"
        '"""\n'
        'UNIT = "litres of vapour"\n'
    )
    root = _repo(tmp_path, {"src/anesthesia_sim/app/units.py": source})
    assert us_spelling_check.sites(root, []) == []


def test_a_code_span_across_a_line_break_hides_only_its_own_words(tmp_path: Path) -> None:
    """`PL-FPGG` found `behaviour` after a code span that a line break splits."""
    source = '"""The test `test_sums_each_row_with_the_\ncompensation` pins that behaviour."""\n'
    root = _repo(tmp_path, {"src/anesthesia_sim/core/sums.py": source})
    assert us_spelling_check.sites(root, []) == [
        'src/anesthesia_sim/core/sums.py:2: "behaviour" is British spelling; write "behavior"'
    ]


def test_a_recorded_quotation_passes_only_in_its_own_file(tmp_path: Path) -> None:
    quoted = (
        "# Lerou and Booij, Model-based administration of\n"
        "# inhalation anaesthesia, Br J Anaesth 2001.\n"
    )
    root = _repo(
        tmp_path,
        {
            "tests/reference/test_parameter_recovery.py": quoted,
            "tests/reference/test_other.py": quoted,
        },
    )
    assert us_spelling_check.sites(root, []) == [
        'tests/reference/test_other.py:2: "anaesthesia" is British spelling; write "anesthesia"'
    ]


def test_a_document_is_read_outside_its_fenced_code(tmp_path: Path) -> None:
    text = "# Model\n\nThe preview is labelled.\n\n```text\nlabelled\n```\n"
    root = _repo(tmp_path, {"docs/INTERFACE.md": text})
    assert us_spelling_check.sites(root, []) == [
        'docs/INTERFACE.md:3: "labelled" is British spelling; write "labeled"'
    ]


def test_a_file_that_will_not_parse_is_declined_and_not_passed(tmp_path: Path) -> None:
    root = _repo(tmp_path, {"tests/unit/test_broken.py": "def broken(:\n    # colour\n"})
    declined: list[str] = []
    assert us_spelling_check.sites(root, declined) == []
    assert [line.split(":", 1)[0] for line in declined] == ["tests/unit/test_broken.py"]


@pytest.mark.parametrize(
    ("word", "us"),
    [
        ("colour", "color"),
        ("Colours", "Colors"),
        ("GREY", "GRAY"),
        ("Modelled", "Modeled"),
        ("color", None),
    ],
)
def test_the_us_form_keeps_the_case_it_was_written_in(word: str, us: str | None) -> None:
    assert us_spelling_check.us_spelling(word) == us


def test_main_exits_1_on_a_british_form(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    british = _repo(tmp_path / "british", {"tests/unit/test_x.py": "# grey\n"})
    clean = _repo(tmp_path / "clean", {"tests/unit/test_x.py": "# gray\n"})
    assert us_spelling_check.main([str(british)]) == 1
    assert "QUOTATIONS" in capsys.readouterr().out
    assert us_spelling_check.main([str(clean)]) == 0
