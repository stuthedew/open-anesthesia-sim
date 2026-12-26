---
id: PL-X54B
title: A test of the dark appearance fails now and then on GitHub because part of the page's scroll bar is still drawn dark after the app sets its own colors
status: untriaged
added: 2026-12-26
filed-pr: 2457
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
