---
id: PL-GX8Z
title: A stopped border drag still lays out the whole tree once per Area for each of up to 21 candidate layouts, about 34 ms a pointer move at 20 Areas in a cloud container after PL-3YND; ending the search once its interval is less than a pixel, not after 20 halvings, would try about 11 for a drag of 1,000 px
status: untriaged
feature: interface-areas
touches: src/anesthesia_sim/app/area_layout.py
added: 2026-12-10
filed-pr: 2426
---

**Problem.** A stopped border drag still lays out the whole tree once per Area for each of up to 21 candidate layouts, about 34 ms a pointer move at 20 Areas in a cloud container after PL-3YND; ending the search once its interval is less than a pixel, not after 20 halvings, would try about 11 for a drag of 1,000 px

**What is left after PL-3YND.** `AreaLayout._farthest` in `app/area_layout.py` tries the pointer's position, then halves the interval between the drag's start and that position `_BORDER_BISECTIONS` (20) times. `_fit_check` lays out each Area's size in the drag's start once for each pointer move since PL-3YND, but it still lays out the moved tree once per Area for every candidate, with that Area given no bound. Measured on 2026-12-10 in a cloud container, with the scripts kept in the project's shared notes for v0.7.0 outside the repository: a drag held past its stop in a grid of 20 Areas at 1600 by 1000 px runs `apportion` 260 times a move, and the move takes about 34 ms, 28 ms of it in the search. A grid of 6 Areas takes about 9 ms. So a drag in a Workspace of many Areas updates about 30 times a second, below a 60 Hz display's frame rate.

**Routes to weigh.** Twenty halvings place the border to a millionth of its interval. A search that stops once the interval is less than one pixel of the split's drawn length would try about 11 candidates for a drag of 1,000 px, not 21. The stored fraction would then differ from today's by less than a pixel, so a saved layout could differ in its last digits. A search that reuses the last stop while the pointer stays past it, and while no settle has changed the bounds, would skip most moves of a held drag, at the cost of state that can go stale. Each route changes where a drag can stop by less than a pixel or keeps state between moves, so the choice needs a design round before any code.

**Done when.** A stopped drag in a grid of 20 Areas takes less time a move than a 60 Hz frame, 16.7 ms, measured as the figures above were, and a test shows the drag stops within one pixel of where it stops today.
