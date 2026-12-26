---
id: PL-4643
title: The instruction audit of 2026-12-26 proposed about 60 checks that nobody has reproduced or filed, and their list is outside the repository
priority: P3
effort: M
status: done
classes: session-cost
feature: executable-instructions
milestone: v0.7.8
touches: docs/items
deferred-from: v0.8.0 - it changes how sessions are instructed, not the patient model
added: 2026-12-26
closed: 2026-12-26
pr: 2490
filed-pr: 2454
payoff: each check the audit proposed is either filed or refused with its reason
verify: grep -qF 'Decisions, 2026-12-26' docs/items/PL-4643-the-instruction-audit-of-2026-12-26-proposed.md
---

**Problem.** The instruction audit of 2026-12-26 proposed about 60 checks that nobody has reproduced or filed, and their list is outside the repository

**Why it matters.** Each proposal names a rule that a session must remember today. A list kept only in the project's shared folder is lost to a session that has no access to it.

**Where the list comes from.** Seven agents read every instruction file for `PL-DNNK` and each named the ten checks most worth building. Nobody has reproduced them. Each is a lead to check against the tree, and `PL-DNNK` says which ones are already filed or refused.

**What to do.** Take the leads below in order. Reproduce each one, then file it or strike it here with the reason. Build a check only where the rule it replaces has failed and a script can decide it, as `.claude/rules/apparatus-standard.md` asks, and delete the text it replaces in the same change.

**Decisions, 2026-12-26.** Each lead was checked against the tree, the item it names and the closures since. A lead is built where the step has gone wrong and a script can decide it, and struck where no failure is recorded, the fault has its own fix, or only judgment can decide it.

*Built*

1. The published pull request body is compared with the one sent: `PL-NRPG` puts the filled-in command in the note, instead of the proposed `tools/pr_text.py`, which would have been a second route to GitHub that the `gh` guard cannot see.
2. The two scripts in the run-the-app skill: `PL-PNCY` replaces them with one tested module.
3. The reading depth of each source: `PL-Q4B2` makes it a field of the data files.

*Already done*

4. `next` and `show` print an item's relation to the gate (`PL-J790`).
5. `app/` modules that do not draw load no Qt (`PL-M9CY`).
6. The modules in `docs/ARCHITECTURE.md`'s maps, the agent files' folder included, are written by `make check` (`PL-RNPK`).
7. `tools/model_review.py` lists the sessions that the ledger lacks, and the monthly review adds them (`PL-3H3M`).
8. `bin/docket stranded` prints the filled-in recovery commands. Nothing has gone wrong with them since `PL-K2C8`.

*Struck: every failure it cites has its own fix, and none has recurred*

9. `arm --apply`. The last of the five items it cites closed on 2026-10-26.
10. `claim` raises the effort and says when the guards did not run. The guards have run in threads since `PL-4J4H`, 2026-11-22.
11. Line numbers in rules, skills and open briefs. No rule or skill cites one now. Four open briefs do, and starting one of them includes checking its brief against the tree.

*Struck: no failure is recorded, or one that did not recur*

12. `verify --self` prints the documents and prose to read. `new_prose.py --compare` and `doc_check.py candidates` print them already, at the step that needs them.
13. `release` refuses a milestone's number without the owner's words.
14. `new` records the item it was filed from, and `new --housekeeping`.
15. The session-start message says when a model review is due. It would cost every session a line for something that happens once a month.
16. Delegated work with an added `# noqa` or `# type: ignore` is refused. `tools/type_ignore_check.py` already checks each `# type: ignore`.
17. `bin/docket brief ID`. `show` prints the brief.
18. `gate --markdown`, and `release` does its own last steps. Each is used once in a milestone, and what remains by hand is judgment.

*Struck: a script would decide the wrong thing*

19. A closure that touches `src/` names the documents it checked. 98 of the 109 such closures since 2026-11-24 do. The rest cannot be told from closures that recorded it in other words.
20. A reason beside each test tolerance. 69 of 84 literal limits have no comment, and most came with `PL-73TD`, whose rounding limits have one shared reason. `tests/conftest.py` already refuses a limit too small to mean anything. Writing 69 reasons after the fact would state reasons that no record holds.
21. `app/` modules that draw do no arithmetic on a model quantity. Which quantities are the model's is judgment.
22. `core/` raises no bare `ValueError`. All 25 are in `core/parameters.py`, where Pydantic requires them and the loader converts them.

23. The `merge-hold` check counts the blind passes. `tools/blind_review_report.py` finds that 340 of the pull requests merged since #1767 owed at least one pass. The only one it lists with no record is #1765, which came before them. `bin/docket arm` already refuses until the passes are recorded.

**The statements that the reviewers say are wrong** are answered in `PL-XLJK` and `PL-3QCX`.

