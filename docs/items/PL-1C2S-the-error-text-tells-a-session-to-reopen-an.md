---
id: PL-1C2S
title: The error text tells a session to reopen an item that has shipped, which every route then refuses
status: untriaged
feature: implicit-state-machines
touches: subprojects/docket/src/docket/checks.py, subprojects/docket/tests/test_checks.py
added: 2026-12-26
---

**Problem.** The error text tells a session to reopen an item that has shipped, which every route then refuses

**What happens.** Changing a fixed field of a closed item is refused, and the error gives reopening the item as the way out. For an item that went out in a release, `bin/docket set --status ready` is refused because of its release stamp, removing the stamp is refused because the notes name the item, and keeping the stamp is refused for the first reason.

**Why it matters.** The refusal is probably right, because the release did ship the item. The advice is wrong and sends a session round three refusals.

**Done when.** For an item with a release stamp, the error says to file a new item instead, and a test checks the text.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in a throwaway repository, with the real command line.
