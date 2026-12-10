---
id: PL-6B5T
title: Two tests of the run surfaces failed once in the full check with a Qt wrapper error while an old dashboard was deleted, and passed when the suite ran again
priority: P2
effort: M
status: done
classes: defect, test
feature: qt-teardown-crashes
milestone: v0.7.0
touches: tests/integration/test_run_surfaces.py, src/anesthesia_sim/app/pinned_heading.py, src/anesthesia_sim/app/qt_widgets.py
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-07
closed: 2026-12-08
pr: 2410
filed-pr: 2393
payoff: the full check does not fail at random on correct work, so a failure it reports is believed
---

**Problem.** On 2026-12-07 the full check on `claude/project-thread-2aiwxd` at `71b2cf8e` failed two tests in `tests/integration/test_run_surfaces.py`, `test_a_dial_moved_in_one_view_sets_the_run_and_moves_the_dial_in_the_other` and `test_replacing_one_of_two_views_leaves_the_other_drawing`, run on one worker of `pytest -n 16 --dist worksteal`. Both failed while `_shown_view` deleted the previous dashboard and built a new one. The first traceback ends in `SystemError: <method-wrapper '__init__' of _PinAfterResize object> returned NULL without setting an exception`, raised by `super().__init__(box)` in `pinned_heading._PinAfterResize`. The second ends in `FocusRing.eventFilter` in `src/anesthesia_sim/app/qt_widgets.py`, where `event.type()` meets an event whose wrapper says "Internal C++ object (PySide6.QtCore.QEvent) already deleted". The file alone passed (4 tests), and the whole suite run again the same way passed 13,728 tests. So the fault is in teardown and depends on the order the workers ran the tests in. It looks like the stale wrapper faults `PL-2D9Z` recorded, where a wrapper was reused for a new object at a freed address.

**Why it matters.** A check that fails at random on correct work is retried, and a retry that passes hides a real failure the next time.

**Measured 2026-12-07: it failed again, and only under the full check's command.** `bin/docket verify --self PL-YXBZ` ran `make check` at `d670c9f9`, and the same two tests failed, with 13,726 passing. So the full check on this branch failed in two of its three runs that day. To see whether the branch causes it, the whole suite was then run twice on `main` at `8589c41b` and twice on the branch with `main` merged in (`cb7ecdf1` plus the branch), each with `uv run pytest -q -n 8 --dist worksteal -p no:cacheprovider` in a 4-processor container. All four runs passed: 13,710 tests on `main` and 13,728 on the branch. The full check's own command adds `--cov=anesthesia_sim.core --cov-branch --cov-fail-under=100`. A fifth run with those flags, on the branch after `main` moved to `8d8ef766` and was merged in again, also passed, with 13,731 tests, and a sixth with the same flags after `main` moved to `8c88e096` passed with 13,739. So in eight runs that day the two tests failed twice, both times inside `make check`, and the five runs on the branch since have passed. Whether `main` fails the same way under the full check's command is unmeasured. GitHub's checks passed on the branch at `4724f8e4`.

**Measured again 2026-12-07, on `claude/project-thread-q1imbu`.** `make check` ran the whole suite once at `baed9398` plus that branch's uncommitted test edits, and the two tests passed, with 13,748 passing and 3 skipped. That branch's own earlier `make check` stopped at the formatting check before any test ran. The thread that triaged this item left it ready for a session that can give it the investigation in § "Next step".

**Next step.** Reproduce it by running `tests/integration/test_run_surfaces.py` after the tests that ran before it on that worker, find which object outlives its dashboard, and say whether PySide6 6.12's fixes reach it. The branch's change at the time added two signal connections to the setting box, and a probe that deleted a window holding the box found neither ran during the teardown.

**Done when.** The two tests no longer fail in the full check's own command, shown by a cause found and fixed with a test that fails without the fix, or the brief records what reproduction was tried and what it found, so the next session starts from there.

**Generator check.** The fact misread is when a Qt object's Python wrapper may still be used after its C++ object is deleted, during the teardown of a dashboard. `PL-Q18P` and `PL-CW51`, both done, were other faults of teardown in the `qt-teardown-crashes` feature, but each had its own cause, and no head's `misread:` names this fact (`bin/docket generators --misread`, read 2026-12-07). So it is a one-off until a cause is found that the other two share.

**Checked 2026-12-08: not reproduced, and one suspected mechanism ruled out.** On `main` at `fe363b39` with PySide6 6.12.0, in a 4-processor container, the full check's own test command (`uv run pytest -n 8 --dist worksteal --cov=anesthesia_sim.core --cov-branch --cov-fail-under=100 -p no:cacheprovider`) ran four times in a row. All four passed, with 13,871 tests each, so the two tests passed in every run. Two full checks the day before, on other branches, also passed both tests. A probe then tested the suspected mechanism, that an event filter receives a Python wrapper left over from an earlier event at a reused address. It kept every `QEvent` wrapper an event filter received over 3,000 resizes and child deletions. The events came from only 4 addresses, so addresses were reused 2,998 times, and each time the filter received a fresh wrapper. No kept wrapper was handed back, and no wrapper the filter received was already deleted. So the wrapper reuse that `PL-2D9Z` recorded does not reach an event filter's `event` argument in this PySide6 version, and the cause is elsewhere. The repeat script and both probes are in the project's shared folder, `v0.7.0/pl-6b5t/`. The next session should start from the failing worker's test order, which only the original run's log could give, and should test `_PinAfterResize`'s construction during a dashboard's deletion, which the first traceback names.

**How it was found.** The full check of `PL-YXBZ`'s closing commit, 2026-12-07.
