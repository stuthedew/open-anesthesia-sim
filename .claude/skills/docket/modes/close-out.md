# docket: close-out

Read this when an item's work is done: the closure commit, the docs sweep, the
gate report and the audit.

## Mode: close out an item

Other files cite these steps by number, so the numbers are not the order. Do the
work in this order: step 9 (blind passes), step 6 (adversarial review), step 2
(documents), step 3 (capture), step 8 (check the text), step 1 (close the item),
step 5 (audit), step 7 (survivors), step 4 (gate progress).

1. **Close the item in the commit that holds the work.** Run `bin/docket set <id>
   --status done --closed DATE`, and lead the commit's subject with **every** id
   it closes, comma-separated. A closure in a later commit can be left on the
   branch when a merge takes the work (`PL-P5S0`).

   **Record what shows the work in the same call.** For code, name the tests
   the branch added or changed: `--tests tests/unit/test_run.py::test_name`.
   For a document or a deletion, give one search for fixed text in `--verify`.
   An item whose brief states its result under a dated bold label records
   nothing more. `.claude/skills/docket/modes/triage.md` § "What shows an item
   is done, and when it is recorded" has each form.

   **Retitle an open pull request to lead with the same ids before pushing the
   closure**, because the title is checked at that push (`PL-X1S4`).

   **The pull request's number rides the closure commit.** `set --status done`
   writes `pr: N` itself where a pull request is open on the branch. Where it
   says it wrote none, open the pull request and run `bin/docket record N`
   before the closure commit, and never edit the field by hand (`PL-QTSB`).
   Where a closure has already merged without its number, run `bin/docket record
   N --merge SHA`.

   **Move every item that `set --status done` says you just unblocked, in this
   pull request** (`PL-2349`). Read each against the tree, and then either run
   `bin/docket set <id> --status ready` with its `--payoff`, or write what is
   really holding it into `blocked-by`, as an item for the condition
   (`PL-0H5D`). Many of them turn out to be done already, or to be held by
   something nobody declared. Two cases are worth more in the reply:

   - An item classed `safety` or `science` that also carries `anticipated` is
     exempt from the debt gate only while it is `blocked`. Say which way you
     moved it and why (`PL-ZF2G`).
   - Where the closure releases several, say so as one group.
2. **Sweep the docs.** Run `python3 tools/doc_check.py candidates --base <ref>`,
   which prints the documentation lines naming anything the diff touched. Spend
   the judgment on what neither it nor `make check` can decide: whether each
   statement is still *true*. A reader who trusts a wrong statement about which
   agent is running, what a value means, or what the interface displays can
   reach a wrong clinical conclusion from a correct number. List in the item
   which files were checked.
3. Capture anything found but not fixed as its own item.
4. **Report gate progress if the item is one the gate contains.** `bin/docket
   wave` prints the gate's open entries by id. Say how many of its frozen
   entries are done, how many remain, and what the remaining ones are, glossed
   and grouped so that the shape is visible (what is blocked on the strongest
   model, what is cheap). Say the same for entries the milestone clears itself.
   When the gate does not contain the item, end without a gate report.
5. **Audit the branch: `bin/docket verify`**, which audits every item the branch
   closes and runs `make check`. Re-run it until it says `ACCEPT`. **Do step 8's
   check of the branch's text first**, because its fixes change files that this
   audit reads. Name an id, as `bin/docket verify <id>`, only when reviewing a
   branch somebody else was commissioned to write.

   A check that prints `NOTE` does not refuse. Read each one, because a path you
   did not expect is the finding.

   **A `REJECT` here is a `REJECT`.** Where you believe the work is correct,
   say so to the project owner with the check's own words. Do not add a
   declaration to the item on this branch to clear it, because a waiver counts
   only when a reviewer wrote it first. You may correct the item's `verify:` or
   `touches:`, which are predictions, and the audit reads the correction
   (`PL-B8HZ`).

   **The mutation check refuses a branch whose unit tests miss a mutant of a
   line it changed**, or that weakens a changed simulator unit test (project
   owner, 2026-10-19, ratified, `PL-CZXN`, `PL-7FPD`). It can take from seconds
   to half an hour, so iterate with `make mutate`, which prints the same
   survivors, rather than by re-running the audit. Clear a refusal in one of
   these ways:

   - **Write the unit test that catches the mutant.** Only the unit tests run
     against it, so an integration test does not count. `uv run --group mutation
     mutmut show NAME` prints its diff.
   - **Mark an equivalent mutant `# pragma: no mutate`**, on the line, where no
     input can tell the mutant from the original. Say in the pull request body
     why each one is equivalent.
   - **Restore what a weakened test checked.** `docs/mutation-testing.md` § "What
     the check of a changed test leaves unmeasured" says what this half misses.

   Where the check says it has no answer, because the run failed, timed out, or
   could not place a mutant on a line, fix that cause and re-run. Never read a
   missing answer as a pass.

