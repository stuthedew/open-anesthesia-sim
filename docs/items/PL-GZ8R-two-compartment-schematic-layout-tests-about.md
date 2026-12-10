---
id: PL-GZ8R
title: Two compartment schematic layout tests about the too-small notice failed together once on CI on 2026-12-10 (run 48512182929, merge 5fa0fafc) and passed on the next head and under DejaVu Sans locally, so they may depend on which tests ran before them
status: untriaged
feature: fewer-red-runs
added: 2026-12-10
filed-pr: 2432
---

**Problem.** Two compartment schematic layout tests about the too-small notice failed together once on CI on 2026-12-10 (run 48512182929, merge 5fa0fafc) and passed on the next head and under DejaVu Sans locally, so they may depend on which tests ran before them

**Where it was found.** The v0.7.0 release pull request (`#2430`), job 149032960236 in run 48512182929, which tested merge `5fa0fafc` of head `b195016b` into `3eabaf3c`. That branch changed no file under `src/` or `tests/`.

**What failed.** `tests/integration/test_compartment_schematic_view.py::test_an_area_with_room_for_the_whole_notice_but_not_the_pinned_row_too_keeps_the_advice` and `::test_a_settle_leaves_the_keyboard_focus_on_the_axis_top_control_over_the_too_small_notice`, both on worker gw1, each at `assert notice is not None`: the Area that `_beside_the_branch_with_the_line(..., 600)` builds had no too-small notice. 2 failed, 8839 passed.

**What did not reproduce it.** The next head (`db9251ca`) passed every check. Locally, under a fontconfig file that rejects Inter so Qt draws in DejaVu Sans as the runners do, both tests passed alone and with the whole file (40 passed), at `b195016b` and at `db9251ca`.

**Done when.** The cause is found, such as a window or font state left by an earlier test on the same worker, and the tests set up what they assert on whatever ran before them; or a record says why the cause could not be found.
