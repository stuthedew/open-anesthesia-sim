---
id: PL-FPGG
title: Docstrings and comments in src/ and tests/ still use British spelling (colour, modelled, vapour, centre, behaviour), though the tree settled on US spelling
priority: P3
effort: L
status: done
classes: defect, docs
feature: prose-quality
milestone: v0.7.0
touches: src/anesthesia_sim, tests
deferred-from: v0.7.0 - filed 2026-11-29 after the freeze; no user sees it, so it is deferred rather than holding the release
added: 2026-11-29
closed: 2026-12-07
pr: 2399
filed-pr: 2383
payoff: a developer reads one spelling in the code and in the documents it cites
tests: tests/unit/test_us_spelling_check.py::test_a_british_form_in_a_docstring_is_reported_at_its_line, tests/unit/test_us_spelling_check.py::test_a_recorded_quotation_passes_only_in_its_own_file, tests/unit/test_us_spelling_check.py::test_main_exits_1_on_a_british_form
---

**Problem.** Docstrings and comments in src/ and tests/ still use British spelling (colour, modelled, vapour, centre, behaviour), though the tree settled on US spelling

**Found 2026-11-29**, merging `main` into pull request 2383 (`PL-0217`, US
spelling in three specification documents). A new docstring that `main`
added in `tests/integration/simulation_view/test_simulation_view_foreground.py`
says "declares its own foreground colour". `PL-XF89` settled the tree on US
spelling, and `PL-SRXT`, `PL-0217`, `PL-KXRB` and `PL-1VWD` moved the
documents, the interface's labels and the model's refusal messages to it. No
item covers the docstrings and comments in `src/` and `tests/`.

A whole-word, case-insensitive count on the branch of pull request 2383 finds
colour or colours 477 times, litre, litres, millilitre or millilitres 355,
vapour 142, modelled or modelling 88, centre or centres 71, grey or greys 37
and behaviour 21, in 48 files under `src/anesthesia_sim/` and 76 under `tests/`.
The count includes string literals that must keep their spelling: the stored
preference words that files saved by v0.6.24 or earlier carry (`PL-MKCD`), and
quotations of sources. Identifiers such as `LITRES_PER_CUBIC_METRE` are not in
it, because the underscore joins them into one word.

**Why it matters.** A developer reads "modelled" in one docstring and
"modeled" in the document it cites, and the tree looks unedited. No user sees
these words.

**Done when.** The docstrings and comments in `src/` and `tests/` use US
spelling. Stored words that saved files carry, quotations of sources, and
identifiers keep their spelling, and a renamed identifier is its own item.

**Generator check.** One-off: the remainder of the US-spelling migration that
`PL-SRXT`, `PL-0217`, `PL-KXRB` and `PL-1VWD` carried out document by
document, here for docstrings and comments. One British form in it was written
after the migration began, the docstring that `PL-WV2L` added on 2026-11-29,
so new writing can still add them and nothing refuses one. When this item
starts, count how many of the British forms were added after `PL-XF89`
settled the tree on US spelling. If new writing keeps adding them, the fact
is a write-time rule that no check enforces, and a check that refuses a
British form in new prose belongs in this item.

**Generator check, taken 2026-11-29.** Four commits on `main` from
2026-11-28 to 2026-11-29 added 22 British forms and removed 5: `99ce30bb`
(`PL-3TJR`) 2, `b20ca496` (`PL-LS34`) 4, `da24c42b` (`PL-BQB6`) 13 and
`510520a0` (`PL-VHBW`) 3. One of them, "labelled", went into
`docs/INTERFACE.md`, which `PL-0217` had already moved to US spelling. So new
writing keeps adding them, and the check this brief asks for is built here.
The pause on new workflow mechanisms does not apply: the two open heads that
carry `generator: live`, `PL-GJ1W` and `PL-LHCL`, are in the product lane, and
this check is the fix for the cause that produced this item.

**Done 2026-12-07.** 1,256 British forms in docstrings and comments now use
US spelling: 584 lines in 56 files under `src/anesthesia_sim/` and 555 lines
in 111 files under `tests/`. A script changed 1,255 of them, only inside
docstrings and comments, which it found with `ast` and `tokenize`, and skipped
code spans, identifiers and paths. No string the interface shows or a test
compares changed. The last is a docstring in `core/matrix_exponential.py` that
the script missed because a code span there breaks across a line, and the new
check found it. Four lines of `docs/INTERFACE.md` changed as well
("labelled", "greyscale", "colour" and "behaviour"). The last came from `main`
on 2026-12-07, after the branch was built, and the new check found it. The work was first done on 2026-11-29
and rebuilt on `main` of 2026-12-07, after `PL-W735` changed many of the same
lines.

Kept as written:

1. Quotations of sources: ISO 5360:2016 Table 2's title and its footnotes b
   and c in `app/theme.py`; the titles of Lerou and Booij 2001 in
   `tests/reference/test_parameter_recovery.py` and of Biro 2014, with its
   abstract, in `tests/reference/test_published_vapour_to_liquid.py`. In
   `docs/MODEL.md`, the reference list keeps the titles of Lerou and Booij
   2001 and of Dräger's *Vapor 2000 and D-Vapor: Vaporisers for Anaesthetic
   Agents*, which `main` added before the rebuild.
2. The old interface text "Modelled, not measured", which
   `tests/integration/simulation_view/test_simulation_view_whole_interface.py`
   quotes to say what a fix replaced.
3. Identifiers such as `declare_interface_colours`, `modelled_label` and
   `LITRES_PER_CUBIC_METRE`, and string literals that are not docstrings,
   such as the stored unit words `DisplayUnit` writes (`PL-MKCD`). Renaming
   an identifier is its own item, as the brief says.

**The check.** `tools/us_spelling_check.py` reads every docstring and comment
under `src/anesthesia_sim/` and `tests/`, and `README.md`, `docs/MODEL.md`,
`docs/INTERFACE.md`, `docs/VERIFICATION.md` and `docs/PARAMETERS.md` outside
fenced code. It reports each British form from its word list outside a code
span, an identifier, a path and the quotations it records by file. `make
check` and the `checks` job in `.github/workflows/quality.yml` run it. Its
tests are in `tests/unit/test_us_spelling_check.py`. The specification
documents are in it because they had already moved to US spelling and one of
them gained "labelled" since. `ROADMAP.md`, `CONTRIBUTING.md` and the
workflow's files still use British forms and are not read, because no item
has moved them.
