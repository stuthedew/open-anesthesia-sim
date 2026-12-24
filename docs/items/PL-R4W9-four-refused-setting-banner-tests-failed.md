---
id: PL-R4W9
title: Four refused-setting banner tests failed together once on CI and passed on the next run, so their Tab focus-out may depend on which tests ran before them
priority: P2
effort: S
status: done
classes: defect, test
feature: fewer-red-runs
milestone: v0.7.4
touches: tests/integration/simulation_view/test_simulation_view_page.py, tests/integration/simulation_view/simulation_view_support.py, tests/integration/simulation_view/test_simulation_view_controls.py, tests/integration/test_interface_wording.py
added: 2026-12-10
closed: 2026-12-24
pr: 2442
payoff: A red check run on a branch means the branch broke something, instead of costing a session a second full run to find out that it did not.
tests: tests/integration/simulation_view/test_simulation_view_page.py::test_a_flow_left_in_its_box_is_refused_while_another_window_is_active
---

**Problem.** Four refused-setting banner tests failed together once on CI and passed on the next run, so their Tab focus-out may depend on which tests ran before them

**What was seen, 2026-12-10.** On pull request #2423 (PL-02Z0), the `checks-part-1` job of run 48508140224, at head `6e585fe9`, failed these four tests on worker `gw3`:

1. `tests/integration/simulation_view/test_simulation_view_page.py::test_the_run_s_banner_moves_each_lesson_no_further_than_its_own_height[Induction-1440-900-refused setting]`
2. the same test at `[Maintenance-1366-768-refused setting]`
3. the same test at `[Maintenance-1920-1080-refused setting]`
4. `test_a_long_paste_in_the_flow_box_leaves_the_window_as_wide_as_it_was`

In each, the refused setting's banner never appeared: `_show_the_banner` found the notice widget hidden, and the long-paste test found `notice()` returning `None`. The halted-run cases of the same banner test passed. The branch changed only the concentration chart, and nothing it changed reaches the flow box or the banner.

The next run, 48509524351 at `3e6b75a9`, passed all four. So did a local run of the same tests alone, in the container's font and in DejaVu Sans, and a local run of the whole of CI's first part with CI's own arguments (`-n 8 --dist worksteal --part 1/2`) in DejaVu Sans, which passed 5,871 of 5,871.

**What the four share.** Each refuses a typed fresh gas flow by sending a Tab to the flow box (`_refuse_a_typed_flow`, or `QTest.keyClick(flow.entry, Qt.Key.Key_Tab)` in the long-paste test). The box applies its typed value when it loses focus (`focusOutEvent` in `src/anesthesia_sim/app/qt_widgets.py`), and that is when it refuses one. Qt's documentation for `QWidget::setFocus` (https://doc.qt.io/qt-6/qwidget.html) says it gives a widget the focus only if the widget's window is the active window, and otherwise when that window becomes active. So a window that an earlier test on the same worker left active in place of the view could keep the box from losing focus at the Tab, and so keep the banner hidden. This is a lead, not a finding: nothing here showed which window was active. `--dist worksteal` moves tests between workers at run time, so the tests that ran before these on `gw3` cannot be read back from the log.

