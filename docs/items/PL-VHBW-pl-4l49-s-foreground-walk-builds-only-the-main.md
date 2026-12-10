---
id: PL-VHBW
title: PL-4L49's foreground walk builds only the main dashboard, so a control added to NewCaseDialog or WorkspaceQuestionDialog declares nothing and is still measured by nothing
priority: P3
effort: S
status: done
classes: defect, test
feature: chrome-colour-audit
milestone: v0.7.0
touches: tests/integration/simulation_view, tests/integration/test_dark_appearance.py, tools/contrast_check.py, docs/INTERFACE.md, .claude/rules/ui-color.md
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-09-22
closed: 2026-11-28
pr: 2376
payoff: a control added to either dialog without a declared foreground fails a test the day it is added, as one on the dashboard already does
tests: tests/integration/simulation_view/test_simulation_view_foreground.py::test_every_control_that_paints_its_own_content_declares_a_foreground, tests/integration/simulation_view/test_simulation_view_foreground.py::test_no_control_kind_is_exempted_from_declaring_a_foreground_without_cause, tests/integration/test_dark_appearance.py::test_no_content_widget_in_the_interface_paints_from_the_host_palette
---

**Problem.** PL-4L49's foreground walk builds only the main dashboard, so a control added to NewCaseDialog or WorkspaceQuestionDialog declares nothing and is still measured by nothing

`test_every_control_that_paints_its_own_content_declares_a_foreground` walks
`SimulationView` and its children, which is everything `main.py` shows at rest.
Neither dialog is built until a reader opens it, so neither is in the walk - and
both carry text controls a reader reads: the new-case confirmation's title,
statement and two buttons, and the bookmark editor's two lists, its entry and
its spin box.

They are not uncovered today. `tests/integration/test_dark_appearance.py`
builds both under a dark host palette and fails on any content widget resolving
to it (`PL-RKRY`, `PL-7W9N`, `PL-0NVN`), which is what caught the six controls
that had declared nothing. What is missing is the *coverage* half: that module
names the widget kinds it checks, so a control of a kind it does not name joins
silently, which is the failure `PL-4L49` was filed against for the dashboard.

**Likely shape.** Extend the walk rather than write a second one: build each
dialog under the same alien palette and run `_content_painters` over it, sharing
`FOREGROUND_NOT_DECLARED`. Where it lives is the open question - the dialogs are
constructed in `tests/integration/test_qt_widgets.py` and in
`test_dark_appearance.py`, and the mapping is read by `tools/contrast_check.py`
from `tests/integration/simulation_view/`, so moving it costs that
reader a path change.

[superseded 2026-11-28 by the re-confirmation below] **Done when** every control a reader can reach - the dashboard and both
dialogs - is held to declaring a foreground by one walk, and the report line's
count covers all of them.

**Why it matters.** `PL-4L49`'s walk exists so that a control added without a
declared foreground fails the moment it is added, whatever its kind. The dialogs
are where that promise quietly stops. `test_dark_appearance.py` names the widget
kinds it checks, so a new control of an unnamed kind in either dialog passes both
tests while painting with the host's text colour. That is the shape of the six
controls `PL-RKRY`, `PL-7W9N` and `PL-0NVN` found by hand.

**Premise re-read 2026-09-22 (`PL-14QR`, triage).** The walk at
`tests/integration/simulation_view/:2952` calls `_content_painters(view)`
on the `SimulationView` alone.

**Checked 2026-11-22** against `d4e8200`: still applies. The walk is now `_content_painters` in `tests/integration/simulation_view/test_simulation_view_foreground.py`, and it still collects only the `SimulationView` and its children. Neither `NewCaseDialog` nor `BookmarkDialog` is built in that file. The two dialogs are still covered only by the widget kinds that `tests/integration/test_dark_appearance.py` names.

**Reclassified 2026-11-28.** From `test` to `defect, test`, under `PL-W0WC`'s rule that a known gap in expected test coverage is a defect. `PL-4L49`'s foreground walk exists so that a control added without a declared foreground fails as soon as it is added, and it does not reach the two dialogs. It is not `safety`: every control the two dialogs hold today is checked by `tests/integration/test_dark_appearance.py`, so the gap is only for a control of a kind that file does not name.

