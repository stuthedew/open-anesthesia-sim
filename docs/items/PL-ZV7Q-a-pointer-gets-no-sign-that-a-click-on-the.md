---
id: PL-ZV7Q
title: A pointer gets no sign that a click on the value above a setting slider opens the box to type the setting in
status: untriaged
feature: presentation-safety
added: 2026-11-29
filed-pr: 2387
---

**Problem.** `PL-LS34` opens the box in which a setting is typed on Return on the slider, or on a click on the value printed above the slider (`ParameterSlider.open_entry`). A keyboard or screen-reader user is told the key through the slider's hint for a screen reader. A pointer user is told nothing: the value looks like plain text, and the pointer keeps its arrow over it. So a user who cannot drag may never find the box, which is the route WCAG 2.2 SC 2.5.7 asks for.

**Approach.** Decide from a source what a pointer should see over a value that opens a box for typing, such as a pointer shape or a hover cue, and build it. Start from Gas Man, then Blender's number fields, then the platform guides, as `.claude/rules/expert-review.md` § "Search the closest analog first" says. Any colour added goes through `tools/contrast_check.py`.

**How it was found.** Building `PL-LS34` on 2026-11-29, no source read in that round named a pointer shape or a hover cue for a value that opens a box.
