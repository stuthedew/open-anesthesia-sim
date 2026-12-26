---
id: PL-5D7P
title: A test of the Workspace tabs ends with the mouse button held, so a later test of a typed setting can fail
priority: P3
effort: S
status: done
classes: defect
milestone: v0.7.7
touches: tests/integration/test_workspace_tabs.py, tests/conftest.py, tests/integration/test_mouse_button_release.py
deferred-from: v0.8.0 - found on 2026-12-26 in a failed check of PL-P9SG; a fault in a test, not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2466
filed-pr: 2466
payoff: a test that leaves a mouse button held fails itself, not a later test
tests: tests/integration/test_mouse_button_release.py::test_a_button_is_held_from_its_press_to_its_release, tests/integration/test_workspace_tabs.py::test_a_double_click_renames_in_place_and_return_takes_the_name, tests/integration/test_mouse_button_release.py::test_the_fixture_fails_the_test_that_leaves_a_button_held_and_not_the_next
---

**Problem.** A test of the Workspace tabs ends with the mouse button held, so a later test of a typed setting can fail

**What happens.** `test_a_double_click_renames_in_place_and_return_takes_the_name` in `tests/integration/test_workspace_tabs.py` sent a double click with `QTest.mouseDClick`, which presses the button a second time and does not release it. Qt then takes the left button as held for the rest of the test process. A setting's box that drops what was typed in it reports that after the button is released (`AfterMouseRelease`), so a later test of such a report finds none. The two tests met in one process on pull request #2461, and `test_each_shipped_workspace_keeps_its_lesson_in_view_in_every_page_state[Maintenance-1440-900-a refused setting]` failed there. Running the two in that order on `main` fails in the same way.

**Why it matters.** The check that has to pass before a merge fails on a change that did nothing wrong, on the few runs that put the two tests together, and it names the wrong test.

**Done when.** The test releases the button, and a test that ends with a button held fails itself.

**Built 2026-12-26.** The test releases the button. An autouse fixture in `tests/conftest.py`, `_mouse_button_released`, fails any test that ends with a button held, so the next one is named where it is made. With the release taken out again, the fixture fails the test that left the button held. All 1,924 integration tests passed with the fixture in place, so no other test leaves a button held.

**Documents checked.** `docs/ARCHITECTURE.md` and `docs/VERIFICATION.md` name none of these tests or fixtures.

**Generator check.** Not a generator. One test left a button held, and the fixture now makes any other test that does so fail by name.

**Closing check.** `bin/docket verify --self PL-DV2W PL-5D7P` passed 15,082 tests and failed one: `docket.toml` did not list `tests/integration/test_mouse_button_release.py` among the workflow files. It is listed now, and `tests/unit/test_workflow_paths_check.py` passes.
