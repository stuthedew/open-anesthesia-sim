---
id: PL-1C2S
title: The error text tells a session to reopen an item that has shipped, which every route then refuses
priority: P3
effort: S
status: done
classes: defect
feature: implicit-state-machines
milestone: v0.7.8
touches: subprojects/docket/src/docket/checks.py, subprojects/docket/tests/test_checks.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2487
payoff: the message tells a session what works for an item that has shipped
tests: subprojects/docket/tests/test_checks.py::test_an_item_a_release_has_shipped_is_corrected_in_a_new_item
---

**Problem.** The error text tells a session to reopen an item that has shipped, which every route then refuses

**What happens.** Changing a fixed field of a closed item is refused, and the error gives reopening the item as the way out. For an item that went out in a release, `bin/docket set --status ready` is refused because of its release stamp, removing the stamp is refused because the notes name the item, and keeping the stamp is refused for the first reason.

**Why it matters.** The refusal is probably right, because the release did ship the item. The advice is wrong and sends a session round three refusals.

**Design, 2026-12-26: a small fix.** Where the base's copy of the item carries a `milestone:`, the messages in `checks._check_records` and `checks._check_landing_records` that say "reopen it and the field is writable again" say instead that the release has shipped the item, so the correction goes in a new item. The refusals themselves stay.

**Done when.** For an item with a release stamp, the error says to file a new item instead, and a test checks the text.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in a throwaway repository, with the real command line.

**Built 2026-12-26 as designed.** For an item that carries a release stamp on
`main`, each message now says that the release has shipped the item and that the
correction goes in a new one. For any other closed item the messages still say
to reopen it. Every refusal stays as it was.

**Documents checked:** `subprojects/docket/README.md`, and `close-out.md` and
`release.md` under `.claude/skills/docket/modes/`. None gives the wrong advice.
