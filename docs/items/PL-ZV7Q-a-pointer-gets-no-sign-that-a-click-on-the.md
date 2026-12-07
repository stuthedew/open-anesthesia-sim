---
id: PL-ZV7Q
title: A pointer gets no sign that a click on the value above a setting slider opens the box to type the setting in
priority: P3
effort: S
status: ready
classes: ux
feature: presentation-safety
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_qt_widgets.py, docs/INTERFACE.md
added: 2026-11-29
filed-pr: 2387
payoff: a user who works with a pointer can find the box that sets an exact value
---

**Problem.** `PL-LS34` opens the box in which a setting is typed on Return on the slider, or on a click on the value printed above the slider (`ParameterSlider.open_entry`). A keyboard or screen-reader user is told the key through the slider's hint for a screen reader. A pointer user is told nothing: the value looks like plain text, and the pointer keeps its arrow over it. So a user who cannot drag may never find the box, which is the route WCAG 2.2 SC 2.5.7 asks for.

**Approach.** Decide from a source what a pointer should see over a value that opens a box for typing, such as a pointer shape or a hover cue, and build it. Start from Gas Man, then Blender's number fields, then the platform guides, as `.claude/rules/expert-review.md` § "Search the closest analog first" says. Any colour added goes through `tools/contrast_check.py`.

**How it was found.** Building `PL-LS34` on 2026-11-29, no source read in that round named a pointer shape or a hover cue for a value that opens a box.

**Why it matters.** The box is the only way to set an exact value without a keyboard. A pointer user who never finds it must drag or click the track to a value, which is slower and less exact.

**Done when.** A pointer over the value above each setting slider shows a cue, chosen from a cited source, that a click there opens the box, and a test checks the cue on each slider.

**Classed `ux` at triage, 2026-12-07.** WCAG 2.2 SC 2.5.7 is met already: a click on the slider's track applies a value with a single pointer and no drag (`test_a_click_on_a_slider_s_track_applies_at_once_and_draws_no_preview`). So no stated requirement fails, and the item is a usability improvement rather than a defect.

**Generator check.** One-off: a cue left out of a new control's first build, not a fact some reader misread.
