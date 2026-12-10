---
id: PL-XMJ8
title: A screen reader that moves the focus out of a setting's box drops the typed step, where a Tab out of the box applies it
priority: P2
effort: S
status: done
classes: defect, ux
feature: presentation-safety
milestone: v0.7.0
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_qt_widgets.py, docs/INTERFACE.md, docs/VERIFICATION.md
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-07
closed: 2026-12-07
pr: 2398
filed-pr: 2393
payoff: a screen-reader user's typed setting is applied when they move on, as a keyboard user's is, instead of being dropped
tests: tests/integration/test_qt_widgets.py::test_a_screen_reader_that_moves_the_focus_out_of_the_box_applies_the_typed_step_once, tests/integration/test_qt_widgets.py::test_a_screen_reader_that_moves_the_focus_out_of_the_box_reports_text_that_is_not_a_step, tests/integration/test_area_header_page_scroll.py::test_a_typed_flow_whose_area_hides_its_view_is_dropped_and_reported, tests/integration/test_qt_widgets.py::test_every_move_of_the_focus_by_the_program_is_one_the_user_asked_for
---

**Problem.** A user types 6.5 in the flow box and then moves on with the screen reader's own navigation rather than with Tab, such as VoiceOver's cursor when it moves the keyboard focus, or a Windows screen reader that moves the focus through UI Automation. The box drops 6.5 and the run's banner says "Setting not applied". The same user pressing Tab would have had 6.5 applied. Nothing is applied without a word, so no setting is wrong, but the two routes out of the box behave differently, and a screen-reader user has to retype the value.

**Why it happens.** `ParameterSlider._on_entry_left` decides who moved the focus by the reason Qt gives. Tab, Backtab, a mouse press and a label's shortcut count as the user leaving the box. Any other move that does not come back is treated as the program's, which drops a typed step and reports it (`PL-69MQ`). A screen reader moves the focus through Qt's accessible focus action, and Qt reports that move with `Qt.OtherFocusReason`, the same reason as a move by the program. In Qt 6.11.2, `QAccessibleWidget::doAction` calls `widget()->setFocus()` for `setFocusAction` (`src/widgets/accessible/qaccessiblewidget.cpp`), and `QWidget::setFocus()` is `setFocus(Qt::OtherFocusReason)` (`src/widgets/kernel/qwidget.h`). The macOS bridge calls that action when VoiceOver sets `NSAccessibilityFocusedAttribute` (`qcocoaaccessibilityelement.mm`, `accessibilitySetValue:forAttribute:`), and the Windows bridge calls it from `QWindowsUiaMainProvider::SetFocus`. All four files were read at the v6.11.2 tag on github.com/qt/qtbase on 2026-12-07.

**Question.** Can the box tell a screen reader's move of the focus from the program's? The program's own moves that do not come back are what `test_a_move_of_the_focus_by_the_program_that_does_not_come_back_applies_nothing` in `tests/integration/test_qt_widgets.py` guards against, so applying the step on every such move would undo that design. Before choosing, find which program moves of the focus out of a visible box exist in the application today, and research how other toolkits, such as GTK and the platform guides, end an entry that assistive technology moves away from.

**Why it matters.** A screen-reader user who types a value and moves on with the screen reader's own navigation has the value dropped, where a sighted keyboard user pressing Tab has it applied. They must notice the banner and type it again. WCAG 2.2's principle that an interface works the same whatever the input method is not met for them.

**Research, 2026-12-07.** Every toolkit read ends a typed entry when the field loses the focus, whatever moved it:

1. Qt's own spin box, `QAbstractSpinBox::focusOutEvent` in `src/widgets/widgets/qabstractspinbox.cpp`, applies pending text and emits `editingFinished` on every focus loss, with no test of the reason. Qt's line edit, `QLineEdit::focusOutEvent` in `src/widgets/widgets/qlineedit.cpp`, emits `editingFinished` on every reason except a pop-up of its own. Both read at the v6.11.2 tag on github.com/qt/qtbase.
2. GTK's spin button, `key_controller_focus_out` in `gtk/gtkspinbutton.c`, calls `gtk_spin_button_update` on every focus loss of an editable field. Read on gitlab.gnome.org at commit `e34b9001`.
3. The WHATWG HTML standard, § 4.10.5.5 "Common event behaviors": "The change event fires when the value is committed, if that makes sense for the control, or else when the control loses focus." Read at html.spec.whatwg.org/multipage/input.html.

**Which moves by the program leave a shown box.** Of the 15 calls to `setFocus` under `src/anesthesia_sim/app/`, read 2026-12-07, one moves the focus out of a box without the user asking: `AreaFrame._move_focus_out_of` in `app/area_layout.py`, which moves it to the View chooser and then, in the same call, hides the View with the box in it. The rest put the focus where the user asked, through a menu entry, a rename or a click, or into a widget that had it before.

**Decided 2026-12-07.** The box stops reading Qt's focus reason to decide who left it. Once control returns to the event loop after the focus leaves, a box that is still shown has been left by the user, by whatever route, so a typed step applies and other text is dropped and reported, as at a Tab. A box that is hidden by then keeps today's rule: nothing applies, and the dropped value is reported (`PL-69MQ`). The research shows one clearly correct answer, so it is taken without asking the owner, as `.claude/rules/instruction-writing.md` rule 14 says.

**Blind review, 2026-12-07.** Both passes found that no test held the drop side through a real Area, and that nothing would fail if a later move of the focus by the program, such as one on a timer, left a box shown and so applied a value still being typed. `test_a_typed_flow_whose_area_hides_its_view_is_dropped_and_reported` now types 6.5 in the dashboard's flow box and has the real Area hide its View, and it fails when the box applies on every focus loss (checked by hand on 2026-12-07). `test_every_move_of_the_focus_by_the_program_is_one_the_user_asked_for` lists all 15 calls to `setFocus` under `app/` with why each cannot leave a shown box without the user asking, so a new call fails it until someone decides. No window size or scroll found on 2026-12-07 shows the parameter controls' too-small notice, because the layout holds them at their whole height, so that test hides the View through the Area's own method. Pass 2 asked to rename `test_a_move_of_the_focus_by_the_program_that_does_not_come_back_applies_nothing`. It is kept, because the closed items `PL-69MQ` and `PL-YX5Q` name it as their test, and its box does not come back, which is what its name says.

**Done when.** A move of the focus out of a shown box by the screen reader's focus action applies a typed step, as Tab does. A box hidden by its Area still applies nothing and reports what it dropped. A test shows each, and `docs/INTERFACE.md` § "A preview of an unapplied setting", item 6, says so.

**Generator check.** One-off. The fact misread is who moved the focus, read from Qt's focus reason, which gives one reason for the program and for assistive technology. No head's `misread:` names it (`bin/docket generators --misread`, read 2026-12-07).

**How it was found.** The first blind review pass of `PL-YXBZ`, 2026-12-07, rated optional. `docs/INTERFACE.md` § "A preview of an unapplied setting", item 6, now states the behaviour.

**Docs checked 2026-12-07.** `docs/INTERFACE.md` § "A preview of an unapplied setting" (item 6 and its note for developers, which names the new tests) and § "Color contrast, and the standard this interface is held to" (the paragraph "A setting slider tells assistive technology the setting, with its unit", whose hint for the box stays true), `docs/VERIFICATION.md`'s hazard table (the row for a dropped typed setting), and `README.md` and `docs/ARCHITECTURE.md`, which say nothing about how a box ends.
