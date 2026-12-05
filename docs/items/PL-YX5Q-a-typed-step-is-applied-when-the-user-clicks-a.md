---
id: PL-YX5Q
title: A typed step is applied when the user clicks a Workspace's tab but dropped with no word when the user switches Workspace from the keyboard
priority: P1
effort: S
status: ready
classes: defect, safety
feature: presentation-safety
touches: src/anesthesia_sim/app/qt_widgets.py, docs/INTERFACE.md, ROADMAP.md, tests/integration/test_qt_widgets.py, tests/integration/simulation_view/test_simulation_view_page.py
added: 2026-11-29
filed-pr: 2389
payoff: a typed setting is never dropped without a word when the user switches Workspace from the keyboard
---

**Problem.** A user who types a step in a setting's box, such as 6.5 in the flow box, and then clicks another Workspace's tab has it applied, because a click outside the box applies a typed step. The same user who presses Ctrl+Page Down instead has it dropped, and nothing says so. The switch builds every View again, so the box hides without a click or a Tab, and a box that stays hidden drops a typed step with no report. That is `docs/INTERFACE.md` § "A preview of an unapplied setting", which `PL-LS34` wrote, so it is the specified behavior and not a defect in the code. The preview ends, and the value above the slider still shows the setting in force. A user who looked away from the box could still believe the setting changed.

Text that is not a step is reported on the keyboard switch since `PL-KCQX`, as it is on the click. Only a typed step differs between the two.

**Question for the project owner.** Should a typed step be applied when the user leaves its box by switching Workspace from the keyboard, as it is when the user clicks the tab?

**Recommendation (Claude, 2026-11-29): apply it.** Both are the user leaving the box, and they should end the same way. The research found so far points the same way. Blender applies a number field's typed value at a click outside it (Blender manual, "Input Fields", read 2026-11-28 and 2026-11-29 for `PL-LS34`). Microsoft's guidelines for text boxes treat the box losing the input focus as the end of input: "If the input data has a value or format that isn't valid, display an input problem balloon when the text box loses input focus" ("Text Boxes", Windows desktop UX guidelines, https://learn.microsoft.com/en-us/windows/win32/uxguide/ctrl-text-boxes, read 2026-11-29).

[superseded 2026-11-29: the research came out clear, so the owner's standing word answers it, below.] The choice is the owner's because it changes behavior a user sees, and it reverses a rule `PL-LS34` wrote.

**Answered 2026-11-29: apply it** (coordinator, 2026-11-29, applying the owner's standing word, over keeping the rule that a box that stays hidden drops its typed step). The owner wrote at 19:54Z on 2026-11-29: "Have all of these research best practice? If not, please do and then if obvious answer then go with that, or re-present after." The coordinator directed at 21:39Z that this item go "the same way: build each on its researched recommendation once triaged, unless the research turns out not to be clear." The rule that a box that stays hidden drops its value was a choice made while building `PL-LS34`, not one the owner ratified. Every source read on 2026-11-29 ends an entry the same way whether the user presses Return or the field loses the focus:

1. Qt's own line edit, which the box is built on. Its `editingFinished` signal "is emitted when the Return or Enter key is used, or if the line edit loses focus and its contents have changed since the last time this signal was emitted" (QLineEdit, Qt 6 documentation, https://doc.qt.io/qt-6/qlineedit.html).
2. Microsoft's NumberBox for Windows apps: "Evaluation is triggered on loss of focus or when the user presses the "Enter" key" (https://learn.microsoft.com/en-us/windows/apps/design/controls/number-box).
3. Microsoft's guidelines for text boxes treat the loss of the input focus as the end of input, quoted above.
4. Blender's number fields apply a typed value at Return or at a click outside the field ("Input Fields", read 2026-11-28 for `PL-LS34`).

None of them treats a move of the focus made by the program differently from one made by the user. The window losing the focus to another application keeps the typed value, as before, because the focus comes back to the box.

**Why it matters.** A typed step dropped with no word can leave a user believing that the run is under a setting it never received, such as 6.5 L/min, which is the hazard `PL-KCQX` fixed for text that is not a step. `CLAUDE.md`'s safety-critical standard asks the interface to prevent stale-state and wrong-context interpretation. `docs/INTERFACE.md` § "A preview of an unapplied setting" fails it here, and it is inconsistent with itself, because its item 1 applies the same step when the user leaves the box by a click on the tab.

**Done when.** A typed step applies once when the focus leaves the box by any route the user takes, a Workspace switch from the keyboard included, as it does at a Tab or a click outside the box. A box hidden for a moment while its Area lays itself out still keeps the typed value. The window losing the focus to another application still keeps it. Text that is not a step is still dropped and reported in the run's banner. Tests show each of these, and `docs/INTERFACE.md` § "A preview of an unapplied setting" says so.

**Reproduced 2026-11-29.** The three new tests, run against the code before the fix at `b92c3ad7`, whose tree is `main`'s `8589c41b`, each fail: `uv run pytest -q -p no:randomly tests/integration/test_qt_widgets.py tests/integration/simulation_view/test_simulation_view_page.py -k "left_hidden_applies or does_not_come_back or keyboard_applies"`. The two widget tests fail with "assert [('preview', 6.5), ('ended',)] == [('preview', ...), ('ended',)]", so the box ended its preview without applying the step. The Workspace-switch test fails with "assert 2.0 == 6.5", so the run kept 2.0 L/min after 6.5 was typed and the user pressed Ctrl+Page Down.

**Generator check.** The fact misread here is that every route out of the box ends a typed entry in the same way, whichever route the user takes. `PL-KCQX` misread it for text that is not a step, and this item for a typed step. Two items are fewer than the three a generator needs, and no head names the fact (`bin/docket generators --misread`, read 2026-12-05). The fix removes the cause: every route out of the box, the program's included, now reaches one method, `ParameterSlider._leave_entry`, which alone decides whether a typed entry applies or is dropped and reported.

**How it was found.** The blind review passes of `PL-KCQX`, 2026-11-29, found that a keyboard switch dropped refused text silently. `test_a_workspace_switch_from_the_keyboard_reports_a_flow_left_in_its_box` in `tests/integration/simulation_view/test_simulation_view_page.py` now holds the refused-text half. A test of this item would type 6.5 and press Ctrl+Page Down in the same way.
