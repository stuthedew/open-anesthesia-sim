---
id: PL-XMJ8
title: A screen reader that moves the focus out of a setting's box drops the typed step, where a Tab out of the box applies it
status: untriaged
feature: presentation-safety
added: 2026-12-07
filed-pr: 2393
---

**Problem.** A user types 6.5 in the flow box and then moves on with the screen reader's own navigation rather than with Tab, such as VoiceOver's cursor when it moves the keyboard focus, or a Windows screen reader that moves the focus through UI Automation. The box drops 6.5 and the run's banner says "Setting not applied". The same user pressing Tab would have had 6.5 applied. Nothing is applied without a word, so no setting is wrong, but the two routes out of the box behave differently, and a screen-reader user has to retype the value.

**Why it happens.** `ParameterSlider._on_entry_left` decides who moved the focus by the reason Qt gives. Tab, Backtab, a mouse press and a label's shortcut count as the user leaving the box. Any other move that does not come back is treated as the program's, which drops a typed step and reports it (`PL-69MQ`). A screen reader moves the focus through Qt's accessible focus action, and Qt reports that move with `Qt.OtherFocusReason`, the same reason as a move by the program. In Qt 6.11.2, `QAccessibleWidget::doAction` calls `widget()->setFocus()` for `setFocusAction` (`src/widgets/accessible/qaccessiblewidget.cpp`), and `QWidget::setFocus()` is `setFocus(Qt::OtherFocusReason)` (`src/widgets/kernel/qwidget.h`). The macOS bridge calls that action when VoiceOver sets `NSAccessibilityFocusedAttribute` (`qcocoaaccessibilityelement.mm`, `accessibilitySetValue:forAttribute:`), and the Windows bridge calls it from `QWindowsUiaMainProvider::SetFocus`. All four files were read at the v6.11.2 tag on github.com/qt/qtbase on 2026-12-07.

**Question.** Can the box tell a screen reader's move of the focus from the program's? The program's own moves that do not come back are what `test_a_move_of_the_focus_by_the_program_that_does_not_come_back_applies_nothing` in `tests/integration/test_qt_widgets.py` guards against, so applying the step on every such move would undo that design. Before choosing, find which program moves of the focus out of a visible box exist in the application today, and research how other toolkits, such as GTK and the platform guides, end an entry that assistive technology moves away from.

**How it was found.** The first blind review pass of `PL-YXBZ`, 2026-12-07, rated optional. `docs/INTERFACE.md` § "A preview of an unapplied setting", item 6, now states the behaviour.
