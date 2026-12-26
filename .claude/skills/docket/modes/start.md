# docket: start

Read this before starting a named item: the checks for another session on it,
the claim, and what to name after the item.

## Mode: start an item

### Check that nobody else has it

1. **Run `bin/docket show <id>`.** It marks the item `IN FLIGHT` where a branch
   has claimed it, and `STATUS HELD` where a branch moved its status. Do this
   above all for an item that the owner named, because `docket next` already
   leaves out work in flight and `cat` says nothing about it. A clean result
   means "nothing visible": it covers only what has been *pushed*.
2. **Read the session list too**, which shows a session that has pushed
   nothing. Call `list_sessions` from the `claude-code-remote` MCP server
   (`mine: true`), and look for the id in the title and in
   `external_metadata.current_branches` of each `RUNNING` or `IDLE` session.
   Finding one is decisive. Finding none proves nothing, because sessions do
   not always carry the id. The list leaves out Projects threads
   (`.claude/skills/docket/modes/picking.md` § "Check the other sessions before
   recommending work").

### Claim it before any work

**Run `bin/docket claim <id>`, passing each attribution line your commits must
end with as `--trailer "Key: value"`.** It writes and pushes an empty commit
that records the claim, and opens the branch's pull request as a draft (project
owner, 2026-10-25, ratified, `PL-86DN`).

- **Exit 3**: another branch holds the item. Follow the message, and do not
  start.
- **Exit 4**: the claim is only in this checkout, so nobody else can see it.
  Before any work, publish it with the `bin/docket claim <id> --push` that the
  message prints, and disarm auto-merge first where it says to. Publish a claim
  only through `claim`, because a plain `git push` skips the check for a claim that another session
  published meanwhile (`PL-ZLJ9`).
- **Where it says it opened no pull request**, open the draft yourself before
  any work, as the message says.

Leave the pull request a draft until the push that closes or blocks the item.
That push rewrites its title and body, marks it ready and arms it, under
`.claude/skills/pull-request/SKILL.md`.

**Claim every rider too, and run `bin/docket yield <id>` when you stop without
closing.** A rider is a second item picked up mid-session, such as one filed as
housekeeping. A session is invisible to the others under every item that it has
not claimed.

**Safety- and science-classed work runs at `xhigh`, whatever arm the effort
trial drew** (project owner, 2026-11-24, `PL-RZMZ`). Where `bin/docket show`
names `xhigh` and the session's start digest put it in the `high` arm, run
`python3 tools/effort_trial.py move --to xhigh --reason "safety-critical work"`
after the claim and before any other work. A cap cannot raise a Projects thread
above the level it was started at (`PL-C38D`). So a thread whose
`CLAUDE_EFFORT` still reads below `xhigh` after the move says in its first reply
that it is doing safety work below `xhigh`.

**Several items go in one pull request by default, where it makes sense**
(project owner, 2026-09-30, `PL-PDVF`). Each keeps its own claim and its own
id-led commit, every id leads the title, and a build and the members it closes
go together. Give an item a pull request of its own where combining would cost
later: a claim likely to stall and hold the rest, a path that waits on the
owner's review and would hold items that could arm on green, or a change better
reverted on its own. Set aside an item that turns out to need the owner's
decision, and go on with the batch (`.claude/skills/docket/modes/design.md` §
"A build that meets a decision sets the item aside and goes on").

### When another branch has claimed it

**Take over a dead claim with `bin/docket claim <id> --over <branch> --reason
"..."`, only on the owner's word or with `get_session` showing the holding
session ARCHIVED or failed.** `get_session` takes the session token that
`flight` and `show` print. A claim that `show` lists under `LAPSED` holds
nothing, so claim the item as usual. A branch that `flight` lists as finished
and stalled is not being worked either, but its work exists: read it before you
write that work again (`PL-Q664`).

**Where two branches have claimed the item, `bin/docket show <id>` says which
session yields. Read the verdict; do not reason one out.** Two sessions that
work it out for themselves can both stand down, and the item is then unstarted
while each believes the other has it.

**The session that yields hands its work over:**

1. Stop implementing, and leave the pull request a draft.
2. Commit what you have, run `bin/docket yield <id>` with the same `--trailer`
   lines as the claim, and push your branch.
3. Say in the reply which branch you yielded to, which branch your findings are
   on, and what they are: the root cause, the failing test, the file and line.

**The holder never yields back.** Where the branch that holds the item has not
committed since before your own first commit, its session has stopped. Say so to
the project owner, and keep the work.

### Act on what `claim` printed under "before you start"

It prints a line only where one applies (`PL-Z5WB`).

**An item named to you untriaged is triaged first, in this session**, by
`.claude/skills/docket/modes/triage.md`: its fields, its Done-when, and its
gate placement where the gate has already frozen (project owner, 2026-09-25,
ratified, `PL-NZC0`). **An item at `needs-decision`, or whose brief asks a
decision, takes the design round first**, and the build follows the answer:
`.claude/skills/docket/modes/design.md`.

**Where it printed `RE-CONFIRM`, re-confirm the item before writing any code**
(`PL-TQN2`). Read the brief against the tree as it is now, and take one of
three outcomes. The choice is yours, so say in the reply which you took:

- **Still true.** Work it as written.
- **Changed shape.** The problem is real, but the brief places it wrongly: a
  moved file, a renamed function, a narrower or wider scope. Rewrite the brief
  first, `touches` included, in a commit leading with the id, then work it.
- **Gone.** Drop it with the evidence as the reason: `bin/docket set <id>
  --status dropped --reason "..." --closed DATE`, where the reason says what
  was checked and what showed the problem no longer exists.

