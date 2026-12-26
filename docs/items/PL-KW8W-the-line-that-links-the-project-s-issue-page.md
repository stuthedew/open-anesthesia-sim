---
id: PL-KW8W
title: The line that links the project's issue page after a run fails takes two Tab presses to reach its link, and shows no focus mark after the first
priority: P3
effort: S
status: done
classes: defect, ux
feature: interface-design-review
milestone: v0.7.4
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/simulation_view/test_simulation_view_failure_details.py, docs/INTERFACE.md
deferred-from: v0.8.0 - found after the gate was frozen, and unrelated to the patient model
added: 2026-12-24
closed: 2026-12-24
pr: 2441
payoff: A keyboard user can see and open the link for reporting a fault with one press of Tab.
tests: tests/integration/simulation_view/test_simulation_view_failure_details.py::test_one_tab_press_reaches_the_issue_page_s_link_and_shows_the_focus_on_it, tests/integration/simulation_view/test_simulation_view_failure_details.py::test_tab_passes_over_the_report_line_when_there_is_no_issue_page_to_link
---

**Problem.** When a run fails, the details under its banner end with a line that
links the project's issue page. A user who presses Tab from "Copy details"
lands on that line, but nothing on screen changes and Enter does nothing. A
second press of Tab outlines the link, and only then does Enter open it.
`docs/INTERFACE.md` says that every control Tab reaches shows when it has the
keyboard focus, as WCAG 2.2 SC 2.4.7 requires, and that this link opens with
Enter.

The cause is how Qt's `QLabel` handles a link. The label takes the focus first,
and its next press of Tab moves to the link inside it. Where the build kept no
address for the issue page, the line has no link, and Tab still stopped on it.

**Found 2026-12-24** while writing the tests for `PL-3QYG` (six faults planted in
the screen modules that no test caught). The walk in
`tests/integration/test_keyboard_focus.py` presses through every control that a
dashboard shows at the start of a run, and this line shows only after a failure.
A script then showed each control that the walk cannot reach and compared its
picture with and without the focus. Every other button and entry among them draws
a mark.

**Why it matters.** A keyboard user loses the place of the focus on the one
panel that asks them to act after a fault, and may take the link for broken.

**Fix.** The line moves the focus to its link as soon as Tab or Shift+Tab gives it
the focus, and Tab passes over it where it holds no link.

**Generator check.** One-off. The behaviour misread is Qt's own, for a label that
holds a link, and this is the only label in the interface whose link the
keyboard can follow.

**Done when** one press of Tab from "Copy details" outlines the link, Enter then
opens it, and tests in
`tests/integration/simulation_view/test_simulation_view_failure_details.py` say
so.

**Done 2026-12-24.** Both tests fail on the code before the fix and pass after
it. The outline that Qt draws round the link was measured at #243B53 on #EFEFEF,
and it keeps that color under a dark system theme, so it exceeds the 3:1 contrast
that `docs/INTERFACE.md` requires of a focus mark.

**Documents checked:** `docs/INTERFACE.md` § on what a failed run shows
(changed: one press of Tab, the outline, and a build that kept no address), its
section on the keyboard focus, and `docs/ARCHITECTURE.md`'s line for
`app/qt_widgets.py`.
