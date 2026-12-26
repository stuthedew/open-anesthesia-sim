#!/usr/bin/env python3
"""Write the package maps from each file's own summary line, or refuse a map that differs.

`docs/ARCHITECTURE.md` maps the simulator's package and `docs/apparatus.md`
maps `tools/`. Each map is a drawn tree inside a fenced block, with one line
for each tracked file and directory. This tool builds the whole block from the
tree, so nobody edits a map by hand:

- A Python file is described by the first line of its docstring, and a
  directory by the first line of its `__init__.py`'s docstring. PEP 257 calls
  that line the summary.
- A TOML file is described by the first line of its opening comment.
- Any other file, such as a JSON data file, is listed by its name alone.

`make check` runs this tool with `--write`, which rewrites each map. CI runs it
without `--write` and refuses a map that differs from what the tree gives. So a
new module needs a docstring and no second edit.

**Why the text is not written by hand.** Until `PL-RNPK` a check compared only
the file names in each map with the tree, and never read the descriptions
beside them. They grew to 64,000 characters, nearly all of it a copy of the
docstrings. When they were compared with the code on 2026-12-26, about 25
statements in them were false or imprecise.

**A summary must be one line**, with a blank line or the end of the docstring
after it, so that the maps stay short. A Python file with no docstring, or
whose first paragraph runs on, is refused by name, and so is a directory with
no `__init__.py`.

Standard library only and floor-parseable, like every tool under `tools/`. It
reads each docstring with the tokenizer rather than the parser, because the
bare `python3` can be older than the simulator's syntax and still read its
tokens (`docket.python`).
"""

from __future__ import annotations

import argparse
import ast
import difflib
import inspect
import sys
import tokenize
from collections.abc import Iterator, Mapping
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "subprojects" / "docket" / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from docket.fences import Block, blocks  # noqa: E402
from docket.lines import split_lines  # noqa: E402
from docket.vcs import Unlisted, tracked_files  # noqa: E402

from product_paths import PACKAGE_DIR  # noqa: E402

#: Each document that holds a map, and the directory its map draws.
MAPS: Mapping[str, str] = {"docs/ARCHITECTURE.md": PACKAGE_DIR, "docs/apparatus.md": "tools"}

#: The file whose docstring describes its directory. It has no line of its own.
DIRECTORY_SUMMARY = "__init__.py"

#: The token types that can come before a module's docstring.
_BEFORE_DOCSTRING = (tokenize.ENCODING, tokenize.COMMENT, tokenize.NL)


class Unmappable(Exception):
    """A map cannot be built or found, for the reason the message gives."""


def docstring(path: Path) -> str:
    """Return a Python file's module docstring, or an empty string where it has none."""
    with path.open("rb") as source:
        for token in tokenize.tokenize(source.readline):
            if token.type == tokenize.STRING:
                value = ast.literal_eval(token.string)
                return inspect.cleandoc(value) if isinstance(value, str) else ""
            if token.type not in _BEFORE_DOCSTRING:
                break
    return ""


def opening_comment(path: Path) -> str:
    """Return the comment lines that open a TOML file, without their `#` marks."""
    found: list[str] = []
    for line in split_lines(path.read_text(encoding="utf-8")):
        if not line.startswith("#"):
            break
        found.append(line[1:].strip())
    return "\n".join(found)


def summary(root: Path, name: str) -> str:
    """Return the one line that describes the tracked file `name`.

    An empty string means that this kind of file holds no description. Raises
    `Unmappable` where a file that should describe itself cannot be read, or
    does not do so in one line. A directory's `__init__.py` is one of them.
    """
    readers = {".py": docstring, ".toml": opening_comment}
    reader = readers.get(PurePosixPath(name).suffix)
    if reader is None:
        return ""
    try:
        first, _, rest = reader(root / name).partition("\n")
    except (OSError, SyntaxError, ValueError, tokenize.TokenError) as error:
        raise Unmappable(f"{name}: cannot be read ({error})") from None
    if not first:
        raise Unmappable(f"{name}: open it with one line that says what the file is for")
    if rest.partition("\n")[0]:
        raise Unmappable(
            f"{name}: its opening paragraph is longer than one line. Open it with one line "
            "that says what the file is for, then a blank line"
        )
    return first


def _drawn(root: Path, directory: str, names: list[str], indent: str = "") -> Iterator[str]:
    """Yield the tree's line for each entry of `directory`, in name order."""
    paths = [PurePosixPath(name).relative_to(directory) for name in names]
    entries = sorted({path.parts[0] for path in paths} - {DIRECTORY_SUMMARY})
    for entry in entries:
        last = entry == entries[-1]
        full = f"{directory}/{entry}"
        held = [name for name in names if name.startswith(f"{full}/")]
        text = summary(root, f"{full}/{DIRECTORY_SUMMARY}" if held else full)
        branch = "└── " if last else "├── "
        yield f"{indent}{branch}{entry}{'/' if held else ''}{f'  # {text}' if text else ''}"
        yield from _drawn(root, full, held, indent + ("    " if last else "│   "))


def package_map(root: Path, directory: str) -> list[str]:
    """Return the lines of the map that draws `directory`.

    Raises `Unmappable` where the directory holds no tracked file, or a file
    in it does not describe itself.
    """
    names = [name for name in tracked_files(root) if name.startswith(f"{directory}/")]
    if not names:
        raise Unmappable(f"{directory}/ holds no tracked file")
    return [f"{directory}/", *_drawn(root, directory, names)]


def _held_map(text: str, directory: str) -> Block:
    """Return the fenced block of `text` that draws `directory`, which its first line names.

    Raises `Unmappable` unless there is exactly one.
    """
    lines = split_lines(text)
    root_line = [f"{directory}/"]
    held = [block for block in blocks(text) if lines[block.start + 1 :][:1] == root_line]
    if len(held) != 1:
        raise Unmappable(
            f"it holds {len(held)} fenced blocks whose first line is `{directory}/`, and the map "
            "needs exactly one to be written in"
        )
    return held[0]


def check_map(root: Path, document: str, directory: str, *, write: bool) -> str | None:
    """Compare one document's map with the tree, and return the problem if there is one.

    With `write`, a map that differs is rewritten, which leaves no problem.
    """
    path = root / document
    try:
        text = path.read_text(encoding="utf-8")
        body = _held_map(text, directory).body
        expected = package_map(root, directory)
    except (OSError, UnicodeDecodeError, Unlisted, Unmappable) as error:
        return f"{document}: the map of {directory}/ cannot be built or found. {error}"
    lines = split_lines(text)
    held = lines[body.start : body.stop]
    if held == expected:
        return None
    if write:
        written = [*lines[: body.start], *expected, *lines[body.stop :]]
        path.write_text("\n".join(written) + "\n", encoding="utf-8")
        print(f"package-map: rewrote the map of {directory}/ in {document}")
        return None
    differing = list(difflib.unified_diff(held, expected, "map", "files", lineterm="", n=0))
    return (
        f"{document}: the map of {directory}/ is not the one its files give. Run "
        "`python3 tools/package_map_check.py --write`, which `make check` runs, and commit the "
        "result.\n" + "\n".join(f"  {line}" for line in differing)
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="repository to check")
    parser.add_argument("--write", action="store_true", help="rewrite a map that differs")
    args = parser.parse_args(argv)

    problems = [
        problem
        for document, directory in MAPS.items()
        if (problem := check_map(args.root, document, directory, write=args.write)) is not None
    ]
    for problem in problems:
        print(f"package-map: {problem}", file=sys.stderr)
    if not problems:
        print(f"package-map: {len(MAPS)} maps match the files they draw")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