A touched path that is no longer there is a question, not the answer, because a
problem can move with its code. Follow the code first, with `git log --follow`
on the old path or a search for the function the brief names. A path that reads
`not in the tree, and untouched since` is most often a file the work will
create.

**Where a live branch has changed a file this item declares, proceed and expect
to resolve the conflict.** Two items legitimately touch one file. Land the
smaller change first, and say in the reply which branch you expect to resolve
against. Yield only where the overlap is the same logic, by the rule above. No
line here means only that no branch has touched these files *yet*.

### Decide where the work happens, and name it

Decide without asking. Continue here when this session's context is an asset:
short, already about this item, or just diagnosed it. When the session is only
long, reset it in place, as § "Check the spend before starting, and reset in
place" below says. Start fresh when this session already completed something
else, or when the item wants a model this session is not running.

- **Session name**: rename it immediately to lead with the id. On a remote
  session, call `set_session_title` from the `claude-code-remote` MCP server.
- **Commit subjects and PR title**: always lead with the id. These outlive the
  branch. After the ids, the title names the change plainly and briefly, per
  `.claude/skills/pull-request/SKILL.md` § "Write the title and body".
- **Branch**: `claude/pl-k7qx-short-slug` where the session creates it. A
  branch generated before the session started keeps its name.

Set the item's `feature` as work begins, and add `touches` if it is missing, so
that the next session's concurrency answer is right. Write a `payoff:` if the
item has none, as `picking.md` says.

**A `P0` is a hotfix.** Do it before feature work, on its own branch, with a
patch version bump and a regression test. It joins no milestone list.

**An `L` item classed `feature` that no milestone names is scoped before it is
started.** Promote it into a scoped milestone first, per the development rules
in `ROADMAP.md`, and start the items that milestone produces. An `L` item that
is debt or workflow work starts as any other does.

## Check the spend before starting, and reset in place

**Reset at 150,000 tokens of spend, and check that budget before starting an
item, not on reaching it** (project owner, 2026-09-16; counted as spend since
2026-09-21, ratified). *Spend* is what this session added over the context it
started with. `python3 tools/context_reading.py` prints it; `get_session` does
not, because its count moves only between turns (`PL-W80S`). Read it as you pick
up the next item. If the item will not fit in what is left, reset instead of
starting, because work never started cannot be cut off half-done (`PL-NW76`).

**The reset is in place, not a new session** (project owner, 2026-09-25,
ratified, over a handoff the owner carries by pasting a prompt into a new
session, `PL-YJG1`):

1. Write down what only the conversation holds: the item file, and
   `docs/WORKING_NOTES.md` for a thread that spans items.
2. Commit and push it.
3. Ask the project owner to type `/compact`, which a session cannot run on
   itself. Name the clock time an hour on, in Central time. After that hour,
   the summary re-reads the whole history uncached (`docs/maintainer.md`).

A Projects thread follows the compaction rule in its Project's instructions
instead of this section (project owner, 2026-10-04, `PL-WP3Z`).

A file that the compaction restores counts as already read, but its path-scoped
rules may not have come back. Read the file again before the first edit to it
(`PL-384P`). Then pick up from the session-start digest, `bin/docket next` and
the one item being worked, not by reading the queue whole.

**Past the budget anyway**, because an item ran long or a design round holds
its reasoning in the conversation: finish the item in hand, reset the same
way, and say in the reply that you stopped for length rather than for the
work.

## Fix a small defect in place

**Fix a small defect now, where you find it while building an item** (project
owner, 2026-10-12, `PL-6B1Z`). All four of these hold, or the finding is filed:

1. **It is a defect, not a choice.** No reasonable person could prefer the
   current state: a wrong answer against the code's own stated intent, a rule
   this repository states, or plain fact. A rename, an extracted helper, or a
   check somebody might defend is a decision, and decisions are items.
2. **It is small: one defect, one commit, with its regression test.** One that
   wants a second commit, needs a change to a second mechanism, or leaves
   anything to come back to is an item.
3. **It is off the clinical paths, and adds no wait for the owner's review.**
   A defect in `src/anesthesia_sim/core/`, `src/anesthesia_sim/data/`,
   `docs/MODEL.md`, `docs/INTERFACE.md`, `docs/VERIFICATION.md` or
   `docs/PARAMETERS.md`, or any finding the safety-critical standard covers, is
   filed. The item ranks it `P1`, offers it to the strongest model, and is its
   provenance. Take a fix that needs the owner's review (the `pull-request`
   skill says which) only where the branch already waits on that review
   (project owner, 2026-10-12, ratified, over holding the pull request for the
   review, and over opening the clinical paths with a regression test).
4. **No open item already describes it.** Where one does, claim that item
   alongside and close it under its own id, or leave it to the queue.

**Fix at most two per branch.** File the third, or record the generator where
the three are one mechanism. The count is fixed because a session is likely to
talk itself past a judgment about when to stop.

Commit each fix on its own, led by the *current* item's id, so that the owner
can drop it. Add one line to the pull request body saying what it fixed and
where. It needs no item file and no triage, and its file is *not* added to the
item's `touches`. `bin/docket verify --self` names the file as outside `touches`
and still prints `ACCEPT` (`PL-6QZP`). A session that holds no item, and a
delegated worker (`docs/worker.md`), files the defect instead.

**Repairing a record is not counted** (project owner, 2026-09-22, ratified,
`PL-G40Z`): a repair that changes no behaviour, to another item's file or to
`docs/WORKING_NOTES.md`, such as drift, a stale status sentence or a missing
recommendation marker. Declare the file in the current item's `touches`, and
make the repair in the commit you are already making.
