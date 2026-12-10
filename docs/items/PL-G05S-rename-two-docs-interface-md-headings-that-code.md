---
id: PL-G05S
title: Rename two docs/INTERFACE.md headings that code comments and a test cite: § "What is not bounded this way" covers only the two volumes, and § "MAC-awake as a chart reference" also holds the 1 MAC line
priority: P3
effort: S
status: done
classes: defect, docs
feature: prose-quality
milestone: v0.7.0
touches: .claude/rules/ui-reader.md, ROADMAP.md, docs/ARCHITECTURE.md, docs/INTERFACE.md, docs/PARAMETERS.md, docs/VERIFICATION.md, src/anesthesia_sim/app/controller.py, src/anesthesia_sim/app/formatting.py, src/anesthesia_sim/app/theme.py, src/anesthesia_sim/data/agents/isoflurane.json, src/anesthesia_sim/data/agents/sevoflurane.json, tests/integration/controller/test_controller_running.py, tests/reference/test_interface_figures.py, tests/reference/test_mac_awake_washout_figures.py, tests/unit/test_chart_frame.py, tests/unit/test_doc_check.py, tools/doc_check.py
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-11-22
closed: 2026-11-28
pr: 2383
payoff: a contributor looking for the 1 MAC line or the volumes with no supported range finds each under a heading that names it
tests: tests/unit/test_doc_check.py::test_a_figure_in_a_section_citation_is_no_figure_the_paragraph_states, tests/reference/test_mac_awake_washout_figures.py::test_the_mac_awake_washout_figures_match_the_model, tests/reference/test_interface_figures.py::test_the_mac_awake_band_takes_the_share_of_the_plot_printed
---

**Problem.** Rename two docs/INTERFACE.md headings that code comments and a test cite: § "What is not bounded this way" covers only the two volumes, and § "MAC-awake as a chart reference" also holds the 1 MAC line

**Found 2026-11-22 by `PL-1VXY`**, which applied the chapter reads of the old
`docs/MODEL.md` (cfb15a4a). Two of their heading proposals were not applied,
because each heading is cited from code comments, and that branch was told not
to re-point code comments while another branch edited them.

1. Chapter read 54 proposes renaming § "What is not bounded this way". Its
   "this way" depends on the heading above it, and the section is now about
   the circuit and alveolar gas volumes only. The read suggests "The circuit
   and alveolar gas volumes have no supported range".
2. Chapter read 63 proposes renaming § "MAC-awake as a chart reference",
   because the section also sets the 1 MAC line. The read suggests "MAC-awake
   and 1 MAC as chart references".

**Citations to update in the same commit** (from a search of the tree on
2026-11-22): `docs/INTERFACE.md` itself, `docs/PARAMETERS.md`,
`docs/VERIFICATION.md`, `.claude/rules/ui-reader.md`,
`src/anesthesia_sim/app/controller.py`, `src/anesthesia_sim/app/theme.py`,
and `tests/reference/test_mac_awake_washout_figures.py`, whose
`SECTION_HEADING` finds the section by its heading text. `ROADMAP.md`, the
release notes and `docs/prose-review/model-reverse-outline.tsv` quote the old
names as history and stay as they are.

**Why it matters.** A heading that does not name what it holds sends a
contributor looking for the 1 MAC line, or for the volumes' missing range, to
the wrong place.

**Done when.** Both headings are renamed and a search of the tree finds no
live citation of either old name.

**Reproduced 2026-11-23.** `docs/INTERFACE.md` still has both old headings.

**Generator check.** A one-off: two headings left unrenamed by `PL-1VXY` because another branch was editing the comments that cite them.

**Reclassified 2026-11-28.** From `docs` to `defect, docs`, under `PL-W0WC`'s definition of a defect. Each of the two headings names less than its section holds, so a contributor sent to it by a citation looks in the wrong place.

**Done 2026-11-28.** `docs/INTERFACE.md` § "What is not bounded this way"
is now § "The circuit and alveolar gas volumes have no supported range", and
§ "MAC-awake as a chart reference" is now § "MAC-awake and 1 MAC as chart
references". Every citation of either follows the rename: in
`docs/INTERFACE.md`, `docs/PARAMETERS.md`, `docs/VERIFICATION.md`,
`docs/ARCHITECTURE.md`, `ROADMAP.md`, `.claude/rules/ui-reader.md`,
`src/anesthesia_sim/app/controller.py`, `src/anesthesia_sim/app/theme.py`,
`src/anesthesia_sim/app/formatting.py`, the `sources` notes of
`src/anesthesia_sim/data/agents/isoflurane.json` and `sevoflurane.json`, and
the tests that read the section by its heading. A search of the tree finds
the old names only in release notes, the prose-review outline and closed
briefs, which are records.

Fixed in place: the documentation check read the "1 MAC" inside a citation of
the new heading as a figure the paragraph states, so it refused each
paragraph that cites the heading without naming a test. It now reads no
figure inside a section citation, and a regression test in
`tests/unit/test_doc_check.py` holds that.
