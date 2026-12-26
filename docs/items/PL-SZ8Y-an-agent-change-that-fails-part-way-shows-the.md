---
id: PL-SZ8Y
title: An agent change that fails part way shows the new agent's name over the old agent's simulation
priority: P1
effort: M
status: done
classes: defect, safety
feature: implicit-state-machines
milestone: v0.7.8
touches: src/anesthesia_sim/app/controller.py, src/anesthesia_sim/core/uptake_system.py, src/anesthesia_sim/core/circuit.py, src/anesthesia_sim/core/alveolar.py, src/anesthesia_sim/core/parameters.py, docs/ARCHITECTURE.md, docs/INTERFACE.md, docs/VERIFICATION.md, docs/PARAMETERS.md, docs/machine-abstraction.md, tests/integration/test_failed_start_over.py, tests/integration/controller/test_controller_branching.py, tests/integration/simulation_view, tests/unit/test_controller_branch_refusal.py, tests/unit/test_controller_new_run.py
added: 2026-12-26
closed: 2026-12-26
pr: 2483
payoff: the agent named on screen is always the agent being simulated, even when changing it fails
tests: tests/integration/test_failed_start_over.py::test_a_failed_read_of_the_patient_s_file_leaves_the_old_agent_named_and_playing, tests/integration/test_failed_start_over.py::test_an_agent_change_that_fails_at_any_call_that_builds_the_new_run_changes_nothing, tests/integration/test_failed_start_over.py::test_a_failed_agent_change_leaves_a_stopped_run_stopped_for_the_same_reason, tests/integration/test_failed_start_over.py::test_an_agent_change_calls_only_methods_that_clear_after_its_first_write, tests/integration/test_failed_start_over.py::test_an_agent_change_reads_each_data_file_once
---

**Problem.** An agent change that fails part way shows the new agent's name over the old agent's simulation

**What happens.** When reading the reference adult's data file fails once during a change from sevoflurane to desflurane, the screen says Desflurane while sevoflurane goes on being simulated. The 1 MAC value (1.8%), the vaporizer's maximum (8%) and the blood:gas coefficient (0.65) are all sevoflurane's. 300 s later the alveolar value shown was 0.8840%, where desflurane at that dial gives 1.0756%. Reset does not repair it. The banner says "The simulation is unchanged and keeps its previous setting", which is false.

**Cause.** `SimulationController._build_state` writes the new agent's id and name, and then calls `load_reference_adult_parameters()`, which reads a file and can raise. The comment above those lines says that nothing after that point can be refused.

**The same method, smaller.** `set_agent` pauses the run and forgets which marks it has reached before `_build_state` can refuse. So a refusal of the new agent's file leaves a playing run paused under the same "unchanged" banner.

**Why it matters.** The agent's name is wrong on every value, and nothing on screen says so. It needs a file read to fail at one moment in a session in which the same read has already worked, so it is unlikely. The same half-finished change follows a Ctrl-C or a lack of memory at that line.

**Related.** `PL-MVCF` handled a start-over that fails after the run is replaced. Its test raises later than this window.

**Design, 2026-12-26: build the new run whole, then replace the old one.** Abrahams ("Exception-Safety in Generic Components", https://boost.org/doc/libs/1_34_0/more/generic_exception_safety.html, read to section 8) calls this the strong guarantee: an operation completes, or it leaves "the program state exactly as it was before the operation started". The way to it is to do everything that can fail on a new copy, and then to swap it in with steps that cannot fail. `reset` already reads its settings record first for this reason (`PL-M4M0`).

1. **In `_build_state`, work out every value into a local name before the first write.** That includes `mac_for_patient(agent_parameters, load_reference_adult_parameters())`, the `SimulationState` and the `RunDefinition`. After the first write there are only plain assignments.
2. **The agent's five facts become one frozen record:** its id, its shown name, its MAC, its MAC-awake and its vapour per liquid volume. They are five attributes today, written one after another and compared one by one when a branch opens. One assignment cannot leave the name of one agent over the MAC of another.
3. **`set_agent` pauses the run and forgets its reached marks only after `_build_state` has returned.** So a refusal leaves a playing run playing, which is what the banner already says.
4. **`runs_discarded` still goes up with the first write**, so the interface withholds the old values exactly when they have gone. Correct its docstring and the comment in `_build_state`, which now becomes true.

**Not changed.** `reset` on a branch can still be interrupted between clearing and reopening. Nothing there reads a file, the refusal is visible, and `PL-TFLW` removes the interruption that was found.

**Before the v0.8.0 build.** That release builds the patient from age, sex, height and weight, so the same method gains more to read. Land this first.

**Done when.** `_build_state` has no call that can fail after its first write, the agent's facts are one record, and a test makes each file read and each constructor in the method fail in turn. After each, the old agent's name, MAC, vaporizer maximum, coefficients, marks, clock and running state are unchanged, and the next steps give the same values as a run that was never asked to change.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), by making the read fail once in the real dashboard.

**Built 2026-12-26.** As designed, with these differences:

1. The three data files are read once for each new run. `load_uptake_system_parameters` returns them as one record, and `AgentUptakeSystem.from_parameters` builds the system from it. The first version still read the agent's and the patient's file twice, once for the system and once for the MAC on screen, so a file edited between the two reads could have given two MACs. `for_agent` remains, and calls both.
2. The run's stop and the clearing of its reached marks are in `_build_state`, after its first write, and not in `set_agent` after it returns. The constructor and an agent change then clear the same things in one place.
3. Three things follow the first write and are more than an assignment of a built value: the run is marked as stopped, and `_forget_reached_marks` and `_clear_control_timeline` write empty values. A test names those two calls and fails if another is added.
4. `reset` counts the discarded run before it pauses, so that the count's docstring is true of it too.

**Changed after the reviews, all at `xhigh`.** Two blind reviews and one review that tried to break the change. Fixed: the second read of the files (above); three existing tests that replaced a function in a module that no longer imports it; the new `core/` record, which lacked the decorator that every record there needs; a test that passed on the old code, because it counted only one of the reads; and two documents that described the old route. The tests now also cover a run that a failure stopped and a run that stands on a mark, where a refused agent change must leave the reason for the stop.

**Not changed.** Ctrl-C during the few assignments after the first write could still leave the new agent's name over the old simulation. It was reached only by placing the interruption at a chosen line. `PL-TFLW` stops Ctrl-C from arriving inside a slot.

**Shown to fail without the fix.** `tests/integration/test_failed_start_over.py` was run with `src/` as it was before the change, and 7 of its 10 tests failed, which include all the new ones. Three deliberate faults in the new code were each caught: clearing the failure before the files are read, clearing the halt on a mark before they are read, and reading the files twice.

**Added after the first closing check.** Thirteen small deliberate faults in the changed lines passed the unit tests, because only the slower tests cover those lines. `tests/unit/test_controller_new_run.py` and one more changed field in `tests/unit/test_controller_branch_refusal.py` now catch them. One condition that could never matter was removed: a branch is built from its parent's agent id, so comparing the two ids needs no exception.

**Effort.** The build ran at `high`, because the thread was started at that level, and the fixes after the second review at `xhigh`. The reviews ran at `xhigh`.

**Documents checked.** `docs/ARCHITECTURE.md`, `docs/INTERFACE.md`, `docs/VERIFICATION.md`, `docs/PARAMETERS.md` and `docs/machine-abstraction.md` name the new method where they said which code gives a run its file values. `docs/MODEL.md` needed no change: no equation, parameter or displayed value changed.