**The leads as the audit wrote them.**

**Leads that replace a step that a session does by hand on every pull request or review.**

- `bin/docket arm --apply` acts on the verdict that `arm` prints, and `gh_write_guard.py` refuses the same request typed by hand (`PL-39Y1`, `PL-TLPH`, `PL-8TPV`, `PL-D902`, `PL-NXRJ`).
- `tools/pr_text.py` screens a pull request's title and body for an email address, sends them, reads them back and reports any difference (`PL-1DN9`, `PL-1RB0`, `PL-RK4Y`, `PL-NGFW`).
- `tools/screenshot.py` replaces two snippets in the `run-the-app` skill that no test runs (`PL-CQRL`, `PL-SGRS`, `PL-NVT4`).
- `tools/session_ledger.py` merges saved session pages into `docs/session-ledger.tsv` and lists the sessions that have no row (`PL-JT1C`).
- `bin/docket stranded` prints the filled-in commands that carry a branch's work over, because the hand-written ones were wrong twice (`PL-39Y1`, `PL-K2C8`).
- `verify --self` prints the documents and the new prose that the close-out steps ask a session to read.
- A closure that touches `src/` names the documents it checked. A loose text search found no such record in 396 of 754 items closed since 2026-11-01. Read 20 of them before relying on that count.

**Leads about the simulator, its sources and its tests.**

- Each `sources` entry in `src/anesthesia_sim/data/` records how much of the source was read. About 13 of 56 entries name no depth (`PL-8ZD7`, `PL-FBY3`, `PL-KQF4`).
- A test tolerance written as a bare number needs a comment that gives its reason. 68 of 161 had none close by (`PL-VXM0`, `PL-NYFZ`, `PL-73TD`).
- `app/` modules other than the ones that draw load neither PySide6 nor pyqtgraph.
- `app/` modules that draw do no arithmetic on a model quantity.
- `core/` raises no bare `ValueError`, and every agent file in `data/agents/` is listed in `docs/ARCHITECTURE.md`.
- An open brief, rule or skill cites no line number, and no name that the code does not hold (`PL-G424`, `PL-JXVD`, `PL-756M`).

**Leads that change a command.**

- `bin/docket brief ID` prints the brief for a thread or a builder (`PL-5PL5`, `PL-9K28`, `PL-GH8L`).
- `next` and `show` print one line, ready to paste, that offers an item with its relation to the gate (`PL-J790`, `PL-B1R4`).
- `claim` raises the effort level itself, and says when the guards did not run (`PL-CR81`, `PL-4J4H`).
- `gate --markdown` prints the frozen list, and `release` does its own last steps.
- `release` refuses a milestone's number without the owner's recorded words (`PL-FLXP`).
- `new` records the item it was filed from, and `new --housekeeping` replaces two commands.
- The session-start message says when a model review is due. The newest run is dated 2026-11-24.
- The `merge-hold` check counts the blind passes, and delegated work with an added `# noqa` or `# type: ignore` is refused.

**Statements that the reviewers say are wrong.** The ones in the developer documents are in `PL-3QCX`. These are in the skills and the path-scoped rules.

*Path-scoped rules*

- `sources-and-docstrings.md` 84-87: "`src/anesthesia_sim/core/validation.py` is what it is being contrasted with: a message naming only the parameter". Its guards name the value since PL-T137 closed on 2026-10-24: `f"{name} must be positive and finite, and {shown(value)} is not finite"`.
- `ui-reader.md` 32-33: "`_mac_reference_text` says ... and `_mac_awake_reference_text` names". Neither exists. The functions are `format_mac_reference` and `format_mac_awake_reference` in `app/formatting.py`. `where-new-code-goes.md` 42-44 sends sessions there for the pattern.
- `sources-and-docstrings.md` 24-25: adopting a reference implementation is what "this project has done so for most of what it stores". `tools/source_tier_counts.py` counts 13 of 49 at that tier.
- `test-oracles.md` 45-46: a 10% MAC-awake error "passes all 1,654 data-dependent unit and integration tests". `tests/unit/test_parameters.py` 870: "Before this test, a 10% error in sevoflurane's fraction passed".
- `run-is-its-definition.md` 74-77 says `predicted_states` in `core/prediction.py` steps "for `PREVIEW_EXACT_S` seconds, and predicts only the drawn seconds after that". `controller.py` 122 holds the constant, and `preview_window` there makes the split.
- `ui-color.md` 48: "with two declared exceptions". The docstring of `test_dark_appearance.py::test_declaring_a_widget_leaves_its_disabled_colours_to_the_platform` says "with one declared exception".

*Skills and `docs/worker.md`*

