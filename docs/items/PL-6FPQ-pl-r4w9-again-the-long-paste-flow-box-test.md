---
id: PL-6FPQ
title: PL-R4W9 again: the long-paste flow box test alone failed on CI at 8653c813 (PL-73TD, a test-only branch) and passed at the next commit
priority: P3
effort: S
status: done
classes: defect, test
feature: fewer-red-runs
milestone: v0.7.4
touches: tests/integration/simulation_view/test_simulation_view_page.py
added: 2026-12-10
closed: 2026-12-24
pr: 2442
filed-pr: 2425
payoff: The long-paste test stops failing on branches that did not touch it, so its red run costs no session a second full check run.
tests: tests/integration/simulation_view/test_simulation_view_page.py::test_a_long_paste_in_the_flow_box_leaves_the_window_as_wide_as_it_was
---

**Problem.** PL-R4W9 again: the long-paste flow box test alone failed on CI at 8653c813 (PL-73TD, a test-only branch) and passed at the next commit

**What was seen, 2026-12-10.** On pull request #2425 (PL-73TD), the `checks-part-1` job 149047171464 of run 48516306981, at head `8653c813` (a merge of main at `4babd309`), failed one test on worker `gw7`: `tests/integration/simulation_view/test_simulation_view_page.py::test_a_long_paste_in_the_flow_box_leaves_the_window_as_wide_as_it_was`, at `assert shown is not None` on line 1282, so the refused setting's banner never appeared. The other 5,878 tests of that part passed, the three banner cases PL-R4W9 lists among them. The branch changes test limits and the test setup's approx check, and nothing under `src/` or in that test file. The next commit, `edab9a0f`, which changed no file, passed the same part. This is the second time the test has failed this way, and the first time it failed without the three banner cases beside it.

**Why it matters.** This run cost pull request #2425 a second full run of its
checks for a fault that was not in its branch, and it showed that the long-paste
test can fail on its own, so the cause is not something the four tests share
beyond the Tab.

**Done when.** `PL-R4W9`'s fix lands, and the long-paste test makes its refusal
without depending on which window is active.

**Closed 2026-12-24 with `PL-R4W9`.** The cause is the one `PL-R4W9` records: a
Tab sent to the fresh gas flow box moves no focus while another window is the
active window, so the box never leaves and never refuses. The long-paste test
now sends the box the focus-out event that Qt delivers on a real Tab.

**Generator check.** This is the same fault as `PL-R4W9`, at the same site,
seen on a later run while that item was still open, so it is a second report of
one defect and not a re-entry of a fix that failed. `PL-R4W9`'s brief holds
the Generator check for all three items that misread the fact that Qt acts on a
key press only in the active window, and says where the head belongs,
`PL-BMC3`.