6. **Review the diff adversarially before the pull request is marked ready,
   where it touches `src/anesthesia_sim/` and changes roughly 200 lines or
   more** (project owner, 2026-09-20, ratified, over leaving it to a session's
   judgment case by case). Below that, `make check` and your own adversarial
   re-read of the diff are enough. `make check` proves only that what has a test
   still holds. `#784` merged green with three real defects, one of them
   `safety`-classed.

   Run independent passes over the change, each looking for a different class of
   defect: lifecycle and state, the domain invariants, what a displayed value
   could mislead a reader into, whether the new tests would fail if the
   behaviour were inverted, the rules this repository states, dead code. Then
   have a different pass attack what they return, because a finding nobody tried
   to refute is a suspicion.

   **Make one of the sceptics run the claim rather than reason about it**, with a
   scratch script under the offscreen platform. **Then distrust a high uphold
   rate.** Sceptics pointed at a named method tend to agree with it, so where
   almost nothing is refuted, check the `should-fix` and `nit` findings by hand
   before any of them reaches the queue.

   A confirmed finding joins the close-out. Fix it on this branch if it is in
   scope and the item's `touches` already include its file. Otherwise file it,
   under one `feature:` where the findings are one problem, and say in the reply
   what you found and what you left.

7. **Sort the survivors that step 5's audit printed**, as
   `docs/mutation-testing.md` § "Read a survivor" says, and list each one with
   its kind in the pull request body. Where a survivor shows a real gap in this
   change, write the test that kills it, and file an item for a gap that is not
   this change's. A survivor on a line the branch did not change never holds the
   pull request (project owner, 2026-10-17, ratified, over a whole-tree mutation
   score as a target, `PL-Y1PS`).

8. **Check every sentence of the text that the branch changed, before step
   5's audit.** Point 12 of `.claude/rules/plain-writing.md` says what the
   check covers. Do it on every branch, for each docstring, comment, message,
   document paragraph and item brief that the branch adds or rewords. The
   writing session does this check itself (project owner, 2026-11-11,
   ratified, over a copy edit of each branch after its text is written,
   `PL-J1ZM`).

   **Then compare the branch with the default branch:
   `python3 tools/new_prose.py --compare`** (`PL-JP8X`). It prints each changed
   passage with its word counts, and then each number, code span, item id,
   citation, equation, date and "no test yet" declaration that a changed file
   holds fewer times now. Put back each one that an edit dropped by mistake,
   because the safety-critical standard requires those facts. For each passage
   that grew, check that the added words give its reader a fact they act on, and
   cut the words that do not.

9. **Run the blind generalist review passes on a simulator branch, before step
   6's review, step 8's check of the text and step 5's audit**, because a fix for a
   finding changes the files those steps read. Every simulator pull request
   gets one pass before it merges, and one that changes the model's code, its
   parameter files or a specification document gets a second (project owner,
   2026-10-24, ratified, over two passes everywhere and over one pass
   everywhere, `PL-TDV9`).

   Commit the work, then run `python3 tools/blind_review.py`. It prints how
   many passes the branch owes. Where it owes none, this step is done.
   Otherwise it prints one brief per pass. Start one `general-purpose` subagent
   per brief, all in one message, at the session's own model and effort. Give
   each its brief exactly as printed and nothing else, so no pass sees this
   session's reasoning or another pass's findings.

   Treat each finding as a review comment on your own pull request. Check it
   against the code first, because a reviewer can be wrong. Fix a real
   `blocking` or `should-fix` finding on this branch, with the regression test
   the standards ask for. File a real finding that is not this change's with
   `bin/docket new`. Fix an `optional` one only where it is plainly correct
   and small. List every finding in the pull request body with the pass that
   named it and what happened to it: fixed in a named commit, filed as an
   item, or rejected with the reason. A fix made for a finding needs no
   further pass.

   Record the passes as a trailer in the last paragraph of the commit that
   applies the last fix, or of the next commit where there was none. List
   every finding by pass, with the reviewer's severity and what happened to
   it (`PL-0BRY`):
   `Blind-review: pass 1: blocking fixed, optional rejected; pass 2: blocking fixed repeat, should-fix filed`.
   Write `repeat` after a finding that a lower-numbered pass also named, and
   `pass 2: none` for a pass that wrote `NO FINDINGS`. Count an `optional`
   finding left as it is as `rejected`. Keep the trailer on one line, or indent
   each continuation line, because an unindented line stops git reading any
   trailer in that paragraph.
