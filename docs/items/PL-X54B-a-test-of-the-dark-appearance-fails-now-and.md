---
id: PL-X54B
title: A test of the dark appearance fails now and then on GitHub because a speed test leaves the app's own style on the application that the tests share
priority: P1
effort: S
status: done
classes: defect, infra
milestone: v0.7.7
touches: tests/conftest.py, tests/benchmarks/frame_cost.py, tests/unit/test_shared_application_look.py
deferred-from: v0.8.0 - filed 2026-12-26, after the 2026-12-10 freeze
added: 2026-12-26
closed: 2026-12-26
pr: 2465
filed-pr: 2457
payoff: a pull request is no longer stopped at random by a test that has nothing to do with it
tests: tests/unit/test_shared_application_look.py::test_the_interface_s_own_style_left_behind_is_refused
---

**Problem.** A test of the dark appearance fails now and then on GitHub because part of the page's scroll bar is still drawn dark after the app sets its own colors

**What happened (2026-12-26, pull request #2457, a change to the hooks alone).**
`test_the_chrome_draws_the_theme_rather_than_the_host_palette` in
`tests/integration/test_dark_appearance.py` failed in the second part of the
split suite, with `assert 0.09324065196548419 == 0.0`
(https://github.com/stuthedew/open-anesthesia-sim/actions/runs/51911655998,
commit `76f9cc6f`). It passed on the branch's last complete run before that, at
`f3f361c3`, and on `main` at `9e687856`.

**What is known.** The bar is 14 by 298 px, so the share is 389 of its 4,172
pixels. The palette had already changed when the failing line ran, because the
line above it checks that. The slider is 14 by 26 px, and 364 of its pixels are
dark before the change, so the likely reading is that the slider and its shadow
were still drawn from the host's palette while the rest of the bar was not. That
is inferred from the count, because the test does not keep the image.

**Seen three times on 2026-12-26.** Each run failed with the same share,
0.09324065196548419, so the same 389 pixels stay dark each time. The other two
runs were on a branch that changes the launch instructions
(https://github.com/stuthedew/open-anesthesia-sim/actions/runs/51897848997, 04:49 UTC)
and on pull request #2462, which changes documents and comments alone
(https://github.com/stuthedew/open-anesthesia-sim/actions/runs/51915505381, 07:35 UTC).
A session cannot run a failed job again, because `.claude/hooks/gh_write_guard.py`
refuses that call, so each failure holds its pull request until the next push.

**What was tried.** The test alone passed 48 times out of 48 with six copies
running at once. It passed after each of 25 of the other 26 files directly in
`tests/integration/`, run before it in the same process. The 26th,
`test_area_header_page_scroll.py`, did not finish within 100 seconds, so it is
not ruled out, and neither are the files in the folders below. A pointer resting on the
slider, the groove or an arrow, or a button held down on them, does not cause it.

**Why it matters.** A failure that has nothing to do with a change stops that
change from merging, and teaches a session to run a red job again without
reading it. If the app itself can draw a dark slider in a light window, a user
whose computer is set to Dark can see it.

**Done when.** The cause is named, and the test passes every time or the app is
fixed. A first step is to make the test save the image it measured when it fails.

**Cause, found 2026-12-26.** The app is right, and the bar's palette was fully light. When `tests/benchmarks/test_frame_cost.py` was the first test in its worker to need a `QApplication`, the harness it runs started one and called the app's own `style_application` on it. `InterfaceStyle` then stayed on the application for every later test in that worker. That style fills a scroll bar's handle in `MUTED`, `#59728A`, on purpose (`PL-NVT4`). Its lightness is 113 of 255, so `_dark_share` counts the handle as dark. `--dist worksteal` decides which worker runs which tests, so the two met only now and then.

**How it was shown.**

- With `InterfaceStyle` installed, the test measures 0.09324065196548419, which is every failure's value to the last digit.
- `pytest tests/benchmarks/test_frame_cost.py tests/integration/test_dark_appearance.py` failed with that value before the fix, and passes after it.

**What was ruled out.** A race while Qt draws: the check passed about 60,000 times on this container's x86 processor under load, and about 115,000 times on one of GitHub's ARM runners. A dark slider left over from the host's palette, which the paragraph above inferred from the pixel count: with any set of the ten declared roles left dark, the count is never 389. The earlier search ran the other files under `tests/integration/` before the test, and the cause is under `tests/benchmarks/`.

**Fixed 2026-12-26.** `tests/conftest.py` now starts a plain application before a worker's first test, so the harness always finds one running and leaves its style alone. The conftest also compares the application's style and palette before a module's first test with those after its last, and fails that last test when they differ, naming the module. It compares modules and not single tests, because `test_qt_rendering.py` declares the light palette for all of its tests on purpose. A first version compared single tests and failed there. `_dark_share` and its limit are unchanged. The step of saving the image is dropped, because the check names the cause directly.

**Blind review, 2026-12-26 (one pass).** It found that the check compared nothing but the style's name for a module that started the application itself, so a palette left behind there passed. Starting the plain application first closes that gap, and it replaced an earlier fix that started one inside `test_frame_cost.py` alone. The optional finding, to compare the application's font too, is not taken: the three test files that call `setFont` on the application each put the old font back, and no failure has come from it.

**Generator check.** Not a generator: one test left one shared object changed, and the new check refuses the next one.
