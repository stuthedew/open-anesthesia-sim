---
id: PL-KCQX
title: The line under an open setting box that names the range pushes the plots out of view, and leaving the box with text that is not a step drops it with no notice
priority: P1
effort: M
status: ready
classes: defect, safety
feature: presentation-safety
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/dashboard_frame.py, src/anesthesia_sim/app/run_surfaces.py, src/anesthesia_sim/app/views.py, src/anesthesia_sim/app/view_contract.py, src/anesthesia_sim/app/simulation_view.py, src/anesthesia_sim/app/run_view.py, docs/INTERFACE.md, ROADMAP.md, tests/integration/test_qt_widgets.py, tests/integration/simulation_view/test_simulation_view_page.py, tests/integration/simulation_view/test_simulation_view_controls.py, tests/unit/test_dashboard_frame.py, tests/integration/approved_interface_strings.json
added: 2026-11-29
filed-pr: 2387
payoff: a setting typed wrong is never dropped without the user being told, and the plots stay in view while it is typed
reenters: PL-LS34
---

**Problem.** Two faults of the line under a setting's box that names the range and the step, such as "Enter 0.2 L/min to 15.0 L/min, in steps of 0.1 L/min." (`dashboard_frame.typed_setting_hint`), which `PL-LS34` added.

1. **It pushes the lesson out of view.** The line shows while the box holds text that is not a step, and wraps to two or three lines on a 171 px card. Measured on 2026-11-29 with the box in the slider's place, it pushed Induction's wash-in plot 32 px out of its Area at 1440 by 900 and Maintenance's containers 31 px out at 1366 by 768, in Inter. In DejaVu Sans the containers had 38 px of room and lost 48, so on a Mac the share lines under each container would be cut through while the line shows (`PL-H100`). The box itself no longer pushes anything, because it opens in the slider's place.
2. **Leaving the box with text that is not a step drops it with no notice.** A Tab or a click outside closes the box and applies nothing, as `docs/INTERFACE.md` § "A preview of an unapplied setting" item 4 says. Nothing then says that the typed value was not applied. The value above the slider still shows the setting in force, but a user who typed "6,5" with a decimal comma, or "6 L/min", can move on believing 6.5 L/min is set. The line also names only the range and the step, so it does not tell that user what was wrong with the text: only digits and one decimal point are read (`formatting.entered_figure`).

A refused drag value is reported in the run's notice banner at release, which `docs/INTERFACE.md` § "A preview of an unapplied setting" describes. A typed value that is refused is not.

**Why it matters.** A typed setting that is silently dropped can leave a clinician believing the run is under a setting it never received, such as 6.5 L/min typed as "6,5". `CLAUDE.md`'s safety-critical standard counts a stale or wrong-context value as a safety failure, and the value above the slider is the only cue that the setting did not change. The pushed lesson matters because both plots draw the typed step's preview while the box is open, and the preview is the reason for typing in the box.

**Design round, 2026-11-29.** Sources read before deciding:

