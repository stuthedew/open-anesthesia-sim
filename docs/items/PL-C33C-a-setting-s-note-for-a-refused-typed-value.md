---
id: PL-C33C
title: A setting's note for a refused typed value could offer the nearest steps for the user to pick, such as 6.5 and 6.6 for 6.55
priority: P3
effort: M
status: ready
classes: feature, ux
feature: presentation-safety
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/dashboard_frame.py, docs/INTERFACE.md, tests/integration/test_qt_widgets.py
added: 2026-11-29
filed-pr: 2389
payoff: a user who types a value between two steps can pick the nearest step instead of typing again
---

**Problem.** When the user presses Return on typed text that is not one of a setting's steps, the note below the box could offer the steps nearest to it as choices to pick, such as 6.5 L/min and 6.6 L/min for "6.55". Nielsen Norman Group's "Error-Message Guidelines" ask, "If possible, guess the correct action and let users pick it from a small list of fixes" (https://www.nngroup.com/articles/error-message-guidelines/, read 2026-11-29). The note now names the range and the step and leaves the user to type again (`PL-KCQX`).

**What it must keep.** Nothing may be applied until the user picks a choice, because the safety standard refuses to put a value the user did not enter on the dial without saying so. A choice for text that is not a number, such as "6,5", would be a guess at what the user meant, so it may be better to offer choices only for a number outside the range or between two steps. The note is drawn over the page and lets clicks through (`qt_widgets.EntryNote`), so choices in it would need the note to take clicks and keyboard focus.

**Why it matters.** A user who typed a value between two steps, or past the range, has to work out the nearest step and type again. Offering it saves that step and the chance of a second wrong entry.

**Decided 2026-12-07: an editable combo box's list, opened below the note.** The W3C's ARIA Authoring Practices Guide, "Combobox Pattern" (https://www.w3.org/WAI/ARIA/apg/patterns/combobox/, read 2026-12-07), gives the keys: the Down Arrow moves into the list, Return accepts the option there, and Escape closes the list and returns the focus to the box. Nielsen Norman Group's "Error-Message Guidelines" (https://www.nngroup.com/articles/error-message-guidelines/, read 2026-12-07) ask to "guess the correct action and let users pick it from a small list of fixes". Qt's `QCompleter` in `UnfilteredPopupCompletion` mode draws that list. It keeps the focus in the box, so none of the box's rules for leaving it fire while the list is open. Buttons inside the note were the other route. A Tab to them would leave the box and drop the typed text, and the note lets every click through, so they would have needed a second set of rules. The note's last sentence names the steps, "Or select the nearest step from the list: 6.5 L/min or 6.6 L/min.", in Google's developer documentation style, which asks for "select" with UI elements (word list, "choose", https://developers.google.com/style/word-list, read 2026-12-07).

Four details follow from the list being a pop-up window. It opens with no step selected, so a second Return selects nothing and applies nothing. Escape in it would also reach the box and close it, so the card stops Escape at the list. It takes every mouse press while open, so a click outside the list and the box reaches the list and not the window's press watch, and the card treats that click as a click outside the box. Qt then passes the click on to what was clicked under Windows and not under macOS or X11 (`ReplayMousePressOutsidePopup` in qtbase 6.11.2's platform plugins, read 2026-12-07). Last, the list takes the box as its focus proxy, so Qt moves the focus out of the box while it deletes a card, and the card now ignores a focus change once its deletion has begun.

**Done when.** After Return on a number that is not a step, the note offers the nearest steps as choices that a pointer and the keyboard can pick, a pick applies only that step, and nothing applies until the user picks. A test shows each of these.

**How it was found.** Checking `PL-KCQX`'s wording against the guidelines above, 2026-11-29.
