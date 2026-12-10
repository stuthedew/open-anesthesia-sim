---
id: PL-C33C
title: A setting's note for a refused typed value could offer the nearest steps for the user to pick, such as 6.5 and 6.6 for 6.55
priority: P3
effort: M
status: done
classes: feature, ux
feature: presentation-safety
milestone: v0.7.0
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/dashboard_frame.py, docs/INTERFACE.md, tests/integration/test_qt_widgets.py
added: 2026-11-29
closed: 2026-12-07
pr: 2400
filed-pr: 2389
payoff: a user who types a value between two steps can pick the nearest step instead of typing again
tests: tests/integration/test_qt_widgets.py::test_return_on_a_number_that_is_not_a_step_lists_the_nearest_steps_and_applies_nothing, tests/integration/test_qt_widgets.py::test_a_step_selected_from_the_list_with_the_keyboard_applies_that_step_once, tests/integration/test_qt_widgets.py::test_a_step_clicked_in_the_list_applies_that_step_once, tests/unit/test_dashboard_frame.py::test_a_slipped_decimal_point_on_the_vaporizer_offers_no_step
---

**Problem.** When the user presses Return on typed text that is not one of a setting's steps, the note below the box could offer the steps nearest to it as choices to pick, such as 6.5 L/min and 6.6 L/min for "6.55". Nielsen Norman Group's "Error-Message Guidelines" ask, "If possible, guess the correct action and let users pick it from a small list of fixes" (https://www.nngroup.com/articles/error-message-guidelines/, read 2026-11-29). The note now names the range and the step and leaves the user to type again (`PL-KCQX`).

**What it must keep.** Nothing may be applied until the user picks a choice, because the safety standard refuses to put a value the user did not enter on the dial without saying so. A choice for text that is not a number, such as "6,5", would be a guess at what the user meant, so it may be better to offer choices only for a number outside the range or between two steps. The note is drawn over the page and lets clicks through (`qt_widgets.EntryNote`), so choices in it would need the note to take clicks and keyboard focus.

**Why it matters.** A user who typed a value between two steps, or past the range, has to work out the nearest step and type again. Offering it saves that step and the chance of a second wrong entry.

**Decided 2026-12-07: an editable combo box's list, opened below the note.** The W3C's ARIA Authoring Practices Guide, "Combobox Pattern" (https://www.w3.org/WAI/ARIA/apg/patterns/combobox/, read 2026-12-07), gives the keys: the Down Arrow moves into the list, Return accepts the option there, and Escape closes the list and returns the focus to the box. Nielsen Norman Group's "Error-Message Guidelines" (https://www.nngroup.com/articles/error-message-guidelines/, read 2026-12-07) ask to "guess the correct action and let users pick it from a small list of fixes". Qt's `QCompleter` in `UnfilteredPopupCompletion` mode draws that list. It keeps the focus in the box, so none of the box's rules for leaving it fire while the list is open. Buttons inside the note were the other route. A Tab to them would leave the box and drop the typed text, and the note lets every click through, so they would have needed a second set of rules. The note's last sentence names the steps, "Or select the nearest step from the list: 6.5 L/min or 6.6 L/min.", in Google's developer documentation style, which asks for "select" with UI elements (word list, "choose", https://developers.google.com/style/word-list, read 2026-12-07).

Four details follow from the list being a pop-up window. It opens with no step selected, so a second Return selects nothing and applies nothing. Escape in it would also reach the box and close it, so the card stops Escape at the list. It takes every mouse press while open, so a click outside the list and the box reaches the list and not the window's press watch, and the card treats that click as a click outside the box. Qt then passes the click on to what was clicked under Windows and not under macOS or X11 (`ReplayMousePressOutsidePopup` in qtbase 6.11.2's platform plugins, read 2026-12-07). Last, the list takes the box as its focus proxy, so Qt moves the focus out of the box while it deletes a card, and the card now ignores a focus change once its deletion has begun.

**Found while testing, 2026-12-07.** While the list is open, Qt moves the focus without telling the box, so a Tab sent straight to the box left the box and its list open with no notice. The card now watches the application's focus changes and leaves the box as a Tab does when the focus moves past an open list (`test_a_focus_move_past_the_open_list_leaves_the_box_as_a_tab_does`).

**Blind review, 2026-12-07.** Two independent review passes agreed on three findings, and the card now handles each.

1. A number far outside the range was offered the end of the range, so "18" typed for 1.8% sevoflurane offered 8.00%, the dial's top setting, one key away. Only a number no more than one step outside the range now gets the end of the range, and a number further out gets no list and must be typed again. A smart infusion pump does the same at a hard limit, which requires "the pump to be reprogrammed using acceptable values" (Health Services Safety Investigations Body, "Procurement, usability and adoption of 'smart' infusion pumps", investigation report, paragraph 1.4, https://www.hssib.org.uk/patient-safety-investigations/procurement-usability-and-adoption-of-smart-infusion-pumps/investigation-report/, read 2026-12-07).
2. `QCompleter` hands Return to the box before it handles the key (`QCompleter::eventFilter` in qtbase 6.11.2, read 2026-12-07), so a step selected with the keyboard was followed by the refusal being read out again to a screen reader. The card now handles Return in the list itself.
3. The list was placed once and could cover the box or the note where Qt put it above them. It is now placed beside the box and the note together and moves with the note. Pass 2 also found that after Escape the note still offered a list that no key reopened. The Down Arrow in the box now reopens it on its first step, as the Combobox Pattern's Down Arrow does wherever the list "is available".

Each new test failed on the code before these fixes. The command was `QT_QPA_PLATFORM=offscreen uv run pytest -q -p no:randomly tests/integration/test_qt_widgets.py tests/unit/test_dashboard_frame.py -k "keyboard_applies or down_arrow or list_follows or slipped or offers_the_steps_nearest"` with `src/` stashed. It failed with `assert ['"6.55" falls between two steps. ...'] == []` for the keyboard selection, `assert (800,) == ()` for "18" on the vaporizer, and `assert (2,) == ()` for "0" in the flow box.

**Done when.** After Return on a number that is not a step, the note offers the nearest steps as choices that a pointer and the keyboard can pick, a pick applies only that step, and nothing applies until the user picks. A test shows each of these.

**Docs checked 2026-12-07.** `docs/INTERFACE.md` § "A preview of an unapplied setting" (item 4, which describes the list, and its note for developers, which names the new tests), `docs/VERIFICATION.md`'s hazard table (a new row for a setting applied from the list that the user did not mean), and `README.md`, `docs/ARCHITECTURE.md` and `ROADMAP.md`, which say nothing about the list.

**How it was found.** Checking `PL-KCQX`'s wording against the guidelines above, 2026-11-29.
