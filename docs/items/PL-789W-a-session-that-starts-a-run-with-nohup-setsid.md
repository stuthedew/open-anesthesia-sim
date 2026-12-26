---
id: PL-789W
title: A session that starts a run with nohup, setsid, disown or a trailing & is never woken when it ends, and only a sentence in CLAUDE.md asks it not to
priority: P2
effort: S
status: done
classes: infra
feature: executable-instructions
milestone: v0.7.6
touches: .claude/hooks/detached_run_guard.py, .claude/hooks/guard.py, .claude/settings.json, tests/unit/test_detached_run_guard.py, docs/apparatus.md, docket.toml
added: 2026-12-26
closed: 2026-12-26
pr: 2457
payoff: a session can no longer wait on a run that nothing will report the end of
tests: tests/unit/test_detached_run_guard.py::test_a_command_that_leaves_a_process_running_is_refused, tests/unit/test_detached_run_guard.py::test_bash_leaves_a_process_running_where_the_guard_says_so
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

**Built 2026-12-26.** `.claude/hooks/detached_run_guard.py` runs on every Bash
call, beside the other guards there. It refuses a trailing `&` that nothing in
the command waits for or kills, `disown`, and `setsid --fork`. The tests compare
its verdicts with what bash does.

Two choices that the audit's proposal did not make:

1. `nohup` and `setsid` on their own are allowed. Each runs its command in the
   foreground and returns when it ends, so the harness tracks the run. The
   detaching is done by the `&`, by `disown` or by `setsid --fork`.
   The test that runs bash leaves `setsid` out, because macOS has no such
   program. The three readings of it were run once by hand on 2026-12-26, with
   util-linux 2.39.3, and each agreed with the guard.
2. A `wait` counts only in the shell that started the run. `(run &); wait`
   returns at once.

`CLAUDE.md` still says "never with `nohup`, a trailing `&` or `setsid`". The
thread that owns that file cuts the clause once this is merged. The rest of that
rule stays, because no guard can see a session about to end its turn.

**Documents checked 2026-12-26.** `docs/apparatus.md` § "Wired hooks" lists the
guards, and now names this one. No skill and no path-scoped rule repeats the
instruction.
