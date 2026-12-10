---
id: PL-3QSX
title: A listed MAC target reads in the same unit as the readout beside it, and no hazard-table row covers mistaking one for a current reading
priority: P2
effort: S
status: done
classes: defect, docs, ux
feature: scenario-branching
milestone: v0.7.0
touches: src/anesthesia_sim/app/qt_widgets.py, docs/VERIFICATION.md, docs/INTERFACE.md, docs/ARCHITECTURE.md, tests/integration/simulation_view/test_simulation_view_bookmarks.py
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and every value it concerns is shown correctly under a heading a test checks, so it is deferred rather than holding the release
added: 2026-09-20
closed: 2026-11-28
pr: 2380
payoff: keeps a height the user asked for from being read as a height the model computed, which is the same compartment in the same unit two panels apart
tests: tests/integration/simulation_view/test_simulation_view_bookmarks.py::test_no_mark_row_is_in_view_without_its_heading_at_any_scroll_position, tests/integration/simulation_view/test_simulation_view_bookmarks.py::test_a_mac_target_changes_nothing_on_screen_outside_the_bookmarks_view, tests/integration/simulation_view/test_simulation_view_bookmarks.py::test_a_run_stopped_on_a_mac_target_gives_no_height_in_its_status_or_branch_control
---

**Problem.** A listed MAC target reads in the same unit as the readout beside it, and no hazard-table row covers mistaking one for a current reading

**Why it matters.** `docs/MODEL.md`'s hazard table carries a row for every way
a reader can take a correct number to mean something it does not, and
`PL-LPLD` put a new class of MAC multiple on screen: one the user *asked
for* rather than one the model computed. "Alveolar 0.34 ×MAC falling" in the
bookmark panel and "Alveolar 0.42 ×MAC" in the readout row are the same unit,
the same compartment name and the same resolution, several inches apart.

Two channels already separate them - the "MAC targets" heading above the rows,
and the direction word, which no reading ever carries - so this is a gap in the
*record* rather than a defect on screen today. The table's own rule is that
every row names the test that holds it; there is no row, so there is no test,
so nothing would catch a later change that dropped either channel.

**It sharpens when `PL-CTD7` lands.** A target a run halts at becomes a value a
user acts on, which is the threshold `CLAUDE.md`'s safety-critical standard
turns on, and the halt will want to say which target was reached - a sentence
naming a compartment and a height, at which point the two readings are on the
same line rather than in two panels.

**Done when.** `docs/MODEL.md`'s hazard table carries a row for reading a
requested value as a modelled one, naming the channels that separate them, and
a test holds it in the shape the table's other rows are held.

**Checked 2026-11-22** against `d4e8200`: still applies. `docs/VERIFICATION.md` § "Reasonably foreseeable misuse, and the hazards the presentation carries" has no row for reading a requested MAC target as a modelled reading, and no test named in `verify:` exists. The case the brief says would sharpen it has arrived: `PL-CTD7` (a run that halts at a target) is done. That table moves to a new verification document with `PL-6PPZ` (claimed elsewhere), so the row goes wherever the table then lives.

**Reclassified 2026-11-28.** From `docs, ux` to `defect, docs, ux`, under `PL-W0WC`'s definition of a defect. The hazard table in `docs/VERIFICATION.md` claims a row, held by a test, for every way a reader can take a correct number to mean something it does not, and it has no row for reading a requested MAC target as a modelled value.

**Checked 2026-11-28.** One of the two channels this brief names is gone. The project owner decided on 2026-09-20 that a target has no crossing direction, so no direction word is shown (the docstring of `MacTarget` in `src/anesthesia_sim/app/bookmarks.py`). The "MAC targets" heading remains, as `MAC_TARGET_HEADING` in `src/anesthesia_sim/app/dashboard_frame.py`, and `tests/integration/simulation_view/test_simulation_view_bookmarks.py` checks it. So the heading is now the only channel, and the new row should name it alone.

