---
id: PL-2DMD
title: In a window 1136 by 760 px, each readout card's large value overlaps the multiple-of-MAC line under it, and the bottom of a value such as 0.00% is cut off, seen under the offscreen test font with and without PL-NVT4's style; confirm on a real display
priority: P1
effort: S
status: done
classes: defect, safety
feature: interface-design-review
milestone: v0.7.0
touches: src/anesthesia_sim/app/simulation_view.py, tests/integration/simulation_view/test_simulation_view_readouts.py, docs/INTERFACE.md, ROADMAP.md
added: 2026-11-29
closed: 2026-12-05
pr: 2392
filed-pr: 2388
payoff: a user never sees a readout value with the foot of its digits cut off, or pressed onto its multiple-of-MAC line, at any window width
tests: tests/integration/simulation_view/test_simulation_view_readouts.py::test_each_readout_value_keeps_its_full_height_at_every_window_width
---

**Problem.** In a window 1136 by 760 px, each readout card's large value overlaps the multiple-of-MAC line under it, and the bottom of a value such as 0.00% is cut off, seen under the offscreen test font with and without PL-NVT4's style; confirm on a real display

**Found 2026-11-29** by the review of `PL-NVT4`'s change, which drew the
dashboard at nine window sizes under the offscreen platform, the smallest of
them 1136 by 760 px. At that size, in every readout card
the large value overlaps the multiple-of-MAC line under it, and the bottom of
the value's glyphs is cut off. The same pixels appear with and without
`PL-NVT4`'s style, so that change did not cause it. The offscreen font only
approximates the font on a real display, so the first step is to confirm it
there, and to find the smallest window size at which it happens. A value
whose digits are cut off can be misread.

**Why it matters.** A readout value is a modelled concentration that a user
reads and compares. With the foot of its digits cut off, "0.08%" and "0.03%"
can look alike, and a value pressed onto the multiple-of-MAC line under it can
be read as part of that line. `CLAUDE.md`'s safety standard counts a correct
number that cannot be read as a safety failure.

**Done when.** At every window width from the narrowest the window allows to
1366 px, each readout panel and its value are laid out at least as tall as
their text needs, in the container's font and in the CI runner's, and a test
fails where one is not.

**Generator check.** A one-off. The fact misread is the height the run rows
above the Areas need at the width they are given, read by one size policy that
took the rows' preferred height for it. `PL-16BG`'s `misread:` states the same
kind of fact for an Area's floor, which the layout model holds. The run rows sit
outside the Areas and read nothing from that model, so this is not an instance
of it. `bin/docket generators --misread` was read for "height", "size", "fit"
and "wrap" on 2026-12-05.

**Cause, found 2026-12-05.** The run rows above the Areas, which hold the
transport row, the readout heading line and the readouts, carried a vertical
size policy of `Maximum`. That caps their height at their preferred height,
which Qt works out as if no line wrapped. Below about 1224 px in Inter and
1320 px in DejaVu Sans, the version-and-model label on the heading line wraps
onto a second line, so the rows needed 15 px more than the cap. The layout took
those pixels from the readout panels: each panel got 96 of its 103 px and each
value 20 of its 27 px. The fix holds the run rows to the top of the band with
an alignment instead of a cap, which gives them the height their width needs.
The records column beside them still decides the band's height where it is
taller, as `PL-HF1B` requires.

**Regression test.** `test_each_readout_value_keeps_its_full_height_at_every_window_width`
in `tests/integration/simulation_view/test_simulation_view_readouts.py`.
Run against the code before the fix with
`QT_QPA_PLATFORM=offscreen uv run pytest -q tests/integration/simulation_view/test_simulation_view_readouts.py -k full_height`,
it fails with "AssertionError: ['Simulated time at 1136 px: panel 96 of 103 px,
value 20 of 27 px', ...". With the fix it passes in Inter and, with the
container's fontconfig set to refuse Inter, in DejaVu Sans.

**Mac check, 2026-12-05.** A throwaway workflow on this branch ran the readout
tests on GitHub's `macos-latest` runner, under Qt's Cocoa platform in the Mac's
own fonts, with the window kept off the runner's 1024 by 768 px screen. With
the fix, all 22 readout tests passed. With `main`'s
`src/anesthesia_sim/app/simulation_view.py` checked out, the new test failed
with "'Simulated time at 1162 px: panel 86 of 102 px, value 13 of 26 px'",
the same for every panel: on a Mac each value lost half its height
(run 47477360245). The workflow was removed before the pull request merged.

**Docs checked, 2026-12-05.** `docs/INTERFACE.md` § "How the readout row fits
the window's width" now says what a wrapped heading line does to the readouts,
and names the new test. `docs/ARCHITECTURE.md` and `README.md` were searched
for the readout row, the heading line and the run rows' height, and say nothing
this change makes untrue. `ROADMAP.md` places the item on the frozen list.
