---
id: PL-G65L
title: bin/docket arm can take a session's old record that it switched auto-merge off as covering the owner's later switch-off
priority: P2
effort: S
status: done
classes: defect
feature: implicit-state-machines
touches: subprojects/docket/src/docket/arming.py, subprojects/docket/README.md, docs/maintainer.md, subprojects/docket/tests/test_cli.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2495
payoff: a pull request the owner holds back stays held
tests: subprojects/docket/tests/test_cli.py::test_an_owner_disarm_is_not_rearmed
---

**Problem.** bin/docket arm can take a session's old record that it switched auto-merge off as covering the owner's later switch-off

**What happens.** A session switches auto-merge off at 10:00. The owner switches it off at 13:00 to hold the pull request back, and `bin/docket arm` answers hold. The session then commits, late, the record of its own 10:00 switch. `bin/docket arm` now answers arm. A rebase that gives the old record a new commit date has the same effect. That route needs a forced push, which the repository's hooks say GitHub refuses.

**Cause.** `_switched_off_here` accepts any `Auto-merge: off` record whose commit is later than the last switch. The record does not say which switch it is about.

**Why it matters.** A session could merge a pull request that the owner is holding back, which is what `PL-8TPV` was built to prevent. A hold for the owner's read still applies.

**Design, 2026-12-26: the record names the switch.** The trailer becomes `Auto-merge: off <time of the switch> - <reason>`, with the time as GitHub gives it. `_switched_off_here` accepts only a record that names the last switch, and no longer compares commit dates. When `bin/docket arm` answers hold because of a switch, it prints the whole trailer with the time filled in, for the session that made the switch. A record without a time covers nothing, so the answer is hold, which is the safe side. `docs/maintainer.md` and `subprojects/docket/README.md` show the trailer, so change them in the same pull request.

**Done when.** A record covers only the switch whose time it carries, and `bin/docket arm` prints the trailer to use. A test has the session switch off, the owner switch off later, and the session's record arrive last, and finds hold. A second test finds arm for a record of the last switch.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in throwaway repositories, with a stand-in for GitHub.

**Built 2026-12-26 as designed, with one addition.** The two times are compared
as times and not as text, so a record written with `+00:00` in place of `Z`
still matches the switch it names. A record that carries no time, or one that
cannot be read as a time, covers nothing, and the answer is hold.

**Also changed here.** When a branch is behind `main`, `bin/docket arm` told the
session to call `update_pull_request_branch`, a GitHub tool that sessions no
longer have. It now gives the git commands that do the same thing.

**Decision (project owner, 2026-12-26, ratified).** Only a record that names the
exact switch covers it, chosen over keeping the rule that any record written
after the latest switch covers it. The owner answered the decision card by
choosing "Name the exact switch".

**Documents checked:** `docs/maintainer.md` and `subprojects/docket/README.md`
(both changed), and the `pull-request` skill, which leaves the wording of the
record to what `bin/docket arm` prints.
