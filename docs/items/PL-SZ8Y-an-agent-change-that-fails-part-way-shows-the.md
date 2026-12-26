---
id: PL-SZ8Y
title: An agent change that fails part way shows the new agent's name over the old agent's simulation
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/app/controller.py, tests/integration/test_failed_start_over.py
added: 2026-12-26
---

**Problem.** An agent change that fails part way shows the new agent's name over the old agent's simulation

**What happens.** When reading the reference adult's data file fails once during a change from sevoflurane to desflurane, the screen says Desflurane while sevoflurane goes on being simulated. The 1 MAC value (1.8%), the vaporizer's maximum (8%) and the blood:gas coefficient (0.65) are all sevoflurane's. 300 s later the alveolar value shown was 0.8840%, where desflurane at that dial gives 1.0756%. Reset does not repair it. The banner says "The simulation is unchanged and keeps its previous setting", which is false.

**Cause.** `SimulationController._build_state` writes the new agent's id and name, and then calls `load_reference_adult_parameters()`, which reads a file and can raise. The comment above those lines says that nothing after that point can be refused.

**The same method, smaller.** `set_agent` pauses the run and forgets which marks it has reached before `_build_state` can refuse. So a refusal of the new agent's file leaves a playing run paused under the same "unchanged" banner.

**Why it matters.** The agent's name is wrong on every value, and nothing on screen says so. It needs a file read to fail at one moment in a session in which the same read has already worked, so it is unlikely. The same half-finished change follows a Ctrl-C or a lack of memory at that line.

**Related.** `PL-MVCF` handled a start-over that fails after the run is replaced. Its test raises later than this window.

**Done when.** Every value is worked out before the first one is written, so that a failure leaves the old run whole and still playing, and a test fails the file read and finds the old agent's name, values and running state.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), by making the read fail once in the real dashboard.
