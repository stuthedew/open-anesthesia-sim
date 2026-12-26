"""The examples in docket's README must work as they are written.

The README shows a few commands and settings. `docket --help` and `Config` are
the whole lists, so nothing here asks the README to be complete (`PL-T8J8`).
"""

from __future__ import annotations

import shlex
from pathlib import Path

from docket.cli import build_parser
from docket.config import CONFIG_NAME, Config, load
from docket.fences import blocks
from docket.lines import split_lines

README = Path(__file__).resolve().parents[1] / "README.md"


def _examples(language: str) -> list[list[str]]:
    """Return the lines of each fenced block that the README marks as `language`."""
    text = README.read_text(encoding="utf-8")
    lines = split_lines(text)
    return [
        lines[block.body.start : block.body.stop]
        for block in blocks(text)
        if lines[block.start].removeprefix("```") == language
    ]


def test_every_command_the_readme_shows_is_one_the_parser_accepts() -> None:
    commands = [
        words[1:]
        for example in _examples("bash")
        for line in example
        if (words := shlex.split(line, comments=True))[:1] == ["docket"]
    ]

    assert commands
    for command in commands:
        build_parser().parse_args(command)


def test_every_setting_the_readme_shows_is_one_docket_reads(tmp_path: Path) -> None:
    examples = [example for example in _examples("toml") if example[:1] == ["[docket]"]]

    assert examples
    for example in examples:
        (tmp_path / CONFIG_NAME).write_text("\n".join(example), encoding="utf-8")
        assert load(tmp_path) != Config()
