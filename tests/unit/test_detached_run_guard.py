"""Tests for the detached-run guard, `.claude/hooks/detached_run_guard.py`.

The guard refuses a Bash command that returns while a process it started is
still running, because nothing wakes a session when such a process ends
(`PL-D1FD`, `PL-789W`). The delicate half is what it lets through: running
commands side by side, and a server that one command starts and stops, are both
written with the `&` it refuses elsewhere.
"""

from __future__ import annotations

import json
import shlex
import shutil
import subprocess
from pathlib import Path

import detached_run_guard
import guard as entry_point
import pytest

REPO = Path(__file__).resolve().parents[2]
HOOK = REPO / ".claude" / "hooks" / "guard.sh"
GUARD = "detached-run-guard"

#: Each command that leaves a process running, and the spelling that does it.
DETACHED = (
    # `PL-D1FD`'s own command, with its two runs shortened.
    ("nohup sh -c 'make check > a.log; make mutate > b.log' > /dev/null 2>&1 &", "&"),
    ("sleep 600 &", "&"),
    ("sleep 600 > /tmp/log 2>&1 & echo $!", "&"),
    ("sleep 600 &> /tmp/log &", "&"),
    ("setsid sleep 600 &", "&"),
    ("cd /tmp && sleep 600 &\necho started", "&"),
    ("for i in 1 2; do sleep 600 & done", "&"),
    ("{ sleep 600; echo done; } &", "&"),
    # The wait comes before the last run, or in a shell that did not start it.
    ("sleep 1 & wait; sleep 600 &", "&"),
    ("(sleep 600 &); wait", "&"),
    ("sleep 600 & (wait)", "&"),
    # A word that is not the command does not end the run.
    ("sleep 600 & echo wait", "&"),
    ("sleep 600 & echo 'kill it later'", "&"),
    # `disown` hides the job from the `wait` after it.
    ("sleep 600 & disown; wait", "disown"),
    ("sleep 600 & pid=$!; disown $pid; kill -0 $pid", "disown"),
    ("setsid --fork sleep 600", "setsid --fork"),
    ("nohup setsid -f sleep 600", "setsid --fork"),
    ("setsid -cf sleep 600", "setsid --fork"),
)

ALLOWED = (
    "make check",
    "make check > /tmp/log 2>&1 && tail /tmp/log",
    "make check |& tail -5",
    "make check &> /tmp/log",
    # Side by side, with the string waiting for each.
    "sleep 1 & sleep 2 & wait",
    "for i in 1 2; do sleep 1 & done; wait",
    "(sleep 1 & wait)",
    "sleep 1 & pid=$!; wait $pid",
    "timeout 5 sleep 600 &\nwait",
    # Started and stopped by one command.
    "python3 -m http.server & pid=$!; curl localhost:8000; kill $pid",
    "python3 -m http.server & sleep 1; curl localhost:8000; pkill -f http.server",
    "trap 'kill $pid' EXIT; python3 -m http.server & pid=$!; curl localhost:8000",
    # Each of these runs its program in the foreground.
    "nohup make check > /tmp/log 2>&1",
    "setsid make check",
    "setsid --fork --wait make check",
    "setsid make check --fork",
    # An `&` that is text.
    "git commit -m 'Tom & Jerry'",
    "echo a \\& b",
    "curl 'https://example.org/?a=1&b=2'",
    "echo hi  # sleep 600 &",
    "cat > notes.md <<'EOF'\nsleep 600 &\nEOF",
    "[[ a && b ]] && echo $(( 6 & 3 ))",
    "echo hi >&2",
    # bash refuses this one itself.
    "echo 'unclosed &",
)

#: Commands that leave a process running and are let through, each a reading
#: the guard does not make. A row moves to `DETACHED` when the guard learns it.
KNOWN_GAPS = ("sh -c 'sleep 600 &'", "coproc sleep 600", "tmux new-session -d 'sleep 600'")


def _decision(command: str, name: str = GUARD) -> dict[str, str] | None:
    """What the entry point answers for one Bash call, or `None` if it stayed quiet."""
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    result = subprocess.run(
        ["bash", str(HOOK), name], input=payload, capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    if not result.stdout.strip():
        return None
    decided: dict[str, str] = json.loads(result.stdout)["hookSpecificOutput"]
    return decided


@pytest.mark.parametrize(("command", "spelling"), DETACHED)
def test_a_command_that_leaves_a_process_running_is_refused(command: str, spelling: str) -> None:
    assert detached_run_guard.left_running(command) == spelling


@pytest.mark.parametrize("command", ALLOWED)
def test_a_command_that_ends_what_it_started_is_let_through(command: str) -> None:
    assert detached_run_guard.left_running(command) is None


@pytest.mark.parametrize("command", KNOWN_GAPS)
def test_a_known_gap_still_gets_the_verdict_it_is_listed_with(command: str) -> None:
    assert detached_run_guard.left_running(command) is None


def test_the_refusal_reaches_the_session_and_says_what_to_do_instead() -> None:
    """Run through `guard.sh`, as Claude Code runs it, in the group its settings wire."""
    assert entry_point.selected(GUARD) is not None
    decision = _decision("sleep 600 &", "pre-bash")
    assert decision is not None
    assert decision["permissionDecision"] == "deny"
    reason = decision["permissionDecisionReason"]
    assert "run_in_background: true" in reason
    assert "send_later" in reason
    assert _decision("sleep 1 & wait", "pre-bash") is None


def test_the_command_the_refusal_suggests_is_allowed() -> None:
    (suggested,) = (
        line.strip()
        for line in detached_run_guard.DETACHED_RUN_REASON.splitlines()
        if line.startswith("    ")
    )
    assert detached_run_guard.left_running(suggested) is None


def test_a_call_to_another_tool_is_not_judged() -> None:
    payload = json.dumps({"tool_name": "Write", "tool_input": {"command": "sleep 600 &"}})
    assert detached_run_guard.decide(payload) == ""


@pytest.mark.skipif(shutil.which("setsid") is None, reason="needs util-linux's setsid")
@pytest.mark.parametrize(
    ("command", "leaves_one"),
    [
        ("sleep {s} &", True),
        ("(sleep {s} &); wait", True),
        ("setsid --fork sleep {s}", True),
        ("sleep {s} & disown; wait", True),
        ("sleep {s} & wait", False),
        ("setsid sleep {s}", False),
        ("setsid --fork --wait sleep {s}", False),
    ],
)
def test_bash_leaves_a_process_running_where_the_guard_says_so(
    command: str, leaves_one: bool, tmp_path: Path
) -> None:
    """The guard's reading is held to what bash does.

    The program marks its end with a file, so whether the file is there when
    bash returns says whether bash returned before it.
    """
    done = tmp_path / "done"
    script = tmp_path / "program"
    script.write_text(f"#!/bin/sh\nsleep 0.5\n: > {shlex.quote(str(done))}\n", encoding="utf-8")
    script.chmod(0o755)
    spelled = command.format(s="600").replace("sleep 600", shlex.quote(str(script)))
    subprocess.run(
        ["bash", "-c", spelled],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=20,
    )
    assert done.exists() is not leaves_one
    assert (detached_run_guard.left_running(spelled) is not None) is leaves_one
