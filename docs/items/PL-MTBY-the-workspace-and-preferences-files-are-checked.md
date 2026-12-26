---
id: PL-MTBY
title: The Workspace and preferences files are checked only at launch, so a second open copy of the app loses saved work
priority: P2
effort: M
status: done
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/user_files.py, src/anesthesia_sim/layout/store.py, src/anesthesia_sim/app/preferences.py, src/anesthesia_sim/app/simulation_view.py, tests/unit/test_layout_store.py, tests/unit/test_preferences.py, tests/integration/test_agent_cost_view.py, tests/integration/test_view_contract.py, docs/ARCHITECTURE.md, docs/INTERFACE.md
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2498
payoff: a second open copy of the app cannot silently overwrite saved layouts and prices
tests: tests/unit/test_layout_store.py::test_a_save_refuses_to_overwrite_what_another_open_copy_saved, tests/unit/test_layout_store.py::test_a_save_leaves_a_file_that_a_newer_build_wrote_during_the_session, tests/unit/test_preferences.py::test_a_save_refuses_to_overwrite_what_another_open_copy_saved, tests/integration/test_agent_cost_view.py::test_a_refused_save_names_no_entry_that_another_copy_has_replaced, tests/integration/test_view_contract.py::test_a_top_another_open_copy_replaced_in_the_file_is_named_as_not_kept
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

**Built, 2026-12-26, with four changes to the design.** Built at high effort, with the fixes after the review at xhigh. One independent review at xhigh effort.

1. A file that has been removed since it was read is written again, not refused. It holds no work to lose.
2. A file that already holds exactly what is being saved is not refused either (review finding 4). Two copies that open a file from an older version convert it to the same document, and the second copy was told that its save would lose a change.
3. The message gives both ways out. A restart uses the file as it is. To keep what the window has, the user moves the file out of its folder and saves again (review finding 2, which said that the only way out lost the user's layout work). "Save as default" stays available after a refusal for that reason.
4. After a save fails, the dashboard reads from the file which axis top the next launch opens at (`PreferencesStore.next_launch`, review finding 3). It compared the top with its own last save. So after another copy had saved 4.5 ×MAC, going back to 3 ×MAC here cleared the line that says the top is not kept.

**Not changed: review finding 1.** Two saves within the same few milliseconds can still pass each other, because the file is not locked and both copies write the same temporary name. The design accepts this, for the reason under "No lock". `user_files.py` now says so, because its text promised more.

**Reviewed again on 2026-12-26, by one reviewer who tried to break it, at xhigh.** The check itself held. 400 random sequences of two copies, restarts, outside edits and failed steps, for each file, lost nothing and refused nothing wrongly. Fixed after it:

1. The preferences message said "make the change again". A price that has been removed cannot be removed again, so a user who followed it was left with no file. It now says to change a price, the unit or the axis top, because each save writes every setting.
2. The message did not name a newer version, as the design asks. A restart of this version does not bring back a file that a newer one saved.
3. After a refused save, the notice could name a refused entry that another copy had since replaced. It now names only those still in the file (`Preferences.with_refused_entries_still_in`).

**Reviewed once more, by a second blind reviewer at xhigh.** Fixed after it:

1. The refused entries that are no longer in the file are now dropped from what the window holds, and not only from the notice. So the offer to discard them goes, the line about a refused axis top goes, and a later save does not write them back. Where the file cannot be read, all of them are kept.
2. A save is also refused while the previous generation is one that a newer version wrote during the session, and the message says to move that file too. A launch already turns saving off for that reason.

**Left as it is.** The line about an axis top that is not kept is worked out at each change here, so it can be out of date after another copy saves, until the next change.

**Documents checked.** `docs/ARCHITECTURE.md` (both sections on user state) and `docs/INTERFACE.md` (§ "A cost at the user's price") now describe the refusal.
