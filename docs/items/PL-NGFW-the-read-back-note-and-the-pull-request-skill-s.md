---
id: PL-NGFW
title: The read-back note and the pull-request skill's pointer fire only on GitHub MCP calls, which are retired, so a pull request created or edited with gh api gets neither: tools/email_screen.py read_back reads MCP payloads alone, and .claude/skills/pull-request/SKILL.md says that hook points there after a pull request is created or updated (found building PL-WBL6)
priority: P2
effort: S
status: done
classes: defect, infra
feature: guards-keyed-on-the-action
milestone: v0.7.0
touches: tools/email_screen.py, .claude/hooks/gh_write_guard.py, .claude/skills/pull-request/SKILL.md, tests/unit/test_gh_write_guard.py
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-07
closed: 2026-12-07
pr: 2407
filed-pr: 2395
payoff: a session that writes a pull request's title or body is told to read it back, so a rewritten body is caught before it merges
tests: tests/unit/test_gh_write_guard.py::test_a_write_that_sends_a_title_or_a_body_is_told_to_read_it_back, tests/unit/test_gh_write_guard.py::test_a_body_sent_from_a_file_is_told_to_read_it_back, tests/unit/test_gh_write_guard.py::test_a_call_that_sends_neither_field_gets_no_note, tests/unit/test_gh_write_guard.py::test_the_script_adds_the_read_back_note
---

**Problem.** The read-back note and the pull-request skill's pointer fire only on GitHub MCP calls, which are retired, so a pull request created or edited with gh api gets neither: tools/email_screen.py read_back reads MCP payloads alone, and .claude/skills/pull-request/SKILL.md says that hook points there after a pull request is created or updated (found building PL-WBL6)

**Why it matters.** Since `PL-WBL6` every session writes a pull request's title and body with `gh api`, so no session is now told to read them back, and the pull-request skill states a pointer that no longer arrives. A body that GitHub rewrote, or that a squash merge then carries into `main`'s history, goes unchecked.

**Done when.** A `gh api` write that the gh write guard lets through to this repository's pull requests, and that sends a title or a body, gets the read-back note, worded for `gh api` rather than for a retired GitHub tool. A test covers a create, an edit and a call that sends neither. `.claude/skills/pull-request/SKILL.md` names the hook that now gives the note.

**Generator check.** The fact misread is which tool a session uses to write a pull request. `read_back` keyed it on the GitHub server's tool names, which `PL-WBL6` retired as the route. `PL-YN60` is the same shape for `owner_ask_guard.py`, and `.claude/rules/apparatus-standard.md` § "The floor" already states the rule for a guard keyed on names another system owns. This is one more instance, not a new head.

**Done 2026-12-07.** `.claude/hooks/gh_write_guard.py` now adds the read-back note after a `gh api` write it lets through that sends a pull request's `title` or `body`, as a field or inside an `--input` file. A write it refuses gets the refusal alone, and a call that sends neither field gets nothing. `.claude/skills/pull-request/SKILL.md` names this hook as the second carrier of the note, beside `push_check_guard.py`. `tools/email_screen.py` still adds the same note on the MCP route, and its docstring stays true. Documents checked: `CLAUDE.md`, `docs/apparatus.md` and `docs/worker.md` do not name the note's carriers.
