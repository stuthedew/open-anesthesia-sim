---
id: PL-3QSX
title: A listed MAC target reads in the same unit as the readout beside it, and no hazard-table row covers mistaking one for a current reading
priority: P2
effort: S
status: done
classes: defect, docs, ux
feature: scenario-branching
touches: docs/VERIFICATION.md, tests/unit/test_dashboard_frame.py, tests/integration/simulation_view/test_simulation_view_bookmarks.py
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and every value it concerns is shown correctly under a heading a test checks, so it is deferred rather than holding the release
added: 2026-09-20
closed: 2026-11-28
pr: 2380
payoff: keeps a height the user asked for from being read as a height the model computed, which is the same compartment in the same unit two panels apart
tests: tests/unit/test_dashboard_frame.py::test_a_requested_mac_target_is_not_read_as_a_measurement, tests/integration/simulation_view/test_simulation_view_bookmarks.py::test_a_mac_target_is_drawn_under_the_heading_that_says_it_was_asked_for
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

**Done 2026-11-28.** The hazard table now has a row for reading a MAC target that the user set as a MAC multiple that the model computed. The table moved from `docs/MODEL.md` to `docs/VERIFICATION.md` § "Reasonably foreseeable misuse, and the hazards the presentation carries" with `PL-6PPZ`, so the row is there and `touches` names that file in place of `docs/MODEL.md`. The row names the heading "MAC targets" as what marks a height as requested. It also states two facts that keep a requested height away from the readouts: the chart draws no target, and when a run stops on a target, the status words and the branch control's label say only that it stopped on a mark. `test_a_requested_mac_target_is_not_read_as_a_measurement` in `tests/unit/test_dashboard_frame.py` checks those words, typed in the test. `test_a_mac_target_is_drawn_under_the_heading_that_says_it_was_asked_for` in `tests/integration/simulation_view/test_simulation_view_bookmarks.py` checks that the heading is on screen above the target's row.

Files checked in the docs sweep: `docs/VERIFICATION.md` (the hazard table, and the neighbouring row on a run that a mark stopped); `docs/INTERFACE.md` § "Halting on a marked crossing" and the paragraph "Time bookmarks and MAC targets are reported in different words", both still true; `docs/MODEL.md` § "MAC multiples", which says only that a target is set in MAC multiples.
