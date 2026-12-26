---
id: PL-XHLZ
title: An item reopened with bin/docket set keeps its closing date and pull request, so reports still count it as closed
status: untriaged
feature: implicit-state-machines
touches: subprojects/docket/src/docket/checks.py, subprojects/docket/src/docket/cli.py, subprojects/docket/tests
added: 2026-12-26
---

**Problem.** An item reopened with bin/docket set keeps its closing date and pull request, so reports still count it as closed

**What happens.** `bin/docket set ID --status ready` on a done item leaves `closed:`, `pr:` and `verify:` in the file, and `bin/docket check` reports no error. `bin/docket trend` then counts the item both as closed and as open, and `bin/docket generators` prints "0/3 done (3 left)" above "1 closed since the head closed". If the item is closed again later, it keeps the first closing date beside the second pull request's number.

**How often.** `main`'s history holds three reopened items, and in each the fields had been removed by hand. No open item carries one today. So nothing is wrong now, and only care keeps it that way.

**Why it matters.** The closing date decides the order in the release notes and the counts that say whether fixes hold.

**Done when.** `bin/docket set` clears the closing fields when it reopens an item, `bin/docket check` refuses them on an open item, and a test covers a reopening and a second closing.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in throwaway repositories, with the real command line.
