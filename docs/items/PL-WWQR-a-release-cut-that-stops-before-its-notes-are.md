---
id: PL-WWQR
title: A release cut that stops before its notes are written is not recognised as unfinished when it has no items of its own
status: untriaged
feature: implicit-state-machines
touches: subprojects/docket/src/docket/release.py, subprojects/docket/src/docket/cli.py, subprojects/docket/tests/test_cli.py
added: 2026-12-26
---

**Problem.** A release cut that stops before its notes are written is not recognised as unfinished when it has no items of its own

**What happens.** A milestone may be cut with no newly finished item. If the session is lost between writing the version and writing the notes, the version has moved and there are no notes. `bin/docket check` and `bin/docket status` say nothing, `bin/docket wave` moves on to the next milestone, and running the cut again answers "Nothing to release" and exits 0. The same loss in a cut that has items is recognised and resumed.

**Cause.** An unfinished cut is recognised only from items that are stamped with a version that has no notes.

**Why it matters.** A release could go out with no notes. The window is the moment between two file writes, and the changed version shows in `git status`, so it is rare.

**Done when.** A version with no notes and no tag is treated as an unfinished cut, and a test stops a cut with no items at that point.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in a throwaway repository, by ending the process at that moment.
