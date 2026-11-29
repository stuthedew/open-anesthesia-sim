---
id: PL-W735
title: Docstrings and comments in src/ call the person using the simulator "the reader"
priority: P3
effort: L
status: ready
classes: defect, docs
feature: prose-quality
touches: src/anesthesia_sim, tests
deferred-from: v0.7.0 - filed 2026-11-28 after the freeze; no user sees it, so it is deferred rather than holding the release
added: 2026-11-28
payoff: a developer reading a docstring can tell the person using the simulator from the person reading the code
---

**Problem.** Docstrings and comments in src/ call the person using the simulator "the reader"

**Found 2026-11-28 by `PL-4VHG`**, which changed "the reader" to "the user"
in the specification documents and in the three refusal messages under
`src/anesthesia_sim/layout/` that said it. No string that the interface
shows or a refusal raises says "reader" any more: an `ast` scan of every
string literal in `src/` that is not a docstring found none outside "screen
reader". Docstrings and comments still do. A whole-word count of "the
reader", "a reader", "reader's" and "readers" gives 701 in 65 files under
`src/`, on the branch of pull request 2378 and the documents branch after it.
Examples are the module docstring of `src/anesthesia_sim/app/qt_agent_cost.py`
and the "the reader's price" docstrings in `src/anesthesia_sim/app/agent_cost.py`.

**Why it matters.** The project owner decided on 2026-11-27 that the person
using the simulator is "the user" everywhere (`PL-PGVL`). In a docstring,
whose reader is a developer, "the reader" can mean either that developer or
the person at the screen, and a developer has to work out which.

**What to do.** Change each use that means the person using the simulator to
"the user" or "a user". Keep "reader" where it means someone reading the code
or a document, a screen reader, or a function that reads a value. The tests
under `tests/` carry the same word in their docstrings and are in scope. Work
file by file, because many uses mean the code's reader. A docstring change
alone moves no value, so the change merges on green.

**Done when.** No docstring or comment under `src/` or `tests/` calls the
person using the simulator "the reader" or "a reader", and the item lists
each file it checked.
