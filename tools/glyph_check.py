#!/usr/bin/env python3
"""Refuse a character the client cannot draw from any string that reaches a reader.

`PL-8XPQ` is what this exists for. `→` (U+2192) had no glyph in the Flutter
client this interface rendered in before its Qt port, and drew as a
replacement box in the control-change list on 2026-09-04. The character that failed was the arrow in
`5.60% -> 0.95%` - the direction of a setting change, which is the one thing
that line exists to state.

**Nothing in the repository could have caught it.** Every string assertion here
compares text the same font-less Python process produced, so the whole test
suite is blind to whether the client can draw what it is given. The failure is
silent, it survives a green suite, and the next non-ASCII character somebody
reaches for hits it again. `CLAUDE.md` treats presentation correctness as part
of the safety standard: a displayed value whose meaning arrives as a missing
character is a presentation failure whatever the number beside it says.

**The rule is default-deny, and that is the whole design.** Every non-ASCII
character in a string that can reach a reader must appear in `CONFIRMED` below.
ASCII is allowed unconditionally - the client draws it, and `%` among the
characters `PL-8XPQ` lists confirmed is ASCII and needs no entry. Adding a
character to `CONFIRMED` is a deliberate act that says *I rendered this and saw
it*, and the entry records the evidence.

**What this must never decide** is whether an unlisted character would in fact
render. That needs a real client, and a tool guessing at it would be worse than
none, because its output would look authoritative and would not be. An
unlisted character is refused, never approved; the remedy is always to render
it, look at it, and write down what was seen. `tools/contrast_check.py` and
`tools/agent_identity_check.py` draw the same line for the same reason.

**Per character, never per Unicode block.** A block is the tempting shortcut
and it defeats the point: Latin-1 Supplement admits `¤`, `þ` and `ð` alongside
the `·`, `±` and `×` this interface has actually shown, and no one has rendered
any of them. A block set would admit thousands of characters on the evidence of
three.

**Three trees, because a displayed string comes from all three.** `app/` is
where `PL-8XPQ` expected the check to look, and it is not the whole set.
`core/` raises the text the view prints verbatim - `app/run_view.py`'s
`_apply_setting` reports a refused `SimulationConfigurationError` as
`Setting refused — {error}`, and its `_halt_run` passes `str(error)` into the
halted-run banner - so a validation message is a displayed string with one more
step in front of it. `data/` holds `display_name`, which reaches the readouts
through `AgentParameters`, and is the one place an edit lands without touching
Python. Measured 2026-09-14: `core/` and `data/` hold no non-ASCII character
that this check would refuse today, so covering them costs nothing now and
closes the two routes by which one could arrive unseen.

**Documentation is excluded, and the test is structural rather than a guess.**
A string that is a bare expression statement is documentation - a module,
class, function or attribute docstring - and never reaches a reader. Nothing
else is excluded. That one rule is what keeps `§`, which appears only in
attribute docstrings in `app/controller.py` and in two `core/` modules, out of
a list that is supposed to mean *this was rendered and seen*. Comments never
enter, `ast` not carrying them.

**A translation-table key is not displayed either.** `str.maketrans` maps the
characters it is given to replacements, so its keys are what a normaliser
removes from text, never what it shows. A key of the dict literal passed to
`maketrans`, and the from and delete strings of its two- and three-argument
forms, are skipped; every replacement is still read (PL-5XKP). Without that,
the fix for an undrawable character was refused for naming it.

**A character built at run time is not seen.** This reads literals, so
`chr(0x2192)`, inside an f-string or out of one, and any other value computed
or interpolated, passes unread. The gap is known and accepted: following such a
value to the screen is dataflow, which a walk over the syntax tree cannot do
(PL-5XKP).

**No rot guard, unlike `KNOWN_SHORTFALLS` in `tools/contrast_check.py`,** and
the asymmetry is deliberate. A listed shortfall that starts passing is an
error there because the entry is an excuse and the excuse has expired. An entry
here is not an excuse but a record of something somebody rendered and looked
at, and that stays true after the last use of the character is deleted.
Dropping the entry would throw the observation away and make the next person
repeat it.

Standard library only, like every tool here. It parses `src/` with `ast`, so it
is invoked through `uv run python` rather than at the bare-`python3` floor, for
the reason `tests/unit/test_tools_portability.py` states: `ast.parse`'s
`feature_version` only ever narrows the syntax accepted, and `src/` targets
3.14 (`PL-L17Q`, `PL-FZ6T`).
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
import unicodedata
from collections.abc import Iterator
from pathlib import Path

from product_paths import APP_DIR, CORE_DIR, DATA_DIR
from workflow_paths_check import tracked_under

# isort: split
# After `workflow_paths_check`, whose import puts docket on the path.
from docket.python import docstrings

ROOT = Path(__file__).resolve().parent.parent

#: The Python trees whose string literals can reach a reader. `app/` draws
#: them; `core/` raises the text the view prints verbatim.
PYTHON_TREES = (Path(APP_DIR), Path(CORE_DIR))

#: The data tree, read as JSON rather than parsed: `display_name` reaches the
#: readouts, and an edit here touches no Python.
DATA_TREE = Path(DATA_DIR)

#: Every non-ASCII character confirmed to render in the client, by code point,
#: with the evidence for each. A character is added here only after somebody has
#: run the interface and looked at it - never because it seemed likely to work.
#:
#: Keyed by code point rather than by the character itself, because `ruff
#: format` rewrites a `\uXXXX` escape into the literal character, and a literal
#: U+00A0 in this file would be invisible to a reader and indistinguishable
#: from the space beside it. A number is legible, greppable and stable.
# How the superscript characters that write a residual's power of ten were seen.
_RESIDUAL_EXPONENT_SEEN = (
    " - the exponent of the accounting panel's residual lines, which "
    "`format_agent_residual` in app/formatting.py writes as `<10⁻¹³ L` (PL-8V6L). Seen in "
    "the Qt build (PySide6 6.11.2, offscreen, the container's Inter, 2026-11-22) through "
    "app/qt_widgets.styled_label at device pixel ratios 1 and 2, in every exponent from "
    "-20 to 1, as a raised small figure of one height with no replacement box."
)

# How the two arrows that step a chart's window were seen.
_WINDOW_STEP_SEEN = (
    " - LATER_WINDOW_TEXT and EARLIER_WINDOW_TEXT in app/dashboard_frame.py, the arrows "
    "either side of a chart's time-base selector (PL-Z7LY). Seen in the Qt build (PySide6 "
    "6.12.0, offscreen, 2026-11-23) on the concentration chart's buttons in the container's "
    "Inter and in DejaVu Sans, which CI draws in, at device pixel ratios 1 and 2, as a "
    "solid triangle with no replacement box."
)

CONFIRMED: dict[int, str] = {
    0x00A0: (
        "NO-BREAK SPACE - EMPTY_METRIC_QUALIFIER and EMPTY_METRIC_SECONDARY_VALUE in "
        "app/dashboard_frame.py, and `_NO_BREAK_SPACE` in app/control_timeline.py. Seen in "
        "the Qt build (PySide6 6.11.2, offscreen, the container's Inter, 2026-10-18) as a "
        "blank with no replacement box (PL-TMSN). The readout spacers need it: an empty Qt "
        "label is one pixel shorter than one holding text in most fonts, 15 px against "
        "16 px on CI (PL-P55M)."
    ),
    0x00B0: (
        "DEGREE SIGN - REFERENCE_TEMPERATURE_LABEL in app/display_units.py, which names "
        "20 °C beside every agent amount. Seen in the Qt build (PySide6 6.11.2, offscreen, "
        "the container's Inter, 2026-11-11) in the accounting panel's unit caption and the "
        "schematic's scale caption, as a raised small circle with no replacement box "
        "(PL-HQPF)."
    ),
    0x00B1: (
        "PLUS-MINUS SIGN - first seen in the Flutter client's wash-in tolerance readout "
        "(PL-8XPQ, 2026-09-04). Seen in the Qt build (PySide6 6.11.2, offscreen, the "
        "container's Inter, 2026-10-18) in the MAC-awake band line and its legend row "
        "(PL-TMSN)."
    ),
    0x00B2: "SUPERSCRIPT TWO" + _RESIDUAL_EXPONENT_SEEN,
    0x00B3: "SUPERSCRIPT THREE" + _RESIDUAL_EXPONENT_SEEN,
    0x00B7: (
        "MIDDLE DOT - first seen in the Flutter client's control-change list (PL-8XPQ, "
        "2026-09-04). Seen in the Qt build (PySide6 6.11.2, offscreen, the container's "
        "Inter, 2026-10-18) in the control-change list (PL-TMSN)."
    ),
    0x00B9: "SUPERSCRIPT ONE" + _RESIDUAL_EXPONENT_SEEN,
    0x00D7: (
        "MULTIPLICATION SIGN - first seen in the Flutter client's MAC-multiple readout "
        "(PL-8XPQ, 2026-09-04). Seen in the Qt build (PySide6 6.11.2, offscreen, the "
        "container's Inter, 2026-10-18) in the readouts' xMAC line and the playback speed "
        "(PL-TMSN)."
    ),
    0x2013: (
        "EN DASH - first seen in the Flutter client's control-change list (PL-8XPQ, "
        "2026-09-04). Seen in the Qt build (PySide6 6.11.2, offscreen, the container's "
        "Inter, 2026-10-18) in the MAC-awake band's range (PL-TMSN)."
    ),
    0x2014: (
        "EM DASH - first seen in the Flutter client's halted-run banner (PL-8XPQ, "
        "2026-09-04). Seen in the Qt build (PySide6 6.11.2, offscreen, the container's "
        "Inter, 2026-10-18) in the version badge, the model-outputs caption and the "
        "control-change list's caption (PL-TMSN)."
    ),
    0x2022: (
        "BULLET - MARK_ROW_BULLET in app/theme.py, where each mark row starts. Rendered "
        "through app/qt_widgets.styled_label under PySide6's offscreen platform in "
        "DejaVu Sans at 12 px, which holds the glyph itself, and looked at beside the "
        "confirmed middle dot it must not be mistaken for (PL-FPY2, 2026-09-22)."
    ),
    0x2026: (
        "HORIZONTAL ELLIPSIS - the mark that ends a word cut to fit an Area's part in "
        "view, which `wrapped_lines` in app/qt_widgets.py takes from "
        "`QFontMetrics.elidedText`, and `_ELLIPSIS` in app/area_layout.py, which looks for "
        "it (PL-BQB6). Seen in the Qt build (PySide6 6.12.0, offscreen, 2026-11-28) at the "
        "end of a wrapping label's bold word and of each line of a View chooser's title, in "
        "the container's Inter and in DejaVu Sans, which CI draws in, at device pixel "
        "ratios 1 and 2, as three dots on the baseline with no replacement box."
    ),
    0x2070: "SUPERSCRIPT ZERO" + _RESIDUAL_EXPONENT_SEEN,
    0x25B6: "BLACK RIGHT-POINTING TRIANGLE" + _WINDOW_STEP_SEEN,
    0x25C0: "BLACK LEFT-POINTING TRIANGLE" + _WINDOW_STEP_SEEN,
    0x2074: "SUPERSCRIPT FOUR" + _RESIDUAL_EXPONENT_SEEN,
    0x2075: "SUPERSCRIPT FIVE" + _RESIDUAL_EXPONENT_SEEN,
    0x2076: "SUPERSCRIPT SIX" + _RESIDUAL_EXPONENT_SEEN,
    0x2077: "SUPERSCRIPT SEVEN" + _RESIDUAL_EXPONENT_SEEN,
    0x2078: "SUPERSCRIPT EIGHT" + _RESIDUAL_EXPONENT_SEEN,
    0x2079: "SUPERSCRIPT NINE" + _RESIDUAL_EXPONENT_SEEN,
    0x207B: "SUPERSCRIPT MINUS" + _RESIDUAL_EXPONENT_SEEN,
}


def translation_keys(tree: ast.Module) -> set[int]:
    """Every string literal a `maketrans` call reads as characters to replace, by identity.

    The keys of a dict literal passed alone, and the first and third arguments
    of the two- and three-argument forms. The replacements are not here,
    because a replacement is what the normalised text shows.
    """
    found: set[int] = set()
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "maketrans"
        ):
            continue
        if len(node.args) == 1 and isinstance(node.args[0], ast.Dict):
            found.update(id(key) for key in node.args[0].keys if isinstance(key, ast.Constant))
        else:
            found.update(
                id(arg)
                for position, arg in enumerate(node.args)
                if position in (0, 2) and isinstance(arg, ast.Constant)
            )
    return found


def python_strings(path: Path) -> Iterator[tuple[int, str]]:
    """Every string literal in a module that no reader is shown, with its line.

    Documentation and `maketrans` keys are left out. f-strings are reached
    through their `Constant` parts, so the literal text around an interpolation
    is checked and the interpolated value - which this tool cannot see - is not.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    excluded = {id(node) for node in docstrings(tree)} | translation_keys(tree)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in excluded
        ):
            yield node.lineno, node.value


