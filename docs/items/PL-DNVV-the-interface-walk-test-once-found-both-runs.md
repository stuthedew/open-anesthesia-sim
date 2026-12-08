---
id: PL-DNVV
title: The interface walk test once found both runs halted by an unexpected error on a fresh dashboard, and its failure message cannot say which error
status: untriaged
touches: tests/integration/test_view_contract.py
added: 2026-12-08
filed-pr: 2416
---

**Problem.** On 2026-12-08, one full `make check` of slice 3 of `PL-LHCL` (branch `claude/project-thread-39pqyp` at e8d6ab83) failed one test: `tests/integration/test_view_contract.py::test_every_registered_view_draws_a_state_alike_whatever_it_drew_before[the whole dashboard]`, at the walk's state "the trunk's Reset asks whether to discard the branch". The first dashboard showed both runs paused. The second dashboard, built over the same runs, showed both runs halted, each with the banner "Simulation stopped — an unexpected error occurred in the simulator, and its cause is not known. ... The values shown are the last completed step." Start was disabled on both. 14,172 other tests passed.

An unexpected error is an exception that the simulator does not raise on purpose (`FailureKind.UNEXPECTED` in `app/failures.py`). Both runs halting together is the path in which `SimulationView.present` cannot draw a frame and halts every run. The walk turns its frame-failing stand-in off before this state, so the stand-in's `RuntimeError` should not be the cause. The exception itself was not recorded anywhere: the banner leaves out the exception's message, the details under the banner were folded, and the walk is a module-scoped fixture, so pytest attached the fixture's logged errors to another test, which passed.

**It did not happen again.** Three later runs of the same tree passed:

1. The test alone: `QT_QPA_PLATFORM=offscreen uv run pytest tests/integration/test_view_contract.py::test_every_registered_view_draws_a_state_alike_whatever_it_drew_before`, 9 passed. The same with a settle step that waits 0.6 s, so that the dashboards' timers fire during the walk: 9 passed.
2. The integration suite with `-n 8 --dist worksteal`: 1,781 passed.
3. The full suite as `make check` runs it, with `-n 8 --dist worksteal` and coverage on `core/`: 14,173 passed.

Runs 2 and 3 logged every error that the simulator logs, under the test that was running. Each one was an error that a test raises on purpose, such as "this frame could not be assembled". None was an unexpected error at this state.

The slice changed no code under `app/`, and nothing under `app/` names the two types it added. The state does not step the model, so the step's new checks do not run in it. So nothing found ties the failure to the slice, and its cause is still unknown.

**What to build.** Make the next occurrence say which exception it was. The walk could record each error that the simulator logs while it shows a state, leave out the ones its own stand-in raises, and fail with the exception's type, message and the state it happened in. Then find and fix the cause from that record.
