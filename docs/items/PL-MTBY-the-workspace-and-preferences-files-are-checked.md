---
id: PL-MTBY
title: The Workspace and preferences files are checked only at launch, so a second open copy of the app loses saved work
priority: P2
effort: M
status: ready
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/layout/store.py, src/anesthesia_sim/app/preferences.py, tests/unit
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
payoff: a second open copy of the app cannot silently overwrite saved layouts and prices
---

**Problem.** The Workspace and preferences files are checked only at launch, so a second open copy of the app loses saved work

**What happens.** With two copies of the app open, the last to save wins and nobody is told. One copy saved a sevoflurane price and the other a desflurane price, and the file then held only desflurane. The Workspace file behaves the same, and a second save removes the lost layout from the previous version too. A file that a newer version of the app writes during the session is also overwritten, although both modules say that such a file is left as it is.

**Cause.** Each store decides at launch whether it may write, and does not look at the file again before it saves.

**Why it matters.** A user can lose saved layouts and prices without a word. No simulated value is in either file.

**Design, 2026-12-26: check the file again at each save, and refuse in words.** Each store remembers the text it last read or wrote, or that there was no file. `save` reads the file again just before it replaces it. If the text differs, it writes nothing and raises the store's own error. The message says that another copy of the application, or a newer version, has changed the file, that this change is not saved, and that a restart loads the file as it is now.

**Why refuse and not merge.** `QSettings` merges changes from several processes key by key (https://doc.qt.io/qt-6/qsettings.html, "Accessing Settings from Multiple Threads or Processes Simultaneously"). Prices could be merged in that way. A saved Workspace set could not, because two edited layouts have no meaningful union. One rule for both files is easier to explain, and refusing never loses the other copy's work. The user keeps the change for this session, as after any failed save.

**No lock.** `QLockFile`'s page names this very use, "verifying if a configuration file has changed before saving new settings" (https://doc.qt.io/qt-6/qlockfile.html). Without a lock, two saves would have to fall within the same few milliseconds, from two windows that one person is working in. `layout/` imports no Qt, so a lock would need a second mechanism for that one case.

**Done when.** Each store refuses to save over a file that it did not last read or write, in words the interface already shows, and leaves the file as it was. For each store, tests cover another copy's save, a newer version's file, a file deleted since, and two saves in a row from one copy.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with two stores open on one file.
