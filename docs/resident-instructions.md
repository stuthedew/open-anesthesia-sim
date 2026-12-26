# What loads before a session has read anything, and why

These files reach every session at launch, before a prompt has been read and
before any tool has run: `CLAUDE.md`, `.claude/rules/instruction-writing.md`,
`.claude/rules/expert-review.md` and `.claude/rules/plain-writing.md`, the
three rules carrying no `paths:` frontmatter and so loading unconditionally. `make check` prints what they
total. Claude Code documents both facts — "Rules without `paths` frontmatter are loaded at
launch with the same priority as .claude/CLAUDE.md", and "target under 200 lines per CLAUDE.md file. Longer
files consume more context and reduce adherence"
([memory](https://code.claude.com/docs/en/memory)).

That is the cost. This file is the ledger of what was done about it: which
resident text was routed to a cheaper carrier, which stayed and on what
argument, and which reductions were considered and refused. It exists so the
question stops being re-opened from scratch — `PL-JQY5` was filed against the
same number and dropped as a duplicate the same day, and the pass it asked for
was never run.

## The standard this applies, which is not readability

The test is **adherence**, not prose quality. Nobody reads these files for
pleasure; the question is whether each rule fires at the moment a session needs
it, at the lowest resident cost. Wordiness is therefore a symptom and never the
defect, and the fix is *routing* — moving a rule to the cheapest carrier that
still delivers it — rather than rewriting. `.claude/rules/plain-writing.md`
holds the prose-quality standard, deliberately apart from this one, and the
`prose-quality` feature's items apply it to the existing text.

`.claude/rules/rule-routing.md` holds the four dispositions, cheapest first: a check or script; a skill; a
path-scoped rule; resident. The question each is answered against is *at what
moment does a session need this rule, and what is the cheapest thing that
delivers it then.*

One constraint decides most of the hard cases. "A path-scoped rule loads when
Claude uses the Read, Write, or Edit tool on a matching file", and when a Bash
command such as `cat` reads one ([memory](https://code.claude.com/docs/en/memory),
section "Path-specific rules", compared with the page's `.md` on 2026-10-19,
`PL-124X`). A rule that loads with a write arrives after that write's content
was composed, so it cannot carry a rule that must fire before a first write,
or before any file is opened at all. Most
of what is resident here is of exactly that shape: it governs how a session
receives a request, decides an approach, or writes a reply, none of which is
preceded by a read.

## What was routed out

| Rule | Was | Is now | Why it moved |
| --- | --- | --- | --- |
| Never prune remote-tracking refs | 10 resident lines | `.claude/hooks/git/reference-transaction`, a git hook the session-start hook installs (`PL-82J5`) | Whether a command deletes a ref is decidable from what git is about to do, which git hands this hook. The prose fired when a session remembered it; the hook fires always, and its deny message carries the recipe the caller actually wanted. It guards agent sessions and not a human at a terminal, which is the scope the prose had too. |
| How to restart a merged branch | inside that bullet | the `docket` skill's `stranded` section, and the hook's deny message | Needed at branch recovery, which is where the skill already is, and at the refusal, which is where the question is being asked. |
| "A push demand after a merged branch may be false" | inside that bullet | `.claude/hooks/stop_hook_patch.py`'s `UNPATCHED` message | Already routed by `PL-WW08`; the resident sentence was a second copy. The message prints at the one moment a session meets a false demand. |
| The doc-sweep procedure | 11 resident lines | the `docket` skill, Mode: close out | Fires at close-out, which `CLAUDE.md` already requires the skill for. The *trigger* stays resident in one sentence, with its safety reason, because without the reason a session reads the sweep as tidiness and skips it under pressure. |
| A prompt naming a lane is `docket next workflow`, run first | 334 characters, § "Session and tool-use efficiency" | `subprojects/docket/src/docket/cli.py`'s lane line, covered by `subprojects/docket/tests/test_cli.py` | The command now prints the fact the rule existed to supply — which lane its own answer is in, and the other lane's pick with the literal command beside it. It is silent only when the caller already named a lane, or when no `workflow_paths` boundary is declared; this project declares one, so it always fires here. What it costs: the print corrects a session *after* a bare run rather than before it, which is one extra command instead of a wrong item started, and that was the whole of `PL-0D4X`'s harm. The rule and that history stay in the `docket` skill (`PL-4H01`). |
| Prefer finishing a feature to advancing several | 159 characters, § "The queue" | `subprojects/docket/src/docket/plan.py`'s `rank()`, which prints the rule beside every ranked item | The ranking implements it and states it verbatim — "A shipped feature beats progress on several, so the feature nearest done ranks first." The clause it does not carry is "do not override it toward novelty", a prohibition on the session that no ranking can enforce; but the printed rationale puts the counter-argument at the moment of the override, which the resident sentence did not. This was the one bullet in that section this file had never tested (`PL-4H01`). |
| "Restarting a branch that carries nothing of its own is a reset rather than a merge" | a clause of the base-merge bullet, § "The queue" | `bin/docket branch`'s restart line, from `format_branch_state` in `subprojects/docket/src/docket/render.py`, pinned by `test_the_branch_state_line_prints_the_command_for_each_state` in `subprojects/docket/tests/test_vcs.py` | Dropped when `PL-6MW8` rewrote the bullet for strict up-to-date checks. The rewritten rule is about open pull requests, and a branch with nothing of its own has none. `bin/docket branch` prints the restart command at the moment it applies, which was confirmed by running its test before the clause was removed. The fuller restart recipe was routed out earlier, in this table's row on how to restart a merged branch. |
| "Run pytest, Ruff, and the configured type checker before finishing" | 70 characters, § "Architecture and development discipline" | nothing — it stays resident, once | A de-duplication rather than a routing. Twenty-seven lines below, equally resident, § "Session and tool-use efficiency" states the same rule more precisely: it names `mypy` rather than "the configured type checker", and adds when to run it in full and what to use while iterating. Nothing was in the deleted line that is not in the surviving one (`PL-4H01`). |
| Which claim shapes hold a captures-only pull request unarmed, and the five decisions behind them | 1,095 characters of `CLAUDE.md`'s commit-and-push bullet, from "A claim on the branch leaves it unarmed" to "merge half the work" | `bin/docket arm`, from `subprojects/docket/src/docket/arming.py`, whose docstring now carries the decision records, pinned by the `test_arm_` tests in `subprojects/docket/tests/test_cli.py` | A claim is a recorded fact since `PL-3FYK`, so whether one rides a branch is read from the tree instead of recognized by each session from a catalog of shapes - and each shape the catalog missed had been an item (`PL-QP9Z`, `PL-1MCK`, `PL-KWCY`). What stays resident, at 520 characters, is the trigger - ask before arming and before every later push - and what each answer does to the pull request, because a push is preceded by no read. The same pass rewrote three sentences, in the housekeeping and naming bullets and in rule 14, that described every in-flight guard as matching commit subjects, which the claim record ends (`PL-MB2W` § "Deleted"); net across both files, 709 fewer characters (`PL-DDYD`). |
| "Keep scientific/simulation code independent of the UI toolkit" | 65 characters with its newline, § "Architecture and development discipline" | `tools/import_boundary_check.py`: `PySide6`, `pyqtgraph`, `numpy` and `anesthesia_sim.app` permitted in no module under `core/`, and `flet` and `flet_charts` in none under `src/`, pinned by `tests/unit/test_import_boundary_check.py` | Retired under § "When a resident rule is retired", below. Its failure is an import, which the check reads from the tracked tree at every `make check` and in CI, where the sentence fired only when a session remembered it. Observed firing on 2026-10-17, before the line was removed: with a staged one-line module under `core/` holding `from PySide6 import QtWidgets`, the tool reported 56 modules read and 1 error naming that line and exited 1; without it, 55 modules and 0 errors; its 70 tests passed. The check, `docs/apparatus.md` and `docs/ARCHITECTURE.md` cited `CLAUDE.md` as the rule's source, which the 2026-09-16 correction below had warned would strand the citation, so all three now cite `docs/ARCHITECTURE.md` § "Layering", the section that states the layering the boundaries enforce (`PL-ZYHX`). |
| "Put no simulation calculations in UI callbacks" | 50 characters with its newline, § "Architecture and development discipline" | `.claude/rules/ui-calculations.md`, loaded by `paths: /src/anesthesia_sim/app/**` | A callback is written only with a file under `app/` open, so the rule reaches the one moment it binds, every time, which is the promise the refused path-scoping of every invariant to `src/**` could not make. It stays prose there, because whether an expression is a simulation calculation is the judgment half no check decides, and the rule now also says where the line sits, `docs/ARCHITECTURE.md` § "Layering", and what is checked around it (`PL-ZYHX`). |
| The pull request procedure: opening on approval without asking, the web harness's "only when asked", item-only arming, `bin/docket arm`'s three answers, bringing `main` in once, the three stops on failed checks, and reading the body back | the commit-and-push bullet after its first sentence, and the whole base-merge bullet, § "The queue": `CLAUDE.md` 4,387 characters shorter, net of the trigger sentence that replaced them | `.claude/skills/pull-request/SKILL.md`, whose 441-character description loads at launch. `.claude/hooks/push_check_guard.py` names it after a push it lets through, and the email guard in `tools/email_screen.py` after a pull request call, pinned by `test_a_push_it_lets_through_names_the_pull_request_skill` and `test_a_pull_request_call_the_guard_lets_through_names_the_read_back` | A session needs it only at a push, a pull request call or a failed check. A hook sees the first two. A failed check arrives as an event that names it, which is the case `PL-SN2Z` measured: a resident sentence and a skill description started the `docket` skill on 8 of 8 requests that named the moment. Section "The pull request procedure, routed to a skill 2026-10-24", below, has what stayed and why (`PL-S2NL`). |
| The generator rules: how a generator is recorded, why a live one ranks above everything but `P0`, the tier of a defect in the machinery that finds them, and the pause's history and end condition | the generator bullet and its `impairs-generators` paragraph, § "The queue", and the pause paragraph, § "What this project is": `CLAUDE.md` 2,363 characters shorter, net of the two paragraphs that replaced them | `.claude/skills/docket/modes/triage.md` § "Generators, and how they rank", with the rules unchanged. The pause was removed on 2026-12-07 (`PL-TB24`). | Triage is where a generator is recorded and ranked. Two rules apply earlier, so they stay resident: the two endings, in the reply that finds a generator, and the pause, before any workflow mechanism is built. Section "The generator rules, routed to the triage mode 2026-10-24", below, has what stayed and why (`PL-6VJ3`). |
| "New tools use the standard library only, so a hook or a bare checkout can run them without the project virtualenv" | 120 characters, § "Prefer deterministic tooling over repeated model work" | `test_no_tool_imports_outside_the_standard_library` in `tests/unit/test_tools_portability.py`, run by `make check` and CI, which reads every Python file under `tools/` and `.claude/hooks/` | Retired under § "When a resident rule is retired". Its failure is an import, which the test reads from the tree. Observed firing on 2026-10-24: with a throwaway probe file under `tools/` holding `import yaml`, the test failed, naming the file and the import and saying the tool "cannot run in a checkout with no virtualenv". Without the probe, it passed. The sentence after it, on why a script beats model work, stays (`PL-JRVV`). |
| "A commit closing more than one item leads with all of them, comma-separated", and its reason, that `docket check` recovers a closed item's pull request from the newest subject naming it | 272 characters, the naming bullet in § "The queue" | `tools/pr_title_check.py`, run in the required `pr-title` job and by `make check`, which refuses a pull request whose title does not lead with every id it closes. Its tests `test_the_incident_this_exists_for_is_refused`, `test_an_id_mentioned_but_not_leading_does_not_count` and `test_a_title_leading_with_every_id_passes` pin that. Step 1 of `.claude/skills/docket/modes/close-out.md` states the rule when the closing commit is written | A squash merge makes the pull request title the only subject that reaches `main`, and the check holds that title to every closed id. The stated reason had also stopped being true. Since `PL-HMZZ`, `bin/docket record` writes the pull request number onto the item, and `tools/pr_record_check.py` refuses a closure without it, so nothing recovers a number from a subject. The three tests passed on 2026-10-24 (`PL-JRVV`). |
| The context-budget reset procedure: what spend is, why `get_session` cannot read it, the reset in place and its Projects-thread variant, what compaction keeps, the case of a session past the budget, and the measurement against trimming instead | the budget bullet in § "Session and tool-use efficiency" after its first sentence | `.claude/skills/docket/modes/start.md` § "Check the spend before starting, and reset in place" | A reset happens when an item starts or a session runs long. The resident sentence keeps the budget, the command and the moment to check, and points to the procedure. § "The reset procedure and the housekeeping rule, routed to the docket skill 2026-10-24". |
| Why housekeeping is filed first, what is too small to file, and the two ratified records on deleting remote branches | the housekeeping bullet in § "The queue", after its first sentence | `.claude/skills/docket/modes/capture.md` § "Mode: housekeeping nobody filed", which already held most of it | The mode applies when a session files work that no item names. The resident sentence keeps the rule, the branch exception and a pointer. Same section. |
| The readers of each document: the rows of the reader table for `docs/MODEL.md`, `docs/INTERFACE.md`, `docs/VERIFICATION.md`, `README.md`, the design records, `docs/machine-survey.md` and `docs/references/`, `ROADMAP.md` and `docs/consultant-brief.md` | nine rows of `.claude/rules/plain-writing.md`'s table, 2,450 characters net of the sentence that points to them, 2026-11-22 | `.claude/rules/document-readers.md`, which loads with those documents, and which `tools/new_prose.py` reads beside the resident table | A session writes in a document only after opening it, so the rule reaches that moment every time. The rows for docstrings, comments, string literals, replies, item briefs, commit messages and pull requests stay resident, because a session writes those without opening a document first. § "The document readers, routed out 2026-11-22" has the count (`PL-7YHK`). |

Net: 548 resident lines to 541, and 39613 characters to 38845. Both units are
here because they answer different questions and `PL-QV1F` made characters the
one the tool reports: lines are what the documented 200-line target is written
in, and characters are what actually moved — `CLAUDE.md` −1006 against
`.claude/rules/instruction-writing.md` +238.

The 238 that came back are the two conclusions this pass had to record where
the question gets asked: the pointer to this file in `CLAUDE.md`'s preamble,
and the settled answer at the top of `.claude/rules/instruction-writing.md`.
Both are conclusions rather than arguments. The arguments are here, where
nothing loads them at launch.

## What stays resident, and on what argument

Grouped by the argument, because the arguments repeat and the blocks do not.

**Fires on receiving a request, before anything is read.** `Working with the
project owner` in full — the outcome-is-the-requirement rule, the stop-and-wait
rule, the three cases for a proposed implementation, and the scope limits on
all of it. There is no read, no tool call and no skill between the prompt
arriving and the session deciding how to answer it; nothing but resident text
reaches that moment. The same argument covers `What this project is`, which
sets the horizon every one of those judgments is made against.

The session-length cap in § "Session and tool-use efficiency" was added on
2026-09-16 on the project owner's decision, and is resident for this group's
reason rather than its own: a session decides whether to keep going while it is
working, and no read precedes that. The four dispositions were put to the owner
as real options — a `SessionStart` budget line, a periodic `get_session`
self-check, a low `/autocompact`, or the habit alone — and the habit was chosen,
so what is resident is the rule and there is no mechanism to route it to. It
carries its own measurement (2.5–5.6% of a 263k–519k context) because the
alternative is every later session re-deriving the trim proposal this pass
refuted; a rule that does not carry its refutation gets re-opened, which is the
cost `docs/resident-instructions.md` exists to stop paying (`PL-H253`).
Since 2026-10-24 the resident sentence keeps only the cap, the command that
reads spend and the moment to check it. The reset procedure and that
measurement moved to `.claude/skills/docket/modes/start.md` § "Check the spend
before starting, and reset in place", as § "The reset procedure and the
housekeeping rule, routed to the docket skill 2026-10-24" records (`PL-Z90G`).

It was reshaped on 2026-09-16, same number and a different moment: the budget
is read *before starting an item* rather than on reaching the cap, and an
overrun externalizes before handing off (`PL-NW76`, owner-approved). That
sharpens this group's argument rather than changing it — the moment is now a
session deciding whether to *begin* the next item, which no read precedes
either, and it is the moment at which the rule can still act without loss. The
stopping form could not: overshoot was bounded by the gap between natural
breaks rather than by the cap, and `PL-H253`'s own author read 176,689 before
looking. Still no mechanism, so there is still nothing to route it to.

It was reshaped again on 2026-09-25, same number and moment and a different
reset: push, then the owner types `/compact`, instead of a handoff the owner
carries by pasting a prompt into a new session (`PL-YJG1`, ratified). The
moment is unchanged, so the argument for residency is too. The edit replaces
the handoff instruction and its 25,000-token rebuild figure, which `PL-W80S`'s
measured floor of 81,048-115,320 had already falsified. The net growth, 543
characters, is the one sentence on what compaction keeps and re-attaches:
without it the next session to read the rule re-derives the objection that
compaction drops detail, which is the objection this edit answers. Still no
mechanism. The `SessionStart` `compact` hook the reset seemed to need was not
built then, because Claude Code 2.1.282 clears its loaded-rule set on
compaction and a path-scoped rule re-attaches on the next matching read.

That reasoning was corrected on 2026-09-27 (`PL-384P`). It holds for a file
read after compaction, but the up-to-five files compaction restores count as
already read, so an edit to one needs no read first and can go without its
rules. The clause saying rules re-attach was replaced by one saying to read a
restored file again before the first edit to it. The ask now names the clock
time an hour on, after which the summary re-reads the whole history uncached.
Net growth: 216 characters. Both additions are needed at a moment no read
precedes: the first edit after a compaction, and the reply asking for one. The
hook is built now, as a line the digest prints on `compact` only. It carries
the re-read at the moment compaction lands; the resident sentence covers a
session where hooks do not run.

The gate-scope bullet in that section was added on 2026-09-16 for the same
reason and against a measured asymmetry. The stop-and-wait rule is stated once,
bolded, at line 66; the cases that release it are stated four times — a note
rather than a gate (line 96), decomposition (line 246), filing an item (line
254), opening the pull request (line 343) — across 250 lines, none of them
emphasised, each buried in a bullet about something else, plus rule 14's three
dispositions in the other resident file. Claude Code's own documentation names
the consequence: "if two instructions contradict each other, Claude may pick
one arbitrarily" ([memory](https://code.claude.com/docs/en/memory)). The project
owner reported the predicted failure — decisions offered that `CLAUDE.md`
already settles. The bullet restates no rule; it names where each release
lives, at the one place a session is guaranteed to read them together. It is
resident because the moment it governs is a request arriving, which this
group's argument already covers, and it costs 683 characters against a hazard
that was costing a decision per session (`PL-5D2R`).

That section's closing paragraph — the apparatus is not judged by its share of
the queue — was added on the same argument and for a measured reason
(`PL-9J2W`). `apparatus` appeared in `CLAUDE.md` three times and every one was a
warning: "at permanent risk of becoming the work instead", "a lower and
different bar", "where the two compete for a session, the simulator wins"; and
`.claude/rules/apparatus-standard.md` adds that polishing it "is the most common
way this project wastes a session". The one sentence arguing for investment is
scoped to the simulator by its own words. So a session that reached the ratio
had three warnings and no counterweight, reliably concluded the project was
overinvesting in tooling, and the project owner supplied the missing half by
hand — every time, and never in writing. It is resident rather than routed
because the judgment happens while a reply is being composed, with no read
before it, which is this group's argument exactly. What was written is the
*test* rather than a defence: the specific objection still lands, and only the
general one is foreclosed.

**Fires on writing a reply.** `.claude/rules/instruction-writing.md`, all of
it, and this is the file the item asked hardest about. Rule 14's closing block
alone is 88 of its 140 lines and applies to every reply of any kind; rules 1–9
apply whenever a reply contains a procedure the reader will execute. A reply is
not preceded by a read, so `paths:` frontmatter would defer the file past the
moment it governs. A skill would not help either: a skill is invoked when the
model judges it relevant, which is the same recognition act the rules already
require, with a load failure added. **It is resident by necessity, and the file
now says so at the top.** Do not re-open this without a new mechanism to point
at.

Rule 14 grew 199 characters on 2026-09-19, on the project owner's own
statement of the division of labour: "I'll say what feature order I want or if
we need to change big picture stuff, but granular stuff, unless it's
incredibly consequential, I don't care to comment on". It sits in rule 14
rather than in a skill because the moment it governs is the closing block
itself - a session choosing between deciding a question and handing it over,
which happens as the reply is written and after any skill has done its work.
The `docket` skill's triage section carried the wrong test and was corrected
to point here rather than to restate it, which is the routing rule's answer to
one rule wanted in two places. `PL-HGN6` carries the finding, and `PL-C4RS` is
the instance that produced it.

**Fires when the approach is being decided.** `.claude/rules/expert-review.md`
— the domains this project's review reaches across and the design principles
that follow from them. The constraint above names three moments: receiving a
request, *deciding an approach*, and writing a reply. This section had a group
for the first and the third and none for the second, which is the moment this
file governs, so the routing pass had nowhere to put it and left it
path-scoped. A design round is a reply — the owner describes a feature, the
session proposes an approach — and no read need precede it; scoped to `src/**`,
`docs/**` and `tests/**` it arrived only when a session happened to open an
item file, which `docs/**` matches by accident. The project owner asked for it
directly (2026-09-05): the expert standard applies in a design round, "equally
if not more critical", because that is where the approach is still free to
change. Refused as the cheaper alternative: leaving it scoped and adding a
resident directive to go and read it, which fails the same way a skill does for
`instruction-writing.md` above — it is the same recognition act, with a load
failure added. Its code-and-provenance half stayed path-scoped in
`.claude/rules/sources-and-docstrings.md`, because the Gas Man rule and the
docstring obligations both fire with a file already open. Cost: +4721
characters, the largest single addition this file records (`PL-WWDT`).
`PL-M7QH` added one principle to its list, parse, don't validate, at +508
characters with nothing cut: the nearest line, favoring interfaces that prevent
errors, is about what a user is shown, and stays. Its pattern went to
`.claude/rules/core-domain.md` on the same split, because it fires with a
`core/` file already open.

*Extended 2026-09-16, +1420 characters (`PL-GDB0`, project owner).* The section "Say
what would falsify it, then record the instance rather than the rule": before
writing a rule into `ROADMAP.md` or `docs/MODEL.md`, name what would make the
sentence stop being true, and where the answer is already on the roadmap,
record an instance with its condition rather than a rule. Three instances in
one session bought it, each caught by the owner and none by any gate.

*Extended 2026-09-21, +2348 characters (`PL-0GMC`, the durable-versus-cheap
trade, project owner).* The section "Count what undoing it would cost, before taking the
cheaper route": where two routes reach one end state and one of them will have
to be redone, name what would have to change to switch later and count what is
already downstream of the choice, then take the cheap route only when that
count is small. The owner's five-year form of the test — *which option will we
be glad we implemented in five years?* — is carried as the tie-breaker for
where the count genuinely cannot be taken, not as the opening move.

**Nothing was cut to pay for it, and the reason is the carrier rather than the
rule.** This is not a new obligation entering the set. It is one the project
owner has been supplying by hand, in chat, whenever a session reached a fork,
and their own report is that it works every time they do — which is the carrier
failure exactly: it reaches the design rounds they are present for and no
others. Nothing resident was doing that job, so there is nothing superseded to
retire here. Two candidates were looked at and both fail the rewrite test in
§ "When a resident rule is retired": `CLAUDE.md`'s "Challenge assumptions when
warranted" is about inertia rather than cost asymmetry, and its
irreversible-architectural-problems clause is a *ranking* where this is a
*trigger* — the new section is what lets a session recognize one, so cutting it
would remove the thing being triggered.

**Why it is a forcing question and not a statement of the philosophy.** A value
("do it right once") can be agreed with and not applied, which is how a
resident rule rots without anyone noticing. A count cannot: either a number was
produced or it was not, and the reply shows which. It is also symmetric, which
is the property that stops it being quoted as licence to over-build — a
mechanism with nothing downstream fails it — and that keeps it from colliding
with `.claude/rules/apparatus-standard.md`, which argues the other way on the
apparatus paths.

**What should retire it.** The decidable sliver is presence rather than
judgment: 74 of the 345 open items carry an `**Approach**` or `**Decision
needed**` section (measured 2026-09-21, excluding `done` and `dropped`), and a
check could refuse one that enumerates two or more routes and records no count
of what is downstream. Not built, on `CLAUDE.md` § "Prefer deterministic
tooling over repeated model work": it would fire on all 74 at once without
changing a decision, which is the defect that section retires a check for.
Build it once the store holds a run of items written under this rule to
calibrate the shape against, and this block goes when it does.

*Extended 2026-10-18, +995 characters (`PL-YJY3`, waiting for another
instance).* The section "Count what undoing it would cost" now says that a
recommendation to build the durable route only once another instance turns up
is the cheap route, so the count applies to it. It also says when the rule of
three applies. Nothing was cut to pay for it. The section's opening frame, "two
routes to one end state", is what the deferral escaped. Rewriting that frame to
cover a deferral would cost about as many characters and would drop the worked
example that makes the case recognizable. That example is `PL-51B7`'s first
recommendation, which deferred checked types this way and which the owner
refused.

**Path-scoping was measured against this rather than waved off, and it loses
on one moment.** Two rules already scope `docs/MODEL.md` — `citing-sources.md`
and `sources-and-docstrings.md` — and nothing scopes `ROADMAP.md`, so the
cheap version was a fourth path-scoped file over both. It would have fired: all
three instances opened the file before writing it. What it would not have
caught is that two of the three were *stated in a reply first* — floating
recorded as refused, and the strip recommended — and reached the project owner
before any file was opened. That is the deciding-an-approach moment this whole
file governs, which is why the rule sits beside the count-first discipline it is
the sibling of rather than in a rule of its own. The alternative refused with
it: widening `citing-sources.md` to `ROADMAP.md`, which would drag a
source-routing document into every roadmap edit.

*Corrected 2026-09-07, +450 characters, no routing change (`PL-X19T`).* The
paragraph carrying the Gas Man rule into a reply said a reference
implementation is *never* the authority for a constant, which the shipped
parameter set contradicts: most of what this project stores adopts one, on
decisions recorded in the data files. The absolute could not simply be
deleted — the case it names, a reply answering "where did this constant come
from?" with "Gas Man", is exactly right and is the reason the paragraph is
resident at all — so what replaced it states the true rule and points at the
one document that decides it, which takes more words than a false absolute
did. No block arrived or left, and the routing argument above is untouched.

**Fires before a first write, which no read precedes.** The architecture
invariants that stay: simulation time as explicit state, deterministic results,
tests with every core behavior change, validated versioned parameter files and
no executable equation in them, plus the milestone bound and the quality suite.
The list had seven until 2026-10-17, and the one-source principle beside them
has its own entry below. Two left that day (`PL-ZYHX`, decided 2026-10-03), and
§ "What was routed out" records where: simulation code independent of the UI
toolkit is retired, because `tools/import_boundary_check.py` catches its
failure, an import, at `make check`; and no calculation in a UI callback loads
with `app/`, the one place a callback is written. The data-file bullet stayed
and was reworded to name the typed payloads in `core/parameters.py`, which
refuse a formula where a number belongs; what is left of it to hold is that no
field is added for an evaluator to read, and no check decides that. Of the
rules that stay, the wall-clock one is also guarded by the same check, which
confines `time`, `datetime`, `random`, `secrets` and `uuid` out of `core/`, and
it stays resident because it is wider than the import: a real duration passed
in from `app/` must not reach the run either, and no import shows that. The
same check confines Pydantic to `core/parameters.py`, the seam the data-file
bullets rest on. The determinism and test bullets have no check that catches
the whole of their failure, so the argument that a check fails at `make check`,
after the code is written, where the invariant is cheaper to hold before, still
carries them.

*Corrected 2026-09-16, +10 characters, no routing change (`PL-Y88W`).* The
toolkit invariant, then the first of seven here, read "independent of Flet"
until `PL-3SQT` took both Flet distributions out of `pyproject.toml`, the port
being complete. The name had outlived the rule twice over.
`import_boundary_check.py` cited `CLAUDE.md` as this rule's authority for
holding `PySide6`, `pyqtgraph` and `numpy` out of `core/` (`PL-9KDK`) while
restating it in three of its own comments as "independent of the UI toolkit" —
so the cited source stood narrower than the boundary built on it. And the count
in this block said *two* invariants had a check behind them when that boundary
had already made it three, which mattered more than the wording: this file is
what § "When a resident rule is retired" reads to decide whether a rule still
has a carrier, so the undercount was an error in the instrument rather than in
the prose.
Both are corrected above. The invariant is now named by what it is rather than
by the toolkit of the day, which is `PL-YVM1`'s rule for version numbers one
category over, and is the wording the enforcing tool had already chosen. No
block arrived or left. The bullet itself left on 2026-10-17, as the paragraph
above records, and the check and `docs/ARCHITECTURE.md` § "Layering" carry
the wording now.

**Fires before the session would have any reason to load the `docket` skill.**
The two working modes, capture, housekeeping-filed-first, capture-intent-by-
readiness, the id in the commit subject, commit-and-push-as-you-go, and the
compounding-friction test. Each of these is acted on *before* a queue workflow
is recognized as one — and the ideation mode's whole content is that capture
must cost nothing, which loading a skill would contradict. The `docket` skill's
own preamble records the same boundary from the other side.

**Fires when a session decides where a new rule goes.** The behavior-change
rule and its four dispositions. This is the routing test itself; it has to be
resident or the routing question is never asked. Path-scoping it to `CLAUDE.md`
would fire only after the session had already chosen this file as the
destination, which is the decision it exists to inform.

**Fires when a session decides to solve something by hand.** `Prefer
deterministic tooling over repeated model work`. Scoping this to `tools/**`
would deliver it only to sessions already writing a tool — precisely the ones
that do not need it. The sessions it is for are the ones that never opened
`tools/`.

**Required unconditionally.** The safety-critical clinical-output standard, and
the two-standards paragraph that keeps `.claude/rules/apparatus-standard.md`
away from `src/`. `PL-6SBB` is what the second one costs when it is scoped
wrongly: a session quoted the apparatus bar as the standard for `src/`,
correctly, from a sentence whose scope was three sentences away.

## What published measurements say about file size and adherence

`PL-H253` concluded that session length, not the size of the resident set, is
what moves adherence. It rested on this project's own count: the resident set
was 2.5-5.6% of the contexts measured. `PL-YJG1` later found two of its three
outside sources overstated. The measurements below were published since, and
they are recorded here so that the next proposal to trim the resident set for
adherence meets them (`PL-RLS3`). All three papers are preprints. Their
summaries below come from the arXiv abstracts as read on 2026-10-04 and again on
2026-10-18. Neither read was verbatim: the abstract pages were reached only
through a fetch tool that summarizes, because this container cannot reach
arXiv directly. Check a figure against the abstract before quoting it. The full
texts were not read, so the range of file sizes each paper tested is not
recorded.

- **McMillan D**, "Instruction Adherence in Coding Agent Configuration Files: A
  Factorial Study of Four File-Structure Variables", arXiv:2605.10039, May 2026,
  https://arxiv.org/abs/2605.10039. Across 1,650 Claude Code sessions, file
  size, instruction position, file architecture and contradictions in adjacent
  files had no detectable effect on compliance after correction for multiple
  testing. The largest effect was within a session: each further function
  generated lowered the odds of compliance by about 5.6% (OR = 0.944).
- **Gloaguen T, Mündler-Sasahara N, Müller MN, Raychev V, Vechev M**,
  "Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding
  Agents?", arXiv:2602.11988, February 2026, https://arxiv.org/abs/2602.11988.
  Context files did not generally improve task success and raised inference
  cost by over 20% on average. Repository overviews did not help, and the
  files were useful for stating non-standard coding practices. Its outcome is task success on a benchmark,
  not adherence to a project's own rules.
- **Jaroslawicz D, Whiting B, Shah P, Maamari K**, "How Many Instructions Can
  LLMs Follow at Once?", arXiv:2507.11538, July 2025,
  https://arxiv.org/abs/2507.11538. Accuracy fell as the number of
  instructions rose, and models favoured earlier instructions.
- **Anthropic**, "How Claude remembers your project",
  https://code.claude.com/docs/en/memory, read verbatim on 2026-10-18: "target under 200
  lines per CLAUDE.md file. Longer files consume more context and reduce
  adherence."

**The sources disagree about adherence and agree about cost.** Anthropic's
documentation says longer files reduce adherence; McMillan's study found no
detectable effect of size. Both Anthropic and Gloaguen et al. say a longer file
costs more context, which is the cost the routing rule in `CLAUDE.md` already
pays down. McMillan's within-session effect points the same way as this
project's own count: the length of the session is the lever. So none of these
is a reason to trim a resident rule. The finding that would reopen the question
is an adherence failure traced to where a rule sits in a file, and none has
been recorded.

## Reductions considered and refused

- **A ceiling on `check_resident_instructions`.** Reopened on 2026-11-20 and
  built on 2026-11-21: § "The cap of 2026-11-21" below. This bullet is the
  earlier refusal, kept as the record of it. Refused in the code itself,
  and the refusal is right: a limit is met by deleting a rule to reach a
  number, which is the one outcome this pass must not produce, and no number
  the tool could hold would know which rules a session must see before it reads
  anything. `MATERIAL_RESIDENT_DELTA` is not that and does not reopen it: it is
  a *floor* below which the advisories stay silent, so a typo fix is not asked
  to justify itself (`PL-QV1F`). A floor withholds a demand; a ceiling would
  create one.
- **Compressing the precedence paragraph in `CLAUDE.md` § "Working with the
  project owner", which restates `.claude/rules/instruction-writing.md`'s own
  PRECEDENCE block.** About 10 lines are recoverable and both files are always
  resident together, so the duplication is real. Kept anyway: the rule is a
  *precedence* rule, whose entire failure mode is a session resolving a
  conflict the wrong way, and stating it only in the subordinate document is
  the weaker arrangement. Reversible in one edit if the project owner would
  rather have the lines.
- **Path-scoping the architecture invariants to `src/**` and `tests/**`.** In
  practice it would fire — almost every session touching the simulator reads a
  matching file first. "Almost" is the objection: these are safety-architecture
  invariants, and a trigger that usually fires is the wrong trade for eight
  lines. Reopened for one of them on 2026-10-03 and done on 2026-10-17
  (`PL-ZYHX`): the callback rule alone moved to `/src/anesthesia_sim/app/**`,
  where the trigger always fires, because a callback is written only with an
  `app/` file open. The rest stay, on this bullet's argument.
- **A check that fails when a resident block has no row in this file.** It is
  decidable, and it would keep this ledger honest. Refused because it would key
  on bold-lead prose, which gets reworded often enough that the check would
  fire without changing a decision — the defect `.claude/rules/apparatus-standard.md`
  § "A check earns its place every run, or it is retired" names. The pointer in the growth advisory does the same job
  at the same moment for no upkeep.

## When a resident rule is retired

`CLAUDE.md` § "Prefer deterministic tooling over repeated model work" gives
*checks* a retirement test — "A check earns its place every run, or it is
retired" — on the ground that one firing every run without changing a decision
costs attention forever. Resident *rules* had no equivalent. What they had was
the protection in § "The queue" ("never delete a rule for being wordy") and the
ceiling refused below, so the set could only grow: 35721 characters to 44697 in
the five days to 2026-09-05, against a routing pass that found 563 characters to
move. `PL-NJTZ` is the counterweight, and this is the test it points at.

**A resident rule is retired when its failure mode is now caught
deterministically** — by a check, a hook, or a command that prints the rule at
the moment it fires. Not when it is long, not when it is old, and not to reach a
number. Wordiness is still never a reason; obsolescence is.

**Or when a measurement shows that sessions do the same without it.** The
project owner asked on 2026-12-26 for proof of "what text actually earns its
context window". `PL-19YP` holds the method: fresh agents answer the same
situations with the text and without it, the answers are graded blind, and a
cut is tested on new situations before it merges.

Three things this deliberately does not become:

- **Not a ceiling.** The refusal below stood unchanged until § "The cap of
  2026-11-21", and was not reopened by this section: "a limit is met by deleting a rule to reach a number, which is
  the one outcome this pass must not produce." A qualitative test names the
  carrier that replaced the rule; a numeric one names only the shortfall.
- **Not a licence to rewrite.** A rule whose *evidence* has gone stale while its
  other triggers have no carrier stays put. The `list_sessions` bullet in
  `.claude/rules/instruction-writing.md` is the worked example: `PL-66FP`'s
  release case is now hard-refused in `release.py`, but a tag, a merge and a
  branch deletion still meet no check, and cutting only the dead clause would be
  rewriting rather than routing. It was measured at 1287 characters, the largest
  single candidate anywhere, and left resident (`PL-4H01`).
- **Not silent.** A retirement is recorded in § "What was routed out" above with
  what now enforces the rule, exactly as an addition is recorded in "What stays
  resident". The ledger is the audit trail in both directions or it is not an
  audit trail: a later session must be able to find where a rule went instead of
  concluding it was dropped.

The carrier has to be observed firing, not assumed. Each of the three routings
recorded above names a file and a test, and each was run against the tree before
the rule was removed.

## What is not a carrier, and why the list stays at four

`CLAUDE.md`'s dispositions are for a **rule** — text that binds a session
whether or not anyone remembers to supply it. Two things this repository uses
look like carriers and are not, and the list is right to omit them (`PL-JQVB`).

- **A paste-able brief** — `docs/consultant-brief.md`. It reaches a session
  only when the project owner pastes it, so a rule routed there binds the
  sessions they happen to paste it into and no others, which is not a rule. Its
  whole design depends on that: `PL-1H3H` chose a pasted user message over a
  skill precisely so that `.claude/rules/instruction-writing.md`'s precedence
  block and `.claude/rules/apparatus-standard.md`'s scoping would *not* reach
  it — a consultant reviewing the apparatus must not load, by opening the thing
  under review, a rule saying that tree is not worth reviewing. A carrier for a
  *pass* rather than for a rule.
- **An agent definition** — a custom subagent. None exists in this tree, and
  `PL-1H3H` records why the one that was considered was refused: a subagent
  returns a summary to a parent and cannot hold a conversation, and a custom
  agent inherits the whole `CLAUDE.md` hierarchy anyway, so the isolation it
  appears to buy is smaller than it looks. Should one ever land, it is a
  *reader* of the rules rather than a carrier of them, and the disposition it
  routes to is still one of the four.

Nothing is lost by the omission: a rule that would have gone to either belongs
in a skill, on a path, or resident, and the list already names those.

## Re-running the measurement

`make check` prints the total in characters over lines, the per-file breakdown
in both, and the change in characters against the default branch on every run;
`python3 tools/doc_check.py check` alone is the same line.

**A second line prints beside it: the instruction text a session can be made to
load** — `.claude/skills/**`, the path-scoped rules, and `docs/worker.md`. It is
reported separately and never summed with the resident total, because a skill
that is never invoked and a rule scoped to `src/**` cost most sessions nothing,
so one figure would overstate every session and describe none. What it closes is
a blind spot rather than a policy gap: between `v0.4.0` and `v0.4.22` this
project's `CLAUDE.md` grew 3,135 characters and `.claude/skills/docket/SKILL.md`
grew 15,416, so the growth advisory reported 16% of the instruction text that
was actually added and a routing pass into the skill read as a pure reduction
(`PL-JQVB`). Routing a rule into a skill remains the preferred answer to the
growth advisory, so the second line raises no advisory of its own — printing
both halves of the move is the whole of what was missing. Characters are the
unit that decides, because a line count resolves nothing inside an unwrapped
paragraph and the two resident files are not wrapped alike (`PL-QV1F`). Growth raises the routing question at the moment text is added,
which is what `PL-H7XN` built and what this file is the first application of.
`PL-BKQW`'s second advisory catches the shape the total cannot see: text added
and other text trimmed to pay for it, which sums to nothing.

**Two more payloads joined the total on 2026-09-21, and the basis changed with
them (`PL-44DG`).** Both reach every session at launch and are resent on every
turn, and neither was counted by anything:

| Payload | Characters, 2026-09-21 | What it is |
| --- | --- | --- |
| SessionStart digest (`.claude/hooks/docket-digest.sh`) | 4,169 | the hook's *output*, measured by running it |
| `docket` skill description frontmatter | 625 | what the skill listing shows before the skill is invoked |

Against a reported 66,773 that is a 7.2% undercount, and the digest is the half
that **grows on its own**: it carries the dead-ends list and scales with the
store, so it is the one component of resident cost that can rise with no edit
to any instruction file — precisely what a size gauge is for. The skill
description is the other end of `PL-JQVB`: routing a rule into a skill moves
its body out of the resident total and leaves its description in, and until
now neither half of that was visible.

**So a figure printed before that date and one printed after are not
comparable.** The series in `CLAUDE.md` § "A behavior change takes effect in
the session that asks for it" — 8,903 at inception, 49,991 on 2026-09-13,
60,199 on 2026-09-19 — is the instruction files alone. `doc_check` still
reports that quantity, as `ResidentInstructions.comparable_total`, and it is
what the growth advisory compares; the printed total is now that plus the
runtime payload. Read a jump across this date as a change of basis, not as
growth.

The digest is deliberately left out of every comparison. `git show <ref>:<path>`
returns a hook's source and never its output, so there is no baseline for it:
compared, it would read as growth of its whole size once and then forever. It
is counted in the total, which is true, and excluded from the delta, which
keeps the advisory meaning what it says. Where the hook will not run, the
measurement declines and says so rather than reporting a total short by four
thousand characters in silence.

## Rule 14's refresh bullet, added 2026-09-19

**The carrier test.** No check can read a reply, so disposition 1 cannot hold
this; a skill loads at its own trigger and a closing block is written in every
reply, so disposition 2 cannot; and a reply is not preceded by a read, which
rules out a `paths:` scope. Resident is the only disposition left, which is the
same argument the rest of this file's rules stand on.

**Why the existing bullet was not enough.** "Re-verify every carried-over item"
already sat beneath it and had been followed by *recalling* rather than by
refreshing. The project owner's words were that the block "is always out of
date", and the sitting that produced the rule is the evidence: a pull request
merged, its branch was deleted, the base moved twice and a third session pushed
a branch re-adding a file this session had renamed - all inside one turn, none
of it visible without a fetch.

**What it costs and what should retire it.** About 500 characters. It first
named three commands, `git fetch origin`, `bin/docket flight` and `bin/docket
stranded`, because no one command answered the question. `PL-CM40` is the item
that would collapse it to one, at which point this block shrinks rather than
grows. `PL-QSGX` made `bin/docket flight` fetch as its siblings do. So the
separate `git fetch origin` step was dropped on 2026-10-18 (`PL-ZKT8`), and the
rule now names two commands. The outcome the owner specified, a refresh before
every closing block, is unchanged.

## The attribution sentence, added 2026-09-24

The bullet of `CLAUDE.md` on naming the work after the item ended, from that
day, with the line every commit a Claude session makes carries: `Co-authored-by: Claude <noreply@anthropic.com>` and never a
model-named co-author, with a `Claude-Session:` line allowed to stay. It
restates the project owner's 2026-09-16 decision in `PL-B11M`, which until then
was written only in item briefs: `PL-B11M`'s, and the two that quote it,
`PL-LWMS` and `PL-SL16`. No file a session reads before
committing stated it, and 800 of the 970 branch commits of the pull requests
merged from 2026-09-17 to 2026-09-24 carried a model-named co-author
(`PL-SL16`).

**The carrier test.** A commit is written before a session would think to look
anything up, and no read precedes it, so no `paths:` scope reaches it. The
`docket` skill reaches the claim commit, but its claim step asks for "each
attribution line your commits must end with" without naming one, and a line
placed there would bind only once the skill had loaded. Disposition 1 is
`PL-LWMS`, a check on the trailers a pull request's commits carry, and it is
held twice: it is a new check under the generator pause, and it is to be built
only if this sentence does not hold.

**What decides it is the instruction it has to beat.** The harness sends each
session an attribution reminder naming a model-named `Co-Authored-By` line, and the
reminder states that
"the user's own instructions about these lines, such as a CLAUDE.md or memory
rule, take precedence over this reminder". A `CLAUDE.md` sentence is the carrier
that clause names. The sentence also says why it wins, because `PL-SL16` found
the reminder winning where nothing said so: `PL-LWMS`'s session passed the
model-named line to `bin/docket claim --trailer`, and only the claim's refusal
of a blocked item kept it off a commit.

**Why nothing is cut.** Nothing resident stated the decision, so nothing is
superseded: before this edit, neither `co-author` nor `attribution` appeared in
any of the four resident instruction files. Nothing else pays for it either.
`tools/doc_check.py`'s growth advisory refuses trimming other resident text to
offset an addition, and names text the project owner asked for as an answer
already given; this is that text, asked for on 2026-09-24.

**What it costs and what should retire it.** 344 characters. It retires only if
a model-named co-author is refused at the moment a commit is written. `PL-LWMS`
as briefed reads the pull request's commits in `pr-title`, after the push, so
it would stand behind the sentence rather than replace it, as the checks behind
the architecture invariants do above: GitHub keeps a pull request's branch
commits after the squash, so a model-named line caught there costs a rewrite of
the branch. Whether the sentence holds is measured rather than assumed.
`PL-LWMS` re-runs `PL-SL16`'s census over the first 30 pull requests merged
from branches cut after the sentence reached `main` - a session keeps the
`CLAUDE.md` it launched with, so an older branch cannot test it - and that
count decides whether the check is built.

## Product focus, added 2026-09-25

`CLAUDE.md` § "What this project is" now declares product focus from
2026-09-25: a session given no particular work picks from `bin/docket next
product`, an apparatus finding stops it only when it blocks it, and root causes
go to the Projects trial's coordinator (`PL-NZC0`). § "A root cause of more
than two items is pulled, not queued" gains one sentence: a head found in a
product session takes the second of its two endings, after the product item.
Both are the project owner's ratification of `PL-2866`'s fourth pass, which
lifted the generator pause for them (`PL-6Q9L`).

**The carrier test.** The blocking test fires when a finding arrives in the
middle of product work, and nothing is read between the finding and the
session deciding whether to stop for it. The generator sentence has to sit
beside the rule it narrows, because that rule is resident and would otherwise
be obeyed whole: a session that has just identified a live head holds the
unamended endings, and the first of them is to fix it in this session. The pick
itself belongs to `docket next`, so the skill carries it as well, in
`SKILL.md`'s Implementation paragraph and
`.claude/skills/docket/modes/picking.md`, and the trial-time
detail - the head waits for the coordinator until the owner adds it to the
trial's Goal line - lives there rather than here.

**Why nothing is cut.** Nothing resident stated a focus, so nothing is
superseded, and the generator sentence narrows a rule rather than replacing
one. The owner asked for this text on 2026-09-25, which the growth advisory
already names as an answer. And the paragraph is written to be removed: product
focus holds until the owner ends it, and ending it deletes the paragraph.

**What it costs and what would falsify it.** 975 characters. The blocking test
is wrong if deferred apparatus defects bite product sessions more often than
about 1 in 10 product items, the rate measured over 2026-09-15..25 (7 found
during product work against 72 simulator items closed); `PL-RB9W` counts it on
or after 2026-10-09. Where the root causes go is tested by the trial's own bar
in `PL-NZC0`, which now carries the fallback if it fails.

**The `focus` key, added 2026-10-25.** The paragraph's last sentence now names
`docket.toml`'s `focus` key, which points the digest's `Top:` line at the
product lane (`PL-2CPD`). The key is what the digest reads, and the paragraph
is the rule a session obeys, so ending the focus has to remove both. The
sentence is resident because the paragraph it ends is. Nothing is cut: the old
clause "ending it deletes this paragraph" is kept inside the new sentence, and
no other resident text says where the focus is recorded. It costs 99
characters.

## Rule 14's Projects-thread sentence, added 2026-09-25

Rule 14's `list_sessions` bullet now ends by saying the call lists no Projects
thread, and that while `PL-NZC0`'s trial runs, its Order list is what the
threads will take, triage included (`PL-DR3G`). It was measured that day.
`list_sessions` returned 28 rows with `mine: true` and 12 without. Neither
listing held the running "Stream B: PL-J16N" thread or the trial's
coordinator, though both reached back past the hour each was created in.
`get_session` read both by id: origin `claude-in-hearth`, tagged
`hearth-thread` and `hearth-overview`. The `tags` filter answered "tags filter
is not currently available", which the tool's own description says it does
for an in-session caller.

**The carrier test.** The sentence fires where the rest of the bullet does, as
a reply recommends work. No read precedes that moment, so a skill or a
`paths:` scope would arrive too late. No check can carry it either. The
harness withholds the threads from every call a session can make, and a
`docket` field marking the Order list's items would be a new mechanism under
the generator pause, restating a list the trial already keeps.
`.claude/skills/docket/modes/start.md` said the call returns every session's
title. It now names the exception and points to the rule, which is where the
fact lives.

**Why nothing is cut.** Nothing resident said the call has a blind spot, so
nothing is superseded. The bullet's other clauses were measured for routing in
`PL-4H01` and kept, for the reason § "When a resident rule is retired" gives.
Without the sentence, the bullet hands over a partial reading as a complete
one. That is the floor `.claude/rules/apparatus-standard.md` refuses.

**What it costs and what should retire it.** 311 characters. The first
sentence goes when `list_sessions` lists a `hearth-thread` session or its
`tags` filter answers inside a session. The second goes when `PL-NZC0`
closes.

## Rule 14's reachability sentence, added 2026-09-26, retired 2026-11-10

**Retired.** The condition at the end of this section was met on 2026-11-10.
A session reads the network setting with the `get_environment` tool, and the
owner set it to `Full` that day, so no list of allowed domains is left to
misreport (`PL-6VZF`). `.claude/rules/citing-sources.md` still says to probe a
host before saying it does not answer. Removing the sentence took 357
characters out of the resident set. What follows is the record of why it was
added.

Rule 14's re-verification bullet now ends by naming a host's reachability as
external state: probe the host before a reply repeats that it is blocked, and
count only a refusal at CONNECT as a block (`PL-M701`). A session asked on
2026-09-26 what v0.6.0 holds had told the project owner that `blender.org` was
blocked, repeating `ROADMAP.md` without probing. The owner had it on the
environment's allowed domains, and every `blender.org` host answered a probe
that day.

**The carrier test.** The failure was in a reply about the release plan, and
no read preceded it that a `paths:` scope could hang on.
`.claude/rules/citing-sources.md` already says to check a host before
concluding anything about a source, and it loads only on `docs/MODEL.md`,
`docs/references/` and the stored parameter files. No check can carry it
either: whether a host answers depends on the owner's settings on the day, not
on the tree, and a script flagging present-tense block claims in prose would be
scripting the judgment half. A skill has no trigger that precedes a reply.

**Why nothing is cut.** The bullet's general sentence, that anything asserted
about external state is checked before it is repeated, is the rule this one
applies, and it did not fire: a block written into a checked-in file reads as a
fact about the tree rather than about the environment. Nothing resident said
otherwise, so nothing is superseded.

**What it costs and what should retire it.** 326 characters of prose, 357 with
its wrapping. It goes when a session can read the allowed domains, since a
check could then compare a document's claim against the list;
`$HTTPS_PROXY/__agentproxy/status` reports the proxy's state and not its
policy, checked 2026-09-26.

## Never cite a source from memory, added 2026-11-10

`PL-6VZF` added four sentences to `CLAUDE.md` § "Proactive expert review and
domain best practices", in the bullet that already says to consult the source
before forming a recommendation. They say to read a source in the session
before citing it, to say what was read, and not to cite a source that cannot
be read. In the design round of 2026-11-10 a session gave the owner five
claims marked "from memory", because the network allowlist refused the hosts
that held their sources. The owner opened the network that day and said: "you
should never cite anything from memory. Should always look it up".

**The carrier test.** A citation is given in a reply, and a session reads no
file before it writes one, so a `paths:` scope cannot carry the rule.
`.claude/rules/citing-sources.md` loads only on the stored parameter files,
`docs/MODEL.md` and `docs/references/`. No check reads a reply before it is
sent.

**What was replaced, and the cost.** The four sentences are 317 characters.
Rule 14's reachability sentence, 357 characters with its wrapping, was retired
in the same change, by the condition its own section set.

**Widened on 2026-11-11 to a fact stated with a disclaimer (`PL-J3H7`).** The
four sentences name a cited source. A session then told the owner where a
macOS setting is, marked "from memory, and not checked against Apple's page",
and cited nothing, so the sentences did not apply. The owner answered: "Can
you stop? Just look it up", and "The looking up instead of from memory
statements should be default behavior for me in all interactions". One
sentence, 159 characters, now says never to state a fact with such a note,
and to look it up and give the source. The carrier test above applies to it
unchanged. Nothing was cut to pay for it: it widens a sentence that is one
day old, and no other sentence in that bullet covers a fact with no citation.

**Widened on 2026-11-24 to a paper's full text (`PL-KQF4`).** The bullet asked
a session to say whether it read a full text, an abstract or an index record,
so a paper read only in abstract could still be cited. In the model review of
that day, several sources reached the owner marked "abstract read". The owner
answered: "If looking at paper, don't just read abstract". Two sentences, which
add 213 characters to the bullet, now say to read a paper's full text, and where
none can be reached, to say so and rest no recommendation on the abstract. The
carrier test above applies to them unchanged. Nothing was cut to pay for them,
and the instruction files stay under the cap.

## Rule 15, clock times in Central, added 2026-09-27

Replies gave clock times in UTC, the zone `bin/docket`'s digest, the
container's `date` and GitHub's timestamps print, and the project owner reads
US Central: the compaction deadline `CLAUDE.md` asks a session to name reached
them as "23:42 UTC", a sum left for them to do. They asked for every time in
Central, "whatever Madison Wisconsin is" (`PL-R852`). The pause on new
workflow mechanisms does not hold it back, being the owner's own request,
which lifts the pause for that request.

**The carrier test.** No check can read a reply, so disposition 1 cannot hold
it; a skill loads at its own trigger and a clock time can turn up in any
reply, so disposition 2 cannot; and a reply is not preceded by a read, which
rules out a `paths:` scope. Resident is what is left, as for the rest of this
file.

**Why nothing is cut.** No resident sentence named a time zone, so nothing was
superseded. The reset procedure's "name the clock time an hour on" said which
time and not in which zone, and took its zone from rule 15. `PL-Z90G` moved
that procedure to `.claude/skills/docket/modes/start.md`, which names the zone
itself.

**What it costs and what should retire it.** About 430 characters, and 30 more
in the scope line. It retires only if the zone replies are read in changes.
Moving the conversion into the tools would spare the command and not the
rule, since git and GitHub print UTC as well.

## Rule 16, copy-edit a decision request or a long reply, added 2026-11-04, retired 2026-11-10

**Retired.** The owner took replies out of the copy editor's review on
2026-11-10: it edits only the documents and code that a clinician, a learner
or a contributor reads, and `tools/new_prose.py` prints no passage for a reply.
Removing the rule took about 620 characters out of the resident set. What
follows is the record of why it was added.

On 2026-11-04 a session's closing block twice asked the owner to "approve,
change or reject the four-part design in my last reply", and the owner had to
ask what the decision was. The owner decided that a reply which asks for a
decision, or runs over 150 words, goes through the `copy-editor` agent before
it is sent, the same agent that edits a branch's prose at close-out
(`PL-J1ZM` part 3, `PL-22T5`).

**The carrier test.** No check or hook reads a reply before it is sent, so
disposition 1 cannot enforce it. A long reply can come in any session, at no
skill's trigger, so disposition 2 cannot carry it either. A reply is not
preceded by a read, which rules out a `paths:` scope. Resident is what is left.

**Why nothing is cut.** No resident sentence said to review a reply before
sending it. Rule 13 asks that a decision request fit on one screen. That
stays, because it is a property of the reply, and the copy editor cuts only
repeated, wordy or misplaced sentences and sets no length.

**What it costs and what should retire it.** Rule 16 costs about 580
characters, with its words in the scope line. Rule 16 retires if the harness
gains a hook that can hand a reply to the agent before it is sent, or if the
owner judges edited replies no better than unedited ones.

## `## Compact Instructions`, added 2026-10-01

Compaction is the routine reset since `PL-YJG1`, and it writes its summary
from a fixed prompt that asks for no sources, no refuted routes and no line
between what was checked and what was inferred. The first live compaction, on
2026-09-25, kept 8 of the 20 references its session had cited (`PL-NK5K`).
The same prompt, read from the Claude Code 2.1.286 binary on 2026-10-01, tells
the summarizer to follow "additional summarization instructions provided in
the included context", with a `## Compact Instructions` section as its first
example, and `CLAUDE.md` is in that context. Asked for by the owner on
2026-10-01, which lifted the generator pause for it; the pause had ended in
any case.

**The carrier test.** The moment is the summarizer's prompt, which reads the
context as it stands. A check cannot write the summary, a skill is re-injected
truncated and only if it was invoked, and a path-scoped rule loaded mid-session
is summarized away with everything else. `CLAUDE.md` is the one carrier the
summarizer certainly sees, so disposition 4 is the only one left.

**What it replaced.** Two historical asides in the reset bullet of § "Session
and tool-use efficiency": the 176,689-token reading of the session that wrote
the start-budget rule, and "not the 25,000 once written here" beside the
compaction floor. Both are provenance, which `PL-NW76` holds, rather than
instruction. That paid about 200 of the section's roughly 470 characters;
`CLAUDE.md` went from 48,851 to 49,123. Nothing else was cut, because the
rest of the bullet is the rule.

**What it costs and what should retire it.** 272 characters net. It retires
if the compaction prompt stops honouring instructions in context, which the
2.1.286 binary was read for and 2.1.288's still does. Read against the
summaries on 2026-10-03 (`PL-YZY4`): the six written with it in context mark
checked conclusions *verified*, 1 to 7 times each, where none of five written
without it does so more than once, and the first lists its refused routes with
their reasons. It stays. Still unmeasured: whether it keeps sources under a
citation load like the 20 above.

## The retirement clause's decision test, added 2026-10-01

`CLAUDE.md` § "Prefer deterministic tooling over repeated model work" ended its
retirement bullet with "an advisory nobody acts on is a candidate for
retirement rather than promotion". It now says an advisory is retired only
after naming the decision it was built to change and where that decision is
taken: still taken somewhere, the advisory is routed to that moment first and
retired only if it still changes nothing there; no such decision, it is fluff
and goes. Nobody reading it is the symptom, not the test (project owner,
2026-10-01, ratified, over an item of its own, `PL-1XZD`).

**What it replaces, and the cost.** The clause it replaces is the one quoted
above, 85 characters; the new one is 449 characters, so the
resident set grows by 364. Nothing else was cut: the bullet's other
sentences each carry a different fact (the build gate, the cost of a check
that fires uselessly, that removal is a legitimate outcome, that hard failure
is for exact rules), and `PL-ZBJ0`'s evidence citation is what a later session
would reopen the bullet against.

**Why "nobody acts on it" was the wrong test.** It conflates no decision
existing, which is fluff, with a decision existing that the signal never
reaches at the moment it is taken, which is the routing question `CLAUDE.md`
asks of every rule and had never asked of a check. The project already
practised the second reading - `PL-G6J5` retired the slow-command advisory on
a count, and `.claude/rules/expert-review.md` lists a check retirement among
the things not tightened without measuring the suppressed side - but the
resident sentence did not point at it, and a reply on 2026-10-01 used the
naive proxy ("nothing would read it") in the owner's hearing.

**The carrier test.** The clause fires when a reply proposes retiring a check,
which is a design round: no read precedes it, so a `paths:` scope arrives too
late, and no check can decide whether a decision still exists somewhere,
which is the judgment half. `.claude/rules/expert-review.md` carries the
count that follows once the decision is named; this clause carries the step
before it.

## Rule 14's obvious-calls test, and three clauses in `CLAUDE.md`, added 2026-10-03

`PL-PDVF` moved the rules the project owner had set for sessions in the
Projects trial's instructions into the repository, one record each, and
`PL-KKHD` wrote the owner's read list into `bin/docket arm`. Four of the moves
are resident, and this section is their test.

**Rule 14's "Which of the first two applies" bullet** now carries the owner's
own words of 2026-09-27: a choice with one clearly correct option is taken,
recorded in the item and said in one line, an item closed on its own
measurements included, and a choice is offered only where it is genuinely
close, changes the goal or cannot be undone, with the recommendation first.
The carrier test is the bullet's own: it governs a reply, which no read
precedes, so a `paths:` scope and the skill both arrive too late and no check
can read a reply. **What it replaced.** The sentence beginning "A choice whose
options are all defensible and whose blast radius is one document's phrasing"
is kept as an instance of the owner's test rather than as the test itself,
with its three examples; nothing else in the bullet said what the owner's
sentence says. About 330 characters net.

**`CLAUDE.md`'s reset bullet** gains one sentence: a Projects thread, into which
the owner cannot type `/compact`, writes its next steps into the item file,
pushes, says so in one line and stops, and the coordinator starts a fresh
thread on the branch. The moment is the budget check the bullet already
prescribes, which precedes no read a `paths:` scope could hang on, and the
`docket` skill has no trigger there. **Why nothing is cut.** The `/compact`
sentence stays true for every session the owner can type into, so nothing is
superseded. About 310 characters.

**`CLAUDE.md`'s commit-and-push bullet** gains the two stop rules the trial's
instructions carried since 2026-09-25 - `main` red for a reason outside the
item, or the same check failing twice, stops the session, which tells the
owner before any retry - and `PL-KKHD` rewrote its `hold` clause for the
owner's read list in the same pull request. A session meets a red check at a
push, after its reads, and would retry before thinking to look anything up,
which is the resident case; the `hold` clause was resident already and is a
rewrite, not a growth, though the advisory counts the longer wording. **Why
nothing is cut.** No resident sentence said what to do with a red `main` or a
second failure: the base-merge bullet waits for `main` to be green again and
did not say to stop. About 290 characters for the stop rules and 559 for the
longer `hold` clause, the two directories the owner added the same day
included.

**What should retire each.** The obvious-calls test, nothing short of the
owner withdrawing it. The Projects-thread sentence, the trial's end
(`PL-NZC0`). The stop rules, a check that holds a push while `main` is red,
which none does. The `hold` clause, `arm` printing the owner's list in every
answer, which it does since `PL-KKHD` - the clause stays because a push is
preceded by no read, as the row above on the claim shapes already found.

## The fix-now door, widened 2026-10-12

`PL-3MJH` built the door narrow on 2026-09-01: no new test, no file outside
the current item's `touches`, no defensible alternative, two per branch. Two
weeks of filings to 2026-10-12 showed what the narrowness cost - 176 S-effort
defects filed, 37 of them incidental finds by ordinary sessions, and the door
named as taken in two pull-request bodies of about 1,440 - and the project
owner asked for small defects fixed in place whenever discovered (`PL-6B1Z`).
The bullet now admits the fix's own regression test, replaces locality with a
record (the fix's own commit under the current item's id, one line in the pull
request body, `bin/docket verify --self` naming the file), keeps the defect
test and the cap, and stops at the clinical floor and at adding a read hold.

**The carrier test.** Unchanged from `PL-3MJH`'s: the rule fires when a
session notices a defect mid-work, which no read precedes, so a `paths:` scope
cannot carry it; whether something is a defect is judgment, so no check can
decide it; and the whole point is that the decision is taken without loading
the queue skill.

**What was cut to pay for it.** Test 1, no new test, and the sentence that made
the safety exclusion automatic through it, replaced by the explicit floor; test
2's two sentences on what `verify --self` does, folded into the record
paragraph; and the sentence pointing at the two widenings `PL-3MJH` refused,
which this edit decides. The bullet still grows by about 1105 characters,
because the floor and the read-hold line have to be said where test 1 used to
imply them, and the fourth test and the record line say what locality used to
make unnecessary.

**What should retire it.** A check that could tell a defect from a choice,
which none can and `CLAUDE.md` refuses to script; or the door falling back
into disuse, which the pull-request bodies under `docs/pr-bodies` would show.

## The one-source-of-truth principle, added 2026-10-12

**Widened 2026-10-19** (`PL-2LB5`). The project owner asked for one source of
truth "everywhere", as "a core design principle", fixed "structurally". The
bullet now names state and documents as well as values, says a second copy is
fixed by its shape rather than as one instance, and names the two copies that
must stay copies: a test's independent expected value and a cited published
value. The test-oracle exception keeps the principle from removing the
independence that verification needs. What it replaces is the history clause about three
heads re-entering under a path-scoped rule, which `PL-4S6C` still carries. The
carrier test below is unchanged: the moment is still a first write that no read
precedes.

`PL-4S6C` wrote one bullet into `CLAUDE.md` § "Architecture and development
discipline": a shared fact has one source of truth, imported from the module
or data file that owns it and never derived again beside it, with the
record-or-read test, the two checks that carry the decidable part, and a
pointer to the apparatus rule's three shapes. The project owner asked for it
in those terms on 2026-10-12 - "I want this to be a hard coding principle.
Shared facts should be one source of truth" - and, offered a check, said both
"I'm not saying we need to build a check, but this seems like critical
context/instruction to follow" and "I'm not saying no check. I'm saying make
sure this happens. However the best approach". So the instruction is wanted
as context in its own right, and the approach that makes it hold was the
session's to choose: the check, beside the sentence.

**The carrier test.** The moment is a session about to write a new reader of
a fact, often into a new file, which no read precedes, so a `paths:` scope
cannot fire first: `.claude/rules/apparatus-standard.md` has carried the
three shapes since 2026-10-01 (`PL-HC8P`) and loads only once an apparatus
file is opened, and three generator heads stating this fact closed and
re-entered under it. A check carries the decidable part -
`tools/literal_home_check.py` for numbers under `src/`,
`tools/import_boundary_check.py` for imports, and `tools/fact_home_check.py` for a
reader of git, the tree, the GitHub API, the default branch or a shell
command outside its home and for a name defined twice - and what no check
reaches is whether two readers read one fact that touches no primitive, which
is the judgment half `CLAUDE.md` refuses to script. The `docket` skill has no
trigger at a write.

**Why nothing is cut.** No resident sentence stated the principle: `PL-40SJ`
grepped `CLAUDE.md` for it at its close on 2026-10-03 and found nothing, and
the same grep found nothing on 2026-10-12. The data-file bullet beside it is an
instance of this rule and says more - validated, versioned - so it stays.
1,237 characters, the bullet's length by the count `make check` applies to the
resident set.

**What should retire it.** Nothing in sight. The checks carry what a check
can decide; what stays resident is the principle the owner asked for as an
instruction, which no check can carry. It shrinks if the judgment half ever
becomes decidable, and goes if the owner withdraws the principle.

## The plain-writing rule, added 2026-10-17

`PL-8ZTQ` added `.claude/rules/plain-writing.md`, a third rule with no
`paths:`. It says how a sentence is worded: whole sentences, words in their
everyday sense, one point per sentence, reasons stated in words, and new prose
written plainly even where the code around it is dense. The project owner
asked for it on 2026-10-17: "How do we make the default doc writing style more
human readable repo wide going forward?"

**The carrier test.** The moment is any write of prose. A docstring edit
follows a read of its file, but an item brief, a commit message, a pull
request body and a reply follow no read, so a `paths:` scope would miss the
texts the owner reads most. No check can carry it: the cheap counts tested
against blind ratings did not separate awkward text from plain, and
readability is the judgment half that `CLAUDE.md` refuses to script. A skill
has no trigger at a write. Subagents load the resident rules, so the rule
reaches them too. `tests/unit/test_doc_check.py` fails if the file gains a
`paths:` scope.

**Why nothing is cut.** No resident sentence said how to word a sentence. The
only prose guidance was the anti-padding paragraph in the path-scoped
`.claude/rules/sources-and-docstrings.md`, which this rule does not repeat. It
is text the owner asked for, and `CLAUDE.md`'s preamble gained one line
pointing at it: 4,180 characters for the rule and 78 for the pointer, by the
count `make check` applies to the resident set.

**What should retire it.** Nothing in sight. `PL-Y55Q` measures whether
sessions follow it, and a failing result adds a review step rather than
removing the rule. It goes if the owner withdraws it.

## Pull request titles, added 2026-10-17

`PL-VGDX` added one paragraph and three examples to the resident
`.claude/rules/plain-writing.md`. The paragraph says that a pull request title,
after the ids the `pr-title` check requires, is a short phrase naming the
change, what it changes and why, in names a reader already knows. The project
owner asked for it on 2026-10-17, after a title read "give the first CI part 2
of every 5 ordinary tests", and judged that title's two later versions as too
conversational and as plain.

**The carrier test.** It stays under the test the rule already passed: a title
is written when a pull request opens or is retitled, and no read precedes
that. The `docket` skill's start mode now points at it, but a session retitling
at close-out does not reload that mode. `tools/pr_title_check.py` cannot carry
it: whether a title is plain is judgment, which `CLAUDE.md` refuses to script.

**Why nothing is cut.** No resident sentence said what a title's words after
its ids are for, so there was nothing to replace. The paragraph and examples
add about 1,200 characters to the resident set, by the count `make check`
applies.

## The pause's lane clause and the fourth friction test, amended 2026-10-17

`PL-KBVW` amended two blocks that were already resident rather than adding one.
In § "What this project is", the generator pause now binds while an open
*workflow-lane* item carries `generator: live` - a head whose `touches` lie in
`workflow_paths`, the lane `Item.lane` reads - where it bound on a head of
either lane. In § "The queue, and how the project owner works", the
compounding-friction bullet lists a fourth test beside its three: a cost paid
on every run, session or commit, at a measured figure. Both were put to the
project owner on ordinary evidence and ratified on 2026-10-17;
`docs/WORKING_NOTES.md` § "Decided: the friction batch goes ahead of product
work" carries the measurements.

**The carrier test.** Each stays under the test the block it amends already
passed. The pause fires when a session meets a finding and is deciding whether
to build the mechanism that answers it, which no read precedes, so the clause
saying which heads bind it has to sit beside the rule: a session holding the
unamended sentence read `PL-X7D5`, a run-view defect under
`src/anesthesia_sim/app/`, as a pause on apparatus housekeeping, which is what
held `PL-ZYHX` after the owner had decided yes on it. The friction bullet fires
before the session would have any reason to load the `docket` skill, as the
group above names it, and a test the bullet does not list is a ground the
finding session never has: `PL-4Z5Y`'s cost was measured in its own brief and
it still waited 20 days, because none of the three tests reached a cost paid
per run. Neither clause is decidable by a check: which lane a head is in is
read by `Item.lane` already, but whether the pause applies is asked at the
moment of a finding, by the session, and whether a cost is measured and
recurring is the judgment the bullet asks for.

**What was replaced, and why nothing else is cut.** The pause's "any open
item" became "any open workflow-lane item", in its opening sentence and in the
sentence that says when the pause ends, and its ratification clause records
what it was narrowed over; the friction bullet's "three tests" became "four",
and the new test carries its own decision record. 297 characters net on the
pause block and 328 on the friction bullet, 625 in all, by the count `make
check` applies to the resident set. Nothing else in either block is
superseded: the decision records they carry are what a later session reopens
them on, and the pause's `PL-CT07` and `PL-6Q9L` sentences describe the
mechanism as narrowed without change.

**What should retire it.** The lane clause goes with the pause itself, when
the owner ends the rule. The fourth test shrinks if a ranking term ever carries
the measured cost: `docs/WORKING_NOTES.md` records the `saves:` field that was
deferred and the inflow at which it is built, and the bullet would then name
the field rather than describe the property.

## Two architecture bullets routed out and one reworded, 2026-10-17

`PL-ZYHX` applied § "When a resident rule is retired" to `CLAUDE.md`
§ "Architecture and development discipline" (project owner, 2026-10-03,
ratified, over leaving resident prose as the carrier for an engineering rule a
check could carry). The item measured on 2026-10-03 that the three architecture
bullets with a check behind them held with no violation in the tree, while the
two without one were the two the owner had named as recurring. What separates a
rule that holds from one that recurs is its carrier, not its length, so the
disposition rule this file already states was applied to the section.

**What left, and where it went.** "Keep scientific/simulation code independent
of the UI toolkit" is retired: `tools/import_boundary_check.py` catches its
failure, an import, at every `make check` and in CI, and the table in § "What
was routed out" records the observation. "Put no simulation calculations in UI
callbacks" is routed to `.claude/rules/ui-calculations.md`, which loads with
any file under `src/anesthesia_sim/app/`. "Do not add executable equations to
data files" stays, reworded to "Keep executable equations out of data files",
and names the typed payloads in `core/parameters.py` that refuse a formula
where a number belongs (observed 2026-10-17: `_AgentPayload` rejects
`"0.65 * 1.1"` and `"0.65"` alike with "must be a number", since its numeric
fields take a number and nothing else).

**The carrier test, per rule.** An import is decidable, and the check reads the
tree before a merge, where the sentence fired only when a session remembered
it; this file's 2026-09-16 entry had already counted the rule as enforced and
kept it for the citation the tool made to `CLAUDE.md`, which this edit
re-points. A callback is written with a file under `app/` open, so a `paths:`
scope reaches that moment every time, which is the case the refused
path-scoping of all seven invariants did not have; its judgment half, what
counts as a calculation, stays prose in the new rule. The data-file rule's
decidable half is the payloads' own, and its judgment half, whether to add a
field for an evaluator to read, is taken in a design round before any file is
open, so it stays resident, one bullet, beside the one-source principle.

**What was replaced, and the cost.** `CLAUDE.md` lost two lines, 65 and 50
characters with their newlines, and its data-file line grew from 49 to 141, so
the file shrinks by 23 characters, 54,009 to 53,986, and `make check` reports
the resident instruction files 23 characters under `origin/main`. Its printed
total moved from 91,081 to 91,054, because the session-start digest it also
counts moved by 4 on its own. The new rule adds 2,065 characters to the
on-demand set, by the same count. The three
documents that cited `CLAUDE.md` as the toolkit rule's source now cite
`docs/ARCHITECTURE.md` § "Layering": `tools/import_boundary_check.py`, in its
docstring and three boundary reasons, `docs/apparatus.md`, and
`docs/ARCHITECTURE.md` itself, whose § "Layering" is the prose home of the
rule.

**What should retire the rest.** The wall-clock bullet goes the day a check
catches a real duration reaching the run, and not only a clock import; the
determinism bullet when a check, rather than the reference tests, compares two
runs of one input; the test bullet when a gate demands a test for every changed
`core/` path; and the data-file bullet when no evaluator can be added without
failing a check, which none decides today.

## The merge hold's clause, rewritten 2026-10-17

`PL-DKBG` rewrote `CLAUDE.md`'s commit-and-push bullet on the owner's rule of
that day: a pull request reaches the owner only for a real decision or a
high-risk change, and housekeeping merges on green. The `hold` clause had
named the read list, five simulator paths and `arming.py`. It now names what
holds instead: a claim, a simulator change no `Owner-read:` record covers, a
record saying `needed`, and `arming.py`. Since 2026-10-19 (`PL-9JHM`) the
last is an edit to a test pinning `arm`'s answers instead of any change to
`arming.py`. The fix-now rule's third condition
said "a fix on the owner's read list" and now says "a fix that needs the
owner's read", the same test under the new hold.

The carrier test is unchanged from `PL-KKHD`'s rewrite of the same clause: a
session meets `arm`'s answer at a push, after its reads, and would arm before
thinking to look anything up. What a record must say, and what counts as
high-risk, is printed by `bin/docket arm` under the hold, the moment a session
needs it, so it stays out of the resident set. How a decision is put to the
owner is not restated anywhere new: the ask points at
`.claude/skills/docket/modes/design.md` step 4.

**What was replaced, and the cost.** The list of paths and the provenance
clause for `PL-KKHD`, which `arming.py`'s decision record and
`docs/maintainer.md` still carry, paid for the new sentence. The file grows by
18 characters, 54,160 to 54,178.

## The repeated-failure stop, rewritten 2026-10-19

`PL-M44T` rewrote the second stop in `CLAUDE.md`'s commit-and-push bullet. It
had stopped a session whenever one check failed twice, and the owner's only
call there was whether to retry on Opus. On #1650 (`PL-L59K`) the second
failure had a new cause that the thread, already on Opus, had reproduced and
fixed, so the stop put a question to the owner that had no answer to weigh.
The bullet now lets a session carry on past a failure whose cause it
reproduced and had not met before on that pull request. A repeated or
unexplained cause, or a need for a stronger model, still stops it. Four failed
runs of one check stop it whatever the causes, so it cannot loop, and the
reply at that stop asks a real question with options and a recommendation.

The carrier test is the one the stop already met (above, under 2026-10-03): a
session meets a red check at a push, after its reads, and would retry before
thinking to look anything up.

**What was replaced, and the cost.** The old stop's half sentence and its
"retry clause ... kind unrecorded" provenance are gone. Nothing else can be
cut, because no other resident sentence says when a repeated failure stops a
session. The file grows by 819 characters, 54,636 to 55,455. That is the
price of a stop the owner asked to keep bounded and to end with a real
question.

## Rule 10's sentence on what the reader is judging, added 2026-10-19

On `#1650` (`PL-L59K`, the chart time-window notes) the project owner had to
ask twice what they were being asked to judge. The ask named the change in the
code's terms and showed nothing. The ask that worked showed one concrete run,
one picture per option and the question in one sentence. The owner then gave
the rule in their own words: every ask must make plain what they are judging,
and a question about different approaches to the interface comes with
annotated screenshots of each (`PL-KYTY`). It is the owner's own request, so
the pause on new workflow mechanisms does not hold it back.

**The carrier test.** A question can go to the owner in any reply, a card or a
pull request, and none of those is preceded by a read, so no `paths:` scope
can carry the rule. A skill loads at its own trigger, which a question does
not have. Rule 10 already decides how a decision request opens, so the rule
joins it there. How to render and annotate the screenshots is a procedure
with its own trigger, so it went to the run-the-app skill. `bin/docket arm`'s
`READ_ASK` text asks for the same things at the moment a held pull request
needs its ask written.

**Why nothing more is cut.** No resident sentence said how plainly an ask must
be worded or that an interface choice comes with pictures, so nothing is
superseded. The story of `#1650` sits here rather than in rule 10.

**A second sentence, the same day.** A workflow thread asked the owner
directly what to work on next. The owner's rule: a session running under a
coordinator sends a question the coordinator can answer to the coordinator,
and the coordinator brings the owner only a real decision. It joins rule 10
for the same reason as the first sentence, because a question is written in a
reply that no read precedes. No resident sentence said where such a session
sends its questions, so nothing is superseded. With both sentences the rules
file grows by 1,157 characters.

## The pull request procedure, routed to a skill 2026-10-24

`PL-S2NL` moved the pull request procedure out of `CLAUDE.md` into
`.claude/skills/pull-request/SKILL.md`. The commit-and-push bullet and the
base-merge bullet had carried it, and a rough split measured them at 4,008 and
1,190 characters. Every session loaded them, but a session needs them only when
it pushes, opens or updates a pull request, or meets a failed check.

**What stayed resident, and why.** One bullet stays. It keeps three things:

- "Commit and push as you go", because it applies before the first push.
- The owner's standing request to open the pull request on approved, green
  work without asking. The web harness tells a session not to open one unless
  the owner asks, so a session that had not loaded the skill would follow the
  harness and stop with the work unopened. The sentence is that ask, and it
  must be in place before the session decides.
- A trigger that names the skill and the moments it covers.

The rules a session applies before its first commit stay where they were, in
the bullet that names the work after the item: the id at the front of every
commit subject and the `Co-authored-by` line. The read-only rule that a
session disarms its own armed pull requests stays too, because it applies
before any push. It now points at the skill for the item-only auto-merge.

**How each moment reaches the skill.**

- **A push.** `.claude/hooks/push_check_guard.py` already decides whether a
  Bash call is a push of this repository. After a push it lets through, it adds
  a note naming the skill and `bin/docket arm`. Claude Code puts a pre-tool
  hook's `additionalContext` "alongside the tool result"
  (https://code.claude.com/docs/en/hooks, section "PreToolUse decision control",
  read 2026-10-24). So the note arrives after the push that carries it, which
  is before the pull request is opened or armed and before the next push. A
  session that armed a pull request has already had the note, because arming
  follows a push. A claim pushed onto an armed pull request is the one case
  the note would reach too late, and `bin/docket claim` already refuses that
  push until auto-merge is off.
- **A pull request call.** The email guard, `tools/email_screen.py`, adds a note
  after a create or update call it lets through: read the body back, and the
  skill has the rest.
- **A failed check.** It arrives as an event that names the check, so the
  moment is in the request, which is the case `PL-SN2Z` measured. The trigger
  sentence names "acting on a failed check".
- **A pull request behind `main`.** `bin/docket arm` answers `behind N`, and
  `bin/docket branch` prints when to bring `main` in, as before.

**What was replaced, and the cost.** The new bullet replaced both old ones.
`CLAUDE.md` went from 55,984 to 51,597 characters. The skill's description adds
441 characters at launch, so the resident set is 3,946 characters smaller. The
skill's body loads only when it is used.

**Order.** `PL-S2NL` had been filed to wait for `PL-6VJ3` and `PL-JRVV`,
which also edit `CLAUDE.md`. The project owner named it first, and the wait
was a sequencing preference: the three items edit different paragraphs and
only had to run one after another. Their briefs now say that this one went
first.

## The generator rules, routed to the triage mode 2026-10-24

`PL-6VJ3` moved the reasoning and history of three `CLAUDE.md` paragraphs into
`.claude/skills/docket/modes/triage.md` § "Generators, and how they rank"
(named "Generators, how they rank, and the pause they set" until 2026-12-07).
The three were the generator bullet, "A root cause of more
than two items is pulled, not queued"; its paragraph on defects in the
machinery that finds and ranks generators; and the generator pause. Triage is
where a generator is recorded and ranked. The new section sits just before the
check that asks each apparatus item where it came from.

**What stayed resident, and why.** Two of the rules apply before any triage.
Moving them wholesale would have loaded them too late, which is the failure
`PL-WWDT` and `PL-4S6C` record.

- **The two endings.** A session that finds a generator must fix it, or end
  its reply with a prompt that starts a fresh session on it. The moment is the
  reply that finds the generator, and no read comes before a reply. The
  resident paragraph keeps the definition of a generator, which items the
  endings bind, the case of a product session, and a pointer.
- **The pause.** It applies before a workflow mechanism is built, which can be
  a session's first write. The resident paragraph keeps what the pause holds,
  what needs no lift, the command that says whether it applies, the owner's
  lift, and a pointer. The standing-approval sentence in § "Prefer
  deterministic tooling over repeated model work" still points at the pause in
  § "What this project is", where the paragraph stays.

**The retirement test, applied to the same paragraphs.** `PL-JRVV` asks of
each `CLAUDE.md` block whether a check now enforces it. Its brief asked that it
and this item be settled together, so that no paragraph is moved by one and
deleted by the other. Two sentences in the moved text describe what
`bin/docket check` enforces: it asks every open generator for its `generator:`
line, and it refuses an `impairs-generators:` claim on code the item never goes
near. They moved rather than being retired, because they explain the rule
around them and moving them costs no resident characters. What stayed resident
is what no check can enforce: how a reply ends, and whether a change is a new
mechanism. So `PL-JRVV` has nothing left to retire in these paragraphs.

**What was replaced, and the cost.** `CLAUDE.md` went from 51,597 to 49,234
characters, and the resident total from 93,730 to 91,367, as
`tools/doc_check.py` reported on 2026-10-24. The triage mode grew by about
4,800 characters, which load only when a session reads that file. The docket
skill's dispatch table now names recording a generator in the triage row, so a
session that records one is sent to the section.

## The reset procedure and the housekeeping rule, routed to the docket skill 2026-10-24

`PL-Z90G` moved two `CLAUDE.md` blocks into the docket skill's mode files, and
left one trigger sentence for each in `CLAUDE.md`. The text went into the mode
files, not the skill's front page. Compaction re-attaches only the first 5,000
tokens of an invoked skill, and the front page is sized to come back whole.

- **The context-budget reset procedure**, from § "Session and tool-use
  efficiency", went to `.claude/skills/docket/modes/start.md` § "Check the
  spend before starting, and reset in place". It covers what spend is, why
  `get_session` cannot measure it, the three steps of a reset in place, the
  Projects-thread variant, what compaction keeps, the case of a session past
  the budget, and the measurement that refutes trimming as a substitute.
- **The housekeeping-filing rule**, from § "The queue, and how the project
  owner works", went to `.claude/skills/docket/modes/capture.md` § "Mode:
  housekeeping nobody filed". That mode already held the reason, the line at a
  commit of its own, and the fix-now exception. The move added what only
  `CLAUDE.md` had stated: the two ratified records on deleting remote branches,
  and the step that runs `python3 tools/branch_sweep.py`.

**What stayed resident, and why.** Each rule applies at a moment that no read
comes before.

- **The budget.** A session decides whether to start an item, or to keep
  going, while it works. The resident sentence keeps the 150,000-token budget,
  the command that reads spend, the moment to check it, and a pointer to the
  procedure. The argument in § "What stays resident, and on what argument"
  still applies to that sentence.
- **Housekeeping.** The rule applies at the first edit to work that no item
  names, and that edit can be a session's first write. The resident sentence
  keeps the rule, its examples, the exception for deleting remote branches,
  and a pointer.

**Evidence that the pointer is followed.** `PL-SN2Z` found that a skill named
by a resident trigger started first in 8 of 8 sessions whose request named its
moment, starting a named item among them. Nothing measured a moment that
arrives mid-task, which is the housekeeping case. The hook covers that moment.

**What cited the moved text.** Five passages were pointed at the new homes:
the start mode's own reset line, the picking mode's reset line, the docstring
of `tools/context_reading.py`, the deny message in
`.claude/hooks/no-prune-guard.sh`, and rule 14's line on remote branches in
`.claude/rules/instruction-writing.md`. Dated records that quote the old text
were left as written: the pull request bodies under `docs/pr-bodies/`,
`docs/WORKING_NOTES.md`, and the table in § "The check-enforced review,
2026-10-24".

<!-- absent: .claude/hooks/no-prune-guard.sh -->

**What was replaced, and the cost.** `CLAUDE.md` went from 48,842 to 45,636
characters, 3,206 fewer. Rule 14 grew by 3 characters for its new pointer. The
resident instruction files fell by 3,203 characters, from 83,862 to 80,659, as
`tools/doc_check.py` reported on 2026-10-24. The total with the session-start
digest's output varies with the queue, so it is not quoted here. The brief estimated about 4,000, from a rough split;
the trigger sentences kept more than it assumed. The start mode grew by 3,275
characters and the capture mode by 539, and both load only when a session
reads them.

## The check-enforced review, 2026-10-24

`PL-JRVV` asked of every `CLAUDE.md` block whether a script, hook or check now
enforces it, and retired the blocks that one does. A check counted as
enforcing a rule only where a run against a violation was seen to fail, by an
existing test or by a probe. Reading the code was not enough, for the reason
§ "When a resident rule is retired" gives. The review covered `CLAUDE.md`
only, as the item's done-when says. The three resident rules files govern a
reply's shape, its wording and design judgment, which no check reads.
Retiring prose builds no mechanism, so the generator pause did not apply.

| Block | What checks it | Outcome |
| --- | --- | --- |
| The preamble, and § "What this project is" apart from the pause | Nothing. They state the project's purpose and judgment. | Kept |
| The generator pause, and the generator bullet in § "The queue" | Reviewed by `PL-6VJ3` the same day. No check can read how a reply ends or tell whether a change is a new mechanism. | Kept |
| § "Working with the project owner" | Nothing here. `.claude/hooks/owner_ask_guard.py` attaches the recorded question to a thread's Projects message that names its held pull request, and refuses nothing (`PL-X4MD`). | Kept |
| Simulation time as explicit state, and deterministic results | `tools/import_boundary_check.py` bars `time`, `datetime`, `random`, `secrets` and `uuid` under `core/` only. `app/` holds the clock legitimately and must keep a tick's real duration out of the run, which nothing checks. | Kept |
| Tests with every core behavior change | CI's 100% coverage gate catches new code that no test runs. It does not catch a changed behavior that the old tests still pass. | Kept |
| One source of truth | `tools/literal_home_check.py` and `tools/fact_home_check.py`, which the bullet already names. It keeps only what neither check reaches, and the owner specified it on 2026-10-12. | Kept |
| Parameters in validated, versioned data files | `tools/literal_home_check.py` accepts a named constant in code, so it does not require a data file. | Kept |
| Executable equations out of data files | The numeric payload types in `core/parameters.py` refuse a string where a number belongs. A new text field holding an expression would pass. | Kept, already a pointer |
| Nothing beyond the current milestone | Nothing. | Kept |
| § "Session and tool-use efficiency" | `tools/context_reading.py` prints the spend, and nothing enforces the reset. `.claude/hooks/push_check_guard.py` runs `doc_check`, the store check and four more of `make check`'s checks before a push, one of them a pytest file, but not Ruff, mypy or the rest of pytest. | Kept |
| § "Prefer deterministic tooling over repeated model work", its bullets | Nothing. Each is a judgment about what to build. | Kept |
| The same section's standard-library sentence | `tests/unit/test_tools_portability.py` | Retired, § "What was routed out" |
| § "The queue": the two modes, the division of labour, when to involve the owner, capture, fix-now, behavior changes, read only, capturing intent, compounding friction and the docs sweep | Nothing. `tools/doc_check.py` checks a sweep's citations, not whether the sentences around them are still true. | Kept |
| Housekeeping is filed before it is done | Nothing. `bin/docket flight` lists a branch that no id names, after the work the rule exists to make visible. | Kept |
| Name the work after the item | `tools/pr_title_check.py` holds a closing pull request's title. The claim, the session's name, each commit subject's id and the co-author line have no check. | Shortened: the sentence on commits closing several items retired, § "What was routed out" |
| Commit and push as you go | Already a pointer to `.claude/skills/pull-request/SKILL.md`. | Kept |
| The safety-critical standard, expert review, and `## Compact Instructions` | Nothing. | Kept |

**What was replaced, and the cost.** `CLAUDE.md` went from 49,234 to 48,842
characters, 392 fewer. Nothing was added to another resident file. The cut is
small because most of `CLAUDE.md` governs a reply, a design choice or an
action taken before any file is read, and no check sees those moments.

## Five machine-writing patterns, added 2026-11-02

`PL-ZT47` added five patterns and one before-and-after example to the resident
`.claude/rules/plain-writing.md`: a tautological aside, a contrast nobody
claimed, narration about the text itself, a defensive scope statement, and a
table cell or paragraph that has grown into an essay. The project owner judged
`docs/MODEL.md` to read "like the worst kind of AI slop" on 2026-11-02, and
asked for the fifth pattern in the same day's thread.

**The carrier test.** It stays under the test the rule already passed: the
moment is any write of prose, and an item brief, a commit message and a reply
follow no read. No check can carry it, for the same reason as the rest of the
rule. A count of "rather than" or ", not " cannot tell a needed contrast from
a reflexive one. Until 2026-11-11 `tools/new_prose.py` printed changed
paragraphs of `docs/MODEL.md` and `README.md` for the close-out reviewer, which
loaded the resident rules and applied the patterns there too. The owner removed
that review on 2026-11-11 (`PL-J1ZM`) and the copy editor on 2026-11-14
(`PL-GL45`).

**Why nothing is cut.** The existing points name compressed wording only, so
no sentence said any of this. The addition is text the owner asked for.

## The reader table, added 2026-11-02

`PL-R7Q6` replaced the one-sentence reader in the resident
`.claude/rules/plain-writing.md`, "a careful newcomer, someone who knows
anesthesia or Python", with a table. Each row names a kind of text, its
readers, what each knows and does not know, and what each will do with the
text. `PL-H76S` found that the single reader let a term pass because some
reader might know it, and that no step named the developer who wants to change
a value.

**The carrier test.** The moment is any write of prose, the same as the rest
of the rule, so the table stays resident. `tools/new_prose.py --compare` reads
the table to choose the files it compares, so it uses the same readers without
a second copy. Until the copy editor was removed on 2026-11-14 (`PL-GL45`), the
tool also printed each unit's readers for it.

**What was replaced, and the cost.** The newcomer sentence went. The rule grew
from 7,925 to 10,211 characters, because no shorter form names two readers of
one document and what each does not know.

## The step before writing, and a chosen value's reason, added 2026-11-03

`PL-TZ7R` added two paragraphs to the resident
`.claude/rules/plain-writing.md`. The first has the writer write down what a
paragraph's reader should take from it and do with it, and send each other
fact to where its own reader looks: the item, or a note for developers at the
end of a `docs/MODEL.md` section. The second has the writer give a chosen
value's purpose, reason and effect from a record, trace the value with
`git log -S` when the reason is not at hand, and never state a reason no record
holds. `PL-H76S` found that no step asked what the reader needed, and that
writers stated reasons with no source.

**The carrier test.** Both faults showed first in drafts posted to the owner
in a reply, before any file was opened, so a `paths:` scope on `docs/MODEL.md`
would have loaded too late. The paragraphs stay with the rest of the rule.

**What was replaced, and the cost.** Point 7's "keep every fact" sentence was
replaced by one that says where a fact may go. The rule grew from 10,211 to
11,763 characters. Nothing else in the rule says when to decide a paragraph's
point or where a value's reason comes from, so nothing could be cut for them.

## When a model limitation earns a sentence, added 2026-11-04

`PL-BS6N` added one sentence to the resident `.claude/rules/plain-writing.md`,
at the end of the paragraph that opens "Write what the reader needs to act on,
and stop". It says to state a model limitation only where it could change what
a clinician concludes from a displayed value. On 2026-11-04 the project owner
had a warning about an error smaller than one count of the last digit taken
out of `PL-J37P`'s text.

**The carrier test.** The sentence applies to replies as well as to
`docs/MODEL.md`. A path scope would miss replies, because a session reads no
file before it writes one, so the sentence stays in the resident rule.

**What was replaced, and the cost.** Nothing was replaced. The rule grew from
14,653 to 14,768 characters. A first version had two sentences and 371
characters, and named the one kind of limitation to leave out. The owner judged
it too specific for a file every session loads, and it read as requiring every
larger limitation to be stated. The rule's closing paragraph still says that
the safety-critical standard decides which facts a text must give, and that
this rule never cuts one.

## Four reporting sentences removed from `CLAUDE.md`, 2026-11-11

`PL-J1ZM` removed four sentences that told a session to report its
record-keeping in a reply: that it filed an item, that it made both the record
and the edit for a behavior change, where it put the item's id, and which
files it checked for stale documentation. The fourth now tells the session to
list those files in the item. The project owner approved the removal on
2026-11-11 (ratified, over keeping the lines in replies), because the owner
does not act on them.

**The carrier test.** Nothing new is resident. The repository already holds
the first three facts. An item's file shows that it was filed, the commit
shows the edit, and each commit subject starts with the id.

**What was replaced, and the cost.** One clause replaced the four sentences.
`CLAUDE.md` fell from 47,389 to 47,271 bytes.

## The five patterns, restored as instructions, and the bad examples removed, 2026-11-14

`PL-J1ZM` deleted the five machine-writing patterns on 2026-11-14. `PL-BFHK`
restored them the same day as points 7 to 11 of the resident
`.claude/rules/plain-writing.md`, each written as what to do, with no bad
example. The project owner asked for that form (project owner, 2026-11-14),
and Anthropic's and OpenAI's prompting guides recommend it. `PL-Q89B` then
removed the rule's other bad examples: point 2's stacked clause, the "Before"
text of each example, and two of the three pull request titles (project
owner, 2026-11-14, ratified, over keeping the before-and-after pairs).

**The carrier test.** Unchanged from the 2026-11-02 section above: the moment
is any write of prose, and no check can tell a needed contrast from a
reflexive one.

**What was replaced, and the cost.** The rule went from 16,404 to 15,333
characters. The five points added 1,013, and the bad examples removed about
2,100.

## The sort of 2026-11-21, and the history it moved here

The project owner approved a sort of every paragraph loaded at launch (project
owner, 2026-11-21, ratified, "Agree", over changing any row). `PL-MR85` holds
the table. Each row is a paragraph, the group it was sorted into, and the
number of lines that stay loaded at launch. The four files had grown from
60,199 characters on 2026-09-19 to 92,660 on 2026-11-20, although every edit
in that time had to name what it replaced.

`PL-2PJ6` moved the rows that the table marks as history. It also shortened
the rows of judgment that the table keeps at fewer lines, because the title of
`PL-2PJ6` lists only the history rows and no other item names the rest. Rows
63 and 69 are left for `PL-CYT1` and `PL-GDN7`, which move the rows that those
two lead into.

Each block below is a paragraph as `origin/main` held it at commit `2b17061`,
word for word. The line above a block says what stays loaded at launch. The
blocks are fenced, so that a path or a heading cited inside one is read as a
record of that day and is not checked against the tree.

**Row 2, `CLAUDE.md`: the map of where each rule is written.** A three-line map
stays.

```text
Everything here is resident: it loads at launch, in every session, before
anything has been read. It is therefore limited to what a session could get
wrong *before* it would think to look anything up. The rest of the working
agreement is routed to where it fires — `.claude/skills/docket/SKILL.md` for
the queue workflows, `.claude/rules/instruction-writing.md` for the shape of a
reply, `.claude/rules/expert-review.md` for the standard every approach is
judged against (resident too, since an approach is chosen in a reply),
`.claude/rules/plain-writing.md` for how a sentence is worded (resident too),
`.claude/rules/core-domain.md` and `.claude/rules/apparatus-standard.md` for
the bars that apply to particular parts of the tree, and
`docs/maintainer.md` for what only the project owner can act on. Nothing was
dropped in that routing; adding to it follows the same test, below, and
`docs/resident-instructions.md` records what each block that stayed was tested
against.
```

**Row 5, `CLAUDE.md`: the level of apparatus work against its trend.** The
expectation stays, in two lines.

```text
**That answers the level, not the trend** (project owner, 2026-09-19). The
apparatus was effectively the product while it was being built, so the
refutation above was written about a period that has ended, and it cannot tell
two claims apart. "There is too much apparatus, the effort belongs on the
product" stays refused. "Apparatus inflow should be declining now that the
functionality is settled, and if it is not, something is generating work we
should go and find" was never asked, is live, and is a diagnostic expectation
rather than a ratio — no ratio is tracked or enforced. `PL-04KR` (the
pre-registered apparatus-convergence baseline) holds its numbers and
predictions; `bin/docket release` names any that break (`PL-WXKD`).
```

**Row 14, `CLAUDE.md`: the ask-gate's one trigger.** The bullet stays without
its last sentence, which said why the list is repeated there.

```text
- **The gate has one trigger and no others: a deliverable that would differ
  materially from the one described.** It is not a general licence to ask, and
  the cases most often mistaken for it are already decided — filing an item,
  decomposing an idea into items, opening the pull request on approved work
  that is green, choosing between approaches with little between them, and
  anything not yet actionable. Each is settled below, in § "The queue", or by
  `.claude/rules/instruction-writing.md` rule 14, which gives the last of them
  three dispositions and makes all three yours. None returns here as a
  question. This list is here rather than only at those five places because a
  session that retains one sentence of this section retains the bolded one.
```

**Row 27, `CLAUDE.md`: which file decides the shape of a reply.** The rule
stays, in four lines.

```text
**`.claude/rules/instruction-writing.md` decides the shape of a reply, and it
wins.** It loads in every session and applies unasked, so it never needs to be
named in a prompt — including its rule 14, the closing block of what the owner
has to do, which every reply ends with. Where it and another instruction —
this file, a skill, an item's brief — describe the same message differently,
the rules file decides *shape* and the other decides *content*: what the reply
must contain, in what words, with what judgment, is theirs; what comes first is
the rules file's. Being the more specific document does not carry the format
question. A prescribed opening that cannot survive that is edited, not obeyed —
say so and fix it, per the behavior-change rule below. This file states no
reply format of its own, deliberately: two documents specifying one thing is
the hazard that rule exists to remove.
```

**Row 28, `CLAUDE.md`: what the ask-gate does not govern.** The rule stays, in
three lines.

```text
The ask-gate in this section, which stops for an answer before building a
deliverable that differs from the one described, governs the deliverable,
not the session. Ordinary judgment inside an
approach already agreed — naming, structure, where a thing lives, how it is
tested, whether the work continues here or moves to a fresh session — stays
yours. The trigger is a deliverable that would differ materially from the one
described, not every decision taken while building it.
```

**Row 29, `CLAUDE.md`: the ask-gate is no licence to widen the goal.** The rule
stays, in five lines.

```text
Nor is the ask-gate a license to redefine the goal, widen the scope, or substitute a
more interesting problem. The end state is theirs; only the route to it is
open to argument. The bar for proposing something other than the named
mechanism is that the alternative is clearly superior *for the same goal* —
not that it is the one you would have picked. And the safety-critical
standard below is a floor rather than a preference: where the described
approach would produce a wrong or misleading clinical value, that is not a
mechanism preference to be weighed but a correctness problem, and saying so
is not optional.
```

**Row 33, `CLAUDE.md`: one source of truth for a shared fact.** The principle
and the two checks' names stay. The owner's words and their dates are below.

```text
- **A shared fact has one source of truth. This is the project's core design
  principle** (project owner, 2026-10-12: "a hard coding principle", and "make
  sure this happens. However the best approach"; 2026-10-19: "one source of
  truth everywhere", "a core design principle", "fix this structurally
  everywhere"). A value, grammar, predicate, state or reading the repository
  already holds is read from the one module, data file or writer that owns
  it. That applies in the simulator, its documents and the apparatus alike,
  and the fact is never derived again beside it. Before writing a reader of a
  fact, ask whether a module or document already states it: read that one,
  or, where none does, write the one record and read it, never a sharper
  heuristic. **Fix a second copy by its shape, not as one instance.** Replace
  it with a read of the home, then make the next copy fail through a checked
  type, a single writer or a check. File the copies a sweep finds under the
  `one-source-of-truth` feature (`PL-2LB5`). Two copies stay copies: a test's
  expected value, which `.claude/rules/test-oracles.md` takes from a source
  independent of the code under test, and a published value restated beside
  its citation. `tools/literal_home_check.py` refuses a second
  copy of a number under `src/`, and `tools/fact_home_check.py` refuses a
  reader of git, the tree, the GitHub API, the default branch or a shell
  command outside the module that owns it, a constant defined in two
  apparatus files, and a hand test of an item's status set or `pr:` number
  outside `docket.model`. What neither check reaches is this sentence's to catch,
  which is why it is resident (`PL-4S6C`).
  `.claude/rules/apparatus-standard.md` § "Read the fact from its record;
  where none exists, write one" has the three shapes a new reader takes.
```

**Row 37, `CLAUDE.md`: why session cost matters.** Two lines stay.

```text
Session cost is turns times context, because the whole conversation is resent
every turn. So the practices below work by keeping context small — and none of
them overrides the safety-critical verification requirements below: trimming
applies to routine iteration, never to skipping a check before a commit or
before finishing.
```

**Row 42, `CLAUDE.md`: editing a file loaded at launch invalidates no cache.**
Nothing stays.

```text
- Editing this file or a resident rule mid-session invalidates no cache. The
  resident set is sent once, at launch, as a user message; an edit on disk
  changes nothing already sent, so this session keeps its launch copy until a
  re-read, such as compaction, sends the changed file as a new message
  (`PL-038`).
```

**Row 44, `CLAUDE.md`: waiting on a long run.** The rule stays, in four lines.

```text
- **Wait on a long run only through the harness** (project owner,
  2026-10-25). Start any command you will wait on with the Bash tool's
  `run_in_background`, never with `nohup`, a trailing `&` or `setsid`. A
  detached process does not wake the session when it ends, and a container
  restart kills it without a trace. Before ending a turn to wait, schedule a
  `send_later` check-in as a fallback. After a gap, run `uptime` before
  trusting that a run is still going. A hook cannot carry this rule, because
  the repository's hooks do not run in project threads (`PL-D1FD`).
```

**Row 46, `CLAUDE.md`: which model a session runs.** Nothing stays.
`docs/maintainer.md` holds the settings.

```text
Which model a session runs is the owner's lever rather than a session's, so it
lives in `docs/maintainer.md` along with the settings that support it.
```

**Row 47, `CLAUDE.md`: why deterministic tooling pays.** Two lines stay.

```text
The section above keeps one session cheap; this one keeps every later session
cheap, and is the higher-leverage of the two. Work moved out of the model is
paid for once and then runs free; work left to the model is re-derived at full
context in every session that needs it. `tools/doc_check.py` and
`subprojects/docket/` are the worked examples. So, when building a mechanism:
```

**Row 48, `CLAUDE.md`: putting the decidable part in code.** The rule stays, in
four lines.

```text
- **Find the decidable part and put it in code.** Anything answerable by
  reading the tree, a data file, or a diff belongs in a script wired into `make
  check`, a hook, or CI. Prefer this without being asked — it is standing
  approval, needing no case put for it each time. The generator pause in
  § "What this project is" suspends it while any open workflow-lane item
  carries `generator: live`.
```

**Row 50, `CLAUDE.md`: the cheapest sufficient tier.** The rule stays, in three
lines.

```text
- **Use the cheapest sufficient tier:** an existing tool, then a
  standard-library script under `tools/`, then a subagent whose transcript
  stays out of the main context, then the session itself — the last by a wide
  margin the most expensive.
```

**Row 51, `CLAUDE.md`: summarizing counts as deterministic work.** The rule
stays, in two lines.

```text
- **Summarizing counts, not only deciding.** Printing the few lines a decision
  needs, instead of loading the documents that hold them, is the same win as
  answering the question outright.
```

**Row 54, `CLAUDE.md`: a script answers identically every run.** Nothing stays.

```text
A script answers identically every
run and states its rule where a reviewer can read it, which is the
safety-critical standard's determinism and auditability arriving free.
```

**Row 55, `CLAUDE.md`: what the queue is.** Three lines stay.

```text
`docs/items/` is the queue: one file per item, read and written through
`bin/docket <command>`, which runs from a bare checkout with no virtualenv.
`ROADMAP.md` holds releases; `docs/WORKING_NOTES.md` holds narrative behind
open threads. **Invoke the `docket` skill for any queue workflow** — picking
what to work on, triaging, freezing a debt gate, shipping a release, closing an
item out — rather than reconstructing it from here; `subprojects/docket/README.md`
carries the item format. The rules below stay resident only because a session
acts on them before it would have any reason to load the skill.
```

**Row 61, `CLAUDE.md`: when a change involves the owner.** The rule stays. The
hard count that was considered and refused is below.

```text
**The trigger for involving them is a real trade-off, not the size of the
change** (project owner, 2026-09-19). A recurring observed issue, or a cheaper
route to behavior the project already has, is yours to fix and report —
including new non-user-facing machinery, and whether or not anyone asked for it.
It becomes theirs when something genuinely has to be weighed: a major refactor,
a material risk of breaking what works, an increase in complexity, or a change
that opens a class of follow-on work. Then put the risk and the reward, and
stop. Report what the fast path did, in a line, every time — a fast path nobody
can audit is indistinguishable from a session doing as it likes. A hard count
on the fast path was considered and refused: any bright line drawn at "adds a
standing mechanism" would have blocked the convergence check the owner asked
for three times in the same conversation (`PL-04KR`, the pre-registered
apparatus-convergence baseline). Nothing was cut to pay for this block; no
existing sentence grants it, and the ask-gate above turns on a different axis —
deviating from a described deliverable, not acting without one.
```

**Row 74, `CLAUDE.md`: read only.** The rule stays. The pull request that
merged under a read-only instruction is below.

```text
- **Read only means read only** (project owner, 2026-09-27). Told "read
  only", or anything meaning look but change nothing, a session writes nothing
  until the owner lifts it: no file, commit, push, pull request, comment, claim
  or merge. What it already set going stops unasked - it disarms auto-merge on
  its own armed pull requests at once and says so, and a check-in it scheduled
  only reads and reports - because letting it finish is a write nobody
  approved, and the owner should never have to confirm a hold to prevent a
  merge. The capture rule and the `pull-request` skill's item-only auto-merge are suspended
  while it holds; a finding goes into the reply, to be filed once the mode
  lifts. `#1213` merged after "Read only for now" because its session left it
  armed and offered a hold (`PL-LK62`).
```

**Row 76, `CLAUDE.md`: friction that compounds.** The rule and its four tests
stay. The example behind the fourth test is below.

```text
- **Friction that compounds is recommended the moment it is found, not filed.**
  Some process findings are paid again by every remaining piece of work. Say so
  in the reply that finds it, with a recommendation to do it first — recording
  it and moving on is not enough, because the owner cannot act on what only
  reached the queue. A finding earns that interruption on any one of four
  tests and on nothing else: it **gives a wrong answer silently**, so a check
  passes while the guarantee it stands for is void; it **is being routed
  around**, a warning or advisory firing so routinely that nobody reads it;
  it **sits upstream of everything**, in the store or the gate that every other
  command reads from; or it **is paid on every run, session or commit, at a
  measured cost** - seconds per CI run, tokens per turn, a step per release -
  so each day it waits for its band pays it again (project owner, 2026-10-17,
  ratified, over the three tests as they stood: `PL-4Z5Y` waited 20 days at
  about 15 minutes of CI a day, `PL-KBVW`). The tests are properties, not
  enthusiasm: work that is
  merely valuable, cleaner or more interesting makes no remaining item cheaper
  and waits for the roadmap.
```

**Row 77, `CLAUDE.md`: the docs sweep before an item closes.** The rule and its
safety reason stay, in four lines.

```text
**Sweep the docs before calling an item done, and list in the item the files
you checked.** Landing a change is not finishing it, and stale documentation is
a safety issue here rather than tidiness: a reader who trusts a wrong statement
about which agent is running, what a value means, or what the interface
displays can reach a wrong clinical conclusion from a correct number. The
`docket` skill's close-out carries what `make check` decides for you and what
it cannot.
```

**Row 117, `.claude/rules/expert-review.md`: why the file names no paths.**
Nothing stays.

```text
**Resident by necessity; no `paths:`, deliberately.** It governs the moment an
approach is chosen — a design round, or any reply recommending one route over
another — and a reply is not preceded by a read. Path-scoped, it reached that
moment only when a session happened to open an item file (`PL-WWDT`);
`docs/resident-instructions.md` carries the argument.
```

**Row 118, `.claude/rules/expert-review.md`: the file's scope.** Three lines
stay.

```text
**Scope, on sight rather than three sentences away.** This is the standard for
the **simulator** — `src/`, `tests/`, `docs/MODEL.md`, `docs/INTERFACE.md`,
`README.md` — and for
any conversation deciding what goes into them. It is not the bar for the
apparatus (`subprojects/docket/`, `bin/`, `tools/`, `.claude/`, `.github/`,
`CLAUDE.md`, `docs/worker.md`, `docs/maintainer.md`, `docs/apparatus.md`,
`docs/resident-instructions.md`), which is held to the deliberately lower
`.claude/rules/apparatus-standard.md`. `PL-6SBB` is what the mirror error cost:
a session applied the apparatus bar to `src/`, quoting it correctly from a
sentence whose scope sat too far away to travel.
```

**Row 119, `.claude/rules/expert-review.md`: the specialist standard,
restated.** One line stays.

```text
`CLAUDE.md` requires review to reach past conventional software-engineering
concerns and to reflect the standard expected from a top-tier specialist in
the relevant field. This file is the list of fields that means here, and the
principles that follow from them.
```

**Row 135, `.claude/rules/expert-review.md`: parse, don't validate.** The
principle stays, in three lines.

```text
- **Parse, don't validate:** the same preference, in the code's own interfaces
  (project owner, 2026-10-04). A quantity with a check of its own — a supported
  range, a whole count — is checked once, by building a type only that check
  produces, and every signature past that point takes the type rather than
  re-checking a `float`. A check repeated at each way in fails at the one
  nobody guarded, as `PL-HSFV`'s settings record did.
  `.claude/rules/core-domain.md` has the pattern and where it stops.
```

**Row 142-143, `.claude/rules/expert-review.md`: the two sources behind naming
the number.** One line of citation stays for each.

```text
This is not a reasoning failure and more careful reasoning does not fix it.
When one side of a trade carries a number and the other does not, the numbered
side wins on *fluency* rather than on merit — 21 preregistered experiments,
N ≈ 23,000, in Chang LW, Kirgios EL, Mullainathan S, Milkman KL, "Does counting
change what counts? Quantification fixation biases decision-making", PNAS
2024;121(46):e2400215121 (https://doi.org/10.1073/pnas.2400215121), who name it
*quantification fixation* and identify comparison fluency as the mechanism. A
session that has just finished computing a rate is at its most exposed, not its
least.

The form is OMB Circular A-4's threshold analysis (2003), which states the
failure and its remedy in one paragraph: "the most efficient alternative will
not necessarily be the one with the largest quantified and monetized net-benefit
estimate … Threshold or 'break-even' analysis answers the question, 'How small
could the value of the non-quantified benefits be (or how large would the value
of the non-quantified costs need to be) before the rule would yield zero net
benefits?'" What is scripted is the question, never the answer: A-4 leaves how
important the non-quantified side may be to professional judgment, which is
`CLAUDE.md`'s own refusal to script the judgment half arriving from regulatory
practice rather than from software.
```

**Row 144, `.claude/rules/expert-review.md`: the worked example of
2026-09-12.** Nothing stays.

```text
**Worked example, 2026-09-12.** A session measured the workflow lane's
self-generation rate at 0.69 new items per item worked and proposed raising the
apparatus capture bar on the strength of it. The count it never ran — how many
open items that bar would have suppressed — was 67% still-real findings, which
killed the proposal. The project owner caught it by instinct first; the number
only confirmed what the objection already said (`PL-LKGL`, `PL-27S8`).
```

**Row 145, `.claude/rules/expert-review.md`: the cheap route is a loan.** Three
lines stay.

```text
`.claude/rules/expert-review.md` § "Name the number that would change your mind,
then go and count it" fires on a proposal to tighten something. This is the
other half of the same trade: two routes to one end state, the durable one
slower, the cheap one destined to be redone. Doing it twice costs more than
doing it once, so the cheap route is a loan — sound or reckless depending on a
number nobody states.
```

**Row 147, `.claude/rules/expert-review.md`: the count runs both ways.** The
rule stays with a one-line citation. Both sources are below in full.

```text
**The count runs both ways, which is what keeps it honest.** A mechanism with
nothing downstream fails this test as surely as a stop-gap under a thousand
call sites passes it, so it is never a licence to build the larger thing.
Reversibility is the discriminator rather than size or effort: Bezos's 2015
letter to Amazon shareholders reserves the slow, deliberate path for the Type 1
decisions that are "consequential and irreversible or nearly irreversible" —
one-way doors — and warns that putting the reversible Type 2 kind through the
same process buys only risk aversion and too little experiment (*2015 Letter to
Shareholders*, Amazon.com, Inc.,
https://s2.q4cdn.com/299287126/files/doc_financials/annual/2015-Letter-to-Shareholders.PDF).
Ward Cunningham's reading of his own debt metaphor has the same shape: the loan
is sound taken deliberately and repaid by refactoring as experience arrives, and
is never a licence for shipping what you already know is wrong (*Debt Metaphor*,
2009, https://www.youtube.com/watch?v=pqeJFYwnkjE).
```

**Row 148, `.claude/rules/expert-review.md`: waiting for another instance.**
The rule stays, in four lines. Fowler's rule of three and the deferral the
owner refused are below.

```text
**Waiting for another instance is the cheap route, not a third one.** A
recommendation to build the durable route only if another instance turns up
builds nothing now. It is the cheap route with its repayment made conditional,
so the count applies to it unchanged, and is taken before the wait is
recommended. The rule of three does not exempt it. Fowler credits that rule to
Don Roberts: refactor on the third similar case, not the first (*Refactoring*,
1999, chapter 2, "The Rule of Three"). It stops an abstraction being extracted
before enough cases show its shape, so it applies while the abstraction is
still unknown. Once the abstraction is chosen, waiting only lets instances pile
up. `PL-51B7`'s first recommendation, on 2026-10-04, deferred checked types for
the supported-range quantities that way, without taking the count. The step's
range had already been captured eight times before `PL-0GJC` typed it as
`SimulationStep`, and the project owner refused the deferral (`PL-YJY3`).
```

**Row 149, `.claude/rules/expert-review.md`: the five-year horizon.** Four
lines stay.

```text
**Where the count cannot be taken, the horizon decides.** The project owner's
form of it, and the one to quote back: *of these options, which will we be glad
we implemented in five years?* `CLAUDE.md` § "What this project is" is why that
resolves anything here. It is the tie-breaker and not the opening move: reach
for it where the count genuinely is not available, never to avoid taking one.
```

**Row 151, `.claude/rules/expert-review.md`: a wrongly permanent rule fails
quietly.** Two lines stay.

```text
It fails quietly. A wrongly permanent sentence trips no check and never can,
because altitude is judgment rather than a fact about the tree; it simply sits
there being obeyed by sessions that were not there when it was written.
```

**Row 152, `.claude/rules/expert-review.md`: three instances from one
session.** Nothing stays.

```text
`PL-GDB0` holds three instances from a single session, each caught by the
project owner and none by any gate: floating windows recorded as permanently
refused where a not-yet was asked for; a persistent strip recommended before
counting what it would have to carry; and the minimum display's unconditional
set written as the inhaled model's own list of concentrations, which
planned-milestone item 13's intravenous models would have falsified. All three
began from a sound argument about the mechanism in front of the session, which
is what makes this worth a rule rather than an apology.
```

**Row 153, `.claude/rules/expert-review.md`: the pointer to the safety
standard.** One line stays.

```text
The principles governing what a **displayed clinical value** may imply —
false precision, modeled versus measured, misleading plots, visible model
limitations — are not here. They are in `CLAUDE.md`'s safety-critical
clinical-output standard, so that the safety floor is stated in exactly one
place.
```

**Row 155, `.claude/rules/instruction-writing.md`: precedence over other
instructions.** Four lines stay.

```text
PRECEDENCE. These rules apply to every reply, unasked, and they decide its
shape. Where another instruction — a project file, a skill, a saved
preference — describes the same message differently, that instruction decides
what the reply contains and these rules decide what comes first. Being the
more specific document does not carry the format question: a rule that holds
only until something else has an opinion has to be re-stated in every prompt,
which is what these exist to stop.
```

**Row 156, `.claude/rules/instruction-writing.md`: why these rules load at
launch.** Nothing stays.

```text
RESIDENT BY NECESSITY, and settled. No `paths:` scope can carry these, because
no read comes before a reply. `docs/resident-instructions.md` has the carrier
test and its result for every rule below. Do not re-open a rule's residency
without a new carrier to name.
```

**Row 172c, `.claude/rules/instruction-writing.md`: rule 14, ordering the
closing block.** Seven lines stay.

```text
    - Order the block the way it will be done, and let the order carry it.
      This is rule 2 applied to the closing block. Where the items have a
      sequence — one unblocks another, one has to land before the next makes
      sense — the first line is the first thing to do. Never annotate a later
      line with "do this one first": a numbered list states an order whether
      or not one was meant, so an ordering note that disagrees with the
      numbering makes the reader stop and work out which to believe, which is
      exactly the friction the block exists to remove. Where the items are
      genuinely independent, order them by consequence and say in one clause
      that they can be done in any order.
```

**Row 172h, `.claude/rules/instruction-writing.md`: rule 14, every line
actionable now.** The rule stays, in 22 lines. The owner's dated words are
below.

```text
    - Every line must be actionable now. Nothing parked. "Worth deciding
      sometime", "consider at some point", "we should think about X
      eventually" — none of these belong here. They read as items but cannot
      be acted on, so they turn a list of actions into a list of obligations
      that never close, and the genuinely actionable lines get skimmed past
      with them. When something surfaces that is not yet actionable, there
      are exactly three honest dispositions and they are all yours to pick,
      not the reader's: decide it yourself if it is yours to decide; put it
      to them **now** as a real decision, with a recommendation and enough
      context to answer in one read; or record it wherever the project
      records such things and say you did. Raising something in order to
      defer it is the one option that is not available.
      **Which of the first two applies turns on consequence, not on what the
      answer rests on** (project owner, 2026-09-19). Theirs are the
      consequential questions: the order features come in, what the project
      is for, behavior a learner would see, and anything the safety-critical
      standard reaches. **Look, wording and placement are not among them for
      now** (project owner, 2026-10-18). While the structure and function are
      being built, those choices are placeholders. Decide one yourself, record
      it in the item as a placeholder, and say in one line what you chose. A
      choice stays theirs where it decides whether a value the safety-critical
      standard requires is on screen, readable or correctly labelled, because
      that is a correctness question and not one of look (`PL-KBBJ`). **A choice with one clearly correct option is never
      offered: take it, record why in the item, and say in one line what you
      did** (project owner, 2026-09-27), closing an item whose own
      measurements show the work is not worth doing included. Offer a choice
      only where it is genuinely close, changes the goal, or cannot be
      undone, and then lead with the recommendation. A choice whose options
      are all defensible and whose blast radius is one document's phrasing,
      one internal structure or one item's disposition is one of those -
      decide it, say in a line what you decided and why, and carry on.
      Resting on "what the project wants" does not make a granular choice theirs, and handing one back spends their
      attention on exactly what they have said they do not want to spend it
      on. Where one specific point genuinely needs them, ask that point
      rather than handing over the decision around it.
```

**Row 172j, `.claude/rules/instruction-writing.md`: rule 14, naming the
group.** Five lines stay.

```text
    - Where several lines are one problem, say so and name the group. A
      reader tracks problems, not ids: three ids listed flat read as three
      unrelated obligations, and nothing then says the list is finished when
      they close. Lead with the problem and name the `feature:` its items
      carry, so "is that dealt with?" has a command behind it —
      `bin/docket feature <name>` — rather than a memory of this reply
      (`PL-N638`).
```

**Row 172k, `.claude/rules/instruction-writing.md`: rule 14, only what the
discussion raised.** Seven lines stay.

```text
    - Only what this discussion raised. The block closes the reply that was
      actually given, not the project. A status offer, a ranking of what to
      do next, or a reminder about unrelated open work belongs to a reply
      that was asked for one — appended to a design round, a question about
      one mechanism, or a review of one change, it is noise the reader skims
      past, and it drags the genuinely actionable lines past with it. Two
      things are always in scope: the next step of the discussion itself,
      and existing work that would fix or unblock what the discussion found
      — name that one, glossed per rule 7, and say which comes first.
```

**Row 172l, `.claude/rules/instruction-writing.md`: rule 14, refreshing before
the block.** Four lines stay.

```text
    - Re-verify by refreshing, every time, before writing this block — not
      only when something looks stale (project owner, 2026-09-19). Run
      `bin/docket branch`, which fetches before it reads. Cheap, and the
      default has to be refresh-first because a session cannot feel its own
      copy going out of date: the session-start
      digest is written once and resent every turn, its refs line dates that
      moment rather than this one (`PL-XBV4`), and a
      pull request can merge, a branch be deleted and the base move inside one
      turn — all three happened in the sitting that produced this rule.
      An ideation reply runs it too. It reads no document, so it is not
      the detour that `CLAUDE.md` keeps ideation free of
      (`PL-MR2V`).
```

**Row 172m, `.claude/rules/instruction-writing.md`: rule 14, re-verifying
carried-over items.** Seven lines stay.

```text
    - Re-verify every carried-over item before repeating it. An action that
      was outstanding earlier in the session may have been done since — by
      them, or somewhere this session cannot see. Repeating it from memory is
      the single most likely way this block goes wrong, and it costs either a
      lookup or the same work twice. Whether something is merged, tagged,
      closed or still open is a fact to check against the source of truth,
      not a memory to recall. Do this for anything asserted about external
      state anywhere in a reply, not only in this block; the block is merely
      where a stale claim is acted on. Say what the check showed when it
      changes the answer, rather than quietly dropping the item.
```

**Row 173, `.claude/rules/instruction-writing.md`: rule 15, clock times in
Central.** Five lines stay.

```text
15. CLOCK TIMES IN CENTRAL. Give every clock time in a reply, and the date
    beside it, in US Central (`America/Chicago`, the project owner's zone in
    Madison, Wisconsin), marked CDT or CST as that date falls. That includes
    the compaction deadline. The tools here print UTC and the offset moves with
    daylight saving, so convert with a command rather than by hand:
    `TZ=America/Chicago date -d '2026-09-27 23:19 UTC'` (project owner,
    2026-09-27, `PL-R852`).
```

**Row 174, `.claude/rules/plain-writing.md`: why the file names no paths.**
Nothing stays.

```text
**Resident, with no `paths:`.** It applies whenever a session writes prose. A
path scope would miss item briefs, commit messages, pull request bodies and
replies, because no read comes before them. `PL-8ZTQ` has the sources behind
the points about sentences, and `PL-J1ZM` has the measurements behind choosing
what goes in.
```

**Row 178, `.claude/rules/plain-writing.md`: notes on the reader table.**
Nothing stays. The docstring of `tools/new_prose.py` now holds the three notes.

```text
The two `README.md` rows are the readers that `README.md` § "What it is for"
names. `docs/releases/` has no row, because `bin/docket release` writes each
note from item titles, and an edit there would make a note disagree with its
item. `python3 tools/new_prose.py --compare`, which close-out step 8 runs,
reads this table to choose the files it compares, so the table keeps its five
columns.
```

**Row 192, `.claude/rules/plain-writing.md`: why points 7 to 11 exist.**
Nothing stays.

```text

    Points 7 to 11 keep out padding that sounds careful and adds nothing. The
    project owner judged `docs/MODEL.md` to read as machine-written because of
    it (`PL-ZT47`).
```

**Row 196, `.claude/rules/plain-writing.md`: what the rule decides against the
safety standard.** Three lines stay.

```text
This rule decides how a text is worded and ordered, and what it leaves out. The
safety-critical standard in `CLAUDE.md` and `.claude/rules/sources-and-docstrings.md`
decides which facts a docstring, an error message or a displayed value must give,
and this rule never cuts one of those: a unit, a value, a condition or a citation.
`.claude/rules/instruction-writing.md` decides the shape of a reply. Code,
commands, paths and quoted output stay exactly as they are.
```

### The procedures that the `docket` skill holds

`PL-CYT1` moved the rows whose procedures the `docket` skill holds, or should
hold. Each block below is the paragraph as it was loaded at launch before the
move, and the line above it says what stays and which file of the skill holds
the rest. Row 63, which leads into rows 64 and 65, is in one block with them.

**Row 6, `CLAUDE.md`: the pause on new workflow mechanisms.** The rule stays in
three lines. `.claude/skills/docket/modes/triage.md` § "Generators, and how
they rank" already held the full rule. Both were removed on 2026-12-07
(`PL-TB24`).

```text
**While any open workflow-lane item carries `generator: live`, no new workflow
mechanism is built** (project owner, 2026-09-22, ratified, and narrowed to the
workflow lane 2026-10-17, ratified; the triage mode records what each was
chosen over). The pause holds apparatus work unrelated to fixing the
generators, both new features and housekeeping. A new command, check, field or
rule of that kind, or a re-specification of the generator rule, is captured
and not built, and is not offered as the answer to a finding. Work on the
generators needs no lift: fixing a live generator, fixing a defect in what
exists, or fixing the machinery that finds and ranks generators. The pause
applies while `bin/docket generators` marks a workflow-lane head "still
generating", not while `next` shows a generator tier (`PL-CT07`). A request
from the project owner lifts it for that request, and the session says so
(`PL-6Q9L`). `.claude/skills/docket/modes/triage.md` § "Generators, how they
rank, and the pause they set" has the full rule and its history (`PL-6VJ3`).
```

**Row 38, `CLAUDE.md`: the reset at 150,000 tokens of spend.** One line stays.
`.claude/skills/docket/modes/start.md` § "Check the spend before starting, and
reset in place" already held the procedure.

```text
- Keep a session short and scoped to one topic; start a fresh one for an
  unrelated topic rather than continuing or compacting a long one. **Reset at
  150,000 tokens of spend, and check that budget with
  `python3 tools/context_reading.py` before starting an item, not on reaching
  it** (project owner, 2026-09-16; re-anchored to spend 2026-09-21, ratified). When
  the item will not fit in what is left, or a session passes the budget anyway,
  reset in place as `.claude/skills/docket/modes/start.md` § "Check the spend
  before starting, and reset in place" says (`PL-Z90G`).
```

**Row 62, `CLAUDE.md`: capture, always.** The rule stays in four lines.
`.claude/skills/docket/modes/capture.md` holds how to group the titles and when
to update `docs/WORKING_NOTES.md`.

```text
- **Capture, always, and capture cheaply.** Any defect, risk, cleanup,
  optimization, inconsistency, or idea identified in a session and not fixed in
  that same session gets recorded before the session ends — findings the owner
  raises and findings you make on your own alike. `bin/docket new "..."` is the
  whole procedure: no id to allocate, no band to choose, nothing that can
  conflict with another branch, and it takes several titles in one call because
  ideas arrive in clusters.
  **Where those titles are one problem, group them as you file them:**
  `bin/docket new --feature <name> "..." "..."`. The session that diagnosed it
  is the only one that knows they are one thing; the next reads separate
  files. Name the group for what *completes*, and the `docket` skill has the
  rest (`PL-N638`). Do not ask whether to record it — filing an item is
  not a decision the owner needs to make. Where
  a thread is still open when the session ends, update `docs/WORKING_NOTES.md`
  too — but only for a thread spanning more than one item, outliving its item,
  or having none. One item's own reasoning goes in that item, at any length.
```

**Row 63 to 65, `CLAUDE.md`: fixing a small defect in place.** Three lines
stay, which name the paths where a defect is always filed.
`.claude/skills/docket/modes/start.md` § "Fix a small defect in place" holds
the four conditions, the limit of two per branch and the repairs that count
against neither.

```text
- **Or fix it in place, now.** The exemption the capture rule states — "not
  fixed in that same session" — opens for a small defect a session finds while
  building an item, wherever in the tree it finds it (project owner,
  2026-10-12, widening the door `PL-3MJH` built narrow on 2026-09-01; `PL-6B1Z`
  carries the count and the decisions). All four hold, or the finding is filed:

  1. **It is a defect, not a choice.** No reasonable person could prefer the
     current state: a wrong answer against the code's own stated intent, a rule
     this repository states, or plain fact. A rename, an extracted helper, a
     check somebody might defend — that is a decision, and decisions are items.
  2. **It is small: one defect, one commit, with its regression test.** The
     fix carries the test a code change owes under both standards and nothing
     more; one that wants a second commit, reaches a second mechanism, or
     leaves anything to come back to is an item.
  3. **It stays off the clinical floor and adds no read hold.** A defect in
     `src/anesthesia_sim/core/`, `src/anesthesia_sim/data/`, `docs/MODEL.md` or
     `docs/INTERFACE.md`,
     or any finding the safety-critical standard reaches, is filed: the item is
     what ranks it `P1`, offers it to the strongest model and stands as its
     provenance. A fix that needs the owner's read (the `pull-request` skill
     says which) is taken only where the branch already waits on that read, so a fix
     never turns a pull request that would merge on green into one that waits
     on the owner (project owner, 2026-10-12, ratified, over holding the pull
     request for the read, and over opening the clinical paths with a
     regression test).
  4. **No open item already describes it.** Then it is that item's: claim it
     alongside and close it under its own id, or leave it to the queue; a fix
     under another id leaves the item open with its fix merged.

  **Fix at most two per branch**, and the third means stop and file — or, where
  the three are one mechanism, record the generator. A hard count rather than a
  judgement call, because knowing when to call it a day is the judgement a
  session is likeliest to rationalise past; it binds about one finder in 22.
  Record each as its own commit led by the *current* item's id, and one line in
  the pull request body saying what it fixed and where: no item file, no triage,
  and the file is *not* added to the item's `touches`, which derive its lane
  and feed `bin/docket concurrent`. `bin/docket verify --self` names the file
  as outside `touches` and still `ACCEPT`s, the intended reading (`PL-6QZP`); a
  delegated review refuses it, so this is a session's door and never a
  delegated worker's (`docs/worker.md`). The separate commit is what makes this
  safe to grant — the owner can drop it in a rebase — and why a session holding
  no item cannot use the rule, having no id to lead it. A no-behaviour repair
  to another item's file or to `docs/WORKING_NOTES.md` (drift, a stale status
  sentence, a missing recommendation marker) is not a fix-now use at all:
  declare the file in the current item's `touches`, and it rides the commit
  already being made, counting against nothing (project owner, 2026-09-22,
  ratified, over leaving that licence in the path-scoped citation-drift rule,
  which loads only after the decision to file; eleven such repairs became items
  in three days, `PL-G40Z`).
```

**Row 66, `CLAUDE.md`: housekeeping nobody filed.** One line stays.
`.claude/skills/docket/modes/capture.md` § "Mode: housekeeping nobody filed"
already held the rest.

```text
- **Housekeeping you are about to do yourself is filed before you do it.**
  Repository work that no item names, such as resolving a merge, a docs sweep
  or recovering a stranded item, gets `bin/docket new` and a claim before its
  first commit. Deleting remote branches is never filed.
  `.claude/skills/docket/modes/capture.md` § "Mode: housekeeping nobody filed"
  has the reason, what is too small to file, and what a reply does about
  branches instead (`PL-CP74`, `PL-Z90G`).
```

**Row 67, `CLAUDE.md`: a generator's two endings.** Two lines stay.
`.claude/skills/docket/modes/triage.md` § "Generators, and how they rank"
already held the rest.

```text
- **A generator takes one of two endings: fix it in this session, or end the
  reply with a ready-to-paste prompt that starts a fresh session on it**
  (project owner, 2026-09-17). A generator is a mechanism that causes three or
  more items. The two endings bind a head recorded `generator: live`, and an
  item recorded `impairs-generators:`, which is a defect in the machinery that
  finds and ranks generators. Filing it and carrying on is not a third ending,
  because an item alone changes nothing. Found in a product session, it takes
  the prompt, after the product item, unless it blocks that item (project
  owner, 2026-09-25, ratified, over fixing it in that session once the item is
  done, `PL-2866`). A spent generator is ordinary work under the capture rule
  above. How to record a generator, and why a live one ranks above everything
  but `P0`, is in `.claude/skills/docket/modes/triage.md` § "Generators, how
  they rank, and the pause they set" (`PL-6VJ3`).
```

**Row 75, `CLAUDE.md`: routing intent by how ready it is.** Two lines stay.
`.claude/skills/docket/modes/ideas.md` already held the three routes as a
table.

```text
- **Capture intent, and route it by how ready it is.** A **specific change** is
  a queue item, written now. A **feature wanted but not yet ready to build** is
  one unscoped line of intent in `ROADMAP.md` § "Planned milestones" — filing it
  as an `L` queue item instead puts work in the queue that cannot be worked,
  where every session reads past it. A **feature being designed right now** gets
  the design round first and items only once the shape has settled, because an
  idea changes most in its first exchange.
```

**Row 172i, `.claude/rules/instruction-writing.md`: the closing block is a
handover.** Five lines stay. `.claude/skills/docket/modes/capture.md` § "Mode:
housekeeping nobody filed" already held which branches a reply names.

```text
    - The block is a handover, not a store. It is carried in
      `post_turn_summary.needs_action`, which a later session reads from the
      `RUNNING` and `IDLE` rows alone, so archiving this session deletes every
      outstanding request in it silently — `v0.3.8` sat untagged for hours that
      way, and was caught only because a second session happened to raise the
      same thing (`PL-H1JD`). So a line that could reasonably outlive this
      sitting is `bin/docket new "..."` as well, and the block then points at
      the item, though a list of remote branches to delete stays in the reply,
      per the docket skill's housekeeping mode. Name a branch there only when
      `python3 tools/branch_sweep.py` lists it under "Kept" with a reason other
      than its grace period, and it should go anyway. A branch GitHub already
      deleted, or one kept only by the grace period, is never named, because
      nothing is left for the owner to do (`PL-TL6T`). That is `CLAUDE.md`'s capture rule
      reaching the closing block, not a new obligation of its own. A line the
      reader acts on in this sitting — a decision this reply waits on, a tag to
      run now — needs nothing. Where the line asks them to decide something
      **an item
      already holds**, that item is the instrument and `bin/docket new` is
      not: write your recommendation into its brief beside the question, and
      mark it, before the block points at it. A reply is the one carrier
      certain to be gone when the answer comes (`PL-M21Q`).
```

**Row 172n, `.claude/rules/instruction-writing.md`: checking other sessions
before recommending work.** Three lines stay.
`.claude/skills/docket/modes/picking.md` § "Check the other sessions before
recommending work" holds the steps.

```text
    - Before recommending repository work - an item to start, or work that
      carries no item id - check whether another session is already on it or
      has asked for it. Every in-flight guard this project has reads a claim
      on a *pushed* ref, so an item is invisible to all of them until its
      session has claimed it and pushed the claim (`PL-0HPV` was reported
      unstarted twenty minutes into another session's run, `PL-7TVT`), and a
      release cut, a tag, a merge or a branch deletion has no id until somebody
      starts it. Two
      sessions cut v0.3.7 within the hour that way and the second was
      discarded at the merge (`PL-66FP`, two sessions cut the same release
      independently). One call answers it — `list_sessions` from the
      `claude-code-remote` MCP server (`mine: true`, `limit: 8`) — whose
      `post_turn_summary.needs_action` carries each session's own closing
      block, written by the harness rather than by a rule anybody has to
      follow, and cleared when a session is archived. Read the `RUNNING` and
      `IDLE` rows; where one already asks for what you were about to, name
      that session instead of repeating the request. It warns and never
      certifies: the match is a judgment on another model's prose, a session
      still mid-turn has not written its line yet, and two closing in the same
      minute still collide. Finding nothing means nothing; finding something
      is decisive. `list_sessions` lists no Projects thread (measured
      2026-09-25): those, tagged `hearth-thread`, are left out with or without
      `mine`, and the `tags` filter is refused inside a session. So while
      `PL-NZC0`'s Projects trial runs, triage and start nothing its Order list
      reserves (`PL-DR3G`).
```

### The procedures that load with the file they govern

`PL-GDN7` moved the rows that apply only with a known file open into
path-scoped rules. Each block below is the paragraph as it was loaded at launch
before the move, and the line above it says what stays and which rule holds
the rest. Row 69, which leads into row 70, is in one block with it.

**Row 23, `CLAUDE.md`: how to record whether a decision was ratified or
specified.** Two lines stay, which give both forms, because decisions are also
recorded in files that load no path-scoped rule.
`.claude/rules/citation-drift.md` § "Record whether the owner ratified or
specified a decision" holds the rest.

```text
- **Record which it was.** A decision taken on a session's recommendation is
  written `(project owner, DATE, ratified)` and names, in one clause, what it
  was chosen over. One they specified keeps the plain `(project owner, DATE)`,
  but only from 2026-09-16, the day this rule landed: dated earlier, the plain
  form records no kind at all, so read it as unrecorded rather than as
  specified, reopen it on ordinary evidence, and say the kind is unrecorded
  rather than claiming it was ratified. One word and one clause, because the
  reply that put the case is gone and the record is the only carrier - and
  without it a later session cannot tell a design they authored from one they
  nodded at.
```

**Row 53, `CLAUDE.md`: a check earns its place every run.** Two lines stay.
`.claude/rules/apparatus-standard.md` § "A check earns its place every run, or
it is retired" holds the rest.

```text
- **A check earns its place every run, or it is retired.** The gate above
  decides whether to build one; this decides whether to keep it. A check that
  fires every run without changing a decision is a defect in the check — it
  costs attention forever and trains a session to skim the output where a real
  advisory also appears. Removing one is a legitimate outcome of a workflow
  pass, not a loss of coverage. Reserve hard failure for exact rules; a signal
  needing context is an advisory, and an advisory nobody acts on is retired only after naming the decision it
  was built to change and where that decision is taken: if that decision is
  still taken somewhere, route the advisory to that moment first, and retire
  it only if it still changes nothing there; if no such decision exists, it
  is fluff and goes. Nobody reading it is the symptom, not the test (project
  owner, 2026-10-01, ratified, over an item of its own, `PL-1XZD`). `PL-ZBJ0` carries the evidence.
```

**Row 69 and 70, `CLAUDE.md`: routing a behavior change to the cheapest place
that delivers it.** Three lines stay. `.claude/rules/rule-routing.md`, which
loads with `CLAUDE.md` and `.claude/`, holds the four dispositions.

```text
  **Route it; do not append here by default.** Ask *at what moment a session
  needs the rule, and what is the cheapest thing that delivers it then.* Four
  dispositions, cheapest first:

  1. **A check or a script**, wired into `make check`, a hook, or CI. Zero
     resident context, and it never fails to fire. Deleting prose because
     something deterministic now enforces it is the strongest outcome here.
  2. **A skill**, for a multi-step procedure whose trigger is the skill's own
     trigger. It loads only when relevant; the queue workflows are the example.
  3. **A path-scoped rule** — a `.claude/rules/*.md` with `paths:` frontmatter,
     which loads when a session reads, writes or edits a matching file. Right
     for a rule that matters only in part of the tree; wrong for one that must
     fire before a first write, which it reaches only after that write.
  4. **Resident here**, only for what a session could violate before it would
     think to look anything up.
```

**Row 154, `.claude/rules/expert-review.md`: a reference implementation
measured nothing.** Three lines of pointers stay.
`.claude/rules/sources-and-docstrings.md` § "A reference implementation is not
a source" holds the rule.

```text
A **reference implementation measured nothing**, and saying otherwise in a
reply is the same error as writing it into a file: "it comes from Gas Man"
describes a program's parameter set, not a measurement. It may still be
*adopted* as the authority for a constant, on a recorded decision, and this
project has done so for most of what it stores — the `tier` and `adopted`
fields on each entry under `src/anesthesia_sim/data/` are what say which, so a
reply ruling the practice out in general is wrong about the shipped set.
`docs/PARAMETERS.md` § "Source hierarchy: what may be cited as the authority for a
value" is where that question is decided, and the only place it is. That rule
in full, and what a docstring and an error message owe a reader, are in
`.claude/rules/sources-and-docstrings.md`. Both fire with a file already open,
so both load on a path rather than at launch. The concrete bar for `core/` —
that it should read like the domain — is in `.claude/rules/core-domain.md`.
```

**Row 179, `.claude/rules/plain-writing.md`: where the rest goes.** One line
stays. `.claude/rules/sources-and-docstrings.md` § "Write these files plainly"
holds the note for developers.

```text
**Where the rest goes.** Decision history goes in the item. In `docs/MODEL.md`,
detail of the numerical method goes in a note for developers at the end of its
section, a paragraph that opens with "**For developers.**", because the
document must specify the numerical method (`PL-TZ7R`). That note may name the
tests for the paragraphs directly above it (`PL-W8FL`). State a model
limitation only where it could change what a clinician concludes from a
displayed value (`PL-BS6N`). `docs/INTERFACE.md` ends a section with the same
note for developers, for the tests and code behind its requirements.
```

**Row 180, `.claude/rules/plain-writing.md`: take the reason for a chosen value
from a record.** Nothing stays. `.claude/rules/sources-and-docstrings.md` §
"Write these files plainly" holds the rule, and now loads with `tests/` too,
because the rule's own example is a tolerance in a test.

```text
**Take the reason for a chosen value from a record.** Where a docstring, a
comment or a note for developers explains a chosen value, such as a tolerance
or a limit, take the reason from the code or test that uses the value, or from
a cited record. When the reason is not at hand, trace the value's history
first, with `git log -S` and the items. Search for the value as the code
writes it: a 0.5% tolerance was `5e-3` in the test that used it. When the
trace finds no reason, file an item for the missing record, and say in the
text what the trace found. Never state a reason that no record holds.
```

**Row 197 to 202, `.claude/rules/plain-writing.md`: the examples of a
`docs/MODEL.md` paragraph and of a docstring.** Nothing stays.
`.claude/rules/sources-and-docstrings.md` § "Write these files plainly" holds
both examples.

```text
**A paragraph of `docs/MODEL.md`**, for a clinician. The project owner accepted
it on 2026-11-04 (`PL-ZDZ0`).

"The smallest change the MAC readout can show is therefore 0.02
percentage points of sevoflurane, 0.012 of isoflurane and 0.06 of desflurane,
never less than the percent readout's. The two readouts round separately, so
the MAC value can occasionally change while the percent stays the same."

**A docstring**, for a developer. Say what the function returns or does, with
its unit, then what it refuses, then anything a developer would get wrong
without being told. Leave out what the signature, the body or a named type
already shows.

"Return this group's blood flow $`Q_i = f_iQ`$ at a cardiac output, in
L/min. `docs/MODEL.md` § "Tissue groups" defines it. The group stores no flow
of its own, so no write can leave its flow out of step with the cardiac output
(`PL-HQF5`). Raises: TypeError: `cardiac_output_l_min` was not built as a
`CardiacOutput` (`core/supported_ranges.py`)."

Write each part in whole sentences:

"Reject a volume or tissue:gas partition coefficient that would make the
tissue's capacity less than the amount of agent it already holds."
```

### The procedures that the pull-request skill, the coordinator mode and the run-the-app skill hold

`PL-T51K` moved the rows about pull requests, Projects threads and screenshots.
Each block below is the paragraph as it was loaded at launch before the move,
and the line above it says what stays and which file holds the rest.

**Row 7, `CLAUDE.md`: product focus.** The rule stays in four lines.
`.claude/skills/docket/modes/coordinator.md` § "Product focus" holds who works a
root cause, and how the focus ends.

```text
**Product focus, from 2026-09-25** (project owner, 2026-09-25, ratified, over
a fix batch before the switch and over working each root cause in the owner's
own sessions, `PL-2866`). A session given no particular work is a product
session, and picks from `bin/docket next product`. An apparatus finding stops
one only when it blocks it: a hard gate refusing correct work, a state answer
that would lose or duplicate work, or a gap in a safety-floor guard. Any other
is captured as always and the product item finished. Root causes are worked in
parallel by the Projects trial's coordinator (`PL-NZC0`) while that trial runs,
not in the owner's sessions. A product session that finds one
while the trial is paused ends its reply with a ready-to-paste prompt for a
fresh session on it, as the generator rule below says (`PL-0GWD`). It holds until the owner
ends it. Ending it deletes this paragraph and `docket.toml`'s `focus` key, which
points the digest's `Top:` line at the product lane (`PL-2CPD`).
```

**Row 45, `CLAUDE.md`: fill a long wait with work.** Nothing stays.
`.claude/skills/docket/modes/coordinator.md` § "What every brief tells its
thread" holds the rule, which applies to a Projects thread only.

```text
- **Fill a long wait with work** (project owner, 2026-10-25, ratified, over
  leaving the coordinator to notice an idle thread). Before a thread goes idle
  on a wait expected to last more than an hour, it runs `bin/docket next` in
  its lane and takes any ready item inside the scope it was given. If there
  is none, it tells the coordinator, so that the place can be filled
  (`PL-D1FD`).
```

**Row 73, `CLAUDE.md`: commit and push as you go.** Three lines stay.
`.claude/skills/pull-request/SKILL.md` already held the rest.

```text
- **Commit and push as you go, and read the `pull-request` skill before
  opening, arming, updating or merging a pull request, or acting on a failed
  check** (project owner, 2026-08-31; moved to
  `.claude/skills/pull-request/SKILL.md` on 2026-10-24, `PL-S2NL`). The
  container is ephemeral, so an uncommitted thought is one interruption from
  gone and an unpushed commit dies with it. Once the owner has approved a piece
  of work, its pull request opens as soon as the work is finished and green,
  without asking. That standing request is the explicit ask the web harness
  waits for. The skill holds when a pull request arms, when to bring `main` in,
  when failed checks stop the session, and how to check a published body. The
  push and pull request hooks name it at those moments.
```

**Row 167, `.claude/rules/instruction-writing.md`: rule 10, decision first.**
Ten lines stay. `.claude/skills/run-the-app/SKILL.md` § "Compare interface
approaches for the owner" holds the screenshot rule, and
`.claude/skills/docket/modes/coordinator.md` § "What every brief tells its
thread" holds which questions go to the coordinator.

```text
10. DECISION FIRST. A message asking the user to decide opens with the
    question(s) and the recommendation, one line each. Supporting detail
    follows; nothing precedes the questions.
    **The reader must see on first reading what they are judging** (project
    owner, 2026-10-19). This applies to every question, card and read ask.
    Word the question in clinical or learner terms, not the code's or the
    item's. Under each option, say what a learner sees or what changes for
    them. Give the recommendation and its reason, and say why the choice is
    theirs rather than the session's. A question about different approaches
    to the interface carries one screenshot per option, of one concrete run,
    annotated where the options differ. The run-the-app skill § "Compare
    interface approaches for the owner" says how (`PL-KYTY`).
    **A session running under a coordinator asks the coordinator, not the
    owner** (project owner, 2026-10-19). This applies to a Projects thread and
    to any other session that a coordinator session started. Such a session
    sends a question the coordinator can answer to the coordinator, never to
    the owner: what to work on next, which item to take, whether to carry on.
    The coordinator decides it, or brings the owner only a real decision,
    written to the standard above.
```

**Row 172d, `.claude/rules/instruction-writing.md`: a closing-block line whose
answer makes a commit.** Two lines stay. `.claude/skills/pull-request/SKILL.md`
§ "Ask `bin/docket arm` before arming and before every later push" holds how
the item and the pull request wait for the answer.

```text
    - A line whose answer will produce a commit says so, and sorts as work
      rather than as a question. Where that commit belongs in a branch another
      line would merge or close, the decision line comes first. And while a
      pull request is open on that branch, the item the answer goes into
      stays claimed there at `needs-decision`, and the pull request is a
      draft, until the answer is committed. `bin/docket arm` keeps a branch
      with an open claim unarmed, so a merge from the pull request page
      cannot land first and leave the answer on a merged branch (`PL-JHHC`).
```

**Row 194, `.claude/rules/plain-writing.md`: pull request titles.** One line
stays. `.claude/skills/pull-request/SKILL.md` § "Write the title and body"
holds the rule.

```text
**A pull request title names the change plainly and briefly.** The title
becomes the squash commit's subject, the one line of `main`'s history that a
reader sees for the change. After the item ids that the `pr-title` check
requires, write a short phrase rather than a whole sentence: what the change
does, to what, and the reason when it fits. Use names a reader of the
repository already knows, such as a CI job, a check or a panel, not a term
coined while building the change. Give each number the thing it counts. When a
branch closes several items, name what they change together.
```

**Row 205 and 206, `.claude/rules/plain-writing.md`: the pull request body and
title examples.** Nothing stays. `.claude/skills/pull-request/SKILL.md` §
"Write the title and body" already held the two bodies, and now holds the
title.

```text
**A pull request body.** `.claude/skills/pull-request/SKILL.md` § "Write the
title and body" has two.

**A pull request title.** The project owner chose this one, on `#1523`, on
2026-10-17: "PL-ZWQS: rebalance the CI test split to offset part 1's lint
steps". It names the change, what it changes and why.
```

### The paragraphs that a check enforces

`PL-PNB2` cut each paragraph that a check enforces to one line naming the
check. Each block below is the paragraph as it was loaded at launch before the
cut, and the line above it says what stays.

**Row 30 and 31, `CLAUDE.md`: simulation time and determinism.** One line
stays, naming the check that keeps the wall clock and the random sources out of
`core/`. The safety-critical standard still asks for deterministic behavior.

```text
- Treat simulation time as explicit state, never wall-clock time.
- Preserve deterministic results for identical inputs.
```

**Row 32, `CLAUDE.md`: tests with every core change.** One line stays, and it
now names the coverage check.

```text
- Add or update tests with every core behavior change.
```

**Row 35, `CLAUDE.md`: no executable equations in data files.** One line stays.

```text
- Keep executable equations out of data files: the typed payloads in
  `core/parameters.py` already refuse a formula where a number belongs.
```

**Row 43, `CLAUDE.md`: the full quality suite.** One line stays.

```text
- Batch edits before rerunning the full quality suite (`ruff format`, `ruff
  check`, `mypy`, `pytest`) rather than rerunning all four after each one. Run
  it in full before finishing or committing; use `pytest -q` while iterating,
  and `--cov` only when coverage is the question.
```

**Row 71, `CLAUDE.md`: the growth of the instructions loaded at launch.** One
line stays, naming the check that measures them. `PL-G3KZ` turns the measure
into a cap, which replaces the rule that each edit names what it replaces.

```text
  A rule that lands in none of the four has been lost, which is worse than this
  file staying long: never delete a rule for being wordy — but a rule whose
  failure a check now catches is retired rather than kept, on the test in
  `docs/resident-instructions.md` (`PL-NJTZ`). `make check` reports the resident
  character total, so growth raises this question instead of passing silently;
  `PL-H7XN` carries the reasoning. **And every edit to the resident set names
  what it replaces, or says why nothing can be cut** (project owner,
  2026-09-19, ratified, over leaving the growth advisory unthresholded). It ran
  8,903 characters at inception, 49,991 on 2026-09-13 and 60,199 on 2026-09-19 —
  20.4% in six days — and `tools/doc_check.py` records the cause: the rule that a
  behavior change takes effect in the session that asks for it guarantees growth,
  and `PL-034`'s one-time trim regrew inside a release. Naming the payment is the
  smallest thing that makes the growth a decision instead of a default; it is not
  a ceiling, which this file has already refused.
```

**Row 72, `CLAUDE.md`: name the work after the item.** Three lines stay.
`tools/pr_title_check.py` checks the title, and no check requires the id on
each commit subject or the co-author line, so both stay as text.
`.claude/skills/docket/modes/start.md` already held the claim, the session name
and the branch name.

```text
- **Name the work after the item.** On starting one, claim it with
  `bin/docket claim`, rename the session to lead with its id, and put that id
  **at the front of every commit subject** and pull request title. The claim
  tells every other session the item is taken; the leading id attributes each
  commit to it. Name the branch too
  where the session creates it
  (`claude/pl-k7qx-short-slug`); a branch generated before the session started
  cannot be renamed, which is expected rather than a failure.
  **Every commit a Claude session makes ends with
  `Co-authored-by: Claude <noreply@anthropic.com>` and never a model-named
  co-author, whatever the harness's attribution reminder names**, since that
  reminder yields by its own terms to a `CLAUDE.md` rule; a `Claude-Session:`
  line may stay (project owner, 2026-09-24, restating `PL-B11M`).
```

## The cap of 2026-11-21

`tools/doc_check.py` fails `make check` when `CLAUDE.md` and the rules with no
`paths:` hold more than `RESIDENT_CAP` characters, and when a change raises
`RESIDENT_CAP` above the value the default branch holds. The project owner
agreed to a cap on 2026-11-20 (ratified, "Agree with recs", over leaving the
size to the rule that each edit names what it replaces). § "Reductions
considered and refused" records that a ceiling was refused earlier, on the
argument that a limit is met by deleting a rule to reach a number. The new
evidence was the growth under that rule: the four files went from 60,199
characters on 2026-09-19 to 92,660 on 2026-11-20.

The cap was set at 55,120 characters, the total once the five moves of § "The sort of
2026-11-21, and the history it moved here" had merged. It is a count of
characters, where the owner was asked about a count of lines. Lines in the four
files ran from 80 to 1,264 characters, so a line count does not bound what a
session loads, and joining two lines would meet it (`PL-TPXK`). The line count
is still printed beside the total.

The cap replaces the rule that each edit to these files names what it
replaces. An edit that would pass the cap moves a rule to a check, a skill or
a path-scoped rule, as `.claude/rules/rule-routing.md` says. It never deletes
a rule to reach the number. A skill's description and the session-start digest
are printed in the total and are not capped, because the sort covered the
instruction files alone (`PL-G3KZ`).

## The document readers, routed out 2026-11-22

`PL-6PPZ` added `docs/VERIFICATION.md` to the specification. That put a path
in three resident lists that `tools/config_home_check.py` holds to
`SPECIFICATION_DOCS`, a clause in `CLAUDE.md`'s sentence on the authoritative
specification, and a row in the reader table, which
`test_every_product_document_has_a_reader_except_the_release_notes` requires.
`main` held 55,114 characters against the cap of 55,120, so the move could not
land, and `PL-FWR6` will add as much again.

**The carrier test.** § "The reader table, added 2026-11-02" kept the table
resident because the moment is any write of prose. For a document, that write
follows a read of the document, and a rule scoped to the document's path loads
on that read. The rows for texts a session writes without opening a document
first stay resident: docstrings and comments, string literals, replies, item
briefs and the workflow's files, commit messages, and pull requests.
`tools/new_prose.py` reads both tables, so the comparison uses the same
readers.

**What it cost.** `.claude/rules/plain-writing.md` went from 11,482 characters
on `main` to 9,032. The new rule holds the nine rows it moved, unchanged, the
row that `PL-6PPZ` adds for `docs/VERIFICATION.md`, and a short opening
(`PL-7YHK`).


## Rule 10's research step, added 2026-11-22

The project owner asked that every question put to them first be researched
against current best practice. Research that settles the question removes it,
and research that does not settle it goes with the question and shapes the
recommendation (`PL-W7HW`). It is the owner's own request, so the pause on new
workflow mechanisms does not hold it back.

**The carrier test.** It is the same as for § "Rule 10's sentence on what the
reader is judging, added 2026-10-19". A question can be written in any reply,
card or pull request, and no read precedes those, so no `paths:` scope and no
skill's trigger would load the rule in time. Rule 10 already decides what a
question to the owner must carry, so the step joins it there. The design
round, triage's paragraph on recording a recommendation, the coordinator's
reporting rules, `bin/docket arm`'s instructions for an `Owner-ask:` record
and `docs/maintainer.md`'s description of that record each point at rule 10
rather than restating it.

**Why nothing is superseded.** `CLAUDE.md` § "Proactive expert review and
domain best practices" says to consult the source before forming a
recommendation. It does not say that a question waits for the research, or
that research which settles a question means it is not asked. Rule 10 points
at that section for the standard of the research rather than repeating it.


## The closest analog, reworded 2026-11-28

The project owner asked that no session compare a design choice with a patient
monitor, because this is simulation software (`PL-HCHG`). The section of
`.claude/rules/expert-review.md` that `PL-HWZK` added on 2026-11-27 ranked the
same quantity first and named monitors and workstations above Blender, so it
sent design rounds to a monitor. The section now names simulation programs,
Blender and the desktop platform guides in that order, and refuses a monitor or
a workstation as the precedent. It grew by 72 characters.

**The carrier test.** It is the test that `PL-WWDT` applied to the whole file:
an approach is chosen in a reply, and no read precedes that, so the refusal has
to be resident. What is needed only once a design round is under way moved to
`.claude/skills/docket/modes/design.md` step 3: which guidelines and papers
stay citable as sources, and the two things a monitor may still be named for.

## The pause on new workflow mechanisms, removed 2026-12-07

The project owner ended the pause on 2026-12-07 with the words "Stop workflow
pause" (`PL-TB24`). The pause had held since 2026-09-22 that no new workflow
command, check, field or rule was built while an open workflow-lane item
carried `generator: live` (`PL-KVDK`). § "The pause's lane clause and the
fourth friction test, amended 2026-10-17" said that the lane clause would go
with the pause when the owner ended the rule, and it has.

**What was removed.** The three-line pause paragraph in `CLAUDE.md` § "What
this project is", and the sentence in § "Prefer deterministic tooling over
repeated model work" that said the pause suspended it. `CLAUDE.md` is 294
bytes shorter. `.claude/skills/docket/modes/triage.md` replaces the full rule
with a dated paragraph that records its end, and its section is now
§ "Generators, and how they rank".

**What stays.** The two endings for a ranking generator, the rank a live
generator takes, and product focus are separate rules, and none of them
changes. Apparatus inflow should still decline, and § "What this project is"
still says to find the cause when it does not. Whether a new mechanism is
worth building is now decided only by `CLAUDE.md` § "Prefer deterministic
tooling over repeated model work" and `.claude/rules/apparatus-standard.md`.

## A milestone's direction, asked with no recommendation, 2026-12-11

The project owner asked that every milestone be scoped by a skill in which
they choose the milestone's direction in their own words (`PL-V51P`). Rule 10
of `.claude/rules/instruction-writing.md` said that every question opens with
a recommendation, and rule 14 said it again. A session that followed them put
a milestone's direction on a recommended card, which is how v0.8.0 was scoped.
Rule 10 gains one sentence that makes the exception for a milestone's
direction and names the `scope-milestone` skill. Rule 14's clause now points
at rule 10 instead of restating its recommendation and research, so the
exception reaches both rules. The instruction files grew by 93 characters,
and the skill's description, which every session loads as it loads each
repository skill's description, adds 301 more.

**The carrier test.** The procedure is the skill, which loads when a milestone
is scoped, and `tools/doc_check.py`'s `check_scoping_records` refuses a
section that no complete record of the owner's answers backs. The one
sentence has to be resident because rule 10 is resident. Without it, rule 10
tells a scoping session the opposite of the skill on every turn, and a
question is written in a reply, which no read precedes. In dry runs of the
scoping conversation, four of seven moments failed under the rules as they
were, and all seven passed in each of three runs with the skill and this
sentence (`PL-V51P` records the runs).

## The measured cut, 2026-12-26

Fresh agents answered 168 situations with the launch text and without it. They
met 164 criteria with it and 149 without it, so the text as a whole changes what
a session does. `PL-19YP` has the method, the counts for each behaviour, and the
test of the shortened text on new situations.

**What was cut.** For ten behaviours no agent failed in either arm. Their text is
now one or two sentences that state the rule or a name a session cannot guess.
They are: reopening a decision, doing the unasked routine parts, capturing an
idea, putting decidable work in a script, one home for each fact, waiting on a
long run, counting before a rule is tightened, the width of a rule, the closing
block, and checking a state before it is repeated. For the other behaviours an
agent failed only without the text, and their rules stay in fewer words. In both
groups the history behind a rule went first, because the item that each rule
names holds it.

**What was not cut.** Six behaviours were not measured: Central clock times, the
two halves of `.claude/rules/plain-writing.md`, and the three that protect
clinical values. Their text is unchanged.

**The test of the shortened text.** Fresh agents answered 92 new situations with
the full text, the shortened text or no text, and met 91, 90 and 82 of them. No
behaviour failed two more times with the shortened text than with the full one,
which was the rule set in advance for putting text back, so nothing went back.

**The cap.** `RESIDENT_CAP` in `tools/doc_check.py` went from 55,120 characters
to 38,100, because the four files now hold 38,062. The owner's cap was set the
same way, at the total once the text had moved out.

**What the text could not do.** Over both tests, agents put a few plain words
beside every id in 7 of 12 answers with the full text and 4 of 12 without it.
So `.claude/hooks/reply_words_note.py` now tells a Projects thread which ids and
UTC times to correct in a message it has just sent (`PL-K3T5`). Rules 7 and 15
stay as they are, because the hook reads a message only after it is sent, and
reads nothing that an ordinary session writes.

**The whole-file sentence, changed 2026-12-26.** "Read the whole file when
editing it" would load 524,000 bytes for one edit to `docs/INTERFACE.md`. The
sentence now asks for the whole of a source file. In a large document it asks for
the whole section and the lines that `tools/doc_check.py candidates` lists.

**A reply can be checked in a Projects thread.** Two sections above, "Rule 14's
refresh bullet, added 2026-09-19" and the paragraph before "Rule 15, clock times
in Central, added 2026-09-27", keep a rule resident because "No check can read a
reply". `.claude/hooks/owner_ask_guard.py` has read the replies of Projects
threads since 2026-10-19. The reason still applies to every other session.

**Two rules that the tools now keep, cut 2026-12-26.** The sentence that told a
session how to start a long run is gone, because
`.claude/hooks/detached_run_guard.py` refuses a command that leaves a process
running and says what to use instead (`PL-789W`). The sentence on product focus
now names `bin/docket next` without a lane, because that command ranks the lane
that `docket.toml` declares (`PL-2X23`). No check covers the check-in before a
wait or the `uptime` after a gap, so both stay (`PL-V2BK`).

## The measured cut of the rules and skills that load on demand, 2026-12-26

These files load only with a certain file or task, so the cap on the launch text
does not cover them. The same test was used (`PL-19YP`, `PL-L2BN`). Fresh agents
answered 136 new situations, each written so that a sentence marked for cutting would
decide it. With the full text they met 135 of the 136 criteria, with the shortened
text 135, and with no text 102. Two graders who did not know which text an agent
had agreed on every criterion.

**The path-scoped rules** went from 93,791 bytes to 44,863 (`PL-L2BN`). What went
was the history behind a rule, a second copy of a rule, and text that a check now
enforces. `PL-L2BN` lists what was cut from each file and holds the history that
had no other home.

**The docket skill** went from 201,245 bytes to 101,042 (`PL-FW2H`). What went
was the history, a second copy of a rule, and text that a command prints when a
session runs it.

**The pull-request, run-the-app and scope-milestone skills** went from 36,178
bytes to 31,572 (`PL-2LJ6`). The run-the-app skill then lost its two scripts to
`tests/benchmarks/dashboard_screenshot.py`, which a test runs (`PL-PNCY`).
