---
id: PL-BMC3
title: The flow box's refusal on a keyboard workspace switch failed once in CI's part 1 with code and tests that had passed
status: untriaged
added: 2026-12-10
filed-pr: 2427
---

**Problem.** The flow box's refusal on a keyboard workspace switch failed once in CI's part 1 with code and tests that had passed

**What happened, 2026-12-10.** On pull request #2427 (PL-029, the "i" button that names the agent's ISO 5360 color), the `checks-part-1` job on head e2e3b8f8 failed one test, `tests/integration/simulation_view/test_simulation_view_page.py::test_a_workspace_switch_from_the_keyboard_reports_a_flow_left_in_its_box`, with `assert None == 'Setting refused — the fresh gas flow box held "6,5", ...'` at line 1237: after Ctrl+Page Down with "6,5" in the flow box, the run showed no refusal notice. The job log is https://github.com/stuthedew/open-anesthesia-sim/actions/runs/48546045411/job/149150366283.

**Why it looks like chance and not the change.** The same job passed on the previous head, 01881fea. Between the two heads only `tests/integration/test_compartment_schematic_view.py` and the PL-029 item changed, and `pytest --collect-only --part 1/2` puts neither of the two changed schematic tests in part 1, so part 1 ran the same 5,904 tests against the same application code both times. Locally the test passed in Inter and in DejaVu Sans, the whole file passed in DejaVu Sans, and 24 runs of the test alone, 12 at a time on 4 cores, all passed. The test carries `needs_active_window`, and CI runs it under `pytest-xdist` with `--dist worksteal`, so which tests share its worker, and in what order, changes from run to run.

**What to find.** Whether the box's check, which the switch posts before it deletes the old Views, can lose the race to the deletion or to a focus change when the worker is loaded, as the test's docstring says the running application never allows. If it can, the application could drop a refused entry without a word, which the safety standard treats as a defect, not as test noise.
