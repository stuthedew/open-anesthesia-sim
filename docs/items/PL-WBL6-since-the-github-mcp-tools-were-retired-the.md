---
id: PL-WBL6
title: Since the GitHub MCP tools were retired, the hook that refuses gh writes leaves sessions no way to retitle, mark ready, arm or merge a pull request
priority: P1
effort: S
status: ready
classes: defect
feature: guards-keyed-on-the-action
touches: .claude/hooks/gh_write_guard.py, tools/email_screen.py, tests/unit/test_gh_write_guard.py
deferred-from: v0.7.0 - captured after the freeze; a guard-hook defect in the workflow lane, not safety or science, and no user sees it
added: 2026-12-05
filed-pr: 2393
payoff: sessions can carry a pull request to merge again, with every field still screened for an email address
---

**Problem.** `.claude/hooks/gh_write_guard.py` refuses every `gh` call that could change GitHub, because the email guard reads only the GitHub MCP tools' calls (`PL-3986`). The harness now says that the built-in GitHub MCP tools are retired for this organization and that `gh api` REST is the route. So a session has no route left to retitle a pull request, rewrite its body, mark it ready, arm auto-merge or merge it. On 2026-12-05 the hook refused `gh api -X PATCH repos/stuthedew/open-anesthesia-sim/pulls/2393 -f title=...` and named the MCP tools as the route, and a tool search found no `mcp__github__` tool. `bin/docket claim` still opened #2393 as a draft, because the hook reads only the command's own words.

**Why it matters.** Every pull request now needs the owner's hands for each step that `.claude/skills/pull-request/SKILL.md` gives a session: the title and body, ready for review, arming and the merge. It is a hard gate that refuses correct work, so under `CLAUDE.md` § "What this project is" it stops product work.

**Recommendation (Claude, 2026-12-05).** Keep the guard's purpose and change its route: let a `gh api` write through once the email screen has read every field it sends, as the screen read each MCP call. `tools/email_screen.py` already holds the screen. The hook's own header names the risk of teaching it `gh`'s grammar, so the change should accept only `gh api` with explicit `-f`, `-F` or `--input` fields and refuse every other `gh` write. Research how the screen should read a `--input` file before building it.

**Done when.** A session can retitle a pull request, rewrite its body, mark it ready, arm auto-merge and merge it, and every field it sends to GitHub is still screened for an email address.

**Generator check.** The fact misread is the route by which a session writes to GitHub, which the harness owns and changed. The hook refused rather than let an unscreened write through, which is the safe direction `.claude/rules/apparatus-standard.md` asks of a guard keyed on another system's names. No head names the fact (`bin/docket generators --misread`, read 2026-12-05). One-off: a change outside the repository.

**How it was found.** Closing `PL-YX5Q` on pull request #2393, 2026-12-05.
