---
id: PL-YX5Q
title: A typed step is applied when the user clicks a Workspace's tab but dropped with no word when the user switches Workspace from the keyboard
status: untriaged
feature: presentation-safety
added: 2026-11-29
filed-pr: 2389
---

**Problem.** A user who types a step in a setting's box, such as 6.5 in the flow box, and then clicks another Workspace's tab has it applied, because a click outside the box applies a typed step. The same user who presses Ctrl+Page Down instead has it dropped, and nothing says so. The switch builds every View again, so the box hides without a click or a Tab, and a box that stays hidden drops a typed step with no report. That is `docs/INTERFACE.md` § "A preview of an unapplied setting", which `PL-LS34` wrote, so it is the specified behavior and not a defect in the code. The preview ends, and the value above the slider still shows the setting in force. A user who looked away from the box could still believe the setting changed.

Text that is not a step is reported on the keyboard switch since `PL-KCQX`, as it is on the click. Only a typed step differs between the two.

**Question for the project owner.** Should a typed step be applied when the user leaves its box by switching Workspace from the keyboard, as it is when the user clicks the tab?

**Recommendation (Claude, 2026-11-29): apply it.** Both are the user leaving the box, and they should end the same way. The research found so far points the same way. Blender applies a number field's typed value at a click outside it (Blender manual, "Input Fields", read 2026-11-28 and 2026-11-29 for `PL-LS34`). Microsoft's guidelines for text boxes treat the box losing the input focus as the end of input: "If the input data has a value or format that isn't valid, display an input problem balloon when the text box loses input focus" ("Text Boxes", Windows desktop UX guidelines, https://learn.microsoft.com/en-us/windows/win32/uxguide/ctrl-text-boxes, read 2026-11-29). The choice is the owner's because it changes behavior a user sees, and it reverses a rule `PL-LS34` wrote.

**How it was found.** The blind review passes of `PL-KCQX`, 2026-11-29, found that a keyboard switch dropped refused text silently. `test_a_workspace_switch_from_the_keyboard_reports_a_flow_left_in_its_box` in `tests/integration/simulation_view/test_simulation_view_page.py` now holds the refused-text half. A test of this item would type 6.5 and press Ctrl+Page Down in the same way.
