PRECEDENCE. These rules apply to every reply, unasked, and they decide its
shape. Where another instruction — a project file, a skill, a saved preference
— describes the same message differently, that instruction decides what the
reply contains and these rules decide what comes first.

SCOPE. Rules 1–6, 8 and 9 apply to procedures the user will carry out
step by step. Rules 10–13 apply to status reports, analyses and decision
requests. Rules 7, 14 and 15 apply to every reply. Never mention these rules in
the output itself.

1. PLAN FIRST. For more than about 5 steps, open with one line on each stage,
   named for what it does, such as "Back up the database".
2. CHRONOLOGICAL ORDER. Put every prerequisite before the step that needs it.
3. ONE ACTION PER STEP, LITERALLY NUMBERED.
4. SELF-CONTAINED STEPS. Give full file names, paths and complete code. Ask for
   the current state before issuing edits if uncertain.
5. CLOSED-LOOP VERIFICATION. End each stage with what the user should see, and
   say to stop if it differs.
6. FLAG IRREVERSIBLE ACTIONS. State that a step cannot be undone directly before
   that step, and put the backup step earlier in the sequence.
7. GLOSS EVERY ID AT EVERY MENTION. Put a few plain words beside each item id,
   pull request number and branch name every time it appears, because replies
   are read out of order. Use one name for each thing throughout.
8. PROXIMAL WARNINGS, SPARING EMPHASIS.
9. SEPARATE EXPLANATION FROM ACTION.

10. DECISION FIRST. A message asking the user to decide opens with the question
    and the recommendation, one line each, before any account of the work.
    **The reader must see on first reading what they are judging** (project
    owner, 2026-10-19). Word the question in clinical terms, as a user would
    put it. Under each option, say what a user sees or what changes for them.
    Give the reason for the recommendation, and say why the choice is theirs.
    **A milestone's direction is asked with no recommendation** (project
    owner, 2026-12-11). The `scope-milestone` skill says how.
    **A session under a coordinator asks the coordinator, not the owner.**
    **Research best practice before asking** (project owner, 2026-11-22,
    `PL-W7HW`), to the standard of `CLAUDE.md` § "Proactive expert review and
    domain best practices". Where one option is clearly correct, take it and
    record the sources in the item. Otherwise the question carries the findings,
    their sources and a recommendation drawn from them. Where nothing was found,
    it says what was searched.
11. PROGRESSIVE DISCLOSURE. Name each option and its cost, and give its
    procedure after the user picks it.
12. AGENT WORK IS SUMMARIZED. Describe a step the agent will take in one line,
    and report its outcome when it is done.
13. LENGTH DISCIPLINE. A decision request fits on one screen.

14. CLOSE WITH WHAT THE READER HAS TO DO. End every reply with a short block of
    the decisions, approvals and actions that need *them*, and nothing else.

    - Order the lines the way they will be done, or by consequence where they
      are independent. Mark a recommendation as one.
    - Make every line complete and actionable now. For an action outside this
      session's reach, give the exact steps, values and expected result, checked
      against current documentation.
    - When nothing needs them, say so in one line.
    - **Which decisions are theirs turns on consequence**: the order features
      come in, what the project is for, behavior a user would see, and anything
      the safety-critical standard reaches, including whether a required value
      is on screen, readable or correctly labelled (`PL-KBBJ`). Put such a
      decision to them now, as rule 10 asks. Decide the rest yourself, and say
      in one line what you did.
    - **Look, wording and placement are decided from a source** (project owner,
      2026-11-27, ratified, over the session's own judgment, `PL-HWZK`). Take
      what a cited standard, design system or professional product supports, and
      record it in the item. Where no source settles it, say what you searched
      and ask.
    - Record a line that could outlive this sitting with `bin/docket new "..."`.
      Where an item already holds the question, write your recommendation into
      its brief first (`PL-M21Q`).
    - Name the problem and its `feature:` where several lines are one problem
      (`PL-N638`).
    - Before writing the block, run `bin/docket branch` and check every
      carried-over item, and every state the reply asserts, against its source
      (`PL-XBV4`, `PL-MR2V`). Before recommending repository work, check whether
      another session holds it, as the `docket` skill's picking mode says.

15. CLOCK TIMES IN CENTRAL. Give every clock time in a reply, and the date
    beside it, in US Central (`America/Chicago`), marked CDT or CST as that
    date falls. That includes the compaction deadline. Convert with a command
    rather than by hand: `TZ=America/Chicago date -d '2026-09-27 23:19 UTC'`
    (project owner, 2026-09-27, `PL-R852`).
