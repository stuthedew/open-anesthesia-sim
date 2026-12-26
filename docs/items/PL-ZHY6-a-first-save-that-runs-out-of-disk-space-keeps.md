---
id: PL-ZHY6
title: A first save that runs out of disk space keeps a cut-off copy of the old Workspace file as if it were whole
status: untriaged
feature: implicit-state-machines
touches: src/anesthesia_sim/layout/store.py, tests/unit/test_layout_store.py
added: 2026-12-26
---

**Problem.** A first save that runs out of disk space keeps a cut-off copy of the old Workspace file as if it were whole

**What happens.** The first save after an update that changes the file's format keeps a copy of the old file. When the disk fills during that copy, 2,000 of its 3,878 bytes were left and the save was refused. Once there was room again, the next two saves worked, and no whole copy of the old file was left.

**Cause.** `shutil.copyfile` writes the copy straight to its final name, and later saves take the name's existence as proof that the copy is whole. The copy of the previous version avoids this by writing to a temporary name first (`_copy_replacing`).

**Why it matters.** The copy exists so that a user can go back. After this, their saved layouts are lost. No simulated value is in the file.

**Done when.** The copy reaches its name only when it is whole, and a test stops the copy part way. `test_a_pre_migration_copy_that_cannot_be_written_is_the_path_the_error_names` fails before a byte is written, so it does not cover this.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), with a real operating-system limit on the file's size.
