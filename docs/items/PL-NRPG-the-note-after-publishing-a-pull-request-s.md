---
id: PL-NRPG
title: The note after publishing a pull request's title or body tells a session to compare them by hand, though the hook knows the pull request and the file that was sent
priority: P3
effort: S
status: done
classes: infra, session-cost
feature: executable-instructions
milestone: v0.7.8
touches: .claude/hooks/gh_write_guard.py, tests/unit/test_gh_write_guard.py, .claude/skills/pull-request/SKILL.md
added: 2026-12-26
closed: 2026-12-26
pr: 2488
payoff: a session checks a published description with one command
tests: tests/unit/test_gh_write_guard.py::test_a_body_sent_from_a_file_gets_the_command_that_compares_it
---

**Problem.** The note after publishing a pull request's title or body tells a session to compare them by hand, though the hook knows the pull request and the file that was sent.

**Why it matters.** GitHub and the session's proxy change a body and still report success (`PL-1DN9`, `PL-1RB0`, `PL-RK4Y`). Each session wrote its own comparison, or compared two long texts by eye.

**What was built.** Where the body is sent with `-F body=@/absolute/path`, the note now gives the command that compares the published body with that file, with the pull request and the path filled in. It also says which difference is expected. On pull request #2482 the command printed only the footer that every update adds (run 2026-12-26).

**What was not built, and why.** The audit proposed a tool that screens, sends and reads back a body. That would be a second route by which text reaches GitHub, which the `gh` guard could not see, and it would have to repeat the guard's checks. One comparison command does the part that was done by hand.

**Where the idea came from.** It is one of the leads in `PL-4643`, the instruction audit of 2026-12-26.

**Generator check.** Not a head. The changes that the server makes are recorded in one place, the pull-request skill's § "Read the published body back".

**Done when.** The note carries the command for an edit and for a new pull request, and a test holds both.

**Documents checked 2026-12-26.** `.claude/skills/pull-request/SKILL.md`, `CLAUDE.md`, `docs/apparatus.md`, `docs/worker.md` and `docs/maintainer.md`. Only the skill describes the note.