- `scope-milestone/writing.md` lines 51-53: "the item's verify line passes, and CI fails while the item stays open". Nothing fails: `quality.yml` runs `bin/docket check`, which does not read an open item's search. `done.true_before_the_work` is called only by `bin/docket set` (`cli.py` line 2103).
- `pull-request/SKILL.md` line 244: "A session link on a line of its own survives". PL-RK4Y (open): the rewrite "deleted the blank line and the session link with it".
- `arming.py`: "Bring it in once - `update_pull_request_branch`"; `email_screen.py`: "with pull_request_read"; `docs/worker.md` line 257: "the GitHub MCP server offers `create_branch`". `gh_write_guard.py`'s docstring says the harness retired those tools.
- `pull-request/SKILL.md` lines 154-155: disarm "or green CI merges half the work". The required `merge-hold` check now refuses that merge (PL-KH7Y, done), except for a missing blind pass.
- `docs/worker.md` line 178 forbids "`# type: ignore`, `noqa`, `xfail`, `skip`". `verify.py::SUPPRESSIONS` holds only the last two kinds.
- `docs/worker.md` line 75: "`codex/batch-<id>-<id>-...`". `claims.py` line 193: `AGENT_BRANCH_PREFIX = "claude/"`, so the branch sweep never reads such a branch.
- `docs/model-review.md` line 16: "Projects threads are not assigned". Lines 153-154: threads "are assigned from this date".
- `pull-request/SKILL.md` line 11: "two hooks point here". `tools/email_screen.py` is a third.

*The `docket` skill, first half*

- picking.md:215-219 says of an item no milestone places, "nothing prints it", and :227 says "`docket next` gives it no gate sentence". `plan.py::_placed` prints "Placed by no section of ...: neither its frozen list nor its `Required scope` names this id".
- picking.md:315 says safety and science work "wants the strongest available model at high effort". `docket.toml` sets `effort = "xhigh"` for it, start.md:73 says "runs at `xhigh`", and `next` prints "at xhigh effort".
- capture.md:304-308 says "Two limits, both enforced", the second being that housekeeping "cannot seat above product work in `P1`". `checks.py::_groom` only advises, and by counts. I set a housekeeping-only item to P1 in memory, and it gave no new error or advisory.
- capture.md:270-272 says that work with no id "gets a clean answer from every one of them", `flight` included. The same file at 354-356 says "`bin/docket flight` lists a `claude/*` branch ahead of `main` that carries no id", and `cmd_flight` does.
- SKILL.md:13 says "`make docket` is the same validation, wired into `make check`". That Makefile target also runs `tools/generator_check.py`.
- picking.md:124 and :363-364 ("So while `PL-NZC0`'s Projects trial runs") and coordinator.md:190-191 describe a running trial. `docs/items/PL-NZC0` is `status: done`, `closed: 2026-10-25`.
- coordinator.md:109 tells a thread with no hooks to file a new item "naming `PL-4J4H` as the last fix", while docs/maintainer.md names `PL-CR81` for the same failure.
- ideas.md:114, "The exception is a session that is about to end", is an exception to "create nothing on first contact" (:15) but sits at the end of another mode, "bring the roadmap back into the queue".

*The `docket` skill, second half*

- close-out.md:287 "Point 8 of `.claude/rules/plain-writing.md` says what the check covers." Point 8 there is "State the claim directly." The sentence check is point 12.
- triage.md:262 "Sort by what the answer rests on, not by how hard the item looks." Rule 14 of instruction-writing.md: "Which of the first two applies turns on consequence, not on what the answer rests on."
- start.md:338 "Set the item's `status` and `feature` as work begins." `model.py` `OPEN_STATUSES` is untriaged, ready, needs-decision and blocked, so no status means started.
- start.md:333 "Never start an `L` item straight from a queue entry." 55 `L` items have closed as done since 2026-09-15. I did not check how many a milestone had scoped.
- close-out.md:222 "Review the diff adversarially before the pull request opens" and start.md:213 "open no pull request", against start.md:60 "`claim` opens the branch's pull request as a draft once the claim is published".
- close-out.md's steps are numbered out of order: step 9 says it runs "before step 6's review, step 8's check of the text and step 5's audit".
- release.md:43 "nothing reports it missing". `checks.py::_check_gate_dispositions` makes an open debt item an error when the current gate neither lists nor defers it. The sentence holds only for an entry that is not debt.
- release.md:200 "the digest says it in *every* session, including the ones where it is beside the point", against `render.py::_release_advice`, which prints "Offer X before taking new work." The text corrects a line the command could word better.
- triage.md:536 sends the reader to `CLAUDE.md` for the retirement question. `CLAUDE.md` now says "`.claude/rules/apparatus-standard.md` has the test for retiring one."

**Done when.** Each lead and each statement above is filed as an item, corrected, or struck here with its reason.

**Generator check.** None. The owner asked for the audit, and the leads are unchecked proposals.
