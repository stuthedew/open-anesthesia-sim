---
id: PL-2Y1L
title: No test runs on macOS, so a layout that fits the Linux test fonts but not macOS's system font passes every check: five layout tests fail on a GitHub macOS runner that pass on Linux
priority: P1
effort: M
status: done
classes: defect, safety
feature: interface-matches-its-spec
milestone: v0.7.2
touches: .github/workflows/quality.yml, tests/conftest.py, tests/integration/simulation_view/test_simulation_view_page.py, tests/integration/test_compartment_schematic_view.py, tests/integration/test_agent_cost_view.py, tests/integration/test_qt_rendering.py, tests/unit/test_windows_off_screen.py, tests/unit/test_required_checks_check.py, tests/unit/test_main_ci_status.py, docket.toml, docs/INTERFACE.md, docs/ARCHITECTURE.md, docs/items/PL-R4W9-four-refused-setting-banner-tests-failed.md, docs/items/PL-C5TS-a-workspace-s-lesson-loses-room-whenever-other.md
deferred-from: v0.7.0 - safety, deferred on the terms of ROADMAP.md § 'Deferring to the next gate' because its hazard is not live: the one macOS failure that hid a value, PL-H100, closed in #2350, and run 46099466060 of the throwaway macOS workflow after #2346 left only the four failures this brief lists, which move a control 7 px or size an Area 1 px off and hide no value; the release waits only on the owner's test drive (triage 2026-11-28)
added: 2026-11-28
closed: 2026-12-10
pr: 2433
payoff: a layout change that cuts a value on a Mac fails its pull request, as it already does on Linux
tests: tests/unit/test_windows_off_screen.py::test_a_window_is_marked_off_screen_and_keeps_the_size_it_asked_for, tests/unit/test_windows_off_screen.py::test_a_widget_inside_a_window_is_shown_as_before, tests/unit/test_windows_off_screen.py::test_a_second_call_wraps_show_once, tests/integration/simulation_view/test_simulation_view_page.py::test_the_parameter_controls_stand_where_they_did_after_a_tab_switch, tests/integration/simulation_view/test_simulation_view_page.py::test_a_halted_run_s_open_details_move_each_lesson_no_further_than_the_banner_s_height, tests/integration/test_compartment_schematic_view.py::test_an_area_too_short_for_the_line_under_the_axis_top_control_shows_the_too_small_notice, tests/integration/test_compartment_schematic_view.py::test_a_narrower_window_counts_the_rows_the_line_under_the_axis_top_control_takes_there
---

**Problem.** No test runs on macOS, so a layout that fits the Linux test fonts but not macOS's system font passes every check: five layout tests fail on a GitHub macOS runner that pass on Linux

**Measured 2026-11-28**, on the runs `PL-H100` records. Every workflow in `.github/workflows/` runs on Ubuntu, and the tests set Qt's `offscreen` platform (`tests/conftest.py`), so each layout test sees the Fusion style and a Linux font. The project owner uses the app on a Mac, where it draws with the `macos` style and macOS's system font, because the app sets no style.

