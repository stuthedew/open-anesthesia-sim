---
id: PL-MTBY
title: The Workspace and preferences files are checked only at launch, so a second open copy of the app loses saved work
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/layout/store.py, src/anesthesia_sim/app/preferences.py, tests/unit/test_layout_store.py, tests/unit/test_preferences.py
added: 2026-12-26
---

**Problem.** The Workspace and preferences files are checked only at launch, so a second open copy of the app loses saved work

**What happens.** With two copies of the app open, the last to save wins and nobody is told. One copy saved a sevoflurane price and the other a desflurane price, and the file then held only desflurane. The Workspace file behaves the same, and a second save removes the lost layout from the previous version too. A file that a newer version of the app writes during the session is also overwritten, although both modules say that such a file is left as it is.

**Cause.** Each store decides at launch whether it may write, and does not look at the file again before it saves.

**Why it matters.** A user can lose saved layouts and prices without a word. No simulated value is in either file.

**Done when.** Each save checks that the file is still the one that was read, and refuses in words or merges when it is not. A test covers another copy's save and a newer version's file for each store.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with two stores open on one file.
