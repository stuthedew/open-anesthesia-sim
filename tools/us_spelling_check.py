"""Refuse a British spelling in prose that the project has moved to US spelling.

The project writes US spelling (`PL-XF89`). `PL-SRXT`, `PL-0217`, `PL-KXRB`
and `PL-1VWD` moved the specification documents, the interface's labels and
the model's refusal messages to it, and `PL-FPGG` moved the docstrings and
comments under `src/anesthesia_sim/` and `tests/`. Between 2026-11-28 and
2026-11-29, four commits on `main` still added 22 British forms, among them
"labelled" in `docs/INTERFACE.md` and "colours" in new docstrings. Nothing
refused them, so this check does (`PL-FPGG`).

**What it reads.** Each docstring and each run of comment in a `.py` file
under `PROSE_TREES`, and each document in `DOCUMENTS` outside its fenced
code. A code span is skipped, and so is a word joined to an underscore, a
slash or a file suffix, because an identifier or a path keeps its spelling
until it is renamed as its own item. String literals other than docstrings are
not read: some are stored words that files saved by v0.6.24 or earlier carry
(`PL-MKCD`), and the interface's own text was checked by `PL-KXRB`.

**What it does not decide.** Whether a word is a quotation of a source is a
judgment, so `QUOTATIONS` records each kept quotation by its file and its
words. A British form inside one of those passes. A new quotation of a source
that spells a word the British way is added there by hand.

**Which words.** `STEMS` and `WORDS` list the British forms that this tree has
held. A British form missing from both passes, so a word found later is added
to the right one. Run as a command, the check exits 1 with a line for each
British form.
"""

from __future__ import annotations

import ast
import re
import sys
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "subprojects" / "docket" / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from docket.python import UNTOKENIZABLE, docstrings  # noqa: E402
from docket.release import replace_code_spans  # noqa: E402
from docket.vcs import tracked_under  # noqa: E402

import check_support  # noqa: E402
import doc_check  # noqa: E402
import product_paths  # noqa: E402

#: The trees whose docstrings and comments are read.
PROSE_TREES = (product_paths.PACKAGE_DIR, product_paths.TESTS)

#: The documents that are read whole, outside their fenced code.
DOCUMENTS = ("README.md", *product_paths.SPECIFICATION_DOCS)

#: A British stem and its US form. Every word that starts with the stem is
#: British, as "colours", "coloured" and "colouring" all are.
STEMS = {
    "behaviour": "behavior",
    "colour": "color",
    "favour": "favor",
    "honour": "honor",
    "neighbour": "neighbor",
    "vapour": "vapor",
}