1. Gas Man Web Edition 5.0 (https://gasmanweb.com/gasmanonline), run in a headless browser on 2026-11-29. Its Picture screen's fresh gas flow box refused letters at the keystroke, so "abc" left 8.00 in the box. A comma was dropped at the keystroke, so "6,5" became 65. A value above the gauge's scale turned the box's text red, and Return then applied it (50.00 L/min). No message appeared anywhere.
2. Blender's source, `source/blender/editors/interface/interface.cc` (`button_string_set`, `UI_NUMBER_EVAL_ERROR_PREFIX`) and `interface_handlers.cc` (the number branch of the apply that calls `button_string_set`), main branch read 2026-11-29 from projects.blender.org. Typed text that is not a number cancels the edit, so the field keeps its old value, and Blender puts "Error evaluating number, see Info editor for details" with the error in the window's report banner (`WM_report_banner_show`), not under the field.
3. Microsoft's Windows guidelines, "Balloons" (https://learn.microsoft.com/en-us/windows/win32/uxguide/ctrl-balloons) and "Error messages" (https://learn.microsoft.com/en-us/windows/win32/uxguide/mess-error), read 2026-11-29: "Use balloons for non-critical, single-point user input problems detected while in a text box or immediately after a text box loses focus. Balloons don't require available screen space or the dynamic layout that is required to display in-place messages." "Don't use in-place errors for settings that are immediately committed." For a problem with the value, "display the balloon when the owner control loses input focus. Otherwise, displaying balloons while users are entering potentially valid input can be distracting and annoying." "Display balloons below their owner control."
4. Nielsen Norman Group, "Error-Message Guidelines" (Neusesser and Sunwall, 2023, https://www.nngroup.com/articles/error-message-guidelines/) and "10 Design Guidelines for Reporting Errors in Forms" (Krause, 2019, reviewed 2024, https://www.nngroup.com/articles/errors-forms-design-guidelines/), read 2026-11-29: "Display the error message close to the error's source." "Preserve the user's input." "Avoid prematurely displaying errors." "Don't Use Tooltips to Report Errors", meaning a message the user must hover or focus to see.

**Decided 2026-11-29, from the sources above** (placement is decided from a source, `.claude/rules/instruction-writing.md` rule 14):

1. **While typing, nothing is shown.** A value is judged when the user tries to apply it, as Microsoft's balloon rule and Nielsen Norman Group's "avoid prematurely displaying errors" say. The absent preview is the only cue while typing. A screen reader hears the range and the step as the box's hint from the moment it opens.
2. **Return with text that is not a step shows a note below the box, over the content under it**, as Microsoft's balloon is shown: next to its source and taking no room in the layout. It names what is wrong with the text, then the range and the step that the owner approved for the line. The text stays in the box, selected, so the user can correct it. The note goes when the text changes, when the box closes, or at a press or a wheel turn anywhere, and is read out to a screen reader.
3. **Leaving the box with text that is not a step drops it and reports it in the run's banner**, as Blender reports a refused number in its report banner and as this banner already reports a refused drag at release. The banner stays until the next setting is applied, so the user cannot move on without being told. It takes room above the values, as every banner does; no preview is drawn then, because the box is closed. The banner pushing a lesson out of view is not new: a refused drag's banner does it today at Induction 1440 by 900 and Maintenance 1366 by 768 (measured 2026-11-29), and it is filed as `PL-11K6`.

Gas Man's red text is not taken: colour would be the only cue (WCAG 2.2 SC 1.4.1), and it gives no reason. Refusing characters at the keystroke, as Gas Man does, is not taken either: Gas Man turned "6,5" into 65 without a word, which is the silent wrong value this item exists to prevent.

**Generator check.** A re-entry of `PL-LS34`, closed today: its fix moved the box into the slider's place so that opening it pushes nothing, and the line under the box is the same push at a sibling site, in a state (text that is not a step) that `test_each_shipped_workspace_shows_its_lesson_whole_while_a_setting_is_typed` did not reach. `PL-11K6`, the run's banner pushing the same lessons, is a separate cause: the banner sits outside the Areas and predates `PL-LS34`.

**Done when.** No shipped Workspace's lesson leaves view while a setting's box holds text that is not a step, before or after Return. Return with such text shows a note next to the box that names what is wrong and the range and step, and takes no room. Leaving the box with such text applies nothing and puts a refusal naming the setting, the text and the range in the run's banner. `docs/INTERFACE.md` § "A preview of an unapplied setting" says all three. The new wording has the owner's read.

**Approach.** Decide from a source where the line goes and what leaving with refused text shows. One candidate is the run's notice banner, shown at a refused Return or when the user leaves with text that is not a step, as the banner already reports a refused drag at release. The banner takes room too when it shows, so measure it with `test_each_shipped_workspace_shows_its_lesson_whole_while_a_setting_is_typed` extended to text that is not a step. The wording is a refusal a user reads, so it names what failed and what to do, and the owner reads it (`tests/integration/test_interface_wording.py`).

**How it was found.** The two blind review passes on `#2387` (`PL-LS34`) on 2026-11-29: the first found the push, the second the silent drop and the missing reason. The pushes above were measured in a probe of the shipped Workspaces in this container.
