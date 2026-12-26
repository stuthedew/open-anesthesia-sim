---
id: PL-K3T5
title: A reply can name an item id with no words beside it, and the rule against that is met in only 7 of 12 test answers, so the owner has to look the id up
priority: P3
effort: M
status: done
classes: session-cost
feature: executable-instructions
milestone: v0.7.7
touches: .claude/hooks/, .claude/rules/instruction-writing.md, docs/resident-instructions.md
deferred-from: v0.8.0 - it changes how sessions write to the owner, not the patient model
added: 2026-12-26
closed: 2026-12-26
pr: 2480
filed-pr: 2454
payoff: the owner can tell what every id in a reply is without opening a file
tests: tests/unit/test_reply_words_note.py::test_only_the_id_with_no_words_beside_it_is_reported
---

**Problem.** A reply can name an item id with no words beside it, and the rule against that is met in only 7 of 12 test answers, so the owner has to look the id up

**Why it matters.** The owner reads replies out of order, so an id with no words beside it sends them to a file to find out what it is.

**Evidence.** `PL-19YP` tested the rule twice. Agents met it in 7 of 12 answers with the full launch text and in 4 of 12 without it. No other rule tested failed this often with the text loaded. In the audit of `PL-DNNK`, clock times in UTC are the other fault of this kind that a script can recognise (`PL-R852`).

**What to do.** After a message to the owner is sent, a hook reads its text and tells the session each item id that has no words beside it, with the words to add from the item's title, and each time marked UTC, with the time in US Central. The session then corrects the message with `edit_message`.

**Why the hook does not refuse the message.** The owner accepted "the cost of never refusing a message for its wording" (2026-11-03, ratified, `PL-X4MD`), so a refusal would reopen that decision. A hook that rewrites the message is refused by the harness (`PL-DTT9`). Telling the session does neither.

**Limits.** Only a Projects thread sends its replies through a tool, so the hook does not see an ordinary session's reply. Ids inside code, quoted titles and links that show a title need an exemption.

**Done when.** A test sends one message with a bare id and one with a glossed id, and only the first is reported. The gloss rule in `.claude/rules/instruction-writing.md` is reduced to what the hook does not see.

**Generator check.** None. The rule failed in a test, and no recorded fact was misread.

**Built 2026-12-26.** `.claude/hooks/reply_words_note.py` runs after each
`post_message` and `edit_message`. It gives the session the title of each item
whose id has no words beside it, and US Central for each time in UTC, and asks it
to correct the message. It never refuses a message. A paragraph, list item or
table row is read on its own, and one mention with words is enough for it.

*How often it is right.* It was run over the 79 answer files of `PL-19YP`'s two tests,
which name items in many wordings. It reported 208 passages. The first 53 were
read, and in one the id did have words beside it, in the form "(PR 2772,
PL-T8GN)", which the hook now accepts. It passed 162 mentions. A random 45 of
those were read, and every one had words beside it.

*What it does not cover.* A decision card cannot be edited once it is posted, so
it is not read. Neither is a pull request number with no words beside it. A
message sent with `last_message` ends the turn, so the session may read the note
only at its next turn.

**Rule 7 keeps its text.** The brief asked for the rule to be reduced to what the
hook does not see. `PL-DNNK` had already cut it to three lines. They still have to
load, because without them a thread would send most messages twice, and an
ordinary session has no hook on its replies.

**Documents checked 2026-12-26.** `docs/apparatus.md` names the hook and its
group. `docs/resident-instructions.md` says what checks the rule now.
`docs/maintainer.md` describes how a Projects thread gets the repository's hooks,
and this one arrives the same way.
