---
id: PL-ZHY6
title: A first save that runs out of disk space keeps a cut-off copy of the old Workspace file as if it were whole
priority: P2
effort: S
status: done
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/layout/store.py, tests/unit/test_layout_store.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2498
payoff: the copy kept for going back to an older version is always whole
tests: tests/unit/test_layout_store.py::test_a_pre_migration_copy_cut_off_part_way_never_takes_its_name, tests/unit/test_layout_store.py::test_every_copy_is_on_the_disk_before_it_takes_its_name
---

**Problem.** A first save that runs out of disk space keeps a cut-off copy of the old Workspace file as if it were whole

**What happens.** The first save after an update that changes the file's format keeps a copy of the old file. When the disk fills during that copy, 2,000 of its 3,878 bytes were left and the save was refused. Once there was room again, the next two saves worked, and no whole copy of the old file was left.

**Cause.** `shutil.copyfile` writes the copy straight to its final name, and later saves take the name's existence as proof that the copy is whole. The copy of the previous version avoids this by writing to a temporary name first (`_copy_replacing`).

**Why it matters.** The copy exists so that a user can go back. After this, their saved layouts are lost. No simulated value is in the file.

**Design, 2026-12-26: a small fix.** Write the copy with `_copy_replacing`, which the copy of the previous version already uses. It writes to a temporary name and then renames. Python's `os.replace` is atomic when it succeeds (https://docs.python.org/3/library/os.html), and Qt's `QSaveFile` gives the same guarantee as its reason to exist: "no partially-written file is ever present at the final location" (https://doc.qt.io/qt-6/qsavefile.html). The temporary file is removed in the same clean-up as the other two.

**Done when.** The copy reaches its name only when it is whole, and a test stops the copy part way. `test_a_pre_migration_copy_that_cannot_be_written_is_the_path_the_error_names` fails before a byte is written, so it does not cover this.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with a real operating-system limit on the file's size.

**Built, 2026-12-26.** The copy of the old file is written to `workspaces.kept.json.tmp` and renamed, as designed. The two saves' checks now come first, so a save that is refused leaves no copy behind. `test_a_pre_migration_copy_cut_off_part_way_never_takes_its_name` in `tests/unit/test_layout_store.py` stops the copy part way, and fails on the old code. Built at high effort, with the fixes after the review at xhigh. One independent review at xhigh effort, shared with `PL-MTBY`.

**Changed after a second review, on 2026-12-26.** The copy is now also flushed to the disk before it takes its name, in `_copy_replacing`, so the copy of the previous version is too. The reviewer cut the power of a disk image just after a save, and both copies were empty, although the current file was whole. `test_every_copy_is_on_the_disk_before_it_takes_its_name` fails without the flush. A copy that an older release has already cut off is still trusted, because nothing in it says that it is incomplete.
