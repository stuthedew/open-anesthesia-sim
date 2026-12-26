---
id: PL-789W
title: A session that starts a run with nohup, setsid, disown or a trailing & is never woken when it ends, and only a sentence in CLAUDE.md asks it not to
priority: P2
effort: S
status: ready
classes: infra
feature: executable-instructions
touches: .claude/hooks/detached_run_guard.py, .claude/hooks/guard.py, .claude/settings.json, tests/unit/test_detached_run_guard.py, docs/apparatus.md, docket.toml
added: 2026-12-26
payoff: a session can no longer wait on a run that nothing will report the end of
---

**Problem.** A session that starts a run with nohup, setsid, disown or a trailing & is never woken when it ends, and only a sentence in CLAUDE.md asks it not to

**Reproduced 2026-12-26.** `.claude/hooks/guard.py pre-bash` lets
`sleep 600 > /tmp/log 2>&1 &` through. It refuses `nohup make check &`, but only
because a gate's exit status is lost, and its message then suggests another
`nohup` command.

**Why it matters.** The harness wakes a session when a command it is tracking
ends. It does not track a process that a command left in the background.
`PL-D1FD` records a thread that waited about seven hours on two such runs after
a container restart had killed them. That item chose a sentence in `CLAUDE.md`
over a hook, because the repository's hooks did not run in Projects threads.
They have since 2026-10-26 (`PL-X6VN`), so the reason is gone.

**Done when.** A guard on the Bash tool refuses a command that leaves a process
running after it returns: a command ended by `&` with no later `wait` or `kill`,
`disown`, and `setsid --fork`. The refusal names `run_in_background` and
`send_later`. A test shows that a server started and stopped inside one command
still runs.

**Generator check.** Not a generator: the item comes from an audit the owner asked for, and each of its rules is a separate fact. No head in `bin/docket generators --misread` states this one.
