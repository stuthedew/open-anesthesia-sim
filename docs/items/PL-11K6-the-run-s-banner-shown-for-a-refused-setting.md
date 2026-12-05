---
id: PL-11K6
title: The run's banner, shown for a refused setting, pushes Induction's wash-in plot out of its Area at 1440 by 900 and Maintenance's containers out at 1366 by 768
status: untriaged
feature: presentation-safety
added: 2026-11-29
filed-pr: 2389
---

**Problem.** The run's notice banner sits above the readouts, outside the Areas, and takes room when it shows. Measured on 2026-11-29 at `b20ca496` with a refused setting's banner showing (30 px tall where it wraps to two lines), Induction's wash-in plot was no longer wholly in view at 1440 by 900, and Maintenance's schematic containers were no longer wholly in view at 1366 by 768. `test_each_shipped_workspace_shows_its_lesson_whole_with_one_run` in `tests/integration/simulation_view/test_simulation_view_page.py` checks those sizes only with no banner showing. A refused drag shows this banner at its release today, and `PL-KCQX` adds a refused typed value to it.

**How it was found.** Measuring where `PL-KCQX` could report a typed value that the user leaves unapplied, on 2026-11-29.
