# docket: design round

Read this when an item is at `needs-decision`, or its brief asks for a
decision, before any code is written for it.

## Mode: a design round on an item

**An item at `needs-decision`, or a planning item whose brief asks for a
decision, gets a design round before any code**, and the round takes every
open decision in the item at once (project owner, 2026-09-25, ratified, over
coding straight from a brief with an open question, `PL-NZC0`). The round
changes item files only: it writes recommendations and answers into the item,
and its pull request carries nothing else. The session that builds the item
afterwards claims it afresh.

1. **Restart the branch on `origin/main` and claim the item**, as
   `.claude/skills/docket/modes/start.md` says. Leave the pull request a draft
   while the claim is open.
2. **Read what the design must not contradict before writing a word of it**:
   the items this one builds on - its `blocked-by`, the heads it is a member
   of, the closed items of its `feature:` - and the roadmap section that
   places it, which `bin/docket show` names on its `plan:` line. For a
   Workspace, Area or View item that is `ROADMAP.md` planned-milestone item 34
   and `docs/interface-provenance.md`, whose § "What a later design thread owes
   this study" binds the round (project owner, 2026-09-27).
3. **Research each open question, then write a marked recommendation beside
   it, in the item file.** The research and its sources come first, as rule 10
   of `.claude/rules/instruction-writing.md` says (`PL-W7HW`). Mark it with
   `**Recommendation:**`, or say in a marked statement that you owe none and
   why. The reply is deleted with its session, and the item is where the
   owner's answer will be recorded (`PL-KQHN`).

   **Where the research compares with another product, it compares with
   simulation software**, in the order `.claude/rules/expert-review.md` §
   "Search the closest analog first" gives (`PL-HCHG`). Among simulators, one
   that shows the same quantity ranks first. A guideline or paper about
   displays in general, such as NUREG-0700 or a study of linked views, is a
   source rather than a product, and can still be cited. Where one of its
   rules protects a live value that changes behind the display, check that
   the reason applies here, where every value is modelled and a run waits
   while a question is open (`PL-JV5H`). A patient monitor or an anesthesia
   workstation may still be named for two things that are not a design
   precedent: as what a user compares a modelled value with, which is why the
   alveolar readout says "end-tidal-equivalent", and as the source of a
   machine's physical data, as in `docs/machine-survey.md`.
4. **Decide the obvious calls in the round, and put to the owner only what is
   theirs.** Where one option is clearly correct - a measurement, a check, a
   rule this repository already states, or the research of step 3 settles it -
   take it, record why in the item, move the status in the same commit, and
   tell the owner in one line what you did. Closing an item whose own
   measurements show the work is not worth doing is one of these (project
   owner, 2026-09-27). The owner's are the consequential questions, by rule 14
   of `.claude/rules/instruction-writing.md` and
   `.claude/skills/docket/modes/triage.md` § "Whose decision a `needs-decision`
   item is". A round whose every question is an obvious call closes or readies
   its items and arms its pull request without waiting.
5. **Push item files only, and stop for the answer.** A question put to the
   owner leaves the status where it is until the answer. The reply opens with
   the questions and the recommendations, one line each, and its closing block
   asks for them in the order they will be decided.
6. **On the answer, record it beneath the question and leave the question in
   place**, dated and with its kind (`CLAUDE.md` § "Working with the project
   owner"). Mark every passage above it that the answer ended with
   `[superseded DATE: ...]`, write the Done-when in the decided form, and
   **move the status in the same commit** (`PL-JNWS`).
7. **Then run `bin/docket yield <id>`**, with the same `--trailer` lines as the
   claim, push with the command it prints where it exits 4, and do what
   `bin/docket arm` says next.

**A build that meets a decision sets the item aside and goes on** (project
owner, 2026-10-12, `PL-DBRB`). Write the question and a marked recommendation
into that item, set it `needs-decision`, yield its claim, and go on with the
rest of the batch. Do not settle the question yourself. The questions are then
put to the owner together, in one design round over every open `needs-decision`
item in the lane, so that the owner answers in one sitting. While a question is
open, do the parts of the work that are the same under either answer.

A new idea with no item yet is `.claude/skills/docket/modes/ideas.md`'s. A round
that finds itself writing code has become a build with an unrecorded decision in
it, so stop there.
