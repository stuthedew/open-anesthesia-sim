---
id: PL-FPGG
title: Docstrings and comments in src/ and tests/ still use British spelling (colour, modelled, vapour, centre, behaviour), though the tree settled on US spelling
priority: P3
effort: L
status: ready
classes: defect, docs
feature: prose-quality
touches: src/anesthesia_sim, tests
deferred-from: v0.7.0 - filed 2026-11-29 after the freeze; no user sees it, so it is deferred rather than holding the release
added: 2026-11-29
filed-pr: 2383
payoff: a developer reads one spelling in the code and in the documents it cites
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
