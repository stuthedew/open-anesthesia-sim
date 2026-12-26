---
id: PL-2LJ6
title: Cut the pull-request, run-the-app and scope-milestone skills to what a check cannot do and no other file says, and test the shorter text on fresh agents
priority: P2
effort: M
status: done
classes: docs
feature: executable-instructions
milestone: v0.7.8
touches: .claude/skills/pull-request/SKILL.md, .claude/skills/run-the-app/SKILL.md, .claude/skills/scope-milestone, docs/items
added: 2026-12-26
closed: 2026-12-26
pr: 2488
payoff: a session that uses one of these skills reads only what it has to judge or could not look up
verify: grep -qF 'scope-milestone skills** went from' docs/resident-instructions.md
---

**Problem.** Cut the pull-request, run-the-app and scope-milestone skills to what a check cannot do and no other file says, and test the shorter text on fresh agents

**Why it matters.** The audit (`PL-DNNK`) sorted about half of the text in these skills, `docs/worker.md` and the model review as history, as a copy of another file, as something a command prints, or as something a check enforces. Reading it costs context each time the file loads. The model review skill is rewritten by `PL-3H3M`. `docs/worker.md` keeps its text, because a worker under another harness has none of the hooks that enforce those rules. `PL-19YP` cut the launch text by a third on the same grounds, and fresh agents still met 90 of 92 criteria.

**What to do.** Remove what a check or a command already covers, what repeats another copy, and what is history, after confirming that the history is in its item. Keep a repeat that a session needs before the other copy loads. Test the shorter text on new situations before it merges, by the method in `PL-19YP`, and put back what the test shows is needed.

**What was cut, 2026-12-26.** The `pull-request`, `run-the-app` and `scope-milestone` skills' main files, from 36,178 bytes to 31,572. `PL-PNCY` then moved two scripts out of the run-the-app skill, which left 29,124 bytes. `git show 83aff833:.claude/skills/<name>/SKILL.md` prints each one as it was on `main` before the corrections in `PL-XLJK`. The `pull-request` skill lost what `bin/docket arm` prints with its answer, what `tools/pr_title_check.py` and the `merge-hold` check enforce, and the account of how the text moved out of `CLAUDE.md`. The other two lost dated records of commands that were run by hand, and the sources for the form of one list, which are below. `.claude/skills/scope-milestone/writing.md` and `answers-record.md` are as they were, because a check reads the second as a form and the first is a procedure that no command does.

**The test, 2026-12-26.** `PL-L2BN` holds the protocol and the result. Agents met 12 of 12 criteria for the first two skills with the full files, 12 with the shortened ones and 9 with neither. The `scope-milestone` skill was not tested, because only the list of sources went.

**Kept from the cut text.** The sources for the form of the list of ideas left out are Loranger, "7 Tips for Presenting Bulleted Lists in Digital Content" (Nielsen Norman Group, 2017); the Google developer documentation style guide, "Lists", on description lists with run-in headings; and the Digital.gov plain language guide, "Lists".

**Done when.** This brief records what was cut, where each piece of history is held, and the result of the test.

**Generator check.** None. It is work the owner asked for (project owner, 2026-12-26).

**Documents checked 2026-12-26.** `CLAUDE.md`, the rules under `.claude/rules/`, `docs/worker.md`, `docs/maintainer.md`, `docs/apparatus.md`, the hooks that name a heading of the pull-request skill, and `docs/resident-instructions.md`. The last one records the cut.