Run under `cocoa` on a GitHub macOS runner, with each test window kept at its asked size (a throwaway pytest plugin set `WA_DontShowOnScreen` before each window's `show`), five of 162 tests in `test_compartment_schematic_view.py`, `test_agent_cost_view.py`, `test_qt_rendering.py` and `simulation_view/test_simulation_view_page.py` fail:

1. `test_each_shipped_workspace_shows_its_lesson_whole_with_one_run[Maintenance-1366-768]`: the schematic's values are 20 px below the part in view (`PL-H100`).
2. `test_the_parameter_controls_stand_where_they_did_after_a_tab_switch[1920-1080]`: the Parameters Area is at x 1152, 752 px wide, in Default and Induction, and at x 1145, 759 px wide, in Maintenance, so the controls move 7 px on a tab switch.
3. `test_a_whole_view_is_held_at_the_height_it_needs_at_the_width_it_is_drawn[Induction]` and `[Maintenance]`: the Area is 1 px taller than its View needs (391 for 390, 329 for 328).
4. `test_the_parameters_area_is_not_far_taller_than_its_controls[Default-1366-768]`: the Area's scroll box is 153 px for a bound of 152.

Without `WA_DontShowOnScreen` 32 tests fail, because macOS shrinks every window to the runner's 1024 by 768 screen. GitHub's standard runners are free in public repositories, and this one is public.

**Why it matters.** The project owner uses the app on a Mac, and `PL-H100` showed that a layout which passes every Linux test can cut a value there: in the Maintenance Workspace at 1366 by 768, each container's share line was cut through at the schematic's lower edge. So every layout test that holds a required value whole holds it only in the Linux test fonts. `PL-H100` was found only because a session thought to run a throwaway macOS probe.

**Checked 2026-11-28, from the record.** `PL-H100` closed in #2350. Its brief records run 46099466060 of the throwaway `mac-test-drive` workflow, after #2346 merged: `PL-H100`'s test passed under `cocoa`, and the other four failures were the four listed above, failing as before. Those four move the parameter controls 7 px on a tab switch, or size an Area or its scroll box 1 px larger than its bound, and none hides a value.

**What GitHub offers, read 2026-11-28.** GitHub Docs, "GitHub Actions billing" (https://docs.github.com/en/billing/concepts/product-billing/github-actions): "The use of standard GitHub-hosted runners is free:", followed by "In public repositories". "GitHub-hosted runners reference" (https://docs.github.com/en/actions/reference/runners/github-hosted-runners) lists `macos-latest` among the standard runners for public repositories, with 3 M1 cores and 7 GB of memory. "Actions limits" (https://docs.github.com/en/actions/reference/limits) allows 5 concurrent macOS jobs on the Free plan and says that "jobs that run on macOS runners may take longer to start."

**Where to start.** Decide whether a macOS job runs the layout tests on every pull request or on a schedule, and whether the probe's `WA_DontShowOnScreen` belongs in `tests/conftest.py` under `cocoa`. Then fix or re-derive the four smaller failures above. The job is new CI. The pause on new workflow mechanisms that once could have held it ended on 2026-12-07 (`PL-TB24`).

**Decided at triage 2026-11-28: every pull request, not a schedule.** A scheduled run reports a Mac-only break after the change has merged, and that is how `PL-H100` reached `main`. Run only the layout test files listed above, not the whole suite, because macOS jobs start more slowly and only five can run at once on the Free plan. Rule 14 of `.claude/rules/instruction-writing.md` makes this a session's choice, because it changes one internal structure and nothing a user sees.

**Done when.** A macOS job in CI runs the layout test files listed above under Qt's `cocoa` platform on every pull request that runs the test suite, and each of the four failures listed above passes there or has been re-derived for macOS's font, with the reason written in this brief.

**Built 2026-12-10.** `quality.yml` has a `layout-macos` job on `macos-latest`, which named macOS 26 on arm64 that day (https://github.com/actions/runner-images, README, "Available Images", read 2026-12-10). On every pull request that runs the test suite it runs `uv run pytest -n auto -m macos_layout tests/integration` with `QT_QPA_PLATFORM=cocoa`, and the `checks` job fails unless it succeeded. The four layout test files mark every test `macos_layout`. A marker selects them rather than the file paths, because `tools/doc_check.py` reads any existing `.py` path in a workflow's command as a gate script that `make check` must also run. Under `cocoa`, `tests/conftest.py` makes each window carry `WA_DontShowOnScreen` before it is shown, so the window keeps its asked size on the runner's 1024 by 768 screen (`tests/unit/test_windows_off_screen.py`).

**Each failure, on the job's runs** (first run 48520392831, job 149061314052; second run 48529392300, job 149092838187; probe runs 48522839920 and 48529379733 measured the causes):

1. `test_each_shipped_workspace_shows_its_lesson_whole_with_one_run[Maintenance-1366-768]` passes, since `PL-H100`.
2. `test_the_parameter_controls_stand_where_they_did_after_a_tab_switch[1920-1080]` is re-derived. The Area is now at x 1151, 753 px wide, in Maintenance and at x 1152, 752 px wide, elsewhere, so the 7 px move is 1 px. The schematic's least width in macOS's font is 736 px, and with the 17 px kept for its scroll bar its Area needs 753 px, 1 px more than the column's share. The column then widens to what its widest View needs, as it already does at 1366 by 768, and the Area keeps its top and right edges. The test now asks that the Area be the share's width, or the least width of its column where that is wider, with the same top, right edge and height in every Workspace.
3. `test_a_whole_view_is_held_at_the_height_it_needs_at_the_width_it_is_drawn[Induction]` and `[Maintenance]` pass.
4. `test_the_parameters_area_is_not_far_taller_than_its_controls[Default-1366-768]` passes.

**What else the job found, and what was done.**

1. Eleven cases of six tests that press Tab, or type into a box and leave it, failed because a window that is never on screen never becomes the active window, and Tab moves the keyboard focus only in the active window. They carry a new `needs_active_window` marker, and `tests/conftest.py` deselects them under `cocoa` only. Four of them are `PL-R4W9`'s, which now records this.
2. `test_the_concentration_plot_takes_half_its_area_on_a_laptop` failed at 231 of 480 px. The cause was two empty columns of run lines that each cost the plot a 6 px gap, filed and fixed as `PL-57GB`. The plot is 243 px on the second run.
3. Two schematic tests built a window 1366 by 420 and counted from 420 the height that would fit. Under `cocoa` that window came out 431 px tall, though its least height is 319 px, so the second window was 11 px short. They now count from the window's own height.
4. `test_a_halted_run_s_open_details_move_each_lesson_no_further_than_the_banner_s_height[Induction-1440-900]` failed: with the details open, the banner is 172 px on macOS, and the wash-in plot's Area has a view 92 px tall for a 120 px plot. This is the loss `PL-C5TS` records, which waits on the owner's decision, and the same state as two runs compared, whose view is 81 px. `docs/INTERFACE.md` now says so, and the test accepts that one case under `cocoa` only. `PL-C5TS` records the measurements.

**Docs swept 2026-12-10.** Checked against the change: `docs/INTERFACE.md` (the banner paragraph, the halted-details sentences and the schematic's macOS paragraph, all changed), `docs/ARCHITECTURE.md` (the test-platform paragraph, changed; the Qt libraries paragraph, still true), `docs/apparatus.md`, `docs/maintainer.md`, `README.md`, `.claude/skills/pull-request/SKILL.md` and `.claude/skills/docket/modes/start.md` (each names `quality.yml` and stays true), and the docstrings of `tests/conftest.py` and the changed tests.

**Ordered 2026-11-28.** This is the first work after the v0.7.0 cut (project owner, 2026-11-28, ratified, over leaving it to the queue's ordinary order).

**Generator check.** This is the cause `PL-H100` names: every layout test runs in a Linux font and style, so a fit that holds there is never checked in macOS's system font. The fact misread is whether a layout that fits in the test fonts fits in the user's platform font. `PL-H100` is its one member, and one member is not a generator.