#: A British word and its US form, for each word that no stem covers.
WORDS = {
    "anaesthesia": "anesthesia",
    "anaesthetic": "anesthetic",
    "anaesthetics": "anesthetics",
    "anaesthetist": "anesthetist",
    "analyse": "analyze",
    "analysed": "analyzed",
    "analysing": "analyzing",
    "apologise": "apologize",
    "artefact": "artifact",
    "artefacts": "artifacts",
    "cancelled": "canceled",
    "cancelling": "canceling",
    "capitalised": "capitalized",
    "categorised": "categorized",
    "centre": "center",
    "centred": "centered",
    "centres": "centers",
    "centring": "centering",
    "characterise": "characterize",
    "characterised": "characterized",
    "defence": "defense",
    "dialled": "dialed",
    "dialling": "dialing",
    "emphasise": "emphasize",
    "fibre": "fiber",
    "fibres": "fibers",
    "finalised": "finalized",
    "fulfil": "fulfill",
    "grey": "gray",
    "greyed": "grayed",
    "greyish": "grayish",
    "greys": "grays",
    "greyscale": "grayscale",
    "initialise": "initialize",
    "initialised": "initialized",
    "judgement": "judgment",
    "labelled": "labeled",
    "labelling": "labeling",
    "licence": "license",
    "litre": "liter",
    "litres": "liters",
    "manoeuvre": "maneuver",
    "manoeuvres": "maneuvers",
    "maximise": "maximize",
    "maximised": "maximized",
    "metabolise": "metabolize",
    "metabolised": "metabolized",
    "metabolises": "metabolizes",
    "metre": "meter",
    "metres": "meters",
    "millilitre": "milliliter",
    "millilitres": "milliliters",
    "minimise": "minimize",
    "minimised": "minimized",
    "minimises": "minimizes",
    "modelled": "modeled",
    "modeller": "modeler",
    "modellers": "modelers",
    "modelling": "modeling",
    "normalisation": "normalization",
    "normalise": "normalize",
    "normalised": "normalized",
    "normaliser": "normalizer",
    "normalises": "normalizes",
    "normalising": "normalizing",
    "optimisation": "optimization",
    "optimise": "optimize",
    "optimised": "optimized",
    "organise": "organize",
    "organised": "organized",
    "paediatric": "pediatric",
    "parameterised": "parameterized",
    "parametrised": "parametrized",
    "penalise": "penalize",
    "prioritise": "prioritize",
    "programme": "program",
    "randomise": "randomize",
    "randomised": "randomized",
    "realise": "realize",
    "realised": "realized",
    "recognise": "recognize",
    "recognised": "recognized",
    "recognises": "recognizes",
    "recognising": "recognizing",
    "sceptic": "skeptic",
    "sceptical": "skeptical",
    "serialise": "serialize",
    "serialised": "serialized",
    "signalled": "signaled",
    "signalling": "signaling",
    "skilful": "skillful",
    "standardised": "standardized",
    "summarise": "summarize",
    "summarised": "summarized",
    "summarises": "summarizes",
    "synthesises": "synthesizes",
    "tokenises": "tokenizes",
    "travelled": "traveled",
    "travelling": "traveling",
    "unparenthesised": "unparenthesized",
    "unrecognised": "unrecognized",
    "utilise": "utilize",
    "vaporiser": "vaporizer",
    "vaporisers": "vaporizers",
    "visualise": "visualize",
    "visualised": "visualized",
}

#: Each quotation of a source that keeps the source's British spelling, by the
#: file that holds it. A quotation is matched across line breaks and comment
#: marks, so it is written here on one line.
QUOTATIONS = {
    "src/anesthesia_sim/app/theme.py": (
        "Dimensions and colours of agent-specific bottle collars and connectors",
        "If a colour is used on a vaporizer, bottle, or package label to facilitate correct"
        " identification, it is important that only the colour for the appropriate"
        " anaesthetic agent be used.",
        "Munsell colour is the original. Other colour systems show the nearest available"
        " colour sample.",
    ),
    "tests/integration/simulation_view/test_simulation_view_whole_interface.py": (
        "Modelled, not measured",
    ),
    "tests/reference/test_parameter_recovery.py": (
        "Model-based administration of inhalation anaesthesia",
    ),
    "tests/reference/test_published_vapour_to_liquid.py": (
        "Calculation of volatile anaesthetics consumption",
        "The amount of volatile agent vapour deriving",
    ),
    product_paths.MODEL_DOC: (
        "distribution of injected agents and inhaled anaesthetics",
        "Accuracy of ten isoflurane vaporisers",
        "*Anaesthesia*",
        "Vaporisers for Anaesthetic Agents",
        "Model-based administration of inhalation anaesthesia",
        "the depressant effects of general anaesthesia and artificial ventilation",
    ),
    product_paths.INTERFACE_DOC: (
        "Dimensions and colours of agent-specific bottle collars and connectors",
        "if a colour is used on a vaporizer, bottle, or package label to facilitate correct"
        " identification, it is important that only the colour for the appropriate"
        " anaesthetic agent be used",
        "Munsell colour is the original",
        "show the nearest available colour sample",
        "Digital video colourmaps",
    ),
    product_paths.VERIFICATION_DOC: ("Model-based administration of inhalation anaesthesia",),
    product_paths.PARAMETER_DOC: (
        "'low flow anaesthesia'",
        "Calculation of volatile anaesthetics consumption",
    ),
}

#: A word, but not one joined to an identifier, a path or a file suffix. An
#: underscore or a digit joins a word to its neighbor, so `LITRES_PER_CUBIC_METRE`
#: is one word and never a match.
# regex: a search for words through free prose, where the word's neighbors decide whether it is
# an identifier or a path; no parser of prose exists and a string method cannot see neighbors.
WORD_RE = re.compile(r"(?<![\w/.])[A-Za-z]+(?![\w/]|\.\w)")