def json_strings(payload: object) -> Iterator[str]:
    """Every string anywhere in a decoded JSON document, keys included."""
    if isinstance(payload, str):
        yield payload
    elif isinstance(payload, dict):
        for key, value in payload.items():
            yield key
            yield from json_strings(value)
    elif isinstance(payload, list):
        for value in payload:
            yield from json_strings(value)


def describe(character: str) -> str:
    """`U+XXXX NAME`, or `U+XXXX unnamed` for a character Unicode does not name."""
    return f"U+{ord(character):04X} {unicodedata.name(character, 'unnamed')}"


def offenders(text: str) -> list[str]:
    """Every character in `text` that is neither ASCII nor confirmed, in order, once each."""
    seen: dict[str, None] = {}
    for character in text:
        if ord(character) > 127 and ord(character) not in CONFIRMED:
            seen.setdefault(character, None)
    return list(seen)


def problems(root: Path) -> list[str]:
    """One message per string carrying a character nobody has confirmed renders.

    The files are the ones the repository holds, read from `tracked_files`, so
    a scratch module a session has not added fails nothing (`PL-J4YY`).
    """
    found: list[str] = []

    for tree in PYTHON_TREES:
        base = root / tree
        if not base.is_dir():
            found.append(f"{tree.as_posix()}: does not exist, so this check measured nothing there")
            continue
        for path in tracked_under(root, tree, ".py"):
            for lineno, text in python_strings(path):
                for character in offenders(text):
                    found.append(
                        f"{path.relative_to(root).as_posix()}:{lineno}: "
                        f"{describe(character)} is not confirmed to render"
                    )

    data = root / DATA_TREE
    if not data.is_dir():
        found.append(
            f"{DATA_TREE.as_posix()}: does not exist, so this check measured nothing there"
        )
    else:
        for path in tracked_under(root, DATA_TREE, ".json"):
            payload = json.loads(path.read_text(encoding="utf-8"))
            for text in json_strings(payload):
                for character in offenders(text):
                    found.append(
                        f"{path.relative_to(root).as_posix()}: "
                        f"{describe(character)} is not confirmed to render"
                    )

    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Hold displayed strings to characters the client draws."
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="repository to check")
    args = parser.parse_args(argv)

    found = problems(args.root)
    if not found:
        print(
            f"glyph: every non-ASCII character in a displayed string is one of the "
            f"{len(CONFIRMED)} confirmed to render"
        )
        return 0

    print(
        f"glyph: {len(found)} string(s) carry a character nobody has confirmed "
        f"the client can draw.\n"
        + "".join(f"  {problem}\n" for problem in found)
        + "  `→` (U+2192) drew as a replacement box in the control-change list on "
        "2026-09-04, and no test could see it (PL-8XPQ). Run the interface, look at "
        "the character, and either replace it or add it to CONFIRMED in "
        "tools/glyph_check.py with what you saw. Do not add one you have not "
        "rendered: this check refuses an unlisted character and never approves one.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
