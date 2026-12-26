---
id: PL-K3T5
title: A reply can name an item id with no words beside it, and the rule against that is met in only 7 of 12 test answers, so the owner has to look the id up
priority: P3
effort: M
status: ready
classes: session-cost
feature: executable-instructions
touches: .claude/hooks/, .claude/rules/instruction-writing.md, docs/resident-instructions.md
deferred-from: v0.8.0 - it changes how sessions write to the owner, not the patient model
added: 2026-12-26
filed-pr: 2454
payoff: the owner can tell what every id in a reply is without opening a file
---

**Problem.** A reply can name an item id with no words beside it, and the rule against that is met in only 7 of 12 test answers, so the owner has to look the id up

**Why it matters.** The owner reads replies out of order, so an id with no words beside it sends them to a file to find out what it is.

**Evidence.** `PL-19YP` tested the rule twice. Agents met it in 7 of 12 answers with the full launch text and in 4 of 12 without it. No other rule tested failed this often with the text loaded. In the audit of `PL-DNNK`, clock times in UTC are the other fault of this kind that a script can recognise (`PL-R852`).

**What to do.** After a message to the owner is sent, a hook reads its text and tells the session each item id that has no words beside it, with the words to add from the item's title, and each time marked UTC, with the time in US Central. The session then corrects the message with `edit_message`.

**Why the hook does not refuse the message.** The owner accepted "the cost of never refusing a message for its wording" (2026-11-03, ratified, `PL-X4MD`), so a refusal would reopen that decision. A hook that rewrites the message is refused by the harness (`PL-DTT9`). Telling the session does neither.

**Limits.** Only a Projects thread sends its replies through a tool, so the hook does not see an ordinary session's reply. Ids inside code, quoted titles and links that show a title need an exemption.

**Done when.** A test sends one message with a bare id and one with a glossed id, and only the first is reported. The gloss rule in `.claude/rules/instruction-writing.md` is reduced to what the hook does not see.

**Generator check.** None. The rule failed in a test, and no recorded fact was misread.
