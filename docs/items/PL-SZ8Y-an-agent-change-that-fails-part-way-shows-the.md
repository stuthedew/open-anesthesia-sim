---
id: PL-SZ8Y
title: An agent change that fails part way shows the new agent's name over the old agent's simulation
priority: P1
effort: M
status: ready
classes: defect, safety
feature: implicit-state-machines
touches: src/anesthesia_sim/app/controller.py, tests/integration/test_failed_start_over.py
added: 2026-12-26
payoff: the agent named on screen is always the agent being simulated, even when changing it fails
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