**Done 2026-11-28.** The hazard table now has a row for reading a MAC target that the user set as a MAC multiple that the model computed. The table moved from `docs/MODEL.md` to `docs/VERIFICATION.md` § "Reasonably foreseeable misuse, and the hazards the presentation carries" with `PL-6PPZ`, so the row is there and `touches` names that file in place of `docs/MODEL.md`. The row names the heading "MAC targets" as what marks a height as requested, and states two more safeguards: adding a target changes no text outside the Bookmarks View and nothing the chart draws, and a run that a target stops says only that a mark stopped it.

Both blind review passes found that the heading did not hold in the default layout. It was a plain label above the rows. In the Default Workspace at 1366 by 768 the Bookmarks Area is about 150 px tall and scrolls, so a reader who scrolled down to the target rows or the editor saw "Alveolar 0.50 ×MAC" with the heading scrolled out of view. The first draft's test compared positions with `isVisibleTo` and `mapTo`, which are true at any scroll position, so it could not see this. Both passes also found that the first draft's unit test could not fail: it gave `status_word` and `fork_offer` no target, so the height could reach their text only through a constant.

So the fix grew past a row and a test, under the owner's instruction to fix the problems a review finds. `MarkList` in `src/anesthesia_sim/app/qt_widgets.py` is now a `PinnedHeadingSection`, the pattern `PL-3NGZ` built for the compartment schematic's run headings, which `docs/INTERFACE.md` § "The compartment schematic: what its heights, amounts and share bar assert" cites to Apple's SwiftUI documentation and to NUREG-0700 Rev. 3 guideline 1.5-15. Both lists' headings are pinned, because one widget draws both. `docs/INTERFACE.md` § "Halting on a marked crossing" states the requirement and names the three tests. The unit test was removed, and three integration tests replace both first-draft tests:

1. `test_no_mark_row_is_in_view_without_its_heading_at_any_scroll_position` scrolls the Default Workspace's Bookmarks Area at 1366 by 768 through every position with two time bookmarks and three targets. Wherever any part of a row is in view and not under a heading, the row's heading is wholly in view (`pinned_heading.in_view`).
2. `test_a_mac_target_changes_nothing_on_screen_outside_the_bookmarks_view` compares the text of every label, button and selector entry outside the Bookmarks View, and the concentration chart View's pixels, before and after a target is added through the editor.
3. `test_a_run_stopped_on_a_mac_target_gives_no_height_in_its_status_or_branch_control` steps a trunk until a 0.50 ×MAC alveolar target stops it, then reads the status words and the branch control's label and accessible name, with the expected words typed in the test.

Against the code before the fix, the first test fails. The command was `git stash push src/anesthesia_sim/app/qt_widgets.py`, then `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -p no:randomly tests/integration/simulation_view/test_simulation_view_bookmarks.py -k no_mark_row_is_in_view`, which gave `AssertionError: (15, 'Time bookmarks')`, `assert PySide6.QtCore.QRect(0, 1, 499, 14) == PySide6.QtCore.QRect(0, 0, 499, 15)`: at scroll position 15 the time bookmarks' heading was cut by the Area's top edge while a row below it was in view. The test reads only `heading_label`, which both versions have, so it ran unchanged against both.

Files checked in the docs sweep: `docs/VERIFICATION.md` (the hazard table, and the neighbouring row on a run that a mark stopped); `docs/INTERFACE.md` § "Halting on a marked crossing", which gained the paragraph on the headings and its developer note, and the paragraph "Time bookmarks and MAC targets are reported in different words", still true; `docs/INTERFACE.md` § "The compartment schematic: what its heights, amounts and share bar assert", whose pinned-heading paragraphs still describe only the schematic and stay true; `docs/MODEL.md` § "MAC multiples", which says only that a target is set in MAC multiples; `docs/ARCHITECTURE.md`, whose line for `pinned_heading.py` now names the bookmark lists among the headings it pins and whose line for `qt_widgets.py` stays true; and the docstrings of `MarkList`, `BookmarksPanel` and `app/pinned_heading.py`.
