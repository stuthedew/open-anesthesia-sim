---
id: PL-TFLW
title: Ctrl-C in the terminal neither closes the app nor stops the run, and can leave the simulation half written
priority: P1
effort: M
status: ready
classes: defect, safety
feature: implicit-state-machines
touches: src/anesthesia_sim/app/main.py, src/anesthesia_sim/app/simulation_view.py, src/anesthesia_sim/core/uptake_system.py, tests/unit/test_state_capture.py, tests/integration
added: 2026-12-26
payoff: Ctrl-C closes the app cleanly, and a step can never use the matrix of another setting
---

**Problem.** Ctrl-C in the terminal neither closes the app nor stops the run, and can leave the simulation half written

**What happens.** When the app was started from a terminal, Ctrl-C there raises `KeyboardInterrupt` inside whatever slot is running. Qt prints it and carries on, so the app stays open and the run keeps playing from wherever the interrupted code stopped. `halt_gate` catches `Exception`, and `KeyboardInterrupt` is not one.

**What that can leave behind.** Two places write several values in a row that only make sense together.

1. **The stored step matrix.** `AgentUptakeSystem._step_propagator` writes the squaring count, the matrix and then the settings they belong to. Interrupted between the last two, and with the dial then put back, every later step uses the other setting's matrix. In the run the alveolar value was 4.9907% under a 1.8% dial, where 1.1268% is right. The agent accounting still passed, no banner was shown, and Reset did not repair it.
2. **A branch's Reset.** Interrupted between clearing the branch and reopening it at its fork, it leaves a branch whose Reset is refused from then on. That one is visible, and no wrong value was shown.

An agent change interrupted part way is in the item on agent changes in this feature.

**Why it matters.** The first case is a wrong value under a correct label. It is very unlikely: the interruption was placed at a chosen line, so the run shows that the state can be reached and not that it is likely. Running out of memory at the same line would do the same.

**Design, 2026-12-26.** Two separate repairs. Either one closes the route that was found, and both are cheap.

1. **The step matrix is one record.** The key, the matrix and its count of squarings become one frozen value that `_step_propagator` builds and then assigns once. `_propagator`, `_propagator_key` and `_propagator_squarings` go. This also covers running out of memory at that line, which Ctrl-C handling does not. Abrahams (cited in `PL-SZ8Y`) gives the pattern, and React's guide (https://react.dev/learn/choosing-the-state-structure) gives the reason: values that always change together belong in one variable. `docs/MODEL.md` and the numbers do not change.
2. **Ctrl-C closes the app, through Qt's event loop.** Python's documentation says that a `KeyboardInterrupt` can appear anywhere, "may on rare occasions put the program in an unexpected state", and that complex applications "should avoid raising exceptions from signal handlers" and "should install their own SIGINT handler" (https://docs.python.org/3/library/signal.html, "Note on Signal Handlers and Exceptions"). Qt's page "Calling Qt Functions From Unix Signal Handlers" (https://doc.qt.io/qt-6/unix-signals.html) gives the route: the handler writes a byte to a socket pair, and a `QSocketNotifier` reads it in the event loop. In Python, `signal.set_wakeup_fd` writes the byte and the handler itself does nothing. The notifier calls `QCoreApplication.quit()`, so no step is ever cut short. Put it in `main.py`, just before the event loop starts, so that Ctrl-C during the launch still stops the program at once. Tried on 2026-12-26 with the dashboard on Linux, paused and running: the app ended with status 0 about 2 ms after the signal. It was not tried on Windows or on a Mac.
3. **`_halting_every_run = True` moves inside the `try` whose `finally` clears it** (`simulation_view.py`, `_halt_every_run`), together with the two calls between them. If either raised today, no later error would halt the runs.
4. **`halt_gate` stays as it is.** With step 2, no `KeyboardInterrupt` is raised inside a slot. Catching it there would halt a run when the user asked to leave.

**Why closing and not halting.** The user pressed the terminal's key for ending a program, and the app has no question that it asks at closing.

**Done when.** The three cached values are one record with one writer, and a test in which each part of building it fails finds the old record or none. A test starts the app in a process of its own, sends it a real interrupt while a run plays, and finds that it ends with status 0 and prints no traceback. A test makes the failure log raise in `_halt_every_run` and finds that a later error still halts the runs.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with a real interrupt signal sent at a chosen line.
