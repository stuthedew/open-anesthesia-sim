"""Refuse a Bash command that leaves a process running after it returns, as a `PreToolUse` hook.

**What it promises.** It refuses a command that bash would return from while a
process it started is still running, in the three spellings that do that:

- a command ended by `&`, unless a later command in the same string waits for
  it or ends it: `wait` in the same shell, or `kill`, `pkill` or `killall`
  anywhere after it;
- `disown`, which takes a job off the list that `wait` reads;
- `setsid --fork`, which returns at once and leaves its program running.

`nohup` and `setsid` on their own are allowed, because each then runs its
command in the foreground and returns when it ends. A `trap` whose command
kills something is read as ending what the string started, since a script that
starts a server often stops it that way.

**Why it is refused.** The harness wakes a session when a command it is
tracking ends. It tracks the command, never a process that the command left
behind. On 2026-10-25 a Projects thread started two long runs with `nohup sh -c
'...' &` and ended its turn to wait for them. A container restart killed both,
nothing told the thread, and it sat idle for about seven hours (`PL-D1FD`).
`run_in_background` on the Bash tool runs the same command and does wake the
session, so the refusal costs one retry and no capability.

**What it does not read.** A string handed to another shell, as in `sh -c 'x
&'`, a `coproc`, and a program that detaches itself, such as `tmux` or a
daemon. Each is a row of `KNOWN_GAPS` in
`tests/unit/test_detached_run_guard.py`, held to the verdict it gets today, and
filed as an item only once a session is seen writing it.

Where one command ends is the answer of `shell_split.py`, which the Bash guards
share. A command that bash itself would refuse is let through.
"""

from __future__ import annotations

import hook_input
import shell_split

#: The programs that end a process a command started.
ENDS_A_PROCESS = ("kill", "pkill", "killall")


def _forks(arguments: list[str]) -> bool:
    """Whether `setsid`, handed `arguments`, forks its program and returns without waiting for it.

    Read as util-linux's `setsid` reads them: `-f` or `--fork` forks, `-w` or
    `--wait` waits for the program all the same, and the first word that is no
    option is the program.
    """
    fork = waits = False
    for word in arguments:
        if not word.startswith("-") or word == "--":
            break
        if word.startswith("--"):
            fork, waits = fork or word == "--fork", waits or word == "--wait"
        else:
            fork, waits = fork or "f" in word, waits or "w" in word
    return fork and not waits


def _parentheses(segment: list[str], which: str) -> int:
    """How many of `segment`'s words are the operator `which`, rather than a quoted one."""
    return sum(1 for word in segment if isinstance(word, shell_split.Operator) and word == which)


def _ended(later: list[list[str]]) -> bool:
    """Whether a command in `later` waits for, or ends, a process started just before them.

    `wait` waits only for the jobs of the shell it runs in, so one counts only
    where no `(` or `)` has moved the string to another shell in between. A
    process is ended by its number or its name from any shell.
    """
    depth = 0
    for segment in later:
        opened = _parentheses(segment, "(")
        program = shell_split.program_words(segment)
        if program and shell_split.basename(program[0]) in ENDS_A_PROCESS:
            return True
        if shell_split.builtin_words(segment)[:1] == ["wait"] and depth == 0 and not opened:
            return True
        depth += opened - _parentheses(segment, ")")
    return False


def left_running(command: str) -> str | None:
    """The spelling in `command` that leaves a process running after it returns, or None."""
    cut = shell_split.segments(command)
    if cut is None:
        return None
    segments = [segment for segment, _ in cut]
    builtins = [shell_split.builtin_words(segment) for segment in segments]
    if any(words[:1] == ["trap"] and "kill" in " ".join(words[1:]) for words in builtins):
        return None
    for index, (segment, separator) in enumerate(cut):
        if builtins[index][:1] == ["disown"]:
            return "disown"
        program = shell_split.program_words(segment)
        if program and shell_split.basename(program[0]) == "setsid" and _forks(program[1:]):
            return "setsid --fork"
        if separator == "&" and not _ended(segments[index + 1 :]):
            return "&"
    return None


DETACHED_RUN_REASON = (
    "This command leaves a process running after it returns (`{spelling}`). The harness "
    "tracks the command and not that process, so nothing will wake this session when the "
    "process ends, fails, or is killed by a container restart. A thread waited about seven "
    "hours on two such runs that had already died (`PL-D1FD`).\n\n"
    "Run the same command without `{spelling}`, and set `run_in_background: true` on the Bash "
    "call. The session is then woken when it ends. If you will end your turn to wait for it, "
    "schedule a check-in with `send_later` first, because a container restart kills a tracked "
    "run too.\n\n"
    "For a helper that only this command needs, such as a server to test against, end it in "
    "the same command:\n\n"
    "    server & pid=$!; curl localhost:8000; kill $pid\n\n"
    "To run several commands at once, finish the string with `wait`."
)


def decide(payload: str) -> str:
    """The refusal of a call in `payload` that leaves a process running, or ""."""
    call = hook_input.bash_call(payload)
    if call is None:
        return ""
    spelling = left_running(call.command)
    if spelling is None:
        return ""
    return hook_input.deny(
        "detached-run-guard", "detached-run", DETACHED_RUN_REASON.format(spelling=spelling), payload
    )
