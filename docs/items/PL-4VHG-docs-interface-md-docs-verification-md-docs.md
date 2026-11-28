---
id: PL-4VHG
title: docs/INTERFACE.md, docs/VERIFICATION.md, docs/PARAMETERS.md, docs/MODEL.md and README.md still call the person using the simulator the reader, where the owner decided on 2026-11-27 that this person is the user everywhere (PL-PGVL); PL-MKCD changed only docs/ARCHITECTURE.md
priority: P3
effort: M
status: ready
classes: defect, docs
feature: prose-quality
touches: docs/INTERFACE.md, docs/VERIFICATION.md, docs/PARAMETERS.md, docs/MODEL.md, README.md, docs/ARCHITECTURE.md, src/anesthesia_sim/app, tests/unit, tests/integration
deferred-from: v0.7.0 - filed 2026-11-28 after the freeze; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-11-28
filed-pr: 2378
payoff: a contributor reading the specification documents can tell the person using the simulator from the person reading the document
---

**Problem.** docs/INTERFACE.md, docs/VERIFICATION.md, docs/PARAMETERS.md, docs/MODEL.md and README.md still call the person using the simulator the reader, where the owner decided on 2026-11-27 that this person is the user everywhere (PL-PGVL); PL-MKCD changed only docs/ARCHITECTURE.md

**Found 2026-11-28 by `PL-MKCD`**, which changed "the reader" to "the user"
in `docs/ARCHITECTURE.md` only, because its brief named that one document.
The project owner decided on 2026-11-27 that the person using the simulator is
called "the user" everywhere (`PL-PGVL`). `PL-PGVL` replaced "learner",
"student" and "trainee", and left "the reader", which the specification
documents also use for that person.

**Reproduced 2026-11-28** on `822705e7`: whole-word `grep -o -i -w` counts of
"the reader", "a reader", "reader's" and "readers" give 165 in
`docs/INTERFACE.md`, 21 in `docs/VERIFICATION.md`, 8 in `docs/PARAMETERS.md`,
5 in `docs/MODEL.md` and 1 in `README.md`. Most of those in
`docs/INTERFACE.md` mean the person using the simulator, for example
"The interface must not draw the conclusion for the reader" and "The reader
sets and removes a pin from the menu of the Workspace's tab". Four headings
use the word: `docs/INTERFACE.md` § "What the reader chooses: traces, window
and playback rate", § "What this list requires once the layout is the
reader's" and § "A cost at the reader's price", and `docs/VERIFICATION.md`
§ "What a named test, a missing test and a date tell the reader". The first
three are cited from code comments and docstrings in `src/anesthesia_sim/app/`
and from tests, about 60 citations in all.

**Why it matters.** Each of these documents is read by a contributor, so "the
reader" can mean the person reading the document or the person using the
simulator. A rule about whose action is meant, such as who sets a price or
chooses a trace, can then be misread.

**Done when.** In the five documents, each "reader" that means the person using
the simulator says "user" instead. "Reader" stays where it means someone
reading a document, a screen reader, or code that reads a value. Each heading
that changes is renamed together with every citation of it, and
`docs/ARCHITECTURE.md`'s citation of § "A cost at the reader's price" follows
the rename.

**Generator check.** Not a generator: the second item on one decision, after
`PL-MKCD`. The cause is that `PL-PGVL`'s sweep named three words to replace,
and "reader" was not one of them, so the decision was applied only where a
brief named the document.
