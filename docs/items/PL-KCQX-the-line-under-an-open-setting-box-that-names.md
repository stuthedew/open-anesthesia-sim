---
id: PL-KCQX
title: The line under an open setting box that names the range pushes the plots out of view, and leaving the box with text that is not a step drops it with no notice
status: untriaged
feature: presentation-safety
added: 2026-11-29
filed-pr: 2387
---

**Problem.** Two faults of the line under a setting's box that names the range and the step, such as "Enter 0.2 L/min to 15.0 L/min, in steps of 0.1 L/min." (`dashboard_frame.typed_setting_hint`), which `PL-LS34` added.

1. **It pushes the lesson out of view.** The line shows while the box holds text that is not a step, and wraps to two or three lines on a 171 px card. Measured on 2026-11-29 with the box in the slider's place, it pushed Induction's wash-in plot 32 px out of its Area at 1440 by 900 and Maintenance's containers 31 px out at 1366 by 768, in Inter. In DejaVu Sans the containers had 38 px of room and lost 48, so on a Mac the share lines under each container would be cut through while the line shows (`PL-H100`). The box itself no longer pushes anything, because it opens in the slider's place.
2. **Leaving the box with text that is not a step drops it with no notice.** A Tab or a click outside closes the box and applies nothing, as `docs/INTERFACE.md` § "A preview of an unapplied setting" item 4 says. Nothing then says that the typed value was not applied. The value above the slider still shows the setting in force, but a user who typed "6,5" with a decimal comma, or "6 L/min", can move on believing 6.5 L/min is set. The line also names only the range and the step, so it does not tell that user what was wrong with the text: only digits and one decimal point are read (`formatting.entered_figure`).

A refused drag value is reported in the run's notice banner at release, which `docs/INTERFACE.md` § "A preview of an unapplied setting" describes. A typed value that is refused is not.

**Approach.** Decide from a source where the line goes and what leaving with refused text shows. One candidate is the run's notice banner, shown at a refused Return or when the user leaves with text that is not a step, as the banner already reports a refused drag at release. The banner takes room too when it shows, so measure it with `test_each_shipped_workspace_shows_its_lesson_whole_while_a_setting_is_typed` extended to text that is not a step. The wording is a refusal a user reads, so it names what failed and what to do, and the owner reads it (`tests/integration/test_interface_wording.py`).

**How it was found.** The two blind review passes on `#2387` (`PL-LS34`) on 2026-11-29: the first found the push, the second the silent drop and the missing reason. The pushes above were measured in a probe of the shipped Workspaces in this container.
