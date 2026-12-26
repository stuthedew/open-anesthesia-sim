---
id: PL-FW2H
title: Cut the docket skill to what a command does not print and no other file says, and test the shorter text on fresh agents
priority: P2
effort: M
status: done
classes: docs
feature: executable-instructions
milestone: v0.7.8
touches: .claude/skills/docket, docs/items
added: 2026-12-26
closed: 2026-12-26
pr: 2485
payoff: a session that opens a docket mode reads only what the commands do not tell it
verify: grep -qF 'The docket skill** went from' docs/resident-instructions.md
---

**Problem.** Cut the docket skill to what a command does not print and no other file says, and test the shorter text on fresh agents

**Why it matters.** The audit (`PL-DNNK`) sorted 51% of this text as history, as a copy of another file, as something a command prints, or as something a check enforces. Reading it costs context each time the file loads. `PL-19YP` cut the launch text by a third on the same grounds, and fresh agents still met 90 of 92 criteria.

**What to do.** Remove what a check or a command already covers, what repeats another copy, and what is history, after confirming that the history is in its item. Keep a repeat that a session needs before the other copy loads. Test the shorter text on new situations before it merges, by the method in `PL-19YP`, and put back what the test shows is needed.

**What was cut, 2026-12-26.** The `docket` skill's front page and its nine mode files, from 201,245 bytes to 101,042. `git show 83aff833:.claude/skills/docket/<file>` prints each one as it was on `main` before the corrections in `PL-XLJK`. Four kinds of text went: what `bin/docket` prints at the moment it applies, what `bin/docket check` refuses with a message that says so, the account of how a rule was reached, and a second wording of a rule that the same file or `CLAUDE.md` holds. The steps of `.claude/skills/docket/modes/close-out.md` keep their numbers, because tools and other files cite them. Each section that another file cites by name is still there, and so is each decision of the owner that a session acts on.

**The test, 2026-12-26.** `PL-L2BN` holds the protocol and the result for these files too. Agents met 64 of 64 criteria for the skill with the full files, 63 with the shortened ones and 43 with neither. The one that was missed is put back: `.claude/skills/docket/modes/start.md` names `bin/docket claim <id> --push` again.

**Where the history is.** A script compared every number, quotation and date in the cut text with the items that the text cites. These were in no item, so they are kept here:

- The front page was split into one file for each mode because the harness puts back only "the first 5,000 tokens of each" invoked skill after it compacts a session (`PL-2XM2`).
- The rule that a milestone's Definition of done is checked before its release came from the owner's instructions for v0.6.0: "Before v0.6.0 is cut, one thread checks every Definition of done bullet against the tree and reports which hold".
- Two builders that worked at once in one folder overwrote each other's files. One published the other's text on `#1735` (`PL-5PL5`).
- Seventeen items sat on `main` at `needs-decision` after the owner had answered, before `bin/docket check` refused that state (`PL-JNWS`).
- `bin/docket feature --similar` puts the right feature in its first three about seven times in ten (`PL-LRWK`).
- ISO/IEC/IEEE 24765:2017 defines a work product as an "artifact resulting from the execution of a process". Avgeriou, Kruchten, Ozkaya and Seaman define technical debt as a liability "limited to internal system qualities, primarily maintainability and evolvability" (`PL-W0WC` lists both sources).

**Done when.** This brief records what was cut, where each piece of history is held, and the result of the test.

**Generator check.** None. It is work the owner asked for (project owner, 2026-12-26).

**Documents checked 2026-12-26.** `CLAUDE.md`, the rules under `.claude/rules/`, `docs/worker.md`, `docs/maintainer.md`, `docs/apparatus.md`, the tools and hooks that name a file or a heading of the skill, and `docs/resident-instructions.md`. The last one records the cut.