**Checked 2026-12-10** (`PL-2Y1L`). On the macOS CI job, which keeps each test window off the screen so that no window becomes the active window, all four tests failed in its first run, with the same symptom: the refused setting's banner never showed (run 48520392831, job 149061314052). So did the refused-setting case of the banner test at the three other window sizes. That is what this brief's lead predicts for a window that is not active when the Tab is sent. The four now carry the `needs_active_window` marker, which leaves them out on macOS only. On Linux they still run as before, so a fix here still has to make them independent of which window is active. Both blind review passes on `PL-2Y1L` (#2433) noted that a fix which makes the refusal without the Tab, such as by sending the box a focus-out event, would also let the macOS job run the refused setting's banner checks again, which are the only checks of that banner's height in macOS's font. Take the `needs_active_window` marker off these four tests and the other refused-setting cases of the banner test once that is done.

**Seen again, 2026-12-24.** On pull request #2439 (`PL-K1Z5`, the v0.7.3 cut), the `checks-part-1` job 159136723563 of run 51494091921, at head `954fe90b`, failed the banner test's `[Induction-1920-1080-refused setting]` and `[Maintenance-1440-900-refused setting]` cases on worker `gw5`, at `assert shown.isVisible()` in `_show_the_banner`. The other 5,908 tests of that part passed. The branch changes no file under `src/` or `tests/`, and `make check` in a cloud container passed at the same commit. This is the fourth Linux run known to fail this way. The others are the one above, the one `PL-6FPQ` records, and `main`'s own run 48558062649 at `b8196953` on 2026-12-10, whose job 149192583432 failed the `[Maintenance-1440-900-refused setting]` case alone. Each failure on a pull request costs it a second full run of its checks.

**Why it matters.** A test that fails for a reason outside the branch costs the
branch a second full run of its checks, and five runs have now failed this way,
one of them on `main`. A session that meets such a failure has to work out
whether the branch broke anything, which is the cost the failure really
carries. The four tests are also the only checks of the refused setting's
banner height, and they are left out on macOS because of this, so the one font
the project cannot measure any other way goes unchecked for that banner.

**Done when.** The four tests make their refusal without depending on which window is active, or the cause of the one-off failure is found and fixed. A run that makes another window active before them shows that they still pass.

**Found and fixed 2026-12-24.** The lead in this brief is confirmed. A probe
built the Induction Workspace at 1440 by 900 with a second window made the
active window, typed "6,5" in the fresh gas flow box and sent the Tab. The run's
banner read `None`: the box never lost the focus, so it never refused. The same
probe sent the box a focus-out event with Qt's own Tab reason instead, and the
banner read "Setting refused — the fresh gas flow box held "6,5", which is not a
number. Use digits, with a point for decimals. Enter 0.0 L/min to 10.0 L/min, in
steps of 0.1 L/min. The simulation is unchanged and keeps its previous setting.",
with the box hidden as a Tab leaves it. So the failure is not an ordering of
tests at all. It is that `QWidget.setFocus` does nothing while the box's window
is not the active window, and one earlier test leaving another window active is
enough.

The fix sends the box the focus-out event that Qt itself delivers on a Tab, so
the box applies or refuses its text through the same `focusOutEvent` as before,
with nothing resting on which window the platform has activated. Qt's own
handling of Tab keeps its test in
`tests/integration/test_qt_widgets.py::test_a_tab_out_of_the_box_with_text_that_is_not_a_step_drops_it_and_reports_it`,
which runs in a window it activates itself and covers Tab and Backtab both.
`PL-6FPQ` records the third of the four runs and closes with this.

**Generator check.** One fact, which this item, `PL-6FPQ` and `PL-BMC3` each
misread: Qt acts on a key press only in the active window. It gives a widget
the keyboard focus only while that widget's window is the active window
(`QWidget::setFocus`, https://doc.qt.io/qt-6/qwidget.html), and a window
shortcut "is active when its parent widget is a logical subwidget of the active
top-level window" (`Qt::ShortcutContext`, https://doc.qt.io/qt-6/qt.html, read
2026-12-24). So a test that drives the interface with a key press depends on
which window the platform has made active, which no test controls while the
suite runs many tests in one process. No head states that fact. The head
belongs on `PL-BMC3`, the one of the three still open, and the session that
triages it writes the `root-cause-of`, `misread` and `generator` fields there;
this session recorded the fact here instead of claiming `PL-BMC3`, because a
claim it left behind would make that session skip the item. The fix here sends the
box the focus-out event that Qt delivers on a real Tab, which ends the
dependence for the tests named above and for `PL-6FPQ`'s, while `PL-BMC3`'s two
workspace-switch tests still press Ctrl+Page Down, whose action is bound with
`Qt.ShortcutContext.WindowShortcut` in
`src/anesthesia_sim/app/workspace_tabs.py`, and still carry the
`needs_active_window` marker.

**Documents checked before closing, 2026-12-24.** `docs/INTERFACE.md` names
both tests this work changed, in § "The run's notice banner takes its height
from the Areas while it shows" and in the passage on the flow box's refusals.
Neither sentence changes: the test names, the banner heights and what each test
checks are the same, and the document nowhere says that the refused-setting
cases are left out of the macOS job, so nothing in it has become false now that
they run there. `docs/VERIFICATION.md`, `docs/MODEL.md`, `docs/ARCHITECTURE.md`,
`docs/WORKING_NOTES.md`, `README.md`, `docs/apparatus.md` and `docs/worker.md`
say nothing about the active window or the marker. `tests/conftest.py`'s account
of the marker still holds, because four tests still carry it: the two
workspace-switch tests of `PL-BMC3` and two in
`tests/integration/test_compartment_schematic_view.py`.

**The run on `main`, read from the forge on 2026-12-24**, which confirms the
paragraph above from the run's own logs. Run 48558062649, pushed to `main` at
`b8196953` on 2026-12-10, failed its `checks-part-1` job (149192583432) on one
test:
`test_the_run_s_banner_moves_each_lesson_no_further_than_its_own_height[Maintenance-1440-900-refused setting]`,
at `assert False`, with 5,902 other tests passing. That is the refused setting's
banner again, on a commit nobody could blame for it. Five runs are now known to
have failed this way: 48508140224 (#2423), 48516306981 (#2425, `PL-6FPQ`),
48546045411 (#2427, `PL-BMC3`), this one, and 51494091921 (#2439).

**Two more tests carried the same fault, found by this branch's review pass on
2026-12-24.**
`test_a_flow_left_in_its_box_as_text_that_is_not_a_step_is_reported_in_the_banner`
in `tests/integration/simulation_view/test_simulation_view_controls.py` and the
"a typed value left refused" scenario of
`tests/integration/test_interface_wording.py`, which
`test_every_string_the_view_shows_is_on_the_approved_list` reads, each typed
"6,5" and left the box with a Tab, and the helper that shows each window,
`_shown_view`, calls `show()` and `processEvents()` without activating it. Both
assert the refusal, so both could have failed the same way on a branch that
changed nothing they read. The helper now lives in
`tests/integration/simulation_view/simulation_view_support.py` as
`_leave_the_box`, which all three files read, so there is one statement of how a
test leaves a setting box. All 181 tests of the three files pass
(`uv run pytest -q -p no:randomly`, 2026-12-24).
