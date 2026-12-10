---
id: PL-MKCD
title: Call the person using the simulator by one name throughout docs/ARCHITECTURE.md (it says the user, the reader and the learner), choosing it with docs/MODEL.md in view, whose headings say the reader; left out of the PL-SVGH restructure because it is a wording change, which waits on the copy editor fix PL-F0Q2
priority: P3
effort: S
status: done
classes: defect, docs
feature: architecture-md-structure
milestone: v0.7.0
touches: docs/ARCHITECTURE.md
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-11-07
closed: 2026-11-28
pr: 2378
payoff: a contributor reads one name for the person using the simulator, so a rule about whose action is meant cannot be misread
verify: grep -qF '## User state: the user' docs/ARCHITECTURE.md
---

**Problem.** `docs/ARCHITECTURE.md` calls the person using the simulator three things, "the user", "the reader" and "the learner", so a contributor cannot tell whether these are one person. Choose one name with `docs/MODEL.md` in view, and use it throughout `docs/ARCHITECTURE.md`.

[superseded 2026-11-09: `PL-F0Q2` is done, so the wording can change now] **Why.** The structure review of `docs/ARCHITECTURE.md` (`PL-SVGH`, finding "One person, three names") found "the user" in § "Package map" and § "Data flow", "the reader" in § "Layering", both User state chapters and § "Where new code belongs", and "the learner" in the branch chapters. `docs/INTERFACE.md` has two headings that say "the reader's": § "What this list requires once the layout is the reader's" and § "A cost at the reader's price". `PL-SVGH` only moved and deduplicated text, so it left the wording, which waits on the copy editor fix `PL-F0Q2`.

[superseded 2026-11-09: `PL-F0Q2` is done, so the wording can change now] **How.** Once `PL-F0Q2` (the copy editor fix) has merged, choose the name with both documents in view, change each mention, and rename any heading that changes together with every file that cites it. `python3 tools/doc_check.py check` reports a § citation left pointing at a renamed heading.

**Checked 2026-11-09:** `grep -oiw 'the user\|the reader\|the learner' docs/ARCHITECTURE.md | sort | uniq -c` counts 1 "the user", 30 "the reader" and 5 "the learner", with 11 more "a learner" and 9 "a reader". So the document still calls the person using the simulator by three names. `PL-F0Q2`, the copy editor fix this item waited on, is done, so the wording can now change.

**Why it matters.** A contributor cannot tell whether "the user", "the reader" and "the learner" are one person or three. Several rules in the document, such as who owns a setting the learner changed, depend on knowing whose action is meant.

**Done when.** `docs/ARCHITECTURE.md` calls the person using the simulator "the reader" throughout, or "a reader". That name is a placeholder chosen at triage on 2026-11-09, because it is the name both documents use most and the one `docs/MODEL.md`'s headings use. "A user's file", where it names a file that `user_files.py` writes, may stay. Any heading that changes is renamed together with every file that cites it.

**Generator check.** One-off: a finding from the `docs/ARCHITECTURE.md` structure read (`PL-SVGH`).

**Checked 2026-11-09 against the tree at the freeze (`PL-GW0P`).** `git show 817a4d88:docs/ARCHITECTURE.md` already says "the user" (row 279), "the learner" (row 489) and "the reader" (row 128, among others). So the problem was present at the freeze, commit `817a4d88` (2026-10-24), but the item is classed `docs` only, which is not debt, so v0.7.0's gate does not take it and it stays off the frozen list.

**Checked 2026-11-22** against `d4e8200`: still applies. `grep -oiw` over `docs/ARCHITECTURE.md` counts 1 "the user", 3 "a user", 6 "the learner", 9 "a learner" and 43 "the reader" or "a reader", so the document still uses three names.

**Checked 2026-11-27:** the project owner asked on 2026-11-27 for the person using the simulator to be called "the user" everywhere, as general-purpose simulation software that can be used for teaching (`PL-PGVL`). `PL-PGVL` renamed every "learner" in `docs/ARCHITECTURE.md` to "user", so the document now uses two names, "the user" and "the reader". The placeholder name in **Done when** is therefore now "the user", not "the reader": change each "the reader" or "a reader" that means the person using the simulator to "the user" or "a user", and leave "reader" where it means someone reading a document.

**Reclassified 2026-11-28.** From `docs` to `defect, docs`, under `PL-W0WC`'s definition of a defect. `docs/ARCHITECTURE.md` does not meet the project owner's decision of 2026-11-27 that the person using the simulator is called "the user" everywhere (`PL-PGVL`). That decision also answers this brief's question of which name to choose.

**Done 2026-11-28.** `docs/ARCHITECTURE.md` now calls the person using the
simulator "the user" or "a user" in all 45 places where it said "the reader" or
"a reader" for that person. The heading § "User state: the reader's
preferences" is now § "User state: the user's preferences", and the one
citation of it, in the same document, changed with it. "Reader" stays where it
means code that reads a file, a screen reader, or a person reading a document,
and in the citation of `docs/INTERFACE.md` § "A cost at the reader's price",
whose heading `PL-4VHG` renames with the rest of the specification documents.
The same branch moved the document's own prose to US spelling, as a fix in
place. Checked: all of `docs/ARCHITECTURE.md`; a search of every Markdown and
Python file for the old heading, which finds none; and `make doc-check`, which
reports no citation left pointing at a renamed heading.
