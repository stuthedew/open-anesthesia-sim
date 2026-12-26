---
id: PL-XLJK
title: Correct the wrong statements that the instruction audit found in the skills, the path-scoped rules and two tool messages
priority: P2
effort: M
status: done
classes: docs, defect
feature: executable-instructions
milestone: v0.7.7
touches: .claude/rules, .claude/skills, docs/maintainer.md, tests/integration/test_dark_appearance.py, docs/items
deferred-from: v0.8.0 - instruction text for sessions, which no v0.8.0 work waits on
added: 2026-12-26
closed: 2026-12-26
pr: 2482
payoff: a session that follows a skill or a rule is not sent to a tool, a file or a step that no longer exists
verify: grep -qF 'the numbers are not the order' .claude/skills/docket/modes/close-out.md
---

**Problem.** Correct the wrong statements that the instruction audit found in the skills, the path-scoped rules and two tool messages

**Why it matters.** A session follows these files without checking them. A wrong step costs it a failed command, and a wrong reason makes it skip a step that is still needed.

**What to do.** Check each statement that `PL-4643` lists against the tree as it is now. Correct the ones that are wrong, and say here which ones were already right.

**Corrected 2026-12-26.** Each was checked against the file or command named.

| File | What was wrong | What showed it |
| --- | --- | --- |
| `ui-reader.md` | Two function names that do not exist, and the MAC-awake line was said to give the divisor | `format_mac_reference` and `format_mac_awake_reference` in `app/formatting.py`; only the first gives the divisor |
| `sources-and-docstrings.md` | Most stored values were said to come from a reference implementation | `tools/source_tier_counts.py` counts 13 of 49 |
| `test-oracles.md` | A 10% MAC-awake error was said to pass today | `test_mac_awake_matches_its_adopted_primary_source` catches it since `PL-H1JH` |
| `run-is-its-definition.md` | `predicted_states` was said to split the preview | `preview_window` in `app/controller.py` splits it |
| `test_dark_appearance.py` | Its docstring gave one exception for disabled colours | `menu_stylesheet` declares the second (`PL-2KXB`) |
| `scope-milestone/writing.md` | CI was said to fail while the scoping item stays open | Only `bin/docket set` reads an open item's search |
| `pull-request/SKILL.md` | A session link was said to survive below the robot line | `#2442` lost it (`PL-RK4Y`) |
| `pull-request/SKILL.md` | Green CI was said to merge half the work of a held pull request | `merge-hold` refuses that, except for a missing blind review pass (`PL-KH7Y`) |
| `docket/SKILL.md` | `make docket` was said to be only `docket check` | Its Makefile target also runs `tools/generator_check.py`, which `make check` does not |
| `picking.md`, `start.md`, `coordinator.md` | A Projects trial was described as running | `PL-NZC0` closed on 2026-10-25 |
| `picking.md` | An item no milestone places was said to print nothing | `plan.py` prints "Placed by no section of" |
| `picking.md` | Safety work was said to run at high effort | `docket.toml` sets `xhigh` |
| `start.md` | No `L` item was to start from the queue | 26 closed `L` items are named nowhere in `ROADMAP.md`. The rule is now for an `L` feature that no milestone names |
| `start.md` | A session was to set a status when work begins | No open status means started. The claim does |
| `start.md`, `close-out.md` | The pull request was said to open after the review | `claim` opens it as a draft |
| `capture.md` | Two limits on housekeeping were called enforced | The second is an advisory in `checks.py` |
| `capture.md` | `flight` was said to miss a branch with no id | It lists one |
| `close-out.md` | It cited point 8 of `plain-writing.md` | The sentence check is point 12 |
| `close-out.md` | The steps were numbered out of the order they run in | The order is now stated first, because other files cite the numbers |
| `triage.md` | Decisions were sorted by what the answer rests on | Rule 14 of `instruction-writing.md` sorts by consequence |
| `triage.md` | It sent the reader to `CLAUDE.md` for the test that retires a check | That test is in `apparatus-standard.md` |
| `release.md` | Nothing was said to report an entry left off the gate | `checks.py` refuses an open debt item that the gate leaves out |
| `release.md` | A session was to re-run the tag workflow with a tool the harness retired | `gh_write_guard.py` lets `gh api` write only to pull requests |
| `ideas.md` | An exception to "create nothing on first contact" sat in another mode | It now follows that rule |
| `docs/maintainer.md` | A thread with no hooks was to write in a closed item | `coordinator.md` has it file a new one |

**Already right on 2026-12-26.** `sources-and-docstrings.md` on error messages (corrected with `PL-MGNK`), and `docs/worker.md` on the batch branch's name and on `create_branch` (`PL-3QCX`).

**Not faults.** `docs/worker.md` forbids `# type: ignore` and `noqa`, which `bin/docket verify` does not refuse. A rule may ask for more than its check catches. `tools/email_screen.py` names `pull_request_read` in a note that appears only beside the GitHub tools that include it.

**Left to others.** `arming.py` and `cli.py` each name a retired GitHub tool in a message. The thread that holds the docket code has both. `docs/model-review.md` is with `PL-3H3M`.

**Documents checked 2026-12-26.** The files in the table, `CLAUDE.md`, `docs/worker.md`, `docs/apparatus.md` and `docs/resident-instructions.md`, searched for the names and the sentences that changed.

**Done when.** Every statement that `PL-4643` lists is corrected, or is named above with the reason it was left.

**Generator check.** None. The statements were each right when written, and the files they describe moved on. `PL-G424` states that cause for a citation, and closed briefs are the only place where it is not a finding.
