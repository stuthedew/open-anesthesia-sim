---
id: PL-6B5T
title: Two tests of the run surfaces failed once in the full check with a Qt wrapper error while an old dashboard was deleted, and passed when the suite ran again
status: untriaged
feature: qt-teardown-crashes
added: 2026-12-07
filed-pr: 2393
---

**Problem.** On 2026-12-07 the full check on `claude/project-thread-2aiwxd` at `71b2cf8e` failed two tests in `tests/integration/test_run_surfaces.py`, `test_a_dial_moved_in_one_view_sets_the_run_and_moves_the_dial_in_the_other` and `test_replacing_one_of_two_views_leaves_the_other_drawing`, run on one worker of `pytest -n 16 --dist worksteal`. Both failed while `_shown_view` deleted the previous dashboard and built a new one. The first traceback ends in `SystemError: <method-wrapper '__init__' of _PinAfterResize object> returned NULL without setting an exception`, raised by `super().__init__(box)` in `pinned_heading._PinAfterResize`. The second ends in `FocusRing.eventFilter` in `src/anesthesia_sim/app/qt_widgets.py`, where `event.type()` meets an event whose wrapper says "Internal C++ object (PySide6.QtCore.QEvent) already deleted". The file alone passed (4 tests), and the whole suite run again the same way passed 13,728 tests. So the fault is in teardown and depends on the order the workers ran the tests in. It looks like the stale wrapper faults `PL-2D9Z` recorded, where a wrapper was reused for a new object at a freed address.

**Why it matters.** A check that fails at random on correct work is retried, and a retry that passes hides a real failure the next time.

**Next step.** Reproduce it by running `tests/integration/test_run_surfaces.py` after the tests that ran before it on that worker, find which object outlives its dashboard, and say whether PySide6 6.12's fixes reach it. The branch's change at the time added two signal connections to the setting box, and a probe that deleted a window holding the box found neither ran during the teardown.

**How it was found.** The full check of `PL-YXBZ`'s closing commit, 2026-12-07.
