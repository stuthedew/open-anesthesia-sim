---
id: PL-TFLW
title: Ctrl-C in the terminal neither closes the app nor stops the run, and can leave the simulation half written
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/app/halt_gate.py, src/anesthesia_sim/app/main.py, src/anesthesia_sim/core/uptake_system.py, src/anesthesia_sim/app/controller.py, tests/unit/test_halt_gate.py, tests/unit/test_state_capture.py
added: 2026-12-26
---

**Problem.** Ctrl-C in the terminal neither closes the app nor stops the run, and can leave the simulation half written

**What happens.** When the app was started from a terminal, Ctrl-C there raises `KeyboardInterrupt` inside whatever slot is running. Qt prints it and carries on, so the app stays open and the run keeps playing from wherever the interrupted code stopped. `halt_gate` catches `Exception`, and `KeyboardInterrupt` is not one.

**What that can leave behind.** Two places write several values in a row that only make sense together.

1. **The stored step matrix.** `AgentUptakeSystem._step_propagator` writes the squaring count, the matrix and then the settings they belong to. Interrupted between the last two, and with the dial then put back, every later step uses the other setting's matrix. In the run the alveolar value was 4.9907% under a 1.8% dial, where 1.1268% is right. The agent accounting still passed, no banner was shown, and Reset did not repair it.
2. **A branch's Reset.** Interrupted between clearing the branch and reopening it at its fork, it leaves a branch whose Reset is refused from then on. That one is visible, and no wrong value was shown.

An agent change interrupted part way is in the item on agent changes in this feature.

**Why it matters.** The first case is a wrong value under a correct label. It is very unlikely: the interruption was placed at a chosen line, so the run shows that the state can be reached and not that it is likely. Running out of memory at the same line would do the same.

**Done when.** Ctrl-C either closes the app or halts the run, and the matrix, its squaring count and its settings are stored in one step, so they cannot disagree. A test raises `KeyboardInterrupt` in a gated slot.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with a real interrupt signal sent at a chosen line.
