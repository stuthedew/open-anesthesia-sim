---
id: PL-0VY7
title: A setting keeps changing by itself after Return is pressed during a press on a slider's track
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_qt_widgets.py
added: 2026-12-26
---

**Problem.** A setting keeps changing by itself after Return is pressed during a press on a slider's track

**What happens.** Press the track of a setting slider, not its handle, and hold the button. Press Return, let go of the button, then press Escape. The setting goes on climbing with no button down. In the run, the vaporizer went from 1.80% to 2.99% in 9 s. After a press at the far right end it was still climbing at 7.13%, 33 s after Reset. Each step is applied to the run.

**Cause.** `ParameterSlider.open_entry` refuses to open the box for typing only while `isSliderDown()` is true, which is while the handle is held. Under Fusion, a held track press moves the setting on a repeating timer and leaves `isSliderDown()` false. So the box opens and hides the slider, Qt never gives the hidden slider the button's release, and the timer runs on.

**Why it matters.** The run's drug or flow setting changes although nobody is asking for it. The value shown is the true one, so no number is wrong, but the simulated case is no longer the one the user set.

**Related.** `PL-HPD0` ended a held handle at a Reset and left a held track press as it was. `test_return_while_the_handle_is_held_opens_no_box` covers only the handle.

**Limits.** On macOS a click on the track is expected to take hold of the handle, so `open_entry` would refuse. That comes from reading the code.

**Done when.** Return during a track press either opens no box or ends the press first, and a test presses the track, presses Return, releases, and finds the setting unchanged afterwards.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with the real dashboard on Qt's offscreen platform under the Fusion style. It was not tried on a Mac.
