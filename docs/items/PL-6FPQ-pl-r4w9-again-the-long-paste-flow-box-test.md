---
id: PL-6FPQ
title: PL-R4W9 again: the long-paste flow box test alone failed on CI at 8653c813 (PL-73TD, a test-only branch) and passed at the next commit
status: untriaged
added: 2026-12-10
filed-pr: 2425
---

**Problem.** PL-R4W9 again: the long-paste flow box test alone failed on CI at 8653c813 (PL-73TD, a test-only branch) and passed at the next commit

**What was seen, 2026-12-10.** On pull request #2425 (PL-73TD), the `checks-part-1` job 149047171464 of run 48516306981, at head `8653c813` (a merge of main at `4babd309`), failed one test on worker `gw7`: `tests/integration/simulation_view/test_simulation_view_page.py::test_a_long_paste_in_the_flow_box_leaves_the_window_as_wide_as_it_was`, at `assert shown is not None` on line 1282, so the refused setting's banner never appeared. The other 5,878 tests of that part passed, the three banner cases PL-R4W9 lists among them. The branch changes test limits and the test setup's approx check, and nothing under `src/` or in that test file. The next commit, `edab9a0f`, which changed no file, passed the same part. This is the second time the test has failed this way, and the first time it failed without the three banner cases beside it.
