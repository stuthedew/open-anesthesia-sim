---
id: PL-R4W9
title: Four refused-setting banner tests failed together once on CI and passed on the next run, so their Tab focus-out may depend on which tests ran before them
status: untriaged
added: 2026-12-10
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

**Done when.** The four tests make their refusal without depending on which window is active, or the cause of the one-off failure is found and fixed. A run that makes another window active before them shows that they still pass.