def us_spelling(word: str) -> str | None:
    """The US form of `word`, in the case `word` is written in.

    Returns None where `word` is not a British form that `STEMS` or `WORDS` lists.
    """
    lower = word.lower()
    found = WORDS.get(lower)
    if found is None:
        found = next(
            (us + lower[len(stem) :] for stem, us in STEMS.items() if lower.startswith(stem)), None
        )
    if found is None:
        return None
    if word.isupper() and len(word) > 1:
        return found.upper()
    if word[0].isupper():
        return found[0].upper() + found[1:]
    return found


def _quotation_spans(text: str, quotations: tuple[str, ...]) -> list[tuple[int, int]]:
    """Where in `text` each of `quotations` stands, read across line breaks and comment marks."""
    spans: list[tuple[int, int]] = []
    for quotation in quotations:
        # regex: a fixed quotation searched for through prose, where each gap between its words
        # may be a line break and a comment mark; `str.find` cannot allow for the gap.
        pattern = re.compile(r"\s+(?:#:?\s+)?".join(re.escape(part) for part in quotation.split()))
        spans += [(found.start(), found.end()) for found in pattern.finditer(text)]
    return spans


def _blank(found: re.Match[str]) -> str:
    """A code span as spaces, with its line breaks kept, so that offsets stay where they were."""
    return "".join(character if character == "\n" else " " for character in found.group())


def british_forms(text: str, quotations: tuple[str, ...] = ()) -> Iterator[tuple[int, str, str]]:
    """Each British form in `text`, outside code spans and `quotations`.

    Each is returned as its offset in `text`, the word as written, and the US
    form to write instead.
    """
    kept = _quotation_spans(text, quotations)
    for found in WORD_RE.finditer(replace_code_spans(_blank, text)):
        us = us_spelling(found.group())
        if us is None or any(start <= found.start() < end for start, end in kept):
            continue
        yield found.start(), found.group(), us


def _python_prose(source: str) -> Iterator[tuple[int, str]]:
    """Each docstring and each run of comment in `source`, as the row it opens on and its text."""
    for node in docstrings(ast.parse(source)):
        yield node.lineno, str(node.value)
    yield from doc_check._python_comments(source.encode())


def sites(root: Path, declined: list[str]) -> list[str]:
    """A line for each British form in the prose this check reads under `root`.

    A Python file that will not parse is appended to `declined` rather than
    skipped, so a partial result is never given as a whole one.
    """
    found: list[str] = []

    def report(path: str, row: int, text: str, offset: int, word: str, us: str) -> None:
        line = row + text.count("\n", 0, offset)
        found.append(f'{path}:{line}: "{word}" is British spelling; write "{us}"')

    for tree in PROSE_TREES:
        for file in tracked_under(root, tree, ".py"):
            path = file.relative_to(root).as_posix()
            try:
                units = list(_python_prose(file.read_text(encoding="utf-8")))
            except UNTOKENIZABLE as error:
                declined.append(f"{path}: {error}")
                continue
            for row, text in units:
                for offset, word, us in british_forms(text, QUOTATIONS.get(path, ())):
                    report(path, row, text, offset, word, us)
    for path in DOCUMENTS:
        file = root / path
        if not file.is_file():
            continue
        text = doc_check.without_fences(file.read_text(encoding="utf-8"))
        for offset, word, us in british_forms(text, QUOTATIONS.get(path, ())):
            report(path, 1, text, offset, word, us)
    return sorted(found, key=_site_order)


def _site_order(site: str) -> tuple[str, int]:
    """A report line's file and line number, so that lines sort by where they are."""
    path, line, _ = site.split(":", 2)
    return path, int(line)


def main(argv: list[str] | None = None) -> int:
    root = Path(argv[0]) if argv else ROOT
    declined: list[str] = []
    found = sites(root, declined)
    print("\n".join(found) if found else "US spelling: no British form in the prose read")
    if found:
        print(
            "A quotation of a source keeps its spelling:"
            " add it to QUOTATIONS in tools/us_spelling_check.py."
        )
    check_support.print_declined(declined)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