**Re-confirmed 2026-11-28, when the item was started: the problem is real and
its shape has changed.** `BookmarkDialog` is gone. Its editor, `MarkEditor`,
moved into the Bookmarks View under `PL-CHX0`, and the walk has built every
registered View since `PL-R51H`, so the editor is already covered. The
interface now defines a second dialog instead, `WorkspaceQuestionDialog` in
`src/anesthesia_sim/app/workspace_tabs.py`, which asks before a Workspace is
deleted or reset or the set is saved or reset. Neither it nor `NewCaseDialog`
is built in `tests/integration/simulation_view/test_simulation_view_foreground.py`.
`tests/integration/test_dark_appearance.py`'s sweep builds `NewCaseDialog` but
not `WorkspaceQuestionDialog`. So a third dialog would join neither test,
which is how this gap opened a second time.

**Done when** the walk opens every dialog the interface defines, through the
action that opens it in the app, and holds each control in it to declaring a
foreground. A test fails when `src/anesthesia_sim/app/` defines a dialog
class the walk does not open. The dark-host sweep opens the same dialogs.
The report line's count is read from the same walk, and the documents that
describe the walk say it reaches the dialogs.

**Built 2026-11-28.** `open_every_dialog` in
`tests/integration/simulation_view/simulation_view_support.py` opens both
dialogs through the app's own actions: choosing another agent in a run that
holds a record opens `NewCaseDialog`, and "Reset all layouts" on the Workspace
strip opens `WorkspaceQuestionDialog`. Both are children of the dashboard, so
the foreground walk's `_every_view` and the dark-host sweep reach their
controls with no second walk. `interface_dialog_classes` imports every module
of `anesthesia_sim.app` and lists each `QDialog` subclass defined there. Both
tests fail when that list differs from the dialogs opened. The report line's
count still reads `FOREGROUND_NOT_DECLARED`, which the walk uses, and the
dialogs needed no new exempt kind.

**Shown to fail without the change.** Each check below was run with
`QT_QPA_PLATFORM=offscreen uv run pytest -q -p no:randomly`, once on the
branch and once with the three test files stashed back to `origin/main`.

1. A `QPushButton` with the stylesheet `QPushButton { border: 1px solid #243B53; }`,
   which sets no colour, was added to `WorkspaceQuestionDialog`.
   `test_simulation_view_foreground.py -k declares_a_foreground` failed on the
   branch with `['QPushButton draws in #FF00FF']` and passed on `origin/main`.
2. A `QLineEdit` with a border-only stylesheet was added to the same dialog.
   `test_dark_appearance.py -k test_no_content_widget_in_the_interface_paints_from_the_host_palette`
   failed on the branch, naming the undeclared surface, and passed on
   `origin/main`.
3. An empty `class _MutantDialog(QDialog)` was added to `workspace_tabs.py`.
   The foreground walk failed with `defined ['NewCaseDialog',
   'WorkspaceQuestionDialog', '_MutantDialog'], opened ['NewCaseDialog',
   'WorkspaceQuestionDialog']`.

4. A function calling `QMessageBox.warning(None, "Planted", "A stock dialog")`
   was added to `workspace_tabs.py`, after the review below. Both tests
   failed, the foreground walk with `defined ['PySide6.QtWidgets.QMessageBox',
   'anesthesia_sim.app.qt_widgets.NewCaseDialog',
   'anesthesia_sim.app.workspace_tabs.WorkspaceQuestionDialog']` and the
   opened list without the message box.

`src/` was restored after each check, and `git status` showed it unchanged.

**Blind review, 2026-11-28.** Both passes named one gap. A dialog built from
Qt's own classes, such as `QMessageBox`, `QFileDialog` or a plain `QDialog`,
was not in the list of dialogs the tests must open, though the documents said
the tests fail on any dialog the interface defines. `interface_dialog_classes`
now also parses each module of `anesthesia_sim.app` for a call that builds one
of Qt's dialog classes, or a static call on one. A call on `QDialog` itself,
such as a base method, builds nothing and is not counted. The second pass also
noted that two dialogs of one name in two modules counted as one, so dialogs
are now compared by module and class name. It also noted that an abstract
base class shared by two dialogs could never be opened as itself and would
fail both tests. That was left as it is: the failure is loud, so a developer
adding such a base decides then how the tests treat it. The second pass's
other finding was in `PL-NVT4`'s brief, which named a list frame the
interface does not draw, and that brief was corrected.

**Documents checked:** `docs/INTERFACE.md` § "The code and tests behind the
color requirements" (both test paragraphs updated), `.claude/rules/ui-color.md`
(updated), `tools/contrast_check.py` (comments and docstring updated),
`docs/apparatus.md` § on `contrast_check.py` (describes the requirement table,
not the walk's reach, so unchanged), `docs/ARCHITECTURE.md` (lists
`NewCaseDialog` in `qt_widgets.py`, still true) and `docs/VERIFICATION.md`'s
hazard table (does not describe the walk).
