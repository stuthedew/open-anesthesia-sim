---
id: PL-WWQR
title: A release cut that stops before its notes are written is not recognised as unfinished when it has no items of its own
priority: P3
effort: S
status: done
classes: defect
feature: implicit-state-machines
milestone: v0.7.8
touches: subprojects/docket/src/docket/release.py, subprojects/docket/src/docket/cli.py, subprojects/docket/src/docket/checks.py, subprojects/docket/src/docket/render.py, subprojects/docket/README.md, subprojects/docket/tests/test_release.py, subprojects/docket/tests/test_cli.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2487
payoff: a release cut that was cut short is noticed even when it has no items
tests: subprojects/docket/tests/test_cli.py::test_a_cut_of_no_items_that_stopped_before_its_notes_is_reported_and_finished, subprojects/docket/tests/test_release.py::test_a_current_version_with_no_notes_is_an_interrupted_cut_of_no_items
---

**Problem.** A release cut that stops before its notes are written is not recognised as unfinished when it has no items of its own

**What happens.** A milestone may be cut with no newly finished item. If the session is lost between writing the version and writing the notes, the version has moved and there are no notes. `bin/docket check` and `bin/docket status` say nothing, `bin/docket wave` moves on to the next milestone, and running the cut again answers "Nothing to release" and exits 0. The same loss in a cut that has items is recognised and resumed.

**Cause.** An unfinished cut is recognised only from items that are stamped with a version that has no notes.

**Why it matters.** A release could go out with no notes. The window is the moment between two file writes, and the changed version shows in `git status`, so it is rare.

**Design, 2026-12-26: a small fix in the one function that both readers share.** `release.unrecorded_milestones` works from the items' stamps alone. Have it also return the current version when the project writes notes and that version has none. `bin/docket check`, `status` and the session's opening digest then report it, because each already asks this function. `cmd_release` resumes it, but it must also stop answering "Nothing to release" when the cut it resumes has no items. A named state for the cut is not worth adding for one missing case.

**Done when.** A current version with no notes file counts as an unfinished cut wherever the project has notes for an earlier one. A test stops a cut with no items between the version and the notes, finds it reported, and finds that running the cut again writes the notes.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in a throwaway repository, by ending the process at that moment.

**Built 2026-12-26 as designed, with one addition.** Four messages described an
unfinished cut by the items it had stamped, which is wrong for a cut that has
none. They are the error from `bin/docket check`, the line in `bin/docket
status`, the resuming message, and the refusal to start a second cut. All four
now take their description from one function, `release.interrupted_state`, which
says whether the cut stamped any items.

**Also changed here.** `bin/docket release` refuses a new cut while the last
version has no tag, and its message told the session to call `actions_run_trigger`, a GitHub tool that
sessions no longer have. A session cannot start that workflow at all now, so
the warning says to ask the project owner to start it, or to run
`python3 tools/tag_release.py --apply`.

**Documents checked:** `subprojects/docket/README.md` (changed), and
`release.md` under `.claude/skills/docket/modes/`, whose steps for resuming a
cut are still right.
