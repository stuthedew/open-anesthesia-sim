---
id: PL-XHLZ
title: An item reopened with bin/docket set keeps its closing date and pull request, so reports still count it as closed
priority: P2
effort: S
status: ready
classes: defect
feature: implicit-state-machines
touches: subprojects/docket/src/docket/cli.py, subprojects/docket/src/docket/checks.py, subprojects/docket/tests
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
payoff: reports count a reopened item as open
---

**Problem.** An item reopened with bin/docket set keeps its closing date and pull request, so reports still count it as closed

**What happens.** `bin/docket set ID --status ready` on a done item leaves `closed:`, `pr:` and `verify:` in the file, and `bin/docket check` reports no error. `bin/docket trend` then counts the item both as closed and as open, and `bin/docket generators` prints "0/3 done (3 left)" above "1 closed since the head closed". If the item is closed again later, it keeps the first closing date beside the second pull request's number.

**How often.** `main`'s history holds three reopened items, and in each the fields had been removed by hand. No open item carries one today. So nothing is wrong now, and only care keeps it that way.

**Why it matters.** The closing date decides the order in the release notes and the counts that say whether fixes hold.

**Design, 2026-12-26: two rules and no table of states.** `bin/docket set --status` clears `closed:` and `pr:` when it moves an item from done or dropped to an open status, and prints what it removed. `bin/docket check` refuses either field on an open item. `verify:` stays, because open items carry it too. The set of statuses and the moves between them are otherwise already named in `model.py`, so a transition table would add a second home for them.

**Done when.** `bin/docket set` clears `closed:` and `pr:` when it reopens an item, `bin/docket check` refuses them on an open item, and a test reopens an item, closes it a second time and finds the second date and number.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in throwaway repositories, with the real command line.
