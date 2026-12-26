---
id: PL-G65L
title: bin/docket arm can take a session's old record that it switched auto-merge off as covering the owner's later switch-off
status: untriaged
feature: implicit-state-machines
touches: subprojects/docket/src/docket/arming.py, subprojects/docket/tests/test_cli.py
added: 2026-12-26
---

**Problem.** bin/docket arm can take a session's old record that it switched auto-merge off as covering the owner's later switch-off

**What happens.** A session switches auto-merge off at 10:00. The owner switches it off at 13:00 to hold the pull request back, and `bin/docket arm` answers hold. The session then commits, late, the record of its own 10:00 switch. `bin/docket arm` now answers arm. A rebase that gives the old record a new commit date has the same effect. That route needs a forced push, which the repository's hooks say GitHub refuses.

**Cause.** `_switched_off_here` accepts any `Auto-merge: off` record whose commit is later than the last switch. The record does not say which switch it is about.

**Why it matters.** A session could merge a pull request that the owner is holding back, which is what `PL-8TPV` was built to prevent. A hold for the owner's read still applies.

**Done when.** A record covers only the switch it names, and a test has the session switch off, the owner switch off later, and the session's record arrive last.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in throwaway repositories, with a stand-in for GitHub.
